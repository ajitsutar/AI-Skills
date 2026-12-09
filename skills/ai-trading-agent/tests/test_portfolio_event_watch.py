"""Offline portfolio evidence, mandate and independent-assessment regressions."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import portfolio_event_watch as watch
from portfolio_event_sources import acquire


def fixture():
    def read(kind):
        return json.loads((ROOT / f"examples/portfolio-event-watch-{kind}.json").read_bytes())
    return read("mandate"), read("evidence")


def assessment(plan, blind):
    return {
        "reviewer": "Fixture independent reviewer",
        "as_of": plan["as_of"],
        "evidence_packet_sha256": blind["evidence_packet_sha256"],
        "decisions": [
            {"sleeve_id": sleeve["id"], "symbol": symbol, "recommendation": "HOLD",
             "rationale": ("Sample issuer exposure merits patience." if symbol=="EXAMPLE-A" else
                           "No dated source evidence was available for this holding."),
             "evidence_ids": ["alpha-q1"] if symbol=="EXAMPLE-A" else []}
            for sleeve in plan["sleeves"] for symbol in sleeve["positions"]
        ]
    }


def view(plan, evidence):
    return watch.review(plan, evidence)["sleeves"][0]["positions"][0]


def add_headlines(evidence, direction):
    titles = (["Alpha Example reports weak demand","Alpha Example earnings miss estimates"] if direction<0 else
              ["Alpha Example demand improves","Alpha Example earnings beat estimates"])
    evidence["source_files"] = []
    sym = "EXAMPLE-A"
    evidence["coverage"].append({"symbol":sym,"channel":"sentiment","status":"partial","checked_at":evidence["as_of"],
                                 "detail":"Two original publisher feeds examined."})
    for i,(host,title) in enumerate(zip(("gazette.example","daily.example"),titles)):
        sid = "publisher-"+str(i)
        item = "news-"+str(i)
        sha = str(i+1)*64
        url = "https://"+host
        evidence["events"].append({"id":item,"symbol":sym,"kind":"sentiment","source":sid,"summary":title,
            "published_at":"2025-05-08T12:00:00Z","available_at":evidence["as_of"],"evidence_sha256":sha,
            "underlying_event_id":"story-"+str(i),"url":url+"/article",
            "details":{"polarity":direction,"basis":"headline_language","matched_issuer_ids":[sym],
                       "issuer_aliases":[sym,"Alpha Example"]}})
        evidence["source_files"].append({"source_id":sid,"adapter":"publisher_rss","status":"ok","parse_status":"parsed",
            "raw_sha256":sha,"checked_at":evidence["as_of"],"url":url+"/rss","symbols":[sym]})


class PortfolioEventWatchTests(unittest.TestCase):
    def test_whitespace_in_original_publisher_title_is_retained_in_blind_and_normal_review(self):
        plan,evidence = fixture()
        add_headlines(evidence,-1)
        event = evidence["events"][-1]
        event["summary"] = "  " + event["summary"] + " "
        for blind in [True,False]:
            output = watch.review(plan,evidence,evidence_only=blind)
            sources = output["packet"]["sources"] if blind else output["sources"]
            self.assertEqual(next(s["summary"] for s in sources if s["id"]==event["id"]), event["summary"])
        self.assertEqual(view(plan,evidence)["sentiment_veto_evidence_ids"], ["news-0","news-1"])
        event["summary"] = "  "
        with self.assertRaisesRegex(ValueError,"EVENT_SUMMARY"):
            watch.review(plan,evidence)

    def test_corroborated_buy_and_hold_for_both_sleeve_mandates(self):
        plan, evidence = fixture()
        report = watch.review(plan, evidence)
        active, monthly = report["sleeves"]
        self.assertEqual(active["positions"][0]["recommendation"], "BUY")
        self.assertEqual(active["positions"][1]["confidence"], "insufficient")
        self.assertEqual(len(active["positions"][1]["coverage"]), 5)
        self.assertEqual([p["model_view"] for p in monthly["positions"]], ["BUY"])
        self.assertEqual(monthly["positions"][0]["recommendation"], "HOLD")
        self.assertEqual(monthly["next_review_at"], plan["sleeves"][1]["next_review_at"])
        self.assertFalse(report["execution_authorized"])

    def test_negative_conflict_reiteration_and_issuer_periods(self):
        plan, evidence = fixture()
        earns, rating = evidence["events"]
        earns["details"]["actual"] = 0.8
        self.assertEqual(view(plan,evidence)["confidence"], "conflicting")
        rating["details"].update(action="downgraded", old="Buy", new="Hold")
        self.assertEqual(view(plan,evidence)["recommendation"], "SELL")
        for field,value in [("comparison_period","2024Q4"),("comparison_basis","GAAP"),
                            ("comparison_unit","EUR"),("comparison_at",earns["published_at"])]:
            changed = deepcopy(evidence)
            changed["events"][0]["details"][field] = value
            self.assertEqual(view(plan,changed)["confidence"], "insufficient")
        for updates in [dict(firm=""),dict(action="reiterated"),dict(new="Strong Buy")]:
            changed = deepcopy(evidence)
            changed["events"][1]["details"].update(updates)
            self.assertEqual(view(plan,changed)["recommendation"], "HOLD")

    def test_syndication_and_newer_nonreport(self):
        plan, evidence = fixture()
        news = evidence["events"]
        notice = dict(deepcopy(news[0]),id="scheduled",published_at="2025-05-08T14:00:00Z",
                      available_at="2025-05-08T15:00:00Z",summary="Issuer will announce another earnings call.",
                      details={"period":"2025Q2"})
        news.append(notice)
        self.assertEqual(view(plan,evidence)["model_view"], "BUY")
        for row in news:
            row["underlying_event_id"] = "one-economic-event"
        self.assertEqual(view(plan,evidence)["model_view"], "HOLD")
        for row in news:
            row.pop("underlying_event_id")
        news[1]["url"] = news[0]["url"]
        self.assertEqual(view(plan,evidence)["model_view"], "HOLD")

    def test_year_ago_comparators_and_new_uncompared_release(self):
        plan, evidence = fixture()
        eps = evidence["events"][0]
        eps["details"].update(comparison_kind="prior_year",comparison_period="2024Q1")
        self.assertEqual(view(plan,evidence)["model_view"],"BUY")
        eps["details"]["comparison_period"] = "2024Q4"
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")
        eps["details"].update(period="2025-04-30",comparison_period="2024-04-30")
        self.assertEqual(view(plan,evidence)["model_view"],"BUY")
        evidence["events"].append(dict(deepcopy(eps),id="new-release",published_at="2025-05-08T19:00:00Z",
                                       available_at=plan["as_of"],details={"reported_release":True}))
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")

    def test_observed_date_only_issuer_facts_and_consensus(self):
        plan, evidence = fixture()
        eps = evidence["events"][0]
        eps["published_at"] = None
        eps["details"]["publication_date"] = "2025-05-07"
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")
        eps["details"].update(comparison_kind="prior_year",comparison_period="2024Q1")
        self.assertEqual(view(plan,evidence)["model_view"],"BUY")

    def test_confirmed_development_guidance_and_supporting_sentiment(self):
        plan, evidence = fixture()
        e, r = evidence["events"]
        e.update(kind="guidance", details={"metric":"revenue","period":"2025Q2","action":"lowered"})
        r.update(kind="material", details={"confirmed":True,"impact":"negative","development":"Material loss of a customer."})
        evidence["coverage"][0]["channel"] = "guidance"
        evidence["coverage"][1]["channel"] = "material"
        self.assertEqual(view(plan,evidence)["model_view"],"SELL")
        r["details"]["confirmed"] = False
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")
        r.update(kind="sentiment",details={"polarity":-1})
        evidence["coverage"][1]["channel"] = "sentiment"
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")
        e["details"].update(action="withdrawn")
        self.assertFalse(any(r["counts_for_corroboration"] for r in view(plan,evidence)["considered"]))

    def test_independent_sentiment_can_veto_corroborated_buy_or_sell(self):
        for opposite in [-1,1]:
            plan,evidence = fixture()
            if opposite>0:
                evidence["events"][0]["details"]["actual"] = 0.8
                evidence["events"][1]["details"].update(action="downgraded",old="Buy",new="Hold")
            add_headlines(evidence,opposite)
            primary = "BUY" if opposite<0 else "SELL"
            row = view(plan,evidence)
            self.assertEqual((row["view_before_sentiment"],row["model_view"],row["confidence"]),(primary,"HOLD","conflicting"))
            self.assertEqual(row["sentiment_veto_evidence_ids"],["news-0","news-1"])
            self.assertIn("independently sourced",row["rationale"])
            evidence["events"] = evidence["events"][2:]
            self.assertEqual((view(plan,evidence)["model_view"],view(plan,evidence)["confidence"]),("HOLD","insufficient"))
            self.assertNotIn("sentiment_veto_evidence_ids",json.dumps(watch.review(plan,evidence,evidence_only=True)))

    def test_weak_repeated_misattributed_or_stale_headlines_cannot_veto(self):
        plan,base = fixture()
        add_headlines(base,-1)
        for change in ("alone","same origin","same topic","same event","same title","shared domain",
                       "same story as earnings","wrong direction","syndicated","multi issuer","no coverage",
                       "no receipt","unsupported language","unheld named company","opposing mixed","weak","stale source","missing issuer"):
            with self.subTest(change=change):
                evidence = deepcopy(base)
                a,b = evidence["events"][-2:]
                sa,sb = evidence["source_files"]
                if change=="alone": evidence["events"].pop()
                if change=="same origin":
                    a["details"]["publisher_origin"] = b["details"]["publisher_origin"] = "Same Agency"
                if change=="same topic": b["summary"] = "Alpha Example demand declines"
                if change=="same event": b["underlying_event_id"] = a["underlying_event_id"]
                if change=="same title": b["summary"] = a["summary"]
                if change=="shared domain":
                    b["url"] = "https://news.gazette.example/2"
                    sb["url"] = "https://markets.gazette.example/rss"
                if change=="same story as earnings": b["url"] = evidence["events"][0]["url"]+"?mirror=1"
                if change=="wrong direction": b["summary"] = "Alpha Example earnings beat estimates"
                if change=="syndicated": b["details"]["syndicated"] = True
                if change=="multi issuer": b["details"]["matched_issuer_ids"].append("EXAMPLE-B")
                if change=="no coverage": evidence["coverage"][-1]["status"] = "unavailable"
                if change=="no receipt": sb["parse_status"] = "unavailable"
                if change=="unsupported language": b["summary"] = "Alpha Example and a partner see weak earnings"
                if change=="unheld named company": b["summary"] = "Alpha Example says Acme's earnings fell"
                if change=="opposing mixed": b["summary"] = "Alpha Example earnings improved from a weak quarter"
                if change=="weak": b["details"]["polarity"] = -0.2
                if change=="stale source": sb["checked_at"] = "2025-05-03T12:00:00Z"
                if change=="missing issuer": b["summary"] = "An anonymous company reported weak earnings"
                row = view(plan,evidence)
                self.assertEqual(row["model_view"],"BUY")
                self.assertEqual(row["sentiment_veto_evidence_ids"],[])

    def test_coverage_stale_absent_and_newer_failure(self):
        plan,evidence = fixture()
        old_check = evidence["coverage"][0]
        old_check.update(source_id="official",checked_at="2025-05-07T23:00:00Z")
        evidence["coverage"].append(dict(old_check,status="unavailable",checked_at=plan["as_of"]))
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")
        evidence["coverage"].append(dict(old_check,source_id="separate-witness"))
        self.assertEqual(view(plan,evidence)["model_view"],"BUY")
        plan["coverage_max_age_hours"] = 1
        self.assertEqual(view(plan,evidence)["model_view"],"HOLD")
        plan,evidence = fixture()
        plan["max_age_days"] = {"ratings":1}
        self.assertIn("alpha-rating",view(plan,evidence)["stale_evidence_ids"])

    def test_date_only_and_later_information(self):
        plan,evidence = fixture()
        rating = evidence["events"][1]
        rating.update(published_at=None,details=dict(rating["details"],publication_date="2025-05-07"))
        evidence["events"].append(dict(deepcopy(rating),id="later",available_at="2025-06-02T10:00:00Z"))
        blind = watch.review(plan,evidence,evidence_only=True)["packet"]
        self.assertEqual(next(r for r in blind["sources"] if r["id"]=="alpha-rating")["availability"],"publication_date_only")
        self.assertEqual(blind["exclusions"],[{"id":"later","symbol":"EXAMPLE-A","availability":"future"}])
        self.assertEqual(view(plan,evidence)["model_view"],"BUY")
        same_day = dict(deepcopy(rating),id="same-day-action",details=dict(rating["details"],action="downgraded",old="Buy",new="Hold"))
        evidence["events"].append(same_day)
        self.assertEqual(view(plan,evidence)["confidence"],"conflicting")
        evidence["as_of"] = "2025-05-09T20:00:00Z"
        with self.assertRaisesRegex(ValueError,"SOURCE_SNAPSHOT_AFTER"):
            watch.review(plan,evidence)

    def test_blinding_provenance_and_independent_disagreement(self):
        plan,evidence = fixture()
        evidence["source_files"] = [{"source_id":"wire","url":evidence["events"][1]["url"],
                                     "raw_path":"raw/rating.raw","raw_sha256":"b"*64,"checked_at":plan["as_of"]}]
        rating = evidence["events"][1]
        rating.update(evidence_path="raw/rating.raw",locator="RSS item number 1")
        blind = watch.review(plan,evidence,evidence_only=True)
        serial = json.dumps(blind).lower()
        for prohibited in ["model_view","confidence","recommendation","rationale","counts_for_corroboration","polarity"]:
            self.assertNotIn(prohibited,serial)
        self.assertEqual(blind["packet"]["source_files"][0]["raw_path"],"raw/rating.raw")
        self.assertIn("RSS item number 1",json.dumps(blind))
        author = assessment(plan,blind)
        report = watch.review(plan,evidence,author)
        row = report["sleeves"][0]["positions"][0]
        self.assertTrue(row["views_disagree"])
        self.assertEqual(row["independent_assessment"]["recommendation"],"HOLD")
        self.assertEqual(row["model_view"],"BUY")
        evidence["events"].append(dict(deepcopy(rating),id="tone",kind="sentiment",details={"polarity":0.8}))
        author = assessment(plan,watch.review(plan,evidence,evidence_only=True))
        evidence["events"][-1]["details"]["polarity"] = -0.2
        with self.assertRaisesRegex(ValueError,"PACKET_MISMATCH"):
            watch.review(plan,evidence,author)

    def test_independent_requires_complete_dated_source_citations(self):
        plan,evidence = fixture()
        author = assessment(plan,watch.review(plan,evidence,evidence_only=True))
        with self.assertRaisesRegex(ValueError,"CROSS_ISSUER"):
            watch.review(plan,evidence,dict(author,decisions=[dict(author["decisions"][1],evidence_ids=["alpha-q1"])]))
        with self.assertRaisesRegex(ValueError,"FRESH_CITATION"):
            watch.review(plan,evidence,dict(author,decisions=[dict(author["decisions"][1],recommendation="BUY")]))
        with self.assertRaisesRegex(ValueError,"ALL_SLEEVE"):
            watch.review(plan,evidence,dict(author,decisions=author["decisions"][:1]))
        with self.assertRaisesRegex(ValueError,"PACKET_MISMATCH"):
            watch.review(plan,evidence,dict(author,as_of="2025-05-09T20:00:00Z"))
        with self.assertRaisesRegex(ValueError,"BLIND_PACKET"):
            watch.review(plan,evidence,author,evidence_only=True)

    def test_cli_runs_stdlib_only(self):
        cmd = [sys.executable,"-B","-S",str(ROOT/"scripts/portfolio_event_watch.py"),
               str(ROOT/"examples/portfolio-event-watch-mandate.json"),
               str(ROOT/"examples/portfolio-event-watch-evidence.json"),"--evidence-only"]
        proc = subprocess.run(cmd,capture_output=True,text=True,check=True)
        self.assertEqual(len(json.loads(proc.stdout)["evidence_packet_sha256"]),64)

    def test_imported_issuer_and_publisher_bytes_to_independent_review(self):
        cutoff = "2025-05-20T14:00:00Z"
        sources = [
            ("ir","issuer_release","https://ir.example.invalid/q1",
             '<h1>Alpha Reports First Quarter Fiscal 2025 Results</h1>'
             '<meta property="article:published_time" content="2025-05-19T12:00:00Z">'
             '<p>First Quarter Fiscal 2025 Results</p>'
             '<li>GAAP net income attributable to Alpha shareholders was $20 million, or $0.50 per diluted share, '
             'compared with $10 million, or $0.22 per diluted share in the first quarter of 2024.</li>'),
            ("wire","publisher_rss","https://wire.example.invalid/rss",
             '<rss><channel><item><title>Luna Research upgrades Alpha to Buy from Hold</title>'
             '<link>https://wire.example.invalid/alpha</link><pubDate>Tue, 20 May 2025 10:00:00 GMT</pubDate>'
             '</item></channel></rss>')]
        for sid,host,title in [("daily","daily.example","Alpha reports weak demand"),
                               ("journal","journal.example","Alpha earnings miss estimates")]:
            sources.append((sid,"publisher_rss","https://"+host+"/feed",
                            "<rss><channel><item><title>"+title+"</title><link>https://"+host+"/story</link>"
                            "<pubDate>Tue, 20 May 2025 10:15:00 GMT</pubDate></item></channel></rss>"))
        req = {"as_of":cutoff,"holdings":[{"symbol":"ALFA","company":"Alpha"}],
               "retention_basis":"Synthetic release and publisher feed","sources":[]}
        plan = {"as_of":cutoff,"sleeves":[{"id":"demo","mandate":"discretionary","next_review_at":None,"positions":["ALFA"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            captures = {}
            for sid,adapter,url,body in sources:
                raw = body.encode()
                (root / (sid+".raw")).write_bytes(raw)
                captures[sid] = {"status":"ok","observed_at":cutoff,"url":url,"sha256":hashlib.sha256(raw).hexdigest()}
                req["sources"].append({"id":sid,"adapter":adapter,"url":url,"symbols":["ALFA"]})
            (root/"captures.json").write_text(json.dumps(captures))
            bundle = root/"verified"
            evidence = acquire(req,bundle,root)
            blind = watch.review(plan,evidence,evidence_only=True)
            self.assertEqual({s["raw_path"] for s in blind["packet"]["source_files"]},
                             {"raw/ir.raw","raw/wire.raw","raw/daily.raw","raw/journal.raw"})
            eps = next(r for r in blind["packet"]["sources"] if r["facts"].get("actual")==0.5)
            self.assertEqual(eps["facts"]["comparison_period"],"Q1 FY2024")
            self.assertEqual(hashlib.sha256((bundle/eps["evidence_path"]).read_bytes()).hexdigest(),eps["evidence_sha256"])
            authored = {"reviewer":"Independent test analyst","as_of":cutoff,"evidence_packet_sha256":blind["evidence_packet_sha256"],
                        "decisions":[{"sleeve_id":"demo","symbol":"ALFA","recommendation":"BUY","rationale":"Reported results exceed last year.",
                                      "evidence_ids":[eps["id"]]}]}
            row = watch.review(plan,evidence,authored)["sleeves"][0]["positions"][0]
            self.assertEqual((row["view_before_sentiment"],row["model_view"],row["independent_assessment"]["recommendation"]),
                             ("BUY","HOLD","BUY"))
            self.assertEqual(len(row["sentiment_veto_evidence_ids"]),2)

    def test_raw_only_citation_and_clock_issuer_digest_failures(self):
        cutoff = "2025-05-20T14:00:00Z"
        literal = "On May 19, 2025, Alpha announced a binding contract to expand capacity."
        old = "On April 1, 2025, Alpha completed an earlier facility study."
        body = ("<rss><channel><description>"+literal+" "+old+"</description></channel></rss>").encode()
        sha = hashlib.sha256(body).hexdigest()
        url = "https://wire.example.invalid/press"
        h = [{"symbol":"ALFA","company":"Alpha"},{"symbol":"BETA","company":"Beta Example"}]
        req = {"as_of":cutoff,"holdings":h,"retention_basis":"Synthetic public-source example",
               "sources":[{"id":"wire","adapter":"publisher_rss","symbols":["ALFA","BETA"],"url":url}]}
        plan = {"as_of":cutoff,"sleeves":[{"id":"demo","mandate":"discretionary","next_review_at":None,
                                            "positions":["ALFA","BETA"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root/"wire.raw").write_bytes(body)
            (root/"captures.json").write_text(json.dumps({"wire":{"status":"ok","observed_at":cutoff,"url":url,"sha256":sha}}))
            bundle = root/"out"
            evidence = acquire(req,bundle,root)
            self.assertFalse(evidence["events"])
            pin = watch.review(plan,evidence,evidence_only=True)["evidence_packet_sha256"]
            raw = {"source_id":"wire","sha256":sha,"excerpt":literal,"published_at":"2025-05-19T09:00:00Z",
                   "publication_basis":"reviewer_attributed"}
            opinion = {"sleeve_id":"demo","symbol":"ALFA","recommendation":"BUY","evidence_ids":[],
                       "raw_citations":[raw],"rationale":"The reported contract expands capacity."}
            wait = {"sleeve_id":"demo","symbol":"BETA","recommendation":"HOLD","evidence_ids":[],
                    "rationale":"No dated company-specific evidence."}
            author = {"reviewer":"Independent reader","as_of":cutoff,"evidence_packet_sha256":pin,"decisions":[opinion,wait]}
            report = watch.review(plan,evidence,author,bundle=bundle)
            row = report["sleeves"][0]["positions"][0]
            self.assertTrue(row["views_disagree"])
            self.assertEqual(row["model_view"],"HOLD")
            ref = row["independent_assessment"]["verified_raw_citations"][0]
            self.assertIn("time supplied by reviewer",ref["publication_precision"])
            self.assertEqual(ref["observed_at"],cutoff)
            for changes,error in [
                    ({"published_at":"2025-05-21T10:00:00Z"},"PUBLICATION_FUTURE"),
                    ({"published_at":"2025-05-18T09:00:00Z"},"DATE_ABSENT"),
                    ({"published_at":"2025-04-01T10:00:00Z","excerpt":old},"FRESH_CITATION"),
                    ({"excerpt":"On May 19, 2025, Alpha signed something completely different."},"EXCERPT_MISSING"),
                    ({"sha256":"0"*64},"DIGEST_MISMATCH"),
                    ({"publication_basis":"first_observed","published_at":None},"FRESH_CITATION")]:
                with self.subTest(changes=changes), self.assertRaisesRegex(ValueError,error):
                    modified = dict(opinion,raw_citations=[dict(raw,**changes)])
                    watch.review(plan,evidence,dict(author,decisions=[modified,wait]),bundle=bundle)
            with self.assertRaisesRegex(ValueError,"ISSUER_ATTRIBUTION"):
                watch.review(plan,evidence,dict(author,decisions=[dict(opinion,symbol="BETA")]),bundle=bundle)
            with self.assertRaisesRegex(ValueError,"REQUIRE_BUNDLE"):
                watch.review(plan,evidence,author)
            (bundle/"raw/wire.raw").write_bytes(body.replace(b"Alpha",b"Gamma"))
            with self.assertRaisesRegex(ValueError,"HASH_MISMATCH|DIGEST_MISMATCH"):
                watch.review(plan,evidence,author,bundle=bundle)

    @unittest.skipUnless(os.name=="nt" and not os.getenv("PORTFOLIO_WATCH_SHORT_TEMP_CHILD"),"Windows short TEMP alias qualification")
    def test_full_module_with_real_windows_short_temp(self):
        import ctypes
        from ctypes import wintypes
        with tempfile.TemporaryDirectory() as tmp:
            owned = Path(tmp).resolve()/"Long directory for portfolio watch temporary fixtures"
            owned.mkdir()
            get_short = ctypes.WinDLL("kernel32",use_last_error=True).GetShortPathNameW
            get_short.argtypes = (wintypes.LPCWSTR,wintypes.LPWSTR,wintypes.DWORD)
            get_short.restype = wintypes.DWORD
            buffer = ctypes.create_unicode_buffer(32768)
            self.assertTrue(0<get_short(str(owned),buffer,len(buffer))<len(buffer))
            short = Path(buffer.value)
            if short==owned:
                self.skipTest("No distinct filesystem short name")
            self.assertEqual(short.resolve(),owned)
            env = dict(os.environ,TEMP=str(short),TMP=str(short),TMPDIR=str(short),PORTFOLIO_WATCH_SHORT_TEMP_CHILD="1")
            proc = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve())],env=env,capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)


if __name__ == "__main__":
    unittest.main()

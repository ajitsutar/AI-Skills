import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import news_universe as nu


class NewsUniverseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.plan = json.loads((ROOT/"examples/news-universe-fictional.json").read_bytes())
        self.raw = (ROOT/"examples/news-universe-fictional.xml").read_bytes()
        (self.root/"news-universe-fictional.xml").write_bytes(self.raw)

    def capture(self, data, at, name="revision.xml", sid="fictional-wire"):
        (self.root/name).write_bytes(data)
        self.plan["captures"].append({"source_id": sid, "observed_at": at, "status":"ok",
                                     "path":name, "sha256":hashlib.sha256(data).hexdigest()})

    def result(self):
        return nu.replay(self.plan, self.root)["results"]

    def test_publisher_plan_and_sitemap(self):
        universe={k:copy.deepcopy(self.plan[k]) for k in ("strategy_id","members","cutoffs")}
        universe["retention_basis"]="Fictional local replay"
        planned=nu.publisher_plan(universe,["marketwatch","benzinga","newswire","pr-newswire","globenewswire",
                                            "yahoo-finance","cnbc","motley-fool","bloomberg-markets"])
        self.assertEqual(len(planned["sources"]),9)
        source=next(s for s in planned["sources"] if s["id"]=="newswire")
        self.assertEqual((source["source_kind"],source["adapter"]),("wire","news_sitemap"))
        self.plan["sources"]=[source]
        self.plan["captures"]=[]
        raw=b'''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9"><url><loc>https://example.invalid/north</loc><news:news><news:publication_date>2024-12-04T15:00:00Z</news:publication_date><news:title>Northbridge Devices beats estimates</news:title></news:news></url></urlset>'''
        self.capture(raw,"2024-12-04T17:00:00Z",sid="newswire")
        self.assertEqual(self.result()[0]["rankings"][0]["score"],1)
        bad=raw.replace(b"<urlset ",b"<sitemapindex ").replace(b"</urlset>",b"</sitemapindex>")
        self.plan["captures"].clear()
        self.capture(bad,"2024-12-04T17:00:00Z",sid="newswire")
        self.assertEqual(self.result()[0]["sources"][0]["latest_status"],"parse_failed")

    def test_same_article_published_by_wire_and_site(self):
        self.plan["sources"].append(dict(self.plan["sources"][0],id="publisher"))
        self.capture(self.raw.replace(b"beats estimates",b"misses estimates"),
                     "2024-12-04T18:00:00Z",sid="publisher")
        result=self.result()[0]
        issuer=next(r for r in result["rankings"] if r["id"]=="NORTH")
        self.assertEqual((issuer["distinct_events"],issuer["score"]),(1,0))
        groups={e["event"] for e in result["scored_observations"] if e["issuer"]=="NORTH"}
        self.assertEqual(len(groups),1)

    def test_rss_explicit_body_and_absent_body(self):
        self.plan["strategy_id"]="news-fulltext-sentiment"
        self.plan["sources"][0].update(permitted_tiers=["fulltext"],full_feed_bodies=True)
        self.assertFalse(self.result()[0]["rankings"])
        body=b'<content:encoded xmlns:content="http://purl.org/rss/1.0/modules/content/"><![CDATA[Northbridge Devices improved earnings.]]></content:encoded>'
        self.capture(self.raw.replace(b"</description>",b"</description>"+body),"2024-12-04T18:00:00Z")
        self.assertEqual(self.result()[0]["rankings"][0]["score"],1)

    def test_timing_revision_and_null(self):
        self.plan["cutoffs"] = ["2024-12-04T15:30:00Z", "2024-12-04T17:00:00Z","2024-12-04T21:00:00Z"]
        self.capture(self.raw.replace(b"beats estimates",b"misses estimates"), "2024-12-04T18:00:00Z")
        before, first, revised = self.result()
        self.assertEqual(before["rankings"], [])
        self.assertEqual(first["rankings"][0]["score"], 1)
        self.assertTrue(all(r["score"] == -1 for r in revised["rankings"]))
        self.assertEqual(revised["members"][0]["score"], None)
        self.assertEqual(len(revised["scored_observations"]), 2)

    def test_duplicate_and_collision(self):
        self.plan["sources"].append(dict(self.plan["sources"][0], id="second"))
        self.capture(self.raw, "2024-12-04T17:00:00Z",sid="second")
        g=self.result()[0]
        self.assertEqual(g["rankings"][0]["distinct_events"], 1)
        self.plan["members"][1]["aliases"].append("Northbridge Devices")
        g=self.result()[0]
        self.assertEqual([r["id"] for r in g["rankings"]], ["HARBOR"])
        self.assertIn("ambiguous_entity",g["members"][-1]["coverage"])

    def test_source_and_evidence_failures(self):
        self.plan["sources"][0]["result_cap"]=2
        g=self.result()[0]
        self.assertIn("truncated_source", g["rankings"][0]["coverage"])
        self.plan["captures"].append({"source_id":"fictional-wire","observed_at":"2024-12-04T19:00:00Z","status":"denied"})
        self.assertIn("denied",self.result()[0]["rankings"][0]["coverage"])
        self.plan["captures"][0]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"DIGEST"):
            self.result()

    def test_known_alias_interval_and_path(self):
        self.plan["members"][0]["known_at"]="2024-12-05T00:00:00Z"
        self.assertEqual(self.result()[0]["unknown_membership_ids"],["NORTH"])
        self.plan["captures"][0]["path"]="../test.xml"
        with self.assertRaises(ValueError):
            self.result()

    def test_tier_distinction_and_rights(self):
        self.plan["strategy_id"]="news-excerpt-sentiment"
        self.assertEqual([r["id"] for r in self.result()[0]["rankings"]],["NORTH"])
        self.plan["sources"][0]["permitted_tiers"]=["headline"]
        with self.assertRaisesRegex(ValueError,"UNPERMITTED"):
            self.result()
        self.plan["captures"]=[dict(source_id="fictional-wire",observed_at=self.plan["cutoffs"][0],status="rights_withheld")]
        result=self.result()[0]
        self.assertFalse(result["rankings"])
        self.assertIn("rights_withheld",result["members"][0]["coverage"])

    def test_fulltext_and_missing_clock(self):
        self.plan["strategy_id"]="news-fulltext-sentiment"
        source=self.plan["sources"][0]
        source.update(adapter="licensed_text",permitted_tiers=["fulltext"],published_at="2024-12-04T15:00:00Z")
        self.plan["captures"].clear()
        self.capture(b"Northbridge Devices improved earnings.", "2024-12-04T18:00:00Z","release.txt")
        self.assertEqual(self.result()[0]["rankings"][0]["score"],1)
        source.pop("published_at")
        self.assertFalse(self.result()[0]["rankings"])

    def test_gdelt_seen_time_filing_metadata_do_not_score(self):
        self.plan["sources"][0].update(adapter="gdelt",url="https://example.invalid/search?maxrecords=1")
        self.plan["captures"]=[]
        self.capture(json.dumps({"articles":[{"title":"Northbridge Devices beats estimates","url":"https://example.invalid/n",
                              "seendate":"20241204T161000Z"}]}).encode(),"2024-12-04T18:00:00Z","gdelt.json")
        g=self.result()[0]
        self.assertFalse(g["rankings"])
        self.assertIn("publication_clock_unresolved",g["members"][-1]["coverage"])
        self.assertEqual(g["sources"][0]["latest_status"],"capped")

    def test_collect_then_offline_replay_and_history(self):
        self.plan.pop("captures")
        report={"sources":[{"source_id":"fictional-wire","checked_at":"2024-12-04T16:00:00Z","status":"PARSED",
                            "response_sha256":hashlib.sha256(self.raw).hexdigest()}]}
        def mock_poll(config,state,run):
            run.mkdir()
            (run/"fictional-wire.response").write_bytes(self.raw)
            return report
        first=self.root/"capture"
        with patch.dict("os.environ",{"AI_TRADING_NETWORK_MODE":"online"}), patch.object(nu.news_sources,"poll",side_effect=mock_poll):
            captured=nu.collect(self.plan,first)
        req=json.loads((first/"request.json").read_bytes())
        self.assertEqual(captured,nu.replay(req,first))
        report["sources"][0].update(checked_at="2024-12-04T17:00:00Z",status="UNCHANGED")
        second=self.root/"next"
        with patch.dict("os.environ",{"AI_TRADING_NETWORK_MODE":"online"}), patch.object(nu.news_sources,"poll",return_value=report):
            after=nu.collect(self.plan,second,prior=first/"request.json")
        self.assertEqual(after["results"][0]["rankings"][0]["score"],1)
        self.assertIn("not_checked",after["results"][0]["rankings"][0]["coverage"])
        with self.assertRaises(FileExistsError):
            with patch.dict("os.environ",{"AI_TRADING_NETWORK_MODE":"online"}):
                nu.collect(self.plan,second)


if __name__ == "__main__":
    unittest.main()

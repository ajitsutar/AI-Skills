import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from portfolio_event_extract import interpret_headline, release
from portfolio_event_sources import acquire, replay, presets, validate
from news_sources import iso

H={"company":"Alpha","symbol":"ALFA","issuer_cik":"123","industry_terms":["lithography"]}
T="2025-05-20T14:23:00Z"


class PortfolioSourcesTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.capture=self.root/"input"
        self.capture.mkdir()
        self.sources=[];self.captures={}
        self.req={"holdings":[H],"as_of":T,"retention_basis":"Test-created fixtures","sources":self.sources}

    def src(self,id_,adapter,raw,at=T,url=None):
        url=url or "https://publisher.example/"+id_
        self.sources.append({"id":id_,"adapter":adapter,"symbols":["ALFA"],"url":url})
        meta={"status":"ok","observed_at":at,"url":url}
        if raw is not None:
            if isinstance(raw,dict):raw=json.dumps(raw).encode()
            if isinstance(raw,str):raw=raw.encode()
            meta["sha256"]=hashlib.sha256(raw).hexdigest();(self.capture/(id_+".raw")).write_bytes(raw)
        else:meta.update(status="unavailable",detail="HTTP 403")
        self.captures[id_]=meta

    def run_bundle(self):
        (self.capture/"captures.json").write_text(json.dumps(self.captures))
        return acquire(self.req,self.root/"bundle",self.capture)

    def test_capture_replay_hash_and_channel_gaps(self):
        self.src("news","publisher_rss",'''<rss><channel><item><title>Luna Research upgrades Alpha to Buy from Hold</title><link>https://news.example/1</link><pubDate>Tue, 20 May 2025 10:00:00 GMT</pubDate></item>
        <item><title>lithography conference</title><link>https://news.example/2</link></item></channel></rss>''',at="2025-05-20T10:20:00Z")
        self.src("second","publisher_rss",None)
        result=self.run_bundle()
        self.assertEqual(replay(self.root/"bundle"),result)
        vote=next(x for x in result["events"] if x["kind"]=="rating")
        self.assertEqual((vote["details"]["firm"],vote["details"]["old"],vote["details"]["new"]),("Luna Research","Hold","Buy"))
        self.assertEqual(vote["evidence_path"],"raw/news.raw")
        self.assertTrue(any(r["details"].get("scope")=="industry" for r in result["events"]))
        c=next(r for r in result["coverage"] if r["channel"]=="ratings")
        self.assertEqual((c["status"],c["checked_at"]),("partial","2025-05-20T10:20:00Z"))
        (self.root/"bundle"/"raw"/"news.raw").write_bytes(b"X")
        with self.assertRaises(ValueError):replay(self.root/"bundle")

    def test_release_preview_and_partner_attribution(self):
        for head in ("Alpha announces date of first quarter earnings release","Alpha sets date for quarterly results",
                     "Alpha schedules an earnings call","Alpha will report earnings","Alpha earnings call",
                     "Beta reports earnings after signing with Alpha","Beta lowers quarterly EPS guidance to support Alpha"):
            self.assertFalse(any(r["kind"] in ("earnings","guidance") for r in
                         interpret_headline(head,"Company will report next month.",H,True,T,"https://example.com/1","item 1")),head)

    def test_quarterly_release_comparable_figures_only(self):
        raw=b'''<h1>Alpha Reports Fourth Quarter Fiscal 2024 Results</h1><meta property="article:published_time" content="2025-05-18T10:00:00Z">
        <p>Fourth Quarter Fiscal 2024 Results</p>
        <ul><li>GAAP net income attributable to Alpha shareholders was $20 million, or $0.50 per diluted share, compared with $10 million, or $0.22 per diluted share in the fourth quarter of 2023.</li>
        <li>Non-GAAP net income was $36 million, or $0.80 per diluted share, compared with $25 million, or $0.60 per diluted share in the third quarter of 2024.</li></ul>
        <p>First Quarter Fiscal 2025 Guidance</p><li>Revenue to be between $20 million and $30 million.</li>'''
        self.src("issuer","issuer_release",raw)
        rows=self.run_bundle()["events"]
        values=[e["details"] for e in rows if e["kind"]=="earnings" and e["details"].get("metric")]
        self.assertEqual([(d["basis"],d["period"],d["actual"],d["comparison"]) for d in values],
                         [("GAAP","Q4 FY2024",.5,.22),("NON-GAAP","Q4 FY2024",.8,None)])
        g=next(e["details"] for e in rows if e["kind"]=="guidance")
        self.assertEqual((g["low"],g["high"],g["comparison"]),(20,30,None))

    def test_sec_facts_use_acceptance_index_and_prior_year(self):
        a="0000000123-25-000007"; b="0000000123-24-000006"
        self.src("sec","sec_submissions",{"cik":"123","filings":{"recent":{
            "form":["10-Q","10-Q"],"acceptanceDateTime":["2025-05-19T16:00:00Z","2024-05-19T16:00:00Z"],
            "accessionNumber":[a,b],"primaryDocument":["file.htm","file.htm"],"filingDate":["2025-05-19","2024-05-19"]}}},
            at="2025-05-20T14:22:00Z",url="https://data.sec.gov/submissions/CIK0000000123.json")
        n={"accn":a,"form":"10-Q","start":"2025-01-01","end":"2025-03-31","val":.7}
        prior=dict(n,accn=b,start="2024-01-01",end="2024-03-31",val=.5)
        self.src("facts","sec_facts",{"cik":"123","facts":{"us-gaap":{"EarningsPerShareDiluted":{"units":{"USD/shares":[n,prior]}}}}},
                 at="2025-05-20T14:20:00Z",url="https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json")
        rows=self.run_bundle()["events"]
        fact=next(r for r in rows if r["source"]=="facts")
        self.assertEqual((fact["details"]["actual"],fact["details"]["comparison"]),(.7,.5))
        self.assertEqual(fact["available_at"],"2025-05-20T14:22:00Z")
        self.assertEqual(fact["supporting_evidence"][0]["evidence_path"],"raw/sec.raw")

    def test_foreign_future_and_declined_sources_do_not_create_observations(self):
        self.src("future","issuer_rss",b"<bad/>",at="2025-05-21T00:00:00Z")
        self.src("denied","ratings_table",None)
        self.src("unrelated","issuer_release",b"<h1>Beta reports quarterly earnings</h1>")
        out=self.run_bundle()
        self.assertFalse(out["events"])
        self.assertTrue(all(r["status"] in ("unavailable","not_checked") for r in out["coverage"]))

    def test_malformed_feed_preserves_other_observations(self):
        self.src("malformed","publisher_rss","<rss><channel>")
        self.src("good","issuer_rss","<rss><channel><item><title>Alpha reports fourth quarter results</title><link>https://example.test/results</link><pubDate>2025-05-19T14:00:00Z</pubDate></item></channel></rss>")
        out=self.run_bundle()
        self.assertEqual(out["source_files"][0]["parse_status"],"unavailable")
        self.assertTrue(any(e["kind"]=="earnings" and e["source"]=="good" for e in out["events"]))

    def test_news_sitemap_civil_date_and_industry_evidence(self):
        xml = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:n="http://www.google.com/schemas/sitemap-news/0.9"><url><loc>https://example.test/story</loc><n:news><n:publication_date>2025-05-19</n:publication_date><n:title>Alpha opens factory</n:title></n:news></url></urlset>'
        self.src("publisher","publisher_sitemap",xml)
        row=self.run_bundle()["events"][0]
        self.assertEqual(row["details"]["publication_date"],"2025-05-19")
        self.assertIsNone(row["published_at"])
        self.assertEqual(row["available_at"],T)
        defaults={entry["id"] for entry in presets([H])}
        self.assertTrue({"motley-fool","globenewswire","newswire","pr-newswire","cnbc","bloomberg-markets","marketwatch","benzinga","yahoo-finance-1"}<=defaults)

    def test_sentiment_attribution_includes_non_target_holdings_and_original_publisher(self):
        self.req["holdings"].append({"company":"Beta","symbol":"BETA","aliases":["BetaCo"]})
        self.src("one","publisher_rss",'<rss><channel><item><title>Alpha profits rise as BetaCo slips</title><link>https://publisher.example/1</link><source url="https://wire.example/feed">Original Wire</source></item><item><title>Alpha sales rise</title><link>https://publisher.example/2</link></item></channel></rss>')
        rows=[r for r in self.run_bundle()["events"] if r["kind"]=="sentiment"]
        first,second=[r["details"] for r in rows]
        self.assertEqual(first["matched_issuer_ids"],["ALFA","BETA"])
        self.assertEqual(first["issuer_aliases"],["Alpha","ALFA"])
        self.assertEqual((first["basis"],first["publisher_origin"],first["publisher_origin_url"],first["syndicated"]),
                         ("headline_language","Original Wire","https://wire.example/feed",True))
        self.assertEqual(second["matched_issuer_ids"],["ALFA"])
        self.assertNotIn("syndicated",second)
        self.assertNotIn("publisher_origin",second)

    def test_default_sources_and_scope(self):
        entries=presets([H])
        self.assertTrue(any(s["url"]=="https://finviz.com/stock?t=ALFA" for s in entries))
        self.assertTrue(any(s["adapter"]=="sec_facts" for s in entries))
        self.src("bad","publisher_rss","",url="https://someone:secret@example.com/f")
        with self.assertRaises(ValueError): validate(self.req)


if __name__=="__main__":unittest.main()

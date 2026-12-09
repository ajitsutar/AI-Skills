from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import form4_universe as f
from form4_quarters import check_quarters


def lot(code="P", qty="2", direct="D", title="Common Stock", day="2024-02-20"):
    direction = "D" if code == "S" else "A"
    return f"""<nonDerivativeTransaction><securityTitle><value>{title}</value></securityTitle>
    <transactionDate><value>{day}</value></transactionDate>
    <transactionCoding><transactionCode>{code}</transactionCode></transactionCoding>
    <transactionAmounts><transactionShares><value>{qty}</value></transactionShares>
    <transactionAcquiredDisposedCode><value>{direction}</value></transactionAcquiredDisposedCode></transactionAmounts>
    <ownershipNature><directOrIndirectOwnership><value>{direct}</value></directOrIndirectOwnership></ownershipNature>
    </nonDerivativeTransaction>"""


def xml(lots, owners=("222",), form="4"):
    nodes = "".join(f"<reportingOwner><reportingOwnerId><rptOwnerCik>{o}</rptOwnerCik></reportingOwnerId><reportingOwnerRelationship><isOfficer>1</isOfficer></reportingOwnerRelationship></reportingOwner>" for o in owners)
    return f"""<ownershipDocument><documentType>{form}</documentType>
    <dateOfOriginalSubmission>2024-02-21</dateOfOriginalSubmission>
    <issuer><issuerCik>123</issuerCik><issuerTradingSymbol>SYN</issuerTradingSymbol></issuer>{nodes}
    <nonDerivativeTable>{lots}</nonDerivativeTable></ownershipDocument>""".encode()


class InsiderBreadthTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.source=self.root/"src"
        self.source.mkdir()
        self.req={"as_of":"2024-03-01T21:00:00Z","universe_id":"fictional","timing_basis":"reported_filing_day",
                  "members":[{"symbol":"SYN","issuer_cik":"123","identity_on":"2024-02-01","security_titles":["Common Stock"]}]}
        self.request=self.root/"request.json"
        self.page="CIK0000000123.json"
        self.cols={"form":["10-Q"],"filingDate":["2024-03-04"],"primaryDocument":["quarter.htm"],
                   "acceptanceDateTime":["2024-03-04T18:00:00Z"],"accessionNumber":["0000000123-24-900000"]}
        self.page_data={"cik":123,"filings":{"recent":self.cols,"files":[]}}
        self.bodies={}
        self.iteration=0

    def add(self, raw=None, *, filed="2024-02-21", form="4"):
        acc=f"0000000123-24-{len(self.cols['form']):06d}"
        row=dict(form=form,filingDate=filed,acceptanceDateTime=filed+"T21:00:00Z",
                 primaryDocument="xslF345X05/sample.xml",accessionNumber=acc)
        for k,v in row.items(): self.cols[k].append(v)
        if raw is not None:
            (self.source/(acc+".xml")).write_bytes(raw)
            self.bodies[acc]=raw
        return acc

    def replay(self, witnesses=None):
        self.iteration+=1
        (self.source/self.page).write_text(json.dumps(self.page_data))
        self.request.write_text(json.dumps(self.req))
        if witnesses:
            w=self.root/"witness.json";w.write_text(json.dumps(witnesses))
        else: w=None
        d=self.root/("run"+str(self.iteration))
        result=f.run("import",self.request,d,source_dir=self.source,witness_file=w)
        self.assertEqual(result,f.run("replay",None,d))
        return result

    def test_exact_net_shares_duplicate_lots_and_multiple_owners(self):
        self.add(xml(lot(qty="0.1")+lot(qty="0.2")+lot("S","0.3")))
        self.add(xml(lot()+lot()+lot("S","3"),owners=("333",)))
        self.add(xml(lot("S","4"),owners=("444",)))
        x=self.replay()["coverage"][0]
        self.assertEqual((x["score"],x["observed_net_buyers"],x["observed_net_sellers"],x["included_rows"]),(0,1,1,7))

    def test_missing_primary_and_zero_differ(self):
        self.assertEqual(self.replay()["coverage"][0]["status"],"no_filings")
        self.add(xml(lot("F")+lot("M")+lot("A")+lot(direct="I")))
        self.assertEqual(self.replay()["coverage"][0]["status"],"no_qualifying_transactions")
        self.add()
        x=self.replay()
        self.assertEqual(x["rankings"],[])
        self.assertIn("MISSING_PRIMARY_XML",x["coverage"][0]["issues"])

    def test_same_day_and_unobserved_identity(self):
        self.add(xml(lot()),filed="2024-03-01")
        self.assertEqual(self.replay()["coverage"][0]["filings"],0)
        self.req["members"][0]["identity_on"]="2021-01-01"
        self.assertIsNone(self.replay()["coverage"][0]["score"])

    def test_source_inventory_vintage_and_historical_page(self):
        self.cols["filingDate"][0]="2022-01-01"
        self.assertFalse(self.replay()["rankings"])
        self.cols["filingDate"][0]="2024-03-04"
        self.page_data["filings"]["files"]=[dict(name="CIK0000000123-submissions-001.json",
                                                filingFrom="2023-01-01",filingTo="2024-02-01")]
        self.assertFalse(self.replay()["rankings"])

    def test_joint_owner_and_unmatched_class_are_unknown(self):
        self.add(xml(lot(),owners=("222","333")))
        self.assertFalse(self.replay()["rankings"])
        self.bodies.clear()
        path=next(self.source.glob("*.xml"));path.write_bytes(xml(lot(title="Preferred Stock")))
        self.assertFalse(self.replay()["rankings"])
        self.req["members"][0]["excluded_security_titles"]=["Preferred Stock"]
        self.assertEqual(self.replay()["rankings"][0]["score"],0)

    def test_unambiguous_correction_and_unresolved_revision(self):
        a=self.add(xml(lot(qty="3")))
        self.add(xml(lot("S","2")))
        b=self.add(xml(lot(qty="1"),form="4/A"),filed="2024-02-26",form="4/A")
        self.assertFalse(self.replay()["rankings"])
        self.req["amendment_links"]=[{"amendment_accession":b,"original_accession":a,
            "amendment_sha256":sha256(self.bodies[b]).hexdigest(),"original_sha256":sha256(self.bodies[a]).hexdigest(),
            "original_row":0,"amendment_row":0}]
        self.assertEqual(self.replay()["rankings"][0]["score"],-1)
        self.req["amendment_links"][0]["original_row"]=99
        self.assertFalse(self.replay()["rankings"])

    def test_witnesses_do_not_confuse_acceptance_with_publication(self):
        self.cols["filingDate"][0] = "2024-01-04"
        self.cols["acceptanceDateTime"][0] = "2024-01-04T18:00:00Z"
        a=self.add(xml(lot()))
        self.req["timing_basis"]="witnessed"
        self.assertFalse(self.replay()["rankings"])
        w={"inventories":{self.page:{"sha256":sha256(json.dumps(self.page_data).encode()).hexdigest(),
            "covered_through":"2024-03-01T05:00:00Z","observed_at":"2024-03-01T19:00:00Z"}},
            "filings":{a:{"sha256":sha256(self.bodies[a]).hexdigest(),"observed_at":"2024-02-22T15:45:00Z"}}}
        self.assertEqual(self.replay(w)["rankings"][0]["score"],1)
        w["filings"][a]["observed_at"]="2024-03-08T15:45:00Z"
        self.assertFalse(self.replay(w)["rankings"])

    def test_replay_detects_tampering(self):
        a=self.add(xml(lot()))
        self.replay()
        (self.root/"run1"/"raw"/(a+".xml")).write_bytes(xml(lot(qty="100")))
        with self.assertRaisesRegex(ValueError,"DIGEST_MISMATCH"):
            f.run("replay",None,self.root/"run1")

    def test_sec_quarter_census_discrepancies(self):
        a=self.add(xml(lot()))
        x=self.replay()
        q=self.root/"2024q1_form345.zip"
        with zipfile.ZipFile(q,"w") as z:
            z.writestr("SUBMISSION.tsv","ACCESSION_NUMBER\tFILING_DATE\tDOCUMENT_TYPE\tISSUERCIK\n"+
                      a+"\t21-FEB-2024\t4\t0000000123\n"+"0000000123-24-000099\t20-FEB-2024\t4/A\t123\n")
        r=check_quarters(x,[q])["by_issuer"][0]
        self.assertEqual((r["shared"],r["quarter_only"],r["issuer_inventory_only"]),([a],["0000000123-24-000099"],[]))

    def test_imported_auto_identity_requires_dated_snapshot(self):
        self.req["members"][0].pop("issuer_cik")
        raw=json.dumps({"fields":["cik","name","ticker","exchange"],"data":[[123,"Fictional","SYN","NYSE"]]}).encode()
        (self.source/f.TICKERS).write_bytes(raw)
        self.assertFalse(self.replay()["rankings"])
        self.req["identity_snapshot"]={"observed_at":"2024-02-02T00:00:00Z","sha256":sha256(raw).hexdigest()}
        self.assertEqual(self.replay()["coverage"][0]["status"],"no_filings")

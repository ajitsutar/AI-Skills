import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from matched_policy_returns import summarize
from portfolio_policy_profiles import decide


def book():
    return {"as_of":"2024-01-05", "remaining":12, "weekly":True, "bps":0,
            "holdings":{"A":.2,"B":.2,"C":.2,"D":.2,"E":.2}}


def filing(direction, day="2024-01-05"):
    return {"id":"release-123","kind":"comparable_reported_diluted_eps_yoy",
            "available_on":day,"direction":direction,"change":direction*.2}


class PolicyTests(unittest.TestCase):
    def test_opportunity_cost_hurdle_and_deadline(self):
        b=book()
        b.update({"families":{"A":"f"},"issuers":{x:x for x in "ABCDEX"},
                  "ranks":{"f":["X"]+[str(i) for i in range(9)]+["A"]},
                  "returns":{"A":[0]*21,"X":[.002]*21}})
        name="cost-aware-rotation"
        self.assertEqual(decide(name,b)["replacements"],{"X":"A"})
        b["bps"]=150
        self.assertEqual(decide(name,b)["weights"],b["holdings"])
        b["bps"]=0
        b["remaining"]=1
        self.assertEqual(decide(name,b)["replacements"],{})
        b.pop("bps")
        with self.assertRaises(ValueError): decide(name,b)

    def test_event_and_vacancy_provenance(self):
        b=book()
        b.update({"families":{"A":"f","B":"g"},"issuers":{x:x for x in "ABCDEXZ"},
                  "ranks":{"f":["X"],"g":["Z"]},"events":{"A":filing(-1),"B":filing(-1),"X":filing(1)}})
        name="event-driven-trading"
        out=decide(name,b)
        self.assertEqual((out["replacements"],out["cash_exits"]),({"X":"A"},{"B":"g"}))
        b["holdings"]=out["weights"];b["as_of"]="2024-01-08"
        b["vacancies"]={"lot-b":{"family":"g","weight":.19}}
        b["events"]["Z"]=filing(1,b["as_of"])
        out=decide(name,b)
        self.assertEqual(out["vacancy_fills"],{"Z":"lot-b"})
        self.assertEqual(out["weights"]["Z"],.19)
        b["events"]["Z"]["kind"]="unverified_news"
        self.assertEqual(decide(name,b)["vacancy_fills"],{})
        b["vacancies"]["lot-b"]["weight"]=.5
        with self.assertRaises(ValueError): decide(name,b)

    def test_sector_confirmation(self):
        b=book()
        b.update({"families":{"A":"f"},"issuers":{x:x for x in "ABCDEX"},"ranks":{"f":["X"]},
                  "sectors":{"A":"four","X":"one"},
                  "sector_momentum":{n:{"r21":r,"r63":r} for n,r in zip(("one","two","three","four"),(.3,.2,.1,-.2))}})
        name="relative-strength-sector-rotation"
        self.assertEqual(decide(name,b)["replacements"],{"X":"A"})
        for field in ("r21", "r63"):
            with self.subTest(field=field):
                laggard = b["sector_momentum"]["four"]
                laggard[field] = -1.5
                self.assertEqual(decide(name, b)["weights"], b["holdings"])
                laggard[field] = -1
                self.assertEqual(decide(name, b)["replacements"], {"X": "A"})
                laggard[field] = -.2
        b["sector_momentum"]["one"]["r63"]=-.4
        self.assertEqual(decide(name,b)["weights"],b["holdings"])

    def test_risk_and_exposure(self):
        b=book()
        b["returns"]={symbol:[(.08 if symbol=="A" else .02)*math.sin(i*.5+j*.1) for i in range(63)]
                      for j,symbol in enumerate(b["holdings"])}
        target=decide("risk-budgeted-sizing",b)["weights"]
        self.assertAlmostEqual(sum(target.values()),1)
        self.assertLess(target["A"],target["B"])
        self.assertLessEqual(max(target.values()),.25)
        target=decide("volatility-targeted-exposure",b)["weights"]
        self.assertLess(sum(target.values()),.8)
        self.assertAlmostEqual(target["A"],target["B"])

    def test_benchmark_names_order_and_missing_series(self):
        b=book()
        b["holdings"]={"A":.55,"B":.15,"C":.1,"D":.1,"E":.1}
        b["returns"]={k:[(.035 if k=="A" else .008)*math.sin(i*.7+j*.03) for i in range(63)] for j,k in enumerate(b["holdings"])}
        b["returns"]["x"]=[.008*math.sin(i*.7+.1) for i in range(63)]
        b["returns"]["y"]=list(b["returns"]["x"])
        name="benchmark-aware-active"
        b["benchmarks"]={"x":.25,"y":.75}
        first=decide(name,b)
        self.assertNotEqual(first["weights"],b["holdings"])
        b["returns"]["a"]=b["returns"].pop("y"); b["returns"]["z"]=b["returns"].pop("x")
        b["benchmarks"]={"a":.75,"z":.25}
        self.assertEqual(first,decide(name,b))
        b["benchmarks"]={"z":1}
        self.assertEqual(first,decide(name,b))
        b["benchmarks"]={"missing":1}
        self.assertEqual(decide(name,b)["weights"],b["holdings"])
        b.pop("benchmarks")
        with self.assertRaises(ValueError): decide(name,b)

    def test_generic_matched_scorer_and_cli(self):
        goal={"regime":"r","comparators":["x","r"],"up":"beat_all","down":"profit","flat":"profit"}
        window={"start":"2024-01-05","end":"2024-01-08","starting_book_id":"frozen",
                "benchmarks":{"r":".003","x":".04"},"strategies":{"hold":".04","custom":".0400000000000000001"}}
        packet={"objective":goal,"windows":[window]}
        original=summarize(packet)
        self.assertEqual(original["regimes"]["up"]["successes"],{"hold":0,"custom":1})
        renamed=copy.deepcopy(packet)
        renamed["objective"].update(regime="other",comparators=["other","style"])
        renamed["windows"][0]["benchmarks"]={"other":".003","style":".04"}
        self.assertEqual(original,summarize(renamed))
        goal["comparators"]=["r"]
        self.assertEqual(summarize(packet)["regimes"]["up"]["successes"]["hold"],1)
        window["benchmarks"]["r"]="0";window["strategies"]["hold"]="0"
        self.assertEqual(summarize(packet)["regimes"]["flat"]["successes"],{"hold":0,"custom":1})
        with tempfile.TemporaryDirectory() as tmp:
            fixture=Path(tmp).resolve()/"windows.json"
            fixture.write_text(json.dumps(packet))
            out=subprocess.check_output([sys.executable,"-B",str(SCRIPTS/"matched_policy_returns.py"),str(fixture)])
            self.assertEqual(json.loads(out),summarize(packet))
        goal["comparators"]=["unknown"]
        with self.assertRaises(KeyError): summarize(packet)

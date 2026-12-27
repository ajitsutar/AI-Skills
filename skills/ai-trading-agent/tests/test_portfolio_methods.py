"""Fictional histories for independent portfolio diagnostics."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import stdev
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from portfolio_methods import evaluate
from research_calendar import archived_sessions


DAYS = [r["date"] for r in archived_sessions("2023-12-29", "2024-02-29", "XNYS", None)]
BASE = dict(source="Illustration", as_of=DAYS[-1])


def monthly():
    def series(first, second, final):
        return [first if d < "2024" else second if d[:7] == "2024-01" else final
                for d in DAYS[:-1]] + [final]
    def stock(name, sector, mid, end):
        prices = series(100, mid, end)
        prices[-2] = end - 1
        return dict(symbol=name, issuer_id=name, sector=sector, prices=prices)
    return dict(BASE, method="monthly-benchmark-wins", sessions=DAYS[:], months=2, min_wins=1,
                tie_months=1, mean_sessions=2, slots=4, sector_cap=1,
                benchmarks={"FIRST": series(100, 110, 99), "SECOND": series(100, 90, 99)},
                stocks=[stock("ZULU", "BLUE", 115, 138), stock("ALFA", "BLUE", 120, 144),
                        stock("BRAVO", "RED", 110, 165), stock("CHARLIE", "GOLD", 110, 121)])


def factors():
    return dict(BASE, method="factor-sleeves",
                groups=[dict(factor="value", slots=1), dict(factor="quality", slots=2)],
                stocks=[dict(symbol="ZULU", issuer_id="FIRST", quality=6, value=9),
                        dict(symbol="ALFA", issuer_id="FIRST", quality=8, value=9),
                        dict(symbol="BRAVO", issuer_id="SECOND", quality=-1, value=-2)])


def overlapping():
    common = dict(symbol="ALFA", security_id="A1", issuer_id="ONE", units=2)
    return dict(BASE, method="overlapping-sleeves", total_units=100, sleeves=[
        dict(sleeve_id="RED", as_of=BASE["as_of"], units=60, cash_units=1, positions=[
            common, dict(symbol="BRAVO", security_id="B1", issuer_id="TWO", units=1)]),
        dict(sleeve_id="BLUE", as_of=BASE["as_of"], units=30, cash_units=0, positions=[
            dict(common, units=1), dict(symbol="ALFA.B", security_id="A2", issuer_id="ONE", units=2)])])


def state():
    return dict(BASE, method="benchmark-state", sessions=DAYS[-5:], mean_sessions=3,
                peak_sessions=4, short_returns=2, long_returns=4,
                loss_fraction=0.2, volatility_multiple=1,
                benchmarks={"BLUE": [101, 100, 90, 100, 80], "RED": [50] * 5})


def reserves():
    return dict(BASE, method="anchor-exclusions", sessions=DAYS[-3:], anchor_date=DAYS[-3],
                retain_fraction=0.9,
                stocks=[dict(symbol="ALFA", issuer_id="A", prices=[10, 9, 11]),
                        dict(symbol="BRAVO", issuer_id="B", prices=[20, 16, 21]),
                        dict(symbol="CHARLIE", issuer_id="C", prices=[25, 27, 28])])


class PortfolioMethodsTests(unittest.TestCase):
    def test_same_period_strict_test_and_rank_before_sector(self):
        doc = monthly()
        previous = deepcopy(doc)
        answer = evaluate(doc)
        self.assertEqual(doc, previous)
        self.assertEqual(answer["month_ends"], ["2023-12-29", "2024-01-31", "2024-02-29"])
        rows = answer["ranking"]
        self.assertEqual([(a["symbol"], a["wins"]) for a in rows],
                         [("ALFA", 2), ("ZULU", 2), ("BRAVO", 1), ("CHARLIE", 0)])
        self.assertEqual(rows[2]["winning_ends"], ["2024-02-29"])
        self.assertEqual(rows[1]["decision"], "SECTOR_CAP")
        self.assertEqual([a["symbol"] for a in answer["targets"]], ["ALFA", "BRAVO"])
        self.assertEqual(answer["cash_weight"], 0.5)
        self.assertTrue(all(a["weight"] == 0.25 for a in answer["targets"]))

    def test_lookback_and_trend_gate(self):
        doc = monthly()
        doc.update(min_wins=2, tie_months=2)
        doc["stocks"][1]["prices"][-2] = 144
        row = evaluate(doc)
        self.assertFalse(row["ranking"][0]["above_mean"])
        self.assertAlmostEqual(row["ranking"][0]["tie_return"], 0.44)
        self.assertEqual([r["symbol"] for r in row["targets"]], ["ZULU"])
        self.assertEqual(row["cash_weight"], 0.75)

    def test_monthly_share_classes_and_sector_consistency(self):
        doc = monthly()
        doc["stocks"][0]["issuer_id"] = "ALFA"
        doc["sector_cap"] = 2
        self.assertEqual(evaluate(doc)["ranking"][1]["decision"], "ISSUER_ALREADY_SELECTED")
        doc["stocks"][0]["sector"] = "GREY"
        with self.assertRaisesRegex(ValueError, "ISSUER_SECTOR"):
            evaluate(doc)

    def test_missing_session_incomplete_end_and_short_history(self):
        for drop in (0, 12, -1):
            doc = monthly()
            doc["sessions"].pop(drop)
            doc["as_of"] = doc["sessions"][-1]
            with self.assertRaisesRegex(ValueError, "SESSION_GAP|INSUFFICIENT_MONTH"):
                evaluate(doc)
        doc = monthly()
        doc["benchmarks"]["SECOND"].pop()
        with self.assertRaisesRegex(ValueError, "PRICE_COUNT"):
            evaluate(doc)

    def test_factor_priority_ticker_ties_and_shortfall(self):
        doc = factors()
        answer = evaluate(doc)
        self.assertEqual(answer["groups"][0]["selected"], ["ALFA"])
        self.assertEqual(answer["groups"][1]["selected"], ["BRAVO"])
        self.assertEqual(answer["groups"][1]["skipped_issuer_overlap"], ["ALFA", "ZULU"])
        self.assertEqual(answer["groups"][1]["unfilled"], 1)
        self.assertAlmostEqual(answer["cash_weight"], 1 / 3)
        doc["groups"].reverse()
        result = evaluate(doc)
        self.assertEqual(result["groups"][0]["selected"], ["ALFA", "BRAVO"])
        self.assertEqual(result["groups"][1]["selected"], [])

    def test_contributions_cash_and_distinct_share_classes(self):
        doc = overlapping()
        saved = deepcopy(doc)
        result = evaluate(doc)
        self.assertEqual(doc, saved)
        self.assertEqual(result["status"], "RESEARCH_ONLY")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual([(r["security_id"], r["symbol"], r["weight"]) for r in result["targets"]],
                         [("A1", "ALFA", .4), ("A2", "ALFA.B", .2), ("B1", "BRAVO", .15)])
        self.assertEqual(result["targets"][0]["contributions"],
                         [dict(sleeve_id="BLUE", units=1, weight=.1),
                          dict(sleeve_id="RED", units=2, weight=.3)])
        self.assertEqual(result["issuer_weights"], {"ONE": .6, "TWO": .15})
        self.assertEqual(result["unassigned_units"], 10)
        self.assertEqual(result["unassigned_cash_weight"], .1)
        self.assertEqual(result["sleeves"][1], dict(sleeve_id="RED", units=60, weight=.6,
                                                   cash_units=1, relative_units=4, cash_contribution=.15))
        self.assertEqual((result["cash_weight"], result["invested_weight"]), (.25, .75))
        doc["sleeves"].reverse()
        for group in doc["sleeves"]:
            group["positions"].reverse()
        self.assertEqual(evaluate(doc), result)

    def test_relative_units_full_investment_and_cash_only(self):
        doc = overlapping()
        doc["total_units"] = 90
        red, blue = doc["sleeves"]
        red["cash_units"] = 0
        for holding in blue["positions"]:
            holding["units"] *= 17
        answer = evaluate(doc)
        self.assertEqual(answer["cash_weight"], 0)
        self.assertEqual(answer["issuer_weights"], {"ONE": 7/9, "TWO": 2/9})
        for sleeve in doc["sleeves"]:
            sleeve.update(positions=[], cash_units=1)
        cash = evaluate(doc)
        self.assertEqual((cash["cash_weight"], cash["targets"], cash["issuer_weights"]), (1, [], {}))
        red["cash_units"] = 0
        with self.assertRaisesRegex(ValueError, "EMPTY_SLEEVE"):
            evaluate(doc)

    def test_sleeve_duplicate_and_identity_conflicts(self):
        for change, reason in [({"security_id": "ALT"}, "SYMBOL_SECURITY"),
                               ({"issuer_id": "ALT"}, "SECURITY_IDENTITY"),
                               ({"symbol": "ALT"}, "SECURITY_IDENTITY"),
                               ({"symbol": "lower"}, "IDENTIFIER")]:
            doc = overlapping()
            doc["sleeves"][1]["positions"][0].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, reason):
                evaluate(doc)
        doc = overlapping()
        positions = doc["sleeves"][0]["positions"]
        positions.append(deepcopy(positions[0]))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_SLEEVE_SECURITY"):
            evaluate(doc)
        doc = overlapping()
        doc["sleeves"][1]["sleeve_id"] = "RED"
        with self.assertRaisesRegex(ValueError, "DUPLICATE_SLEEVE"):
            evaluate(doc)

    def test_sleeve_dates_fields_and_unit_limits(self):
        for update in [dict(as_of="2024-02-28"), dict(as_of="2024-03-01"), dict(units=0),
                       dict(units=71), dict(units=True), dict(cash_units=-1),
                       dict(cash_units=0.0), dict(unrecognized=True)]:
            doc = overlapping()
            doc["sleeves"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                evaluate(doc)
        for bad in [True, 0, -2, 10**18 + 1, 1.0, "10", float("inf")]:
            doc = overlapping()
            doc["sleeves"][0]["positions"][0]["units"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate(doc)
        doc = overlapping()
        del doc["sleeves"][1]["cash_units"]
        with self.assertRaisesRegex(ValueError, "EXPECTED_FIELDS"):
            evaluate(doc)
        with self.assertRaises(ValueError):
            evaluate(dict(overlapping(), sleeves=[]))
        with self.assertRaises(ValueError):
            evaluate(dict(overlapping(), total_units=False))

    def test_sleeve_unassigned_unit_near_precision_limit(self):
        doc = overlapping()
        doc["total_units"] = 10**18
        doc["sleeves"][0].update(units=10**18-31, cash_units=0)
        answer = evaluate(doc)
        self.assertEqual(answer["unassigned_units"], 1)
        self.assertEqual(answer["cash_weight"], 1e-18)
        doc["sleeves"][0]["units"] += 2
        with self.assertRaisesRegex(ValueError, "SLEEVE_BUDGET_EXCEEDED"):
            evaluate(doc)

    def test_independent_flags_at_threshold(self):
        doc = state()
        # Returns of 1, 1, -1/2 and 1/2 give identical short and long sample variance.
        doc["benchmarks"]["GOLD"] = [10, 20, 40, 20, 30]
        results = evaluate(doc)["benchmarks"]
        self.assertEqual(results["GOLD"]["volatility_ratio"], 1)
        self.assertTrue(results["GOLD"]["volatility_trigger"])
        blue = results["BLUE"]
        self.assertTrue(blue["loss_trigger"])
        self.assertFalse(blue["above_mean"])
        p = doc["benchmarks"]["BLUE"]
        r = [y / x - 1 for x, y in zip(p, p[1:])]
        self.assertAlmostEqual(blue["volatility_ratio"], stdev(r[-2:]) / stdev(r))
        self.assertTrue(blue["volatility_trigger"])
        self.assertIsNone(results["RED"]["volatility_trigger"])
        self.assertIsNone(results["RED"]["volatility_ratio"])
        self.assertFalse(results["RED"]["above_mean"])
        doc.update(volatility_multiple=2, loss_fraction=Decimal("0.2000000000000000001"))
        changed = evaluate(doc)["benchmarks"]["BLUE"]
        self.assertFalse(changed["loss_trigger"])
        self.assertFalse(changed["volatility_trigger"])

    def test_exclusion_strictly_below_and_unused_candidate(self):
        doc = reserves()
        result = evaluate(doc)
        self.assertEqual(result["survivor"], "ALFA")
        self.assertEqual(result["audit"][1]["first_breach"], DAYS[-2])
        doc["stocks"][0]["prices"][1] = Decimal("8.99999999999999999999")
        self.assertEqual(evaluate(doc)["survivor"], "CHARLIE")
        doc["stocks"][2]["prices"][-1] = 1
        result = evaluate(doc)
        self.assertIsNone(result["survivor"])
        self.assertEqual(result["reason"], "EXHAUSTED")

    def test_gap_only_blocks_material_survivor(self):
        doc = reserves()
        doc["stocks"][2]["prices"][-2] = None
        self.assertEqual(evaluate(doc)["survivor"], "ALFA")
        doc["stocks"][0]["prices"][0] = None
        result = evaluate(doc)
        self.assertEqual(result["status"], "UNRESOLVED")
        self.assertEqual(result["blocked_symbol"], "ALFA")
        self.assertIsNone(result["survivor"])
        doc["stocks"][0]["prices"] = [10, None, 8]
        self.assertEqual(evaluate(doc)["blocked_symbol"], "CHARLIE")

    def test_invalid_controls_and_evidence(self):
        for doc, key, bad in ((monthly(), "slots", True), (state(), "long_returns", 5),
                              (state(), "mean_sessions", 0), (state(), "loss_fraction", -1),
                              (reserves(), "anchor_date", DAYS[-2]), (reserves(), "source", " "),
                              (factors(), "as_of", "2024-01-01"), (monthly(), "benchmarks", {}),
                              (state(), "benchmarks", {"X": [1, 2, 3, 4, float("nan")]})):
            doc[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate(doc)
        for builder in (state, factors, monthly, reserves):
            self.assertFalse(evaluate(builder())["execution_authorized"])
            with self.assertRaises(ValueError):
                evaluate(dict(builder(), extra=7))

    def test_duplicate_and_incomplete_identity(self):
        for doc in (factors(), monthly(), reserves()):
            doc["stocks"].append(deepcopy(doc["stocks"][0]))
            with self.assertRaisesRegex(ValueError, "DUPLICATE"):
                evaluate(doc)
        doc = reserves()
        doc["stocks"][2]["issuer_id"] = "B"
        with self.assertRaisesRegex(ValueError, "DUPLICATE_RESERVE"):
            evaluate(doc)
        doc = factors()
        del doc["stocks"][1]["value"]
        with self.assertRaises(ValueError):
            evaluate(doc)

    def test_cli_raw_precision_and_duplicate_keys(self):
        body = json.dumps(reserves()).replace("[10, 9, 11]", "[10, 8.99999999999999999999, 11]")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "input.json"
            for raw, ok in [(body, True), ('{"x":1,"x":2}', False), ('{"x":NaN}', False)]:
                path.write_bytes(raw.encode())
                p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/portfolio_methods.py"),
                                    str(path)], capture_output=True, check=False)
                result = json.loads(p.stdout)
                self.assertEqual(p.returncode == 0, ok)
                self.assertFalse(result["execution_authorized"])
                if ok:
                    self.assertEqual(result["survivor"], "CHARLIE")
                    self.assertEqual(result["request_sha256"], sha256(raw.encode()).hexdigest())

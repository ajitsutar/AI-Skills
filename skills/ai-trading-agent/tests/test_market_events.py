import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from market_events import evaluate


SIZE = ROOT / "examples" / "market-events-fictional.json"


class MarketEventsTests(unittest.TestCase):
    def setUp(self):
        self.size = json.loads(SIZE.read_bytes())
        guide = (ROOT / "references" / "market-events.md").read_text(encoding="utf-8")
        self.dividend, self.earnings = [
            json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", guide, re.DOTALL)]
        self.small = self.size["securities"][0]
        self.payer = self.dividend["securities"][0]
        self.company = self.earnings["securities"][0]
        self.event = self.payer["dividends"][0]
        self.actual = self.company["releases"][0]
        self.forecast = self.company["forecasts"][0]

    def missing(self, job, reason):
        result = evaluate(job)
        self.assertEqual(result["exclusions"][0]["reason"], reason)
        self.assertEqual(result["scored"] + len(result["exclusions"]), result["supplied"])
        self.assertFalse(result["execution_authorized"])

    def test_examples_and_exact_request_identity(self):
        command = [sys.executable, "-B", "-S", str(ROOT / "scripts" / "market_events.py"), str(SIZE)]
        result = json.loads(subprocess.check_output(command))
        self.assertEqual(result.pop("request_sha256"), hashlib.sha256(SIZE.read_bytes()).hexdigest())
        self.assertEqual(result, evaluate(self.size))
        self.assertEqual([r["total_market_cap_usd"] for r in result["ranking"]], [1200000, 1400000])
        self.assertEqual(result["selected"][0]["symbol"], "Toy-C")
        for job, score in ((self.size, -1200000), (self.dividend, .025), (self.earnings, .25)):
            before = copy.deepcopy(job)
            result = evaluate(job)
            self.assertEqual(job, before)
            self.assertEqual(result["strategy_id"], job["strategy_id"])
            self.assertEqual(result["strategy_version"], "2.0.0")
            self.assertEqual(result["status"], "RESEARCH_ONLY")
            self.assertFalse(result["execution_authorized"])
            self.assertEqual(result["selected"][0]["score"], score)

    def test_invalid_jobs(self):
        for job in (self.size, self.dividend, self.earnings):
            for bad in [dict(job, as_of="2025-04-15T22:00:00"), dict(job, strategy_id="bad"),
                        dict(job, parameters=dict(job["parameters"], top_k=True)),
                        dict(job, securities=job["securities"] * 2), dict(job, extra=3)]:
                self.assertRaises(ValueError, evaluate, bad)
            row = job["securities"][0]
            row["complete"] = 1
            self.assertRaises(ValueError, evaluate, job)
            row["complete"] = False
            self.missing(job, "INCOMPLETE_COVERAGE")
            row.update(complete=True, currency="CAD")
            self.missing(job, "USD_REQUIRED")
            row.update(currency="USD", available_at="2025-04-15T22:00:00.001Z")
            self.missing(job, "FUTURE_SNAPSHOT")

    def test_class_integrity_and_liquidity(self):
        item = self.small["classes"][1]
        item.update(symbol="toy-c")
        self.assertRaisesRegex(ValueError, "DUPLICATE_CLASS", evaluate, self.size)
        item.update(symbol="Toy-B", shares=None)
        self.missing(self.size, "MISSING_CLASS_DATA")
        item.update(shares=True)
        self.assertRaises(ValueError, evaluate, self.size)
        item.update(shares=200000, share_basis="older-units")
        self.missing(self.size, "CLASS_BASIS_MISMATCH")
        item.update(share_basis="april-units")
        self.small.update(turnover_usd=19999)
        self.missing(self.size, "LOW_TURNOVER")
        self.small.update(turnover_usd=20000, symbol="Toy-X")
        self.assertRaisesRegex(ValueError, "REPRESENTATIVE", evaluate, self.size)

    def test_age_and_knowledge(self):
        item = self.small["classes"][1]
        item["shares_at"] = "2025-04-15T20:00:00.001Z"
        self.missing(self.size, "FUTURE_SHARES")
        item["shares_at"] = "2024-01-01T00:00:00Z"
        self.missing(self.size, "STALE_SHARES")
        self.small["price_at"] = "2025-04-14T21:59:59Z"
        self.missing(self.size, "STALE_PRICE")
        self.small["price_at"] = "2025-04-15T21:00:01Z"
        self.missing(self.size, "PRICE_NOT_AVAILABLE")

    def test_precise_cap_and_tie_order(self):
        self.size["securities"].reverse()
        item = self.small["classes"][1]
        item.update(shares=100000, price=7)
        self.assertEqual(evaluate(self.size)["ranking"][0]["symbol"], "Toy-A")
        item.update(price=Decimal("7.00000000000000001"))
        self.assertEqual(evaluate(self.size)["ranking"][0]["symbol"], "Toy-C")
        for bad in [float("inf"), float("nan"), -1, False, 0]:
            item.update(price=bad)
            self.assertRaises(ValueError, evaluate, self.size)

    def test_zero_and_unknown_cash(self):
        self.event.update(cash=None)
        self.missing(self.dividend, "MISSING_CASH")
        self.payer["dividends"] = []
        self.assertEqual(evaluate(self.dividend)["ranking"][0]["score"], 0)
        self.payer["complete"] = False
        self.missing(self.dividend, "INCOMPLETE_COVERAGE")

    def test_distributions_window_split_basis_and_duplicates(self):
        self.event.update(ex_at="2024-04-15T22:00:00Z", available_at="2024-04-01T14:00:00Z")
        self.assertEqual(evaluate(self.dividend)["ranking"][0]["score"], 0)
        self.event.update(ex_at="2024-04-15T22:00:00.001Z")
        self.assertEqual(evaluate(self.dividend)["ranking"][0]["score"], .025)
        self.event.update(ex_at="2025-04-16T14:00:00Z")
        self.assertEqual(evaluate(self.dividend)["ranking"][0]["score"], 0)
        self.event.update(ex_at="2025-04-15T21:00:00Z")
        self.missing(self.dividend, "QUOTE_PRECEDES_EX_DATE")
        self.event.update(ex_at="2025-04-15T14:00:00Z", share_basis="before-split")
        self.missing(self.dividend, "PAYOUT_BASIS_MISMATCH")
        self.event.update(share_basis="april-units", available_at="2025-04-16T14:00:00Z")
        self.missing(self.dividend, "PAYOUT_NOT_AVAILABLE")
        self.event.update(available_at="2025-04-10T14:00:00Z")
        self.payer["dividends"].append(dict(self.event))
        self.assertRaisesRegex(ValueError, "DUPLICATE_DISTRIBUTION", evaluate, self.dividend)

    def test_forecast_availability_and_disclosure_ambiguity(self):
        self.forecast.update(available_at="2025-04-15T16:10:00-04:00")
        self.missing(self.earnings, "NO_COMPARABLE_PRE_RELEASE_FORECAST")
        self.forecast.update(available_at="2025-04-15T16:09:59-04:00")
        self.assertEqual(evaluate(self.earnings)["ranking"][0]["score"], .25)
        self.company["forecasts"].append(dict(self.forecast))
        self.missing(self.earnings, "AMBIGUOUS_FORECAST")
        self.company["releases"].append(dict(self.actual))
        self.missing(self.earnings, "AMBIGUOUS_RELEASE")

    def test_latest_consensus_first_release_only(self):
        self.company["forecasts"].extend([
            dict(self.forecast, forecast_at="2025-04-13T13:00:00Z", eps=100),
            dict(self.forecast, forecast_at="2025-04-15T13:00:00Z",
                 available_at="2025-04-15T20:11:00Z", eps=100)])
        self.company["releases"].extend([
            dict(self.actual, released_at="2025-04-15T20:30:00Z",
                 available_at="2025-04-15T20:32:00Z", eps=100),
            dict(self.actual, period_end="2025-06-30", released_at="2025-07-15T20:30:00Z",
                 available_at="2025-07-15T20:35:00Z", eps=100)])
        self.assertEqual(evaluate(self.earnings)["ranking"][0]["score"], .25)
        self.actual["eps"] = None
        self.missing(self.earnings, "MISSING_ACTUAL")

    def test_no_fallback_to_prior_period(self):
        self.company["releases"].append(dict(self.actual, period_end="2024-12-31"))
        self.forecast["period_end"] = "2024-12-31"
        self.missing(self.earnings, "NO_COMPARABLE_PRE_RELEASE_FORECAST")
        self.actual["available_at"] = "2025-04-17T00:00:00Z"
        self.missing(self.earnings, "RELEASE_NOT_AVAILABLE")

    def test_eps_matching_age_and_floor(self):
        self.forecast.update(share_basis="other")
        self.missing(self.earnings, "NO_COMPARABLE_PRE_RELEASE_FORECAST")
        self.forecast.update(share_basis="april-units", eps_basis="ADJUSTED_DILUTED")
        self.missing(self.earnings, "NO_COMPARABLE_PRE_RELEASE_FORECAST")
        self.forecast.update(eps_basis="GAAP_DILUTED", eps=0)
        self.missing(self.earnings, "NEAR_ZERO_FORECAST")
        self.forecast.update(eps=.05)
        self.assertEqual(evaluate(self.earnings)["ranking"][0]["score"], -7)
        self.forecast.update(forecast_at="2024-12-31T15:00:00Z")
        self.missing(self.earnings, "STALE_FORECAST")
        self.earnings.update(as_of="2025-06-01T00:00:00Z")
        self.missing(self.earnings, "STALE_RELEASE")


if __name__ == "__main__":
    unittest.main()

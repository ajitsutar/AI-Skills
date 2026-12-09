import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from equity_challengers import score_panel, score_series


def fixture():
    return {"as_of": "2024-11-29T18:00:00Z", "snapshot_at": "2024-11-29T18:00:00Z",
            "vintage": "as_of_capture", "universe_id": "fictional", "universe_basis": "dated_membership",
            "market_id": "fictional-market", "currency": "USD", "price_basis": "split_adjusted_close_ex_dividends",
            "return_basis": "simple_total_return_decimal", "sessions": ["2024-11-27", "2024-11-29"],
            "market_returns": [0.01, 0.02], "securities": [
                {"id": "B", "eligible": True, "closes": [11, 11], "returns": [0, 0]},
                {"id": "A", "eligible": None, "closes": [12, 12], "returns": [0, 0]}]}


class EquityChallengersTests(unittest.TestCase):
    def test_four_scores_use_separate_registered_observations(self):
        market = [-0.01, 0.0, 0.01] * 84
        # Training errors are centered and orthogonal to the market regressor.
        errors = ([0.02] * 3 + [-0.02] * 3) * 21
        y = [0.001 + 1.5 * m + e for m, e in zip(market, errors)]
        y.extend(0.001 + 1.5 * m + 0.01 for m in market[126:231])
        y.extend([0.005] * 21)
        close = [80] * 250 + [100, 90]
        result = score_series(close, y, market)
        self.assertAlmostEqual(result["close_high_252"], 0.9)
        self.assertAlmostEqual(result["market_residual_momentum"], 0.01 / (0.02 * math.sqrt(126 / 124)))
        self.assertAlmostEqual(result["short_reversal_21"], -(1.005 ** 21 - 1))
        # A large change in the skipped window changes reversal, never residual momentum.
        y[-21:] = [-0.01] * 21
        other = score_series(close, y, market)
        self.assertEqual(other["market_residual_momentum"], result["market_residual_momentum"])
        self.assertGreater(other["short_reversal_21"], 0)

    def test_residual_risk_in_daily_units_with_two_fitted_coefficients(self):
        x = [-0.01, 0.0, 0.01] * 21
        noise = [0.002, -0.004, 0.002] * 21
        y = [0.001 + 2 * a + b for a, b in zip(x, noise)]
        result = score_series([99] * 63, y, x)
        expected = math.sqrt(21 * (0.002 ** 2 * 2 + 0.004 ** 2) / 61)
        self.assertAlmostEqual(result["low_idiosyncratic_volatility"], -expected)
        self.assertIsNone(result["market_residual_momentum"])

    def test_missing_input_remains_local_to_its_window(self):
        x = [-0.01, 0, 0.01] * 84
        y = [m + (i % 5 - 2) / 200 for i, m in enumerate(x)]
        prices = [100] * 252
        before = score_series(prices, y, x)
        x[-1] = float("nan")
        prices[0] = None
        after = score_series(prices, y, x)
        self.assertIsNone(after["close_high_252"])
        self.assertIsNone(after["low_idiosyncratic_volatility"])
        self.assertEqual(after["market_residual_momentum"], before["market_residual_momentum"])
        self.assertEqual(after["short_reversal_21"], before["short_reversal_21"])
        y[-1] = -1.01
        self.assertIsNone(score_series(prices, y, x)["short_reversal_21"])
        y[-1] = -1
        self.assertEqual(score_series(prices, y, x)["short_reversal_21"], 1)

    def test_no_estimate_from_constant_market_or_zero_residual_scale(self):
        x = [-0.01, 0, 0.01] * 84
        y = [0.001 + 2 * v for v in x]
        linear = score_series([1] * 252, y, x)
        self.assertIsNone(linear["market_residual_momentum"])
        self.assertEqual(linear["low_idiosyncratic_volatility"], 0)
        constant = score_series([1] * 252, y, [0.01] * 252)
        self.assertIsNone(constant["low_idiosyncratic_volatility"])
        self.assertIsNone(constant["market_residual_momentum"])
        with self.assertRaisesRegex(ValueError, "SERIES_LENGTH"):
            score_series([1], [0] * 21, [0] * 21)

    def test_vintage_grid_and_remaining_denominators(self):
        panel = fixture()
        result = score_panel(panel)
        self.assertEqual(result["eligibility_counts"], {"eligible": 1, "ineligible": 0, "unknown": 1, "supplied": 2})
        self.assertEqual(result["coverage"]["short_reversal_21"], {"ranked": 0, "eligible_without_score": 1})
        panel["snapshot_at"] = "2025-01-02T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "SNAPSHOT_AFTER"):
            score_panel(panel)
        panel.update(vintage="retrospective_snapshot", universe_basis="fixed_roster")
        self.assertEqual(score_panel(panel)["vintage"], "retrospective_snapshot")
        panel["sessions"][0] = "2024-11-26"
        with self.assertRaisesRegex(ValueError, "COMPLETE_GRID"):
            score_panel(panel)

    def test_duplicate_assets_future_marks_and_ambiguous_times(self):
        cases = []
        duplicate = fixture()
        duplicate["securities"].append(duplicate["securities"][0])
        cases.append((duplicate, "DUPLICATE_SECURITY"))
        early = fixture()
        early.update(as_of="2024-11-29T17:59:59Z", snapshot_at="2024-11-29T17:59:59Z")
        cases.append((early, "COMPLETE_GRID"))
        vintage = fixture()
        vintage["snapshot_at"] = "2024-11-27T22:00:00Z"
        cases.append((vintage, "SNAPSHOT_BEFORE"))
        basis = fixture()
        basis["price_basis"] = "dividend_adjusted_close"
        cases.append((basis, "BASIS_MISMATCH"))
        for stamp in ("2024-11-29T18:00:00-00:00", "2024-11-29T18:00:00.0000001Z"):
            d = fixture()
            d["as_of"] = stamp
            cases.append((d, "timestamp"))
        for panel, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                score_panel(panel)

    def test_example_cli_surfaces_stable_ties_and_all_ranked_counts(self):
        example = subprocess.run([sys.executable, "-B", str(ROOT / "examples/equity-challengers-fictional.py")],
                                 capture_output=True, check=True)
        doc = json.loads(example.stdout)
        twin = copy.deepcopy(doc["securities"][0])
        twin["id"] = "AAA-ALPHABETIC-TWIN"
        doc["securities"].append(twin)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "panel.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            cmd = [sys.executable, "-B", str(ROOT / "scripts/equity_challengers.py"), str(path)]
            result = json.loads(subprocess.run(cmd, capture_output=True, check=True).stdout)
            for signal, order in result["rankings"].items():
                self.assertEqual(len(order), 4)
                self.assertLess(order.index(twin["id"]), order.index("EXAMPLE-A"))
                self.assertEqual(result["coverage"][signal]["ranked"], 4)
            path.write_text('{"as_of": 1, "as_of": 2}', encoding="utf-8")
            invalid = subprocess.run(cmd, capture_output=True)
            self.assertEqual(invalid.returncode, 2)
            self.assertIn(b"DUPLICATE_JSON_KEY", invalid.stderr)

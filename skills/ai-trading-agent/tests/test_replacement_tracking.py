"""Check the economics, matched coverage, validation and portable replacement CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from replacement_tracking import compare, parse_weights


PRICES = b"""date,A,B,X,Y
2024-01-02,100,100,50,80
2024-01-03,200,50,100,80
2024-01-04,100,100,55,72
"""
WEIGHTS = "A=0.75,B=0.25"


class ReplacementTracking(unittest.TestCase):
    def test_fixed_entry_weights_without_daily_rebalancing(self):
        result = compare(PRICES, WEIGHTS, 2)
        # Both sold positions return to their starting prices. Candidates gain/lose 10%.
        for row in result["candidates"]:
            self.assertAlmostEqual(row["mean_absolute_gap_pp"], 10)
            self.assertAlmostEqual(row["worst_signed_gap_pp"], 10 if row["symbol"] == "X" else -10)
            self.assertEqual((row["worst_window_start"], row["worst_window_end"]),
                             ("2024-01-02", "2024-01-04"))
        self.assertEqual(result["coverage"]["common_windows"], 1)

    def test_rolling_signed_gaps_and_sort_order(self):
        # Benchmark windows return +62.5% and -12.5%. Y returns 0% and -10%.
        rows = compare(PRICES, WEIGHTS, 1)["candidates"]
        self.assertEqual([r["symbol"] for r in rows], ["Y", "X"])
        self.assertAlmostEqual(rows[0]["mean_absolute_gap_pp"], 32.5)
        self.assertAlmostEqual(rows[0]["mean_signed_gap_pp"], -30)
        self.assertAlmostEqual(rows[0]["worst_signed_gap_pp"], -62.5)
        self.assertAlmostEqual(rows[1]["mean_absolute_gap_pp"], 35)
        self.assertAlmostEqual(rows[1]["worst_signed_gap_pp"], -32.5)
        self.assertEqual(rows[1]["worst_window_end"], "2024-01-04")

    def test_matched_endpoints_without_compressing_dates(self):
        raw = PRICES.replace(b"200,50,100,80", b"200,50,,80")
        r = compare(raw, WEIGHTS, 1)
        self.assertEqual(r["coverage"]["missing_closes_by_symbol"]["X"], 1)
        self.assertEqual(r["coverage"]["possible_windows"], 2)
        self.assertEqual(r["coverage"]["excluded_windows"], 2)
        self.assertEqual(r["coverage"]["status"], "NO_COMMON_WINDOWS")
        self.assertEqual(r["candidates"], [])
        self.assertEqual(compare(raw, WEIGHTS, 2)["coverage"]["common_windows"], 1)
        self.assertEqual(compare(raw, WEIGHTS, 10)["coverage"]["possible_windows"], 0)

    def test_explicit_single_asset_benchmark_and_ties(self):
        raw = b"date,B,Z,Y\n2024-02-01,100,20,60\n2024-02-02,110,20,60\n"
        report = compare(raw, "B=1", 1)
        self.assertEqual([r["symbol"] for r in report["candidates"]], ["Y", "Z"])
        self.assertEqual(compare(raw.replace(b"date,", b"Date,"), "B=1", 1)["candidates"],
                         report["candidates"])
        self.assertEqual(report["csv_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertAlmostEqual(report["candidates"][0]["worst_signed_gap_pp"], -10)

    def test_weights_require_explicit_coverage_and_unit_sum(self):
        for spec in ["", "A", "A=nan", "A=1.01", "A=.1,B=.8", "A=.1,A=.9", "A=0,B=1",
                     "B=1.00000000000000000001", "B=0.99999999999999999999", "A=-.2,B=1.2"]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                parse_weights(spec)
        with self.assertRaisesRegex(ValueError, "Missing benchmark"):
            compare(PRICES, "D=.25,A=.75", 1)
        with self.assertRaisesRegex(ValueError, "candidate"):
            compare(PRICES, "A=.2,B=.2,X=.2,Y=.4", 1)
        for sessions in [False, 0, -1, 1.5]:
            with self.subTest(sessions=sessions), self.assertRaises(ValueError):
                compare(PRICES, WEIGHTS, sessions)

    def test_rejects_malformed_dates_duplicate_headers_and_bad_prices(self):
        for raw in [PRICES.replace(b",X,Y\n", b",X,X\n"),
                    PRICES.replace(b"2024-01-03", b"2024-01-02"),
                    PRICES.replace(b"2024-01-03", b"2023-01-03"),
                    PRICES.replace(b"100,100,50,80", b"100,100,50"),
                    PRICES.replace(b"100,100,50", b"100,100,nan"),
                    PRICES.replace(b"100,100,50", b"100,100,-1")]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                compare(raw, WEIGHTS, 1)

    def test_portable_cli_and_error_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levels.csv"
            path.write_bytes(PRICES)
            command = [sys.executable, "-I", "-S", "-B", str(SCRIPTS / "replacement_tracking.py"),
                       str(path), "--weights", WEIGHTS, "--sessions"]
            ok = subprocess.run(command + ["1"], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(ok.stdout), compare(PRICES, WEIGHTS, 1))
            bad = subprocess.run(command + ["0"], capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, "")
            self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()

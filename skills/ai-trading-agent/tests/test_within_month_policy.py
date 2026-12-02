import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from within_month_policy import summarize


def window(start="2024-01-02", end="2024-01-31", **values):
    return {"start": start, "end": end, "starting_book_id": "example-A", "spy": "0.01",
            "vug": "0.02", "hold": "0.02", "exit_to_cash": "0.019",
            "exit_and_replace": "0.020000000000000000001", **values}


class WithinMonthPolicyTests(unittest.TestCase):
    def test_strict_benchmark_and_absolute_profit(self):
        rows = [
            window(),
            window("2024-02-01", "2024-02-29", spy="-0.04", vug="0.15",
                   hold="0.001", exit_to_cash="0.00", exit_and_replace="-0.01"),
            window("2024-03-01", "2024-03-28", spy="0", vug="0.07",
                   hold="-0.001", exit_to_cash="0", exit_and_replace="0.001"),
        ]
        result = summarize(rows)
        self.assertEqual(result["total_windows"], 3)
        groups = result["regimes"]
        self.assertEqual(groups["spy_up"]["successes"], {"hold": 0, "exit_to_cash": 0, "exit_and_replace": 1})
        self.assertEqual(groups["spy_down"]["successes"], {"hold": 1, "exit_to_cash": 0, "exit_and_replace": 0})
        self.assertEqual(groups["spy_flat"]["successes"], {"hold": 0, "exit_to_cash": 0, "exit_and_replace": 1})
        self.assertEqual(groups["spy_up"]["versus_hold"]["exit_and_replace"]["challenger_only"], 1)
        self.assertEqual(groups["spy_down"]["versus_hold"]["exit_to_cash"]["hold_only"], 1)

    def test_missing_regime_preserves_zero_denominator(self):
        self.assertEqual(summarize([window()])["regimes"]["spy_down"]["windows"], 0)

    def test_missing_and_invalid_observations_and_overlapping_windows(self):
        for value in (None, False, "NaN", "Infinity", "-1.01", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                summarize([window(exit_and_replace=value)])
        missing = window()
        del missing["exit_and_replace"]
        with self.assertRaises(KeyError):
            summarize([missing])
        for rows in ([window(starting_book_id="  ")], [window(), window()], []):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                summarize(rows)


if __name__ == "__main__":
    unittest.main()

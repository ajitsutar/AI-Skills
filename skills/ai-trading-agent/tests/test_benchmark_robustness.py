"""Fictional paired benchmarks and cutoff-sensitive comparisons."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark_robustness as br
from catalog_performance import compare_robustness
from trading_calendar import sessions


def month_ends():
    days = sessions("2019-12-01", "2023-12-31")
    return list({d["date"][:7]: d["close"] for d in days}.values())


def data(name, dates, levels, benchmark=False):
    return dict(id=name, currency="USD", basis=br.BENCHMARK if benchmark else br.PORTFOLIO,
                marks=[dict(at=d, available_at=d, level=v) for d, v in zip(dates, levels)])


def request(dates, book, first, second):
    return dict(as_of=dates[-1], hurdles_pp=[10, 15], trials=[data("paper", dates, book)],
                benchmarks=[data("A", dates, first, True), data("B", dates, second, True)])


class RobustnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = month_ends()

    def test_relative_gain_with_absolute_loss_and_two_benchmarks(self):
        d = request(self.grid[:13], [100] * 12 + [95], [100] * 12 + [80], [100] * 12 + [85])
        r = br.evaluate(d)
        self.assertFalse(r["execution_authorized"])
        a = r["trials"]["paper"]
        self.assertEqual(a["windows"][0]["lead_pp"], 10)
        down = a["rolling"]["down"]
        self.assertEqual(down["profitable"], 0)
        self.assertEqual(down["hurdles"][0]["hits"], 1)
        self.assertEqual(down["hurdles"][0]["profitable_hits"], 0)
        self.assertEqual(down["hurdles"][1]["floor"], "MISSED")
        self.assertEqual(a["calendar"]["up"]["hurdles"][0]["floor"], "UNKNOWN")
        self.assertEqual(a["monthly_drawdowns"][0]["change_pct"], -5)

    def test_zero_benchmark_and_tie(self):
        d = request(self.grid[:13], [10] * 13, [10] * 13, [10] * 12 + [5])
        a = br.evaluate(d)["trials"]["paper"]
        self.assertEqual(a["rolling"]["mixed"]["ties"], 1)
        self.assertEqual(a["calendar"]["all"]["hurdles"][0]["hits"], 0)
        self.assertEqual(a["monthly_drawdowns"], [])

    def test_overlapping_windows_and_partial_calendar_years(self):
        d = request(self.grid[1:26], [100] * 25, list(range(100, 75, -1)), list(range(110, 85, -1)))
        a = br.evaluate(d)["trials"]["paper"]
        self.assertEqual(a["rolling"]["down"]["known"], 13)
        self.assertEqual(a["overlapping_down_clusters"][0]["count"], 13)
        self.assertEqual(a["calendar"]["all"]["known"], 1)
        self.assertEqual(a["calendar_years"][0]["end"], self.grid[24])

    def test_missing_annual_launch_optimism_cannot_erase_known_miss(self):
        d = request(self.grid[:25], [100] * 25, [100] * 25, [100] * 25)
        d["annual_launches"] = [dict(id="paper", currency="USD", start=self.grid[0],
                                      end=self.grid[12], available_at=self.grid[12], net_return_pct=6)]
        a = br.evaluate(d)["trials"]["paper"]["fresh_launches"]["calendar"]["all"]
        self.assertEqual((a["known"], a["unknown"], a["hurdles"][0]["optimistic_hits"]), (1, 1, 1))
        self.assertEqual(a["hurdles"][0]["floor"], "MISSED")
        d["annual_launches"] *= 2
        with self.assertRaises(ValueError):
            br.evaluate(d)

    def test_gap_not_rescored_and_month_replacement(self):
        d = request(self.grid[:25], [100] * 12 + [120] * 13, [100] * 25, [100] * 25)
        d["remove_best_months"] = 1
        r = br.evaluate(d)["trials"]["paper"]
        self.assertEqual(r["rolling"]["all"]["hurdles"][0]["hits"], 12)
        self.assertEqual(r["best_month_replacement"]["rolling"]["all"]["hurdles"][0]["hits"], 0)
        d["trials"][0]["marks"][10]["level"] = None
        r = br.evaluate(d)["trials"]["paper"]
        self.assertEqual(r["rolling"]["all"]["unknown"], 11)
        self.assertEqual(r["calendar"]["all"]["unknown"], 1)
        self.assertIsNone(r["monthly_drawdowns"])

    def test_strict_alignments(self):
        base = request(self.grid[:13], [100] * 13, [100] * 13, [100] * 13)
        for key, value in (("at", self.grid[0]), ("at", "2020-01-31T20:59:59Z"),
                           ("available_at", self.grid[15]), ("available_at", self.grid[0]),
                           ("level", False), ("level", -1), ("level", "NaN")):
            d = deepcopy(base)
            d["trials"][0]["marks"][1][key] = value
            with self.assertRaises(ValueError):
                br.evaluate(d)
        for key, value in (("id", "a"), ("basis", "price_only"), ("currency", "CAD")):
            d = deepcopy(base)
            d["benchmarks"][1][key] = value
            with self.assertRaises(ValueError):
                br.evaluate(d)
        for row in base["benchmarks"] + base["trials"]:
            row["marks"][0]["at"] = "2019-12-30T21:00:00Z"
        with self.assertRaisesRegex(ValueError, "MONTH_END"):
            br.evaluate(base)

    def test_selection_locked_before_gap_and_unavailable_first_block(self):
        d = request(self.grid[:25], [100] * 12 + [140] * 12 + [None], [100] * 25, [100] * 25)
        d["fit_through"] = self.grid[12]
        d["trials"].append(data("late", self.grid, [100] * 12 + [200] * 13))
        d["trials"][1]["marks"][9]["available_at"] = self.grid[13]
        s = br.evaluate(d)["selection_check"]
        self.assertEqual(s["growth_leader"], "paper")
        self.assertEqual(s["excluded_at_fit"], ["late"])
        self.assertEqual(s["leader_result"]["later"]["all"]["unknown"], 1)
        d["benchmarks"][0]["marks"][0]["available_at"] = self.grid[13]
        with self.assertRaises(ValueError):
            br.evaluate(d)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "scipy required for hindsight experiment")
    def test_fit_optimizer_and_later_collapse(self):
        d = request(self.grid[:25], [100] * 12 + [150] * 12 + [75], [100] * 25, [100] * 25)
        d["fit_through"] = self.grid[12]
        d["optimize_hindsight"] = True
        d["trials"].append(data("slow", self.grid, [100] * 25))
        opt = br.evaluate(d)["selection_check"]["hindsight_only"]
        self.assertAlmostEqual(opt["initial_fraction"]["paper"], Decimal(1), places=6)
        self.assertAlmostEqual(opt["later"]["all"]["worst_lead_pp"], Decimal(-50), places=6)
        d["trials"][0]["marks"][-1]["level"] = None
        gap = br.evaluate(d)["selection_check"]["hindsight_only"]
        self.assertEqual(gap["initial_fraction"], opt["initial_fraction"])
        self.assertEqual(gap["later"]["all"]["unknown"], 1)

    def test_duplicates_counted_by_normalized_return_path(self):
        d = request(self.grid[:13], [100] * 13, [100] * 13, [100] * 13)
        d["trials"].append(data("rescaled", self.grid[:13], [1000] * 13))
        self.assertEqual(br.evaluate(d)["distinct_complete_paths"], 1)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "scipy required for hindsight experiment")
    def test_static_sleeves_drift_instead_of_monthly_reset(self):
        grid = self.grid[:37]
        d = request(grid, [100] * 12 + [200] * 25, [100] * 37, [100] * 37)
        d["fit_through"] = grid[24]
        d["optimize_hindsight"] = True
        d["trials"].append(data("other", grid, [100] * 24 + [200] * 13))
        opt = br.evaluate(d)["selection_check"]["hindsight_only"]
        # Equalize (1+w) and 2/(1+w), the two possible rolling growth factors.
        self.assertAlmostEqual(opt["initial_fraction"]["paper"], Decimal(2).sqrt() - 1, places=6)
        self.assertEqual(opt["later"]["all"]["hurdles"][0]["floor"], "MISSED")

    def test_total_loss_and_recovered_episodes(self):
        d = request(self.grid[:13], [100, 80, 100, 110] + [90] * 8 + [0], [100] * 13, [100] * 13)
        result = br.evaluate(d)["trials"]["paper"]
        self.assertEqual(result["full_horizon"]["annualized_pct"], -100)
        self.assertEqual(len(result["monthly_drawdowns"]), 2)
        self.assertEqual(result["monthly_drawdowns"][0]["recovered"], self.grid[2])
        self.assertIsNone(result["monthly_drawdowns"][1]["recovered"])

    def test_month_end_gaps_and_fit_cutoff(self):
        grid = self.grid[:26]
        d = request(grid, [100] * 26, [100] * 26, [100] * 26)
        d["fit_through"] = grid[14]
        with self.assertRaisesRegex(ValueError, "12_MONTHS"):
            br.evaluate(d)
        for item in d["benchmarks"] + d["trials"]:
            item["marks"].pop(8)
        with self.assertRaisesRegex(ValueError, "GAPS"):
            br.evaluate(d)

    def test_cli_and_nonfinite_rejection(self):
        d = request(self.grid[:13], [100] * 13, [100] * 13, [100] * 13)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "request.json"
            for body, success in [(json.dumps(d), True), ('{"a":0,"a":1}', False), ('{"x":NaN}', False)]:
                path.write_text(body, encoding="utf-8")
                p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/benchmark_robustness.py"),
                                    "levels", str(path)], capture_output=True, check=False)
                self.assertEqual(p.returncode == 0, success)
                self.assertFalse(json.loads(p.stdout)["execution_authorized"])

    def test_catalog_levels_preserve_internal_precision_only(self):
        grid = self.grid[:13]
        d = dict(as_of=grid[-1], runs=[], hurdles_pp=[10],
                 secondary_benchmark=data("second", grid, [10] * 12 + [7], True))
        source = dict(expected_marks=grid, currency="USD", benchmark="first",
                      strategies=[dict(attempt_id="paper", result_recorded_at=grid[-1])])
        with patch("strategy_catalog.compare_runs", return_value=source), localcontext() as ctx:
            ctx.prec = 100
            for end, hits in [(Decimal(31), 1), (Decimal(31) - Decimal("1e-30"), 0), (Decimal(2), 0)]:
                last = dict(attempt_id="paper", cumulative_net_return=str(end / 30 - 1),
                            cumulative_benchmark_return=str(Decimal(28) / 30 - 1))
                flat = dict(attempt_id="paper", cumulative_net_return="0", cumulative_benchmark_return="0")
                source["by_date"] = [dict(rows=[flat])] * 11 + [dict(rows=[last])]
                result = compare_robustness(d, None)["trials"]["paper"]
                self.assertEqual(result["rolling"]["all"]["hurdles"][0]["hits"], hits)
            d["secondary_benchmark"]["marks"][-1]["level"] = Decimal(7) / 3
            with self.assertRaisesRegex(ValueError, "AMOUNT_OUTSIDE_SUPPORTED_PRECISION"):
                compare_robustness(d, None)

    def test_registry_bridge_uses_reconciled_net_returns(self):
        # Exercise the same fictional retained records as the unextended comparison.
        spec = importlib.util.spec_from_file_location("catalog_fixtures", ROOT / "tests/test_catalog_performance.py")
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        days = sessions("2025-01-01", "2026-01-31")
        grid = list({d["date"][:7]: d["close"] for d in days}.values())
        with patch.object(fixtures, "GRID", grid), patch.object(fixtures, "DECISION", "2025-01-30T21:00:00Z"):
            case = fixtures.CatalogPerformanceTests()
            case.setUp()
            self.addCleanup(case.doCleanups)
            item = fixtures.document("fictional", "close-high-252", "FICTION-A", [100, 140] + [140] * 11)
            item["benchmark"]["marks"] = [dict(at=d, available_at=d, level=100) for d in grid]
            run = case.complete(item)
            d = dict(as_of=datetime.now(timezone.utc).isoformat(), runs=[run], hurdles_pp=[10],
                     secondary_benchmark=data("second", grid, [100] * 12 + [109], True))
            result = compare_robustness(d, case.home)
            a = result["trials"]["fictional"]["windows"][0]
            self.assertEqual(a["net_pct"], 19)
            self.assertEqual(a["lead_pp"], 10)
            self.assertFalse(result["execution_authorized"])
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "paired.json"
                for field, higher in (("hurdles_pp", "10.0000000000000001"), ("level", "109.0000000000000001")):
                    sample = deepcopy(d)
                    if field == "level":
                        sample["secondary_benchmark"]["marks"][-1][field] = "more"
                    else:
                        sample[field] = ["more"]
                    path.write_text(json.dumps(sample).replace('"more"', higher), encoding="utf-8")
                    cli = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/benchmark_robustness.py"),
                                          "catalog", str(path), "--registry", str(case.home)], capture_output=True)
                    self.assertEqual(cli.returncode, 0, cli.stdout)
                    result = json.loads(cli.stdout)["trials"]["fictional"]
                    self.assertEqual(result["rolling"]["all"]["hurdles"][0]["hits"], 0)
            d["secondary_benchmark"]["currency"] = "CAD"
            with self.assertRaises(ValueError):
                compare_robustness(d, case.home)

"""Portable checks for independent stock selection snapshots with invented data."""
from copy import deepcopy
from decimal import localcontext
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stock_rankings as sr


DATES = ["2023-11-22", "2023-11-24", "2023-11-27", "2023-11-28",
         "2023-11-29", "2023-11-30", "2023-12-01"]


def case(strategy, paths, **settings):
    return dict(strategy=strategy, sessions=DATES[:], as_of=DATES[-1], source="Fabricated panel",
                parameters=settings, stocks=[
                    dict(symbol="SYN" + str(i), issuer_id="COMPANY" + str(i), prices=path)
                    for i, path in enumerate(paths)])


def trading(doc, volumes):
    for row, v in zip(doc["stocks"], volumes):
        row.update(raw_close=[12] * 7, volume=[4] * 4 + v)
    return doc


class StockRankingsTests(unittest.TestCase):
    def test_mean_dollars_cutoff_then_skipped_return_ceiling(self):
        doc = case("liquidity-skip", [[10] * 5 + [v, 50 - v] for v in (18, 15, 11, 30, 40)],
                   lookback=6, skip=1, pool_size=3, min_price=12, fraction_bps=4000, liquidity_days=3)
        trading(doc, [[3, 3, 0], [3] * 3, [1] * 3, [1] * 3, [0] * 3])
        doc["stocks"].reverse()
        r = sr.evaluate(doc)
        self.assertEqual(r["pool_size"], 3)
        self.assertEqual([s["symbol"] for s in r["selected"]], ["SYN0", "SYN1"])
        self.assertEqual(r["selected"][0]["score"], .8)
        self.assertEqual(r["selected"][0]["factors"]["turnover"], 24)
        self.assertEqual([e["reason"] for e in r["exclusions"]], ["OUTSIDE_POOL", "TURNOVER"])
        doc["stocks"][1]["raw_close"][-1] = 11
        self.assertEqual(sr.evaluate(doc)["exclusions"][0]["reason"], "PRICE_FLOOR")

    def test_median_liquidity_and_full_pool_percentiles_before_filter(self):
        doc = case("trend-persistence", [[10, 11, 12, 13, 14, 15, 16],
                                         [10, 11, 12, 14, 10, 17, 8],
                                         [10] * 6 + [12], [10] * 5 + [30, 31], [10] * 7],
                   lookback=6, skip=1, secondary=3, weights=[2, 1, 1], average_days=3,
                   pool_size=3, liquidity_days=3, min_price=0, top_k=2)
        trading(doc, [[4, 5, 2], [3] * 3, [2] * 3, [1, 1, 1000], [5, 5, 0]])
        r = sr.evaluate(doc)
        self.assertEqual([s["symbol"] for s in r["selected"]], ["SYN0"])
        a = r["selected"][0]
        # Ranks 2, 2, 3 in the original three-line pool.
        self.assertEqual(a["score"], 9 / 12)
        self.assertEqual(a["factors"]["up_fraction"], 1)
        self.assertAlmostEqual(a["factors"]["secondary_return"], 15 / 13 - 1)
        self.assertEqual(a["factors"]["turnover"], 48)
        self.assertEqual([x["reason"] for x in r["exclusions"]],
                         ["RETURN_OR_TREND", "RETURN_OR_TREND", "OUTSIDE_POOL", "TURNOVER"])
        doc["stocks"][0]["prices"][-1] = 14.5
        r = sr.evaluate(doc)
        self.assertEqual(r["status"], "NO_QUALIFIERS")
        self.assertEqual(r["selected"], [])
        doc["parameters"]["min_price"] = 15
        self.assertEqual(sr.evaluate(doc)["pool_size"], 0)

    def test_durable_blocks_are_disjoint_and_use_strict_outperformance(self):
        ref = [10, 10, 11, 10, 10, 9, 10]
        doc = case("durable-strength", [[10, 10, 11, 10, 10, 10, 11], ref],
                   lookback=6, skip=1, medium=3, short=1, block_days=2, blocks=3, top_k=1)
        doc["benchmark"] = ref
        r = sr.evaluate(doc)
        self.assertEqual([x["factors"]["block_wins"] for x in r["ranking"]], [1, 0])
        # First name wins long, medium and block count, loses recent return.
        self.assertEqual(r["selected"][0]["score"], 7 / 8)
        doc["parameters"]["blocks"] = 4
        with self.assertRaises(ValueError):
            sr.evaluate(doc)

    def test_nested_beta_ranks_and_constant_market(self):
        ref = [10, 11, 12, 13, 14, 12, 15]
        doc = case("beta-leadership", [ref, [10] * 7, [10] * 5 + [11, 12]],
                   lookback=6, skip=1, medium=3, short=1, beta_days=2, top_k=2)
        doc["benchmark"] = ref
        rows = sr.evaluate(doc)["ranking"]
        self.assertEqual([row["symbol"] for row in rows], ["SYN0", "SYN2", "SYN1"])
        self.assertEqual([row["factors"]["inner_rank_sum"] for row in rows], [8, 6, 4])
        self.assertEqual([row["score"] for row in rows], [8/9, 7/9, 3/9])
        self.assertEqual(rows[0]["factors"]["beta"], 1)
        self.assertLess(rows[1]["factors"]["beta"], 0)
        doc["benchmark"] = [1, 2, 4, 8, 16, 32, 64]
        with self.assertRaisesRegex(ValueError, "CONSTANT_BENCHMARK"):
            sr.evaluate(doc)

    def test_rebound_ranks_and_average_ties(self):
        doc = case("rebound-rank", [[10, 10, 10, 8, 6, 7, 9], [10] * 5 + [14, 13],
                                    [10, 10, 10, 8, 6, 7, 9]],
                   lookback=6, medium=2, short=1, top_k=2)
        r = sr.evaluate(doc)
        self.assertEqual([s["symbol"] for s in r["selected"]], ["SYN0", "SYN2"])
        self.assertEqual(r["selected"][0]["score"], 2.5 / 3)
        self.assertEqual(r["ranking"][2]["score"], 1 / 3)

    def test_exact_zero_covariance_with_repeating_decimal_returns(self):
        doc = case("beta-leadership", [[9, 9, 9, 10, 11, 11, 11],
                                       [9, 9, 9, 13, 11, 11, 11]],
                   lookback=4, skip=1, medium=2, short=1, beta_days=4, top_k=1)
        doc["benchmark"] = [27, 27, 27, 36, 48, 80, 80]
        r = sr.evaluate(doc)
        self.assertEqual([x["factors"]["beta"] for x in r["ranking"]], [0, 0])
        self.assertEqual(r["selected"][0]["symbol"], "SYN0")

    def test_recent_return_breaks_ties_then_deduplicates(self):
        doc = case("recent-return", [[10] * 6 + [v] for v in (11, 12, 12)],
                   lookback=1, top_k=2)
        doc["stocks"][0]["issuer_id"] = "COMPANY2"
        doc["stocks"].reverse()
        r = sr.evaluate(doc)
        self.assertEqual([s["symbol"] for s in r["selected"]], ["SYN1", "SYN2"])
        self.assertEqual(r["exclusions"], [dict(symbol="SYN0", reason="SAME_ISSUER")])
        self.assertFalse(r["execution_authorized"])

    def test_skipped_return_and_beta_use_separate_endpoints(self):
        doc = case("beta-adjusted-momentum", [[100]*5 + [125, 131.25], [100]*5 + [115, 143.75]],
                   lookback=6, skip=1, beta_days=2, top_k=2)
        doc["benchmark"] = [100]*5 + [110, 110]
        r = sr.evaluate(doc)
        self.assertEqual((r["return_start"], r["return_end"]), (DATES[0], DATES[5]))
        self.assertEqual((r["beta_start"], r["beta_end"]), (DATES[4], DATES[6]))
        self.assertEqual(r["earliest_entry"], "NEXT_SESSION")
        self.assertFalse(r["execution_authorized"])
        # Market returns 10%, 0%. Stock returns 25%, 5% and 15%, 25%.
        self.assertEqual([x["factors"]["beta"] for x in r["ranking"]], [-1, 2])
        self.assertEqual([x["score"] for x in r["ranking"]], [.25, .05])
        self.assertEqual(r["ranking"][0]["factors"]["market_contribution"], -.1)
        doc["parameters"]["skip"] = 0
        self.assertEqual([x["score"] for x in sr.evaluate(doc)["ranking"]], [.5375, .1125])

    def test_pair_mask_excludes_both_edges_of_each_market_or_stock_gap(self):
        doc = case("beta-adjusted-momentum", [[100, 125, None, 100, 120, 120, 174]],
                   lookback=6, skip=1, beta_days=6, min_pairs=2, top_k=1)
        doc["benchmark"] = [100, 110, 99, 99, None, 110, 132]
        r = sr.evaluate(doc)
        f = r["selected"][0]["factors"]
        # Only the first and last intervals survive. Slope = (.45-.25)/(.2-.1).
        self.assertEqual(f["paired_count"], 2)
        self.assertEqual((f["stock_gap_ends"], f["benchmark_gap_ends"]), (DATES[2:4], DATES[4:6]))
        self.assertEqual((f["beta"], f["primary_return"], f["benchmark_return"]), (2, .2, .1))
        self.assertEqual(r["selected"][0]["score"], 0)
        doc["stocks"][0]["prices"][6] = 162
        self.assertEqual(sr.evaluate(doc)["selected"][0]["score"], .1)
        del doc["parameters"]["min_pairs"]
        r = sr.evaluate(doc)
        self.assertEqual((r["status"], r["min_pairs"]), ("NO_QUALIFIERS", 6))
        self.assertEqual(r["exclusions"][0]["reason"], "INSUFFICIENT_PAIRS")
        self.assertEqual(r["exclusions"][0]["factors"]["paired_count"], 2)

    def test_paired_endpoint_and_constant_exclusions_are_explicit(self):
        doc = case("beta-adjusted-momentum", [[100]*5 + [125, 131.25], [100]*7],
                   lookback=6, skip=1, beta_days=2, top_k=2)
        doc["benchmark"] = [100]*5 + [110, 110]
        self.assertEqual(sr.evaluate(doc)["exclusions"][0]["reason"], "CONSTANT_STOCK_RETURNS")
        for series in ["stock", "benchmark"]:
            for pos in (0, 5, 6):
                bad = deepcopy(doc)
                levels = bad["benchmark"] if series == "benchmark" else bad["stocks"][0]["prices"]
                levels[pos] = None
                r = sr.evaluate(bad)
                self.assertFalse(r["selected"])
                self.assertEqual(r["exclusions"][0]["reason"], "MISSING_ENDPOINT_OR_CUTOFF")
        doc["benchmark"] = [1, 2, 4, 8, 16, 32, 64]
        self.assertEqual({x["reason"] for x in sr.evaluate(doc)["exclusions"]},
                         {"CONSTANT_BENCHMARK_RETURNS"})

    def test_paired_screen_rejects_invalid_data_even_on_unpaired_intervals(self):
        doc = case("beta-adjusted-momentum", [[100, 125, None, 100, 120, 120, 174]],
                   lookback=6, skip=1, beta_days=6, min_pairs=2, top_k=1)
        doc["benchmark"] = [100, 110, 99, 99, None, 110, 132]
        for value in (True, "2", 1, 0, 7, None):
            with self.assertRaises(ValueError):
                sr.evaluate(dict(doc, parameters=dict(doc["parameters"], min_pairs=value)))
        for value in (True, "3", 0, -1, float("nan"), float("inf")):
            bad = deepcopy(doc)
            bad["stocks"][0]["prices"][4] = value
            with self.assertRaises(ValueError):
                sr.evaluate(bad)

    def test_strict_screen_checks_all_references_and_ranks_the_weakest_lead(self):
        doc = case("multi-benchmark-strength", [[100]*5 + [120, 138], [100]*5 + [100, 130],
                                                 [100]*5 + [120, 132], [100]*5 + [90, 125]],
                   horizons=[6, 1], top_k=3)
        doc["benchmarks"] = {"IDXB": [100]*5 + [120, 126], "IDXA": [100]*5 + [110, 121]}
        r = sr.evaluate(doc)
        self.assertEqual([(v["horizon"], v["start"], v["strongest"]) for v in r["comparisons"]],
                         [(1, DATES[-2], "IDXA"), (6, DATES[0], "IDXB")])
        self.assertEqual([v["score"] for v in r["selected"]], [.05, .04])
        self.assertEqual([v["factors"]["weakest_benchmark"] for v in r["selected"]], ["IDXA", "IDXB"])
        self.assertEqual(r["selected"][0]["factors"]["returns"], [.15, .38])
        self.assertEqual([v["factors"]["minimum_excess"] for v in r["exclusions"]], [0, -.01])
        self.assertEqual(r["pool_size"], 4)
        doc["stocks"].reverse()
        doc["parameters"]["horizons"].reverse()
        doc["benchmarks"] = dict(reversed(list(doc["benchmarks"].items())))
        self.assertEqual(sr.evaluate(doc), r)
        doc["stocks"] = doc["stocks"][:2]
        self.assertEqual(sr.evaluate(doc)["status"], "NO_QUALIFIERS")

    def test_strict_screen_negative_returns_ties_and_issuer_deduplication(self):
        doc = case("multi-benchmark-strength", [[100]*6 + [95]] * 3,
                   horizons=[3, 1], top_k=3)
        doc["stocks"][1]["issuer_id"] = "COMPANY0"
        doc["benchmarks"] = {"REFZ": [200]*6 + [180], "REFA": [100]*6 + [90]}
        r = sr.evaluate(doc)
        self.assertEqual([v["symbol"] for v in r["ranking"]], ["SYN0", "SYN2"])
        self.assertEqual(r["exclusions"][0]["reason"], "SAME_ISSUER")
        f = r["selected"][0]["factors"]
        self.assertEqual((f["weakest_horizon"], f["weakest_benchmark"], f["minimum_excess"]),
                         (1, "REFA", .05))

    def test_strict_screen_requires_distinct_lags_and_complete_references(self):
        path = [100]*7
        doc = case("multi-benchmark-strength", [path], horizons=[3, 1], top_k=1)
        doc["benchmarks"] = {"X": path, "Y": path}
        for horizons in ([1], [1, 1], [0, 3], [3, True], [2, 7], [2, 1.5], [1, []], None):
            with self.assertRaises(ValueError):
                sr.evaluate(dict(doc, parameters=dict(doc["parameters"], horizons=horizons)))
        for refs in ({"X": path}, {"X": path, " Y": path}, {"X": path, "Y": path[:-1]},
                     {"X": path, "Y": [100, None]+[100]*5}, [path, path], None):
            with self.assertRaises(ValueError):
                sr.evaluate(dict(doc, benchmarks=refs))

    def test_validation_does_not_silently_shrink_the_universe(self):
        base = case("recent-return", [[1] * 7, [2] * 7], top_k=1, lookback=2)
        for key, bad in (("lookback", 7), ("top_k", True), ("lookback", 0), ("other", 1)):
            doc = deepcopy(base)
            doc["parameters"][key] = bad
            with self.assertRaises(ValueError):
                sr.evaluate(doc)
        for row in [dict(symbol="SYN0"), dict(issuer_id=" "), dict(prices=[2] * 6),
                    dict(extra=1)] + [dict(prices=[1]*6 + [v]) for v in
                                     (None, -1, 0, True, "1", float("nan"), float("inf"))]:
            doc = deepcopy(base)
            doc["stocks"][1].update(row)
            with self.assertRaises(ValueError):
                sr.evaluate(doc)
        for field, value in [("sessions", [DATES[0], "2023-11-23"] + DATES[2:]),
                             ("as_of", DATES[0]), ("benchmark", [1]*7), ("strategy", "UNKNOWN")]:
            with self.assertRaises(ValueError):
                sr.evaluate(dict(base, **{field: value}))

    def test_cli_precision_and_invalid_json(self):
        good = case("recent-return", [[10] * 7, [10] * 6 + ["precise"]], top_k=1, lookback=1)
        data = json.dumps(good).replace('"precise"', "10.0000000000000001").encode()
        for raw, ok in [(data, True), (b'{"a":0,"a":1}', False), (b'{"a":NaN}', False)]:
            out = io.StringIO()
            with patch.object(sys, "argv", ["ranking", "input.json"]), \
                    patch.object(sr, "Path") as mocked, patch.object(sys, "stdout", out), localcontext() as ctx:
                ctx.prec = 5
                src = mocked.return_value
                src.is_file.return_value = True
                src.is_symlink.return_value = False
                src.open.return_value = io.BytesIO(raw)
                self.assertEqual(sr.main(), 0 if ok else 2)
            r = json.loads(out.getvalue())
            self.assertFalse(r["execution_authorized"])
            if ok:
                self.assertEqual(r["request_sha256"], hashlib.sha256(data).hexdigest())
                self.assertEqual(r["selected"][0]["symbol"], "SYN1")
            else:
                self.assertEqual(r["status"], "UNAVAILABLE")

"""Fictional adjusted-price panels with independently checkable results."""
from copy import deepcopy
from datetime import date, timedelta
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from desk_markets import check_sessions, factors, momentum, risk


# No XNYS holidays in this window.
WINDOW = [date(2024, 4, 1) + timedelta(days=i) for i in range(40)]
DATES = [d.isoformat() for d in WINDOW if d.weekday() < 5]


def portfolio():
    return dict(workflow="risk", dates=DATES[:6], cutoff=DATES[5], p=.7, es_limit=.2,
                weights=dict(ONE=.5, TWO=.5),
                closes=dict(ONE=[100, 140, 80, 44, 60, 44], TWO=[100] * 6))


def exposure(alpha=.001):
    # Balanced orthogonal factors. Alternating residuals are orthogonal to both.
    x = [.02, .02, -.02, -.02] * 6
    s = [-.01, .01, .01, -.01] * 6
    e = [.003, -.003] * 12

    def levels(returns):
        result = [100]
        for r in returns:
            result.append(result[-1] * (1 + r))
        return result

    return dict(workflow="factors", dates=DATES[:25], cutoff=DATES[24], asset="SYN", lags=2,
                closes=dict(SYN=levels(alpha + 1.75*m - .5*z + u for m, z, u in zip(x, s, e)),
                            SPY=levels(x), VUG=levels(m + z for m, z in zip(x, s))))


def screen():
    return dict(workflow="momentum", dates=DATES[:7], cutoff=DATES[6], lookback=6,
                skip=1, beta_days=6, min_pairs=4,
                closes=dict(SPY=[100, 110, 110, 120, 90, 90, 99],
                            SYN=[100, 120, 120, None, 100, 105, 126]))


class DeskMarketTests(unittest.TestCase):
    def test_tail_fraction_and_buy_and_hold(self):
        # Closing wealth 100, 120, 90, 72, 80, 72. Half of the second loss enters ES.
        result = risk(portfolio())
        self.assertEqual(result["decision"], "BREACH")
        self.assertEqual(result["observations"], 5)
        self.assertEqual(result["worst_loss"], .25)
        self.assertEqual(result["var"], .2)
        self.assertAlmostEqual(result["expected_shortfall"], (.25 + .5 * .2) / 1.5)
        self.assertEqual(result["max_drawdown"], .4)
        self.assertEqual(result["total_return"], -.28)

    def test_integer_tail_strict_limit_and_subobservation_tail(self):
        result = risk(dict(portfolio(), p=.8, es_limit=.25))
        self.assertEqual((result["var"], result["expected_shortfall"]), (.2, .25))
        self.assertEqual(result["decision"], "WITHIN")
        result = risk(dict(portfolio(), p=.95, es_limit=math.nextafter(.25, 0)))
        self.assertEqual((result["var"], result["expected_shortfall"]), (.25, .25))
        self.assertEqual(result["decision"], "BREACH")

    def test_negative_loss_and_inception_peak(self):
        job = dict(portfolio(), dates=DATES[:2], cutoff=DATES[1],
                   weights={"SYN": 1}, closes={"SYN": [100, 110]})
        result = risk(job)
        self.assertEqual(result["worst_loss"], -.1)
        self.assertEqual(result["expected_shortfall"], -.1)
        self.assertEqual(result["max_drawdown"], 0)
        self.assertEqual(risk(dict(job, closes={"SYN": [100, 80]}))["max_drawdown"], .2)

    def test_bartlett_lags_and_small_sample_correction(self):
        # Centered factors make the intercept the sample mean. Its Bartlett
        # numerator is (.003)^2 times 24 + 2*(-23*2/3 + 22/3) = 8*(.003)^2.
        result = factors(exposure())
        se = .003 * math.sqrt(8 / (24 * (24 - 3)))
        self.assertEqual(result["observations"], 24)
        self.assertAlmostEqual(result["market_beta"], 1.75, places=12)
        self.assertAlmostEqual(result["spread_beta"], -.5, places=12)
        self.assertAlmostEqual(result["alpha"], .001, places=12)
        self.assertAlmostEqual(result["alpha_se"], se, places=12)
        self.assertAlmostEqual(result["alpha_t"], .001 / se, places=10)
        self.assertEqual(result["decision"], "POSITIVE")
        zero = factors(dict(exposure(), lags=0))
        self.assertAlmostEqual(zero["alpha_se"], .003 / math.sqrt(21), places=12)
        self.assertEqual(zero["decision"], "UNCLEAR")

    def test_factor_overrides_and_threshold_equality(self):
        job = dict(exposure(-.001), market="MARKET", growth="STYLE")
        for new, old in (("MARKET", "SPY"), ("STYLE", "VUG")):
            job["closes"][new] = job["closes"].pop(old)
        result = factors(job)
        self.assertEqual(result["decision"], "NEGATIVE")
        job["threshold"] = -result["alpha_t"]
        self.assertEqual(factors(job)["decision"], "UNCLEAR")

    def test_unidentified_or_unsupported_inference(self):
        for key in ("SYN", "VUG"):
            job = exposure()
            job["closes"][key] = job["closes"]["SPY"][:]
            with self.assertRaises(ValueError):
                factors(job)
        with self.assertRaisesRegex(ValueError, "20_RETURNS"):
            factors(dict(exposure(), cutoff=DATES[19]))
        fit = dict(coefficients=dict(intercept=.01, market=.5, spread=0.),
                   standard_errors_hac=dict(intercept=0.))
        with patch("quant_validation.factor_attribution", return_value=fit):
            with self.assertRaisesRegex(ValueError, "POSITIVE_ALPHA_SE"):
                factors(exposure())

    def test_adjacent_pairs_skip_and_tie_break(self):
        job = screen()
        closes = job["closes"]
        closes["AAA"] = closes["SYN"][:]
        for name, i in (("ZZZ", 0), ("YYY", 5), ("XXX", 6), ("WWW", 1)):
            closes[name] = closes["SYN"][:]
            closes[name][i] = None
        result = momentum(job)
        self.assertEqual(result["decision"], "AAA")
        self.assertEqual(result["excluded"], ["WWW", "XXX", "YYY", "ZZZ"])
        # Mean paired stock returns .20 and .025 at market returns .10 and 0.
        self.assertEqual(result["pairs"], 4)
        self.assertEqual(result["beta"], 1.75)
        self.assertEqual(result["asset_return"], .05)
        self.assertEqual(result["market_return"], -.1)
        self.assertEqual(result["score"], .225)

    def test_market_gap_and_zero_slope_asset(self):
        job = dict(screen(), market="INDEX")
        closes = job["closes"]
        closes["INDEX"] = closes.pop("SPY")
        closes["INDEX"][3] = None
        closes["SYN"][3] = 25
        self.assertEqual(momentum(job)["score"], .225)
        with self.assertRaises(ValueError):
            momentum(dict(job, min_pairs=5))
        closes["SYN"] = [50] * 7
        result = momentum(job)
        self.assertEqual((result["score"], result["beta"]), (0., 0.))
        closes["INDEX"] = [100] * 7
        with self.assertRaises(ValueError):
            momentum(job)

    def test_only_retained_prices_influence_results(self):
        for run, make in ((risk, portfolio), (factors, exposure), (momentum, screen)):
            job = make()
            expected = run(job)
            job["dates"].append(DATES[-1])
            for levels in job["closes"].values():
                levels.append("ignored")
            original = deepcopy(job)
            self.assertEqual(run(job), expected)
            self.assertEqual(job, original)

    def test_calendar_required_outside_archive_and_cannot_override_overlap(self):
        later = ["2099-01-05", "2099-01-06"]
        for supplied in (None, later, ["2099-01-02"] + later):
            with self.subTest(supplied=supplied), self.assertRaisesRegex(ValueError, "XNYS_CALENDAR_COVERAGE_REQUIRED"):
                check_sessions(later, supplied)
        with self.assertRaisesRegex(ValueError, "SUPPLIED_SESSION_MISMATCH"):
            check_sessions(later, later[:1])
        with self.assertRaisesRegex(ValueError, "XNYS_SESSION_MISMATCH"):
            check_sessions(DATES[::2], DATES[::2])
        with self.assertRaisesRegex(ValueError, "XNYS_CALENDAR_COVERAGE_REQUIRED"):
            check_sessions([DATES[0], *later], [DATES[0], *later])
        check_sessions(DATES[1:-1], DATES)

    def test_desk_extension_preserves_historical_grid(self):
        from desk_markets import desk_grid
        from research_calendar import archived_grid
        history, extended = archived_grid(), desk_grid()
        self.assertEqual(history["end"], "2026-12-03")
        self.assertEqual(extended["end"], "2028-12-31")
        self.assertEqual(extended["sessions"][:len(history["sessions"])], history["sessions"])
        self.assertEqual(extended["sessions"][len(history["sessions"])], "2026-12-04 14:30 21:00")
        check_sessions(["2026-12-03", "2026-12-04", "2026-12-07"])
        with self.assertRaisesRegex(ValueError, "XNYS_SESSION_MISMATCH"):
            check_sessions(["2026-12-03", "2026-12-07"])

    def test_extended_calendar_checks_holidays_and_observed_dates(self):
        check_sessions(["2026-12-24", "2026-12-28"])
        check_sessions(["2027-06-17", "2027-06-21"])
        check_sessions(["2027-12-30", "2027-12-31", "2028-01-03"])
        check_sessions(["2028-07-03", "2028-07-05"])
        check_sessions(["2028-12-28", "2028-12-29"])
        with self.assertRaisesRegex(ValueError, "XNYS_SESSION_MISMATCH"):
            check_sessions(["2027-12-30", "2028-01-03"])

    def test_bad_panels_and_controls_fail_closed(self):
        variants = [
            (risk, portfolio, [dict(weights={"ONE": 1}), dict(weights=dict(ONE=.7, TWO=.5)),
                               dict(weights=dict(ONE=True, TWO=0)), dict(p=1), dict(es_limit=-1)]),
            (factors, exposure, [dict(lags=True), dict(lags=23), dict(threshold=math.inf),
                                 dict(threshold=0), dict(market="SYN"), dict(growth="UNKNOWN")]),
            (momentum, screen, [dict(min_pairs=1), dict(min_pairs=7), dict(lookback=7),
                                dict(skip=6), dict(beta_days=True), dict(market="UNKNOWN")]),
        ]
        for run, make, controls in variants:
            base = make()
            invalid = controls + [dict(extra=True), dict(cutoff=DATES[-1]), dict(sessions=None),
                                  dict(dates=base["dates"][1:]), dict(dates=base["dates"][::-1])]
            for change in invalid:
                with self.subTest(run=run.__name__, change=change), self.assertRaises(ValueError):
                    run(dict(base, **change))
            for value in [0, True, -1, math.inf, "5"] + ([] if run == momentum else [None]):
                job = make()
                next(iter(job["closes"].values()))[2] = value
                with self.subTest(run=run.__name__, value=value), self.assertRaises(ValueError):
                    run(job)


if __name__ == "__main__":
    unittest.main()

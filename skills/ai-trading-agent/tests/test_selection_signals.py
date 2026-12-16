"""Independent numerical examples with fictional issuers."""
from pathlib import Path
import json
import statistics
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import selection_signals as ss

DATES = ["2023-11-22", "2023-11-24", "2023-11-27", "2023-11-28", "2023-11-29",
         "2023-11-30", "2023-12-01"]
MARKET = [100, 90, 99, 110, 99, 110, 121]
X = [100, 80, 90, 100, 90, 112, 111]
Y = [100, 110, 105, 106, 107, 108, 109]


def data(rule, a=X, b=Y, **settings):
    d = dict(strategy=rule, source="Fictional marks", as_of=DATES[-1], sessions=DATES[:],
             stocks=[dict(symbol=name, issuer_id=name, prices=path) for name, path in
                     [("UVW", a), ("XYZ", b)]], parameters=dict(top_k=1, **settings))
    if rule in ss.MARKET:
        d["benchmark"] = MARKET
    return d


def returns(levels):
    return [b/a - 1 for a, b in zip(levels, levels[1:])]


def first(d):
    z = ss.evaluate(d)
    assert z["execution_authorized"] is False and len(z["selected"]) == 1
    return z["selected"][0]


class TestSelectionSignals(unittest.TestCase):
    def test_no_variation_in_training(self):
        constant = [10, 81, 27, 9, 3, 1, 2]
        for left, right in [(MARKET, constant), (constant, MARKET)]:
            d = data("two-factor-residual", training=4, evaluation=1, skip=0)
            d.update(benchmark=left, second_index=right)
            with self.assertRaisesRegex(ValueError, "DEPENDENT_FACTORS"):
                ss.evaluate(d)

    def test_constant_returns_tie(self):
        for method in ("historical-volatility", "market-sensitivity"):
            d = data(method, [21, 10, 81, 27, 9, 3, 1], [1] * 7, lookback=4)
            self.assertEqual(first(d)["symbol"], "UVW")
            self.assertEqual([r["score"] for r in ss.evaluate(d)["ranking"]], [0, 0])

    def test_equivalent_returns(self):
        # Multiplying successive gross returns by rotation preserves variance.
        x = [1, 1, 21, 15, 5, 10, 40]
        y = [1, 1, 21, 7, 14, 56, 40]
        d = data("historical-volatility", x, y, lookback=4)
        self.assertEqual(first(d)["symbol"], "UVW")
        # Adding one to each gross return preserves slope.
        z = [1, 1, 21, 36, 48, 144, 720]
        d = data("market-sensitivity", x, z, lookback=4)
        self.assertEqual(first(d)["symbol"], "UVW")
        self.assertEqual(len({r["score"] for r in ss.evaluate(d)["ranking"]}), 1)

    def test_continuity(self):
        d = data("return-continuity", lookback=6, skip=1, pool_bps=5000)
        self.assertEqual(first(d)["symbol"], "UVW")
        self.assertAlmostEqual(first(d)["score"], 1/5)
        self.assertEqual(len(ss.evaluate(d)["exclusions"]), 1)
        d["parameters"]["pool_bps"] = 10000
        self.assertAlmostEqual(first(d)["score"], 3/5)

    def test_reversal(self):
        d = data("trend-pullback", lookback=6, short=1, pool_bps=5000)
        self.assertAlmostEqual(first(d)["score"], 1/112)
        d["parameters"]["pool_bps"] = 1
        self.assertEqual(first(d)["symbol"], "UVW")

    def test_volatility(self):
        d = data("historical-volatility", lookback=6)
        self.assertAlmostEqual(first(d)["score"], -statistics.stdev(returns(Y)))
        d = data("volatility-contraction", short=3, lookback=5)
        self.assertAlmostEqual(first(d)["score"], max(-statistics.stdev(returns(x)[-3:]) /
                               statistics.stdev(returns(x)[-5:]) for x in (X, Y)))

    def test_direct_factor(self):
        d = data("market-sensitivity", MARKET, [40]*7, lookback=6)
        self.assertAlmostEqual(first(d)["score"], 1.0)
        d["benchmark"] = [1]*7
        with self.assertRaises(ValueError):
            first(d)

    def test_shortfall(self):
        d = data("down-market-shortfall", lookback=6)
        ranks = ss.evaluate(d)["ranking"]
        self.assertEqual(ranks[0]["score"], 0)
        self.assertAlmostEqual(ranks[1]["score"], -(.01/2)**.5)
        d["benchmark"] = list(range(1, 8))
        with self.assertRaises(ValueError):
            first(d)

    def test_relative(self):
        d = data("multi-horizon-strength", lags=[1, 6])
        self.assertEqual([(v["symbol"], v["score"]) for v in ss.evaluate(d)["ranking"]],
                         [("UVW", 1.5), ("XYZ", 1.5)])
        v = first(data("volatility-adjusted-trend", lookback=6, secondary=5, skip=1, risk_days=3))
        self.assertEqual(v["score"], 0)
        self.assertEqual(v["symbol"], "UVW")

    def test_speed(self):
        d = data("multi-speed-trend", pairs=[[1, 2], [2, 5]], risk_days=4, clip=3)
        def speed(path, a, b):
            v = (statistics.mean(path[-a:])/statistics.mean(path[-b:]) - 1)
            return min(3, max(-3, v / (statistics.stdev(returns(path)[-4:]) * b**.5)))
        self.assertAlmostEqual(first(d)["score"], max(
            (speed(w, 1, 2)+speed(w, 2, 5))/2 for w in (X, Y)))

    def test_factor_fit(self):
        # Orthogonal training factors. The residual signs alternate in pairs.
        def path(signs):
            z = [1000000]
            for sign in signs:
                z.append(z[-1]*(10+sign)//10)
            return z
        a = path([1, -1, -1, 1, 1, 1])
        d = data("two-factor-residual", a, a, training=4, evaluation=1, skip=1)
        d["benchmark"] = path([1, 1, -1, -1, 1, 1])
        d["second_index"] = path([1, -1, 1, -1, 1, 1])
        self.assertAlmostEqual(first(d)["score"], .5)
        d["second_index"] = d["benchmark"]
        with self.assertRaises(ValueError):
            first(d)

    def test_contract(self):
        for k, v in (("lags", [1, 1]), ("lags", [True, 2]), ("top_k", 0), ("lags", [1, 7])):
            d = data("multi-horizon-strength", lags=[1, 2])
            d["parameters"][k] = v
            with self.assertRaises(ValueError):
                ss.evaluate(d)
        for c in ("duplicate", "time", "extra", "flat", "gap"):
            d = data("multi-speed-trend", pairs=[[1, 2]], risk_days=3, clip=1)
            if c == "duplicate":
                d["stocks"][1]["issuer_id"] = "UVW"
            elif c == "time":
                d["as_of"] = DATES[1]
            elif c == "extra":
                d["portfolio"] = True
            elif c == "flat":
                d["stocks"][1]["prices"] = [1]*7
            else:
                d["sessions"].pop(2)
            with self.assertRaises(ValueError):
                ss.evaluate(d)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "fiction.json"
            p.write_text(json.dumps(data("historical-volatility", lookback=4)))
            cmd = [sys.executable, "-B", ss.__file__, str(p)]
            self.assertFalse(json.loads(subprocess.check_output(cmd))["execution_authorized"])
            p.write_text('{"a":1,"a":1}')
            bad = subprocess.run(cmd, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(json.loads(bad.stdout)["status"], "UNAVAILABLE")

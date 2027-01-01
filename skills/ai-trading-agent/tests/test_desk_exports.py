"""Synthetic CSV joins and end-to-end desk calculations, with zero modeled costs."""
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from desk_workflow import FIELDS, analyze, markdown, report


# The window includes two early closes and skips both exchange holidays.
DAYS = ["2024-11-27", "2024-11-29"] + [
    "2024-12-" + d for d in "02 03 04 05 06 09 10 11 12 13 16 17 18 19 20 23 24 26 27".split()]
TAPE = "id,day,open,high,low,close,adj,volume\n"


def prices(workflow, series, **controls):
    """Each symbol has a separate tape. Only headers identify the roles."""
    dates = DAYS[:len(next(iter(series.values())))]
    directory = "\ufeffticker,divisor,id\r\n"
    clocks = []
    files = {}
    for n, (ticker, values) in enumerate(series.items(), 1):
        directory += f'"{ticker}",{10**n},key{n}\r\n'
        rows = []
        for d, value in zip(dates, values, strict=True):
            day = d[5:].replace("-", "/") + "/2024"
            if n == 1:
                hour = 18 if d in ("2024-11-29", "2024-12-24") else 21
                end = f"{d}T{hour}:00:00Z"
                clocks.append(f"{day},{d}T14:30:00Z,{end},{end},{d}T{hour-5}:00:00-05:00\n")
            rows.append(f"key{n},{day},100,120,75,100,{value},500\n")
        files[str(n)] = TAPE + "".join(rows)
    files["map"] = directory
    files["hours"] = "day,bell,end,stamp,receipt\n" + "".join(reversed(clocks))
    if workflow != "crossover":
        controls["cutoff"] = dates[-1]
    return dict(workflow=workflow, start=dates[0], files=files, **controls)


def risk():
    return prices("risk", {"SYN001": [1000, 800, 1000, 900, 1080], "SYN002": [5000]*5},
                  weights={"SYN002": .5, "SYN001": .5}, p=.625, es_limit=.08)


def momentum():
    return prices("momentum", {"SYN001": [1000, 1200, "NA", 1400, 1120, 1344],
                               "SPY": [10000, 11000, 9900, 10890, 9801, 10781.1],
                               "SYN002": [9000]*5 + [""]},
                  candidates=["SYN002", "SYN001"], lookback=5, skip=1, beta_days=5, min_pairs=3)


def factors():
    # Each block spans all four sign combinations. The product is an orthogonal residual.
    paths = {"SPY": [100], "VUG": [100], "SYN001": [100]}
    for x, y in [(-1, -1), (1, -1), (-1, 1), (1, 1)] * 5:
        m, s = .01*x, .005*y
        for symbol, r in (("SPY", m), ("VUG", m+s), ("SYN001", .001+.75*m+.5*s+.001*x*y)):
            path = paths[symbol]
            path.append(round(path[-1]*(1+r), 10))
    return prices("factors", paths, asset="SYN001", lags=0)


def crossover():
    job = prices("crossover", {"SYN001": [100, 80, 120, 150, 120, 100, 140]},
                 as_of="2024-12-06T16:00:00-05:00", symbol="SYN001", fast=1, slow=2, initial_cash=120)
    tape = job["files"]["1"]
    job["files"]["1"] = tape.replace("12/03/2024,100,", "12/03/2024,80,").replace(
        "12/05/2024,100,", "12/05/2024,110,")
    return job


def revenue():
    reports = """issuer,accn,filed,accepted,form
0000000001,0000000001-25-000003,2025-03-10,2025-03-11T03:55:00Z,10-K/A
0000000001,0000000001-24-000001,2024-02-20,,10-K
0000000001,0000000001-25-000002,2025-02-19,2025-02-19T17:00:00Z,10-K
"""
    ledger = """issuer,accn,tag,unit,multiplier,begin,end,amount
0000000001,0000000001-25-000002,Revenues,USD,1000,2024-01-01,2024-12-31,112.5
0000000001,0000000001-24-000001,Revenues,USD,1000000,2023-01-01,2023-12-31,0.1
0000000001,0000000001-25-000003,Revenues,USD,1,2024-01-01,2024-12-31,120000
0000000001,0000000001-25-000002,Revenues,USD,1,2024-10-01,2024-12-31,55
0000000001,0000000001-25-000002,Revenues,EUR,1,2024-01-01,2024-12-31,99
0000000001,0000000001-25-000002,Assets,USD,1,2024-01-01,2024-12-31,99
0000000002,0000000001-25-000002,Revenues,USD,1,2024-01-01,2024-12-31,99
"""
    return dict(workflow="revenue", as_of="2025-03-11T03:59:59Z", ticker="SYN001", cik="0000000001",
                concept="Revenues", hurdle=.125, files={"facts": ledger, "index": reports})


def raw(job):
    return analyze(job, raw_workflow=job["workflow"])


class ExportTests(unittest.TestCase):
    def check(self, job, decision, **metrics):
        before = json.dumps(job)
        result = raw(job)
        self.assertEqual(json.dumps(job), before)
        self.assertEqual((result["status"], result["decision"]), ("COMPUTED", decision), result)
        for key, value in metrics.items():
            if isinstance(value, float):
                self.assertAlmostEqual(result[key], value, places=8, msg=key)
            else:
                self.assertEqual(result[key], value, key)
        return result

    def blocked(self, job, reason):
        out = raw(job)
        self.assertEqual((out["status"], out["decision"], out["reason"]), ("BLOCKED", "BLOCK", reason))
        self.assertTrue(all(out[k] is None for k in FIELDS[job["workflow"]].split()))

    def corrupt(self, factory, table, old, new, reason):
        with self.subTest(table=table, value=new):
            job = factory()
            self.assertIn(old, job["files"][table])
            job["files"][table] = job["files"][table].replace(old, new, 1)
            self.blocked(job, reason)

    def test_fixed_shares_and_fractional_tail(self):
        # Wealth is 100, 90, 100, 95, 104. The tail includes half the 5% loss.
        self.check(risk(), "BREACH", var=.05, expected_shortfall=1/12, worst_loss=.1,
                   max_drawdown=.1, total_return=.04, observations=4)

    def test_momentum_keeps_only_adjacent_pairs_and_excludes_missing_cutoff(self):
        self.check(momentum(), "SYN001", beta=2., pairs=3, asset_return=.12,
                   market_return=-.0199, score=.1598, excluded=["SYN002"])
        self.blocked(dict(momentum(), min_pairs=4), "NO_ASSET_WITH_ENDPOINTS_AND_ENOUGH_VARYING_MARKET_PAIRS")
        self.blocked(dict(momentum(), candidates=["SPY"]), "DISTINCT_SYMBOLS_REQUIRED")

    def test_orthogonal_factor_fit(self):
        self.check(factors(), "POSITIVE", observations=20, alpha=.001, market_beta=.75,
                   spread_beta=.5, alpha_se=.001/sqrt(17), alpha_t=sqrt(17))

    def test_next_open_uses_each_days_adjustment_and_leaves_last_signal_pending(self):
        # Buy at 80 * 15/100 and sell at 110 * 10/100. The peak is 150.
        job = crossover()
        self.check(job, "CASH", fills=2, first_entry="2024-12-03", last_fill="2024-12-05",
                   equity=110., max_drawdown=40/150, total_return=-1/12)
        self.check(dict(job, as_of="2024-12-03T21:00:00Z"), "LONG", equity=150., fills=1)
        self.blocked(dict(job, as_of="2024-12-03T20:59:59Z"), "NEED_EXACT_AS_OF_CLOSE")
        self.corrupt(crossover, "1", ",100,500", ",100.000000000000001,500", "CHECK_CLOSE_PRECISION")
        self.corrupt(crossover, "1", ",120,75,", ",99,75,", "INVALID_OHLC_OR_VOLUME")
        self.corrupt(crossover, "1", ",500", ",NA", "INCOMPLETE_BAR")

    def test_issuer_concept_unit_scale_and_amendment_at_eastern_midnight(self):
        job = revenue()
        self.check(job, "REVIEW", previous_usd=100000., latest_usd=112500., growth=.125,
                   previous_accession="0000000001-24-000001", latest_accession="0000000001-25-000002",
                   latest_end="2024-12-31")
        self.check(dict(job, as_of="2025-03-11T04:00:00Z"), "EXPAND", growth=.2, latest_usd=120000.,
                   latest_accession="0000000001-25-000003")
        self.blocked(dict(job, as_of="2025-02-19T23:59:59-05:00"), "NEED_TWO_DISTINCT_ANNUAL_PERIODS")

    def test_joint_calendar_and_tape_omission_must_not_hide_loss(self):
        def panel(year, rows):
            hours = ["day,bell,end,stamp,receipt"]
            marks = [TAPE.strip()]
            for day, value, hour in rows:
                d = f"{year}-12-{day:02d}"
                label = f"12/{day:02d}/{year}"
                close = f"{d}T{hour}:00:00Z"
                hours.append(f"{label},{d}T14:30:00Z,{close},{close},{close}")
                marks.append(f"A,{label},{value},{value},{value},{value},{value},20")
            return dict(workflow="risk", weights={"ONE": 1}, p=.95, es_limit=.05,
                        start=f"{year}-12-{rows[0][0]:02d}", cutoff=f"{year}-12-{rows[-1][0]:02d}",
                        files=dict(ids="id,ticker,divisor\nA,ONE,1", hours="\n".join(hours),
                                   tape="\n".join(marks)))

        rows = [(7, 100, 21), (8, 80, 21), (9, 100, 21)]
        full = analyze(panel(2026, rows), raw_workflow="risk")
        self.assertEqual((full["decision"], full["expected_shortfall"]), ("BREACH", .20))
        self.blocked(panel(2026, rows[::2]), "XNYS_SESSION_MISMATCH")
        self.blocked(panel(2029, [(3, 100, 21), (4, 100, 21)]), "XNYS_CALENDAR_COVERAGE_REQUIRED")
        short = [(23, 100, 21), (24, 100, 18), (28, 100, 21)]
        self.assertEqual(analyze(panel(2026, short), raw_workflow="risk")["decision"], "WITHIN")
        short[1] = (24, 100, 21)
        self.blocked(panel(2026, short), "OFFICIAL_SESSION_CLOCK_MISMATCH")

    def test_accession_alias_cannot_change_revision_order(self):
        for role in ("index", "facts"):
            self.corrupt(revenue, role, "25-000002", "25-00000\uff12", "ACCESSION_INVALID")
        job = revenue()
        for role in ("index", "facts"):
            text = job["files"][role]
            row = next(line for line in text.splitlines() if "25-000002" in line)
            alias = row.replace("25-000002", "25-00000\uff12").replace("112.5", "200")
            job["files"][role] = text.rstrip() + "\n" + alias + "\n"
        self.blocked(job, "ACCESSION_INVALID")

    def test_unresolved_revisions_and_units(self):
        self.corrupt(revenue, "index", "2025-02-19T17", "2023-02-19T17", "ACCEPTANCE_BEFORE_PERIOD_END")
        self.corrupt(revenue, "index", "02-19T17", "02-20T17", "ACCEPTANCE_AFTER_FILING_DATE")
        self.corrupt(revenue, "facts", "25-000002", "25-000004", "UNMATCHED_FILING")
        self.corrupt(revenue, "facts", ",1000,", ",20,", "POWER_OF_TEN_REQUIRED")
        self.corrupt(revenue, "facts", "112.5", "112.500000000000001", "CHECK_REVENUE_PRECISION")
        self.corrupt(revenue, "facts", "Revenues,EUR", "Revenues,USD", "CONFLICTING_ANNUAL_FACT")
        self.corrupt(revenue, "index", "25-000003", "25-000002", "AMBIGUOUS_REPORT")
        self.blocked(dict(revenue(), cik="1"), "TEN_DIGIT_CIK_REQUIRED")

    def test_divisor_is_applied_before_the_panel_price_floor(self):
        # Returns alone would be unchanged if a constant per-symbol divisor were ignored.
        job = prices("risk", {"SYN001": ["0.00000000001"]*2}, weights={"SYN001": 1}, p=.5, es_limit=0)
        self.check(job, "WITHIN", observations=1, total_return=0.)
        job["files"]["map"] = job["files"]["map"].replace(",10,", ",100,")
        self.blocked(job, "NUMBER_OUT_OF_RANGE")

    def test_missing_and_ambiguous_rows(self):
        self.corrupt(risk, "map", "SYN001", "SYN002", "AMBIGUOUS_DIRECTORY")
        self.corrupt(risk, "map", "key1", "key2", "AMBIGUOUS_DIRECTORY")
        self.corrupt(risk, "map", ",10,", ",0,", "POWER_OF_TEN_REQUIRED")
        self.corrupt(risk, "1", "key1", "key3", "UNMATCHED_TAPE_ROW")
        self.corrupt(risk, "1", "11/27/2024", "2024-11-27", "EXPECTED_MM_DD_YYYY")
        self.corrupt(risk, "1", ",800,", ",NaN,", "INVALID_CSV_NUMBER")
        self.corrupt(factors, "2", ",100,500", ",NA,500", "NUMBER_REQUIRED")
        for factory, reason in ((risk, "NUMBER_REQUIRED"), (crossover, "INCOMPLETE_BAR")):
            job = factory()
            job["files"]["1"] = "".join(line for line in job["files"]["1"].splitlines(True)
                                        if "11/29/2024" not in line)
            self.blocked(job, reason)

    def test_session_hours_and_receipts(self):
        for factory in (risk, factors, momentum, crossover):
            with self.subTest(workflow=factory.__name__):
                self.corrupt(factory, "hours", "11-29T14:30", "11-29T14:31", "OFFICIAL_SESSION_CLOCK_MISMATCH")
                self.corrupt(factory, "hours", "13:00:00-05:00", "13:00:01-05:00", "SESSION_AVAILABILITY_MISMATCH")
        self.corrupt(risk, "hours", "13:00:00-05:00", "12:59:59-05:00", "SESSION_AVAILABILITY_MISMATCH")
        job = risk()
        job["files"]["hours"] = job["files"]["hours"].replace("T18:", "T21:").replace("T13:", "T16:")
        self.blocked(job, "OFFICIAL_SESSION_CLOCK_MISMATCH")
        job = risk()
        for key in ("1", "2", "hours"):
            job["files"][key] = "".join(line for line in job["files"][key].splitlines(True)
                                        if "11/29/2024" not in line)
        self.blocked(job, "XNYS_SESSION_MISMATCH")

    def test_csv_structure_and_duplicate_partitions(self):
        self.corrupt(risk, "map", "ticker,", "ticker,ticker,", "INVALID_CSV_HEADER")
        self.corrupt(risk, "1", ",500", ",500,0", "INVALID_CSV_ROW")
        self.corrupt(risk, "1", "key1", '"key1', "INVALID_CSV_SYNTAX")
        for label, reason in (("map", "DUPLICATE_CSV_TABLE"), ("1", "DUPLICATE_TAPE_ROW")):
            job = risk()
            job["files"]["copy"] = job["files"][label]
            self.blocked(job, reason)
        job = risk()
        del job["files"]["hours"]
        self.blocked(job, "MISSING_CSV_TABLE")
        self.blocked(dict(job, files={"map": None}), "CSV_TEXTS_REQUIRED")

    def test_no_implicit_or_mixed_mode(self):
        self.assertEqual(analyze(risk())["status"], "BLOCKED")
        for field in ("closes", "dates", "sessions", "bars", "payload"):
            self.blocked(dict(risk(), **{field: None}), "MIXED_RAW_AND_PREPARED_INPUTS")

    def test_replay_binds_even_unused_future_rows(self):
        job = risk()
        original = report(json.dumps(job).encode(), raw_workflow="risk")
        job["files"]["1"] += "key1,12/05/2024,100,120,75,100,invalid,500\n"
        data = json.dumps(job).encode()
        result = report(data, raw_workflow="risk")
        self.assertEqual(result, report(data, raw_workflow="risk"))
        self.assertNotEqual(original["input_sha256"], result["input_sha256"])
        self.assertEqual(result, dict(original, input_sha256=sha256(data).hexdigest()))
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["modeled_trading_costs"], 0)
        self.assertIn("Decision: BREACH", markdown(result))

    def test_isolated_launcher_binds_selector_to_input(self):
        command = [sys.executable, "-I", "-B", str(ROOT / "scripts" / "desk.py"),
                   "--python", sys.executable, "--json", "--raw"]
        data = json.dumps(revenue()).encode()
        ok = subprocess.check_output(command + ["revenue", "-"], input=data)
        self.assertEqual(json.loads(ok), report(data, raw_workflow="revenue"))
        bad = subprocess.run(command + ["risk", "-"], input=data, capture_output=True)
        self.assertEqual(bad.returncode, 2)
        result = json.loads(bad.stdout)
        self.assertEqual(result["reason"], "RAW_WORKFLOW_MISMATCH")
        self.assertIsNone(result["growth"])


if __name__ == "__main__":
    unittest.main()

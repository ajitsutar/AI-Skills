"""Offline catalog comparisons on fictional stock, cash, cost and benchmark records."""
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import strategy_catalog as catalog
from experiment_registry import Registry

DECISION = "2025-02-03T21:00:00Z"
GRID = ["2025-02-04T14:30:00Z", "2025-02-04T21:00:00Z", "2025-02-05T21:00:00Z"]
IDS = ["FICTION-A", "FICTION-B"]


def document(attempt_id, strategy_id, held, closes):
    query = {
        "strategy_id": strategy_id, "strategy_version": "1.0.0",
        "population": "declared_universe", "eligibility_rule": "Both fictional issuers at the decision.",
        "upstream_selection": None,
        "data_vintages": [{"id": "fictional-snapshot", "sha256": "1" * 64, "available_at": DECISION}],
        "sessions": [{"decision_at": DECISION, "members": IDS.copy(), "observations": [
            {"id": i, "state": "executable" if i == held else "rule_excluded",
             "reason": "Constructed coverage for the two-slot example."} for i in IDS
        ]}],
    }
    accounting = {
        "setup": strategy_id, "version": "1.0.0", "phase": "test", "currency": "USD",
        "source_kind": "historical_reconstruction",
        "flow_basis": "all_external_flows_at_period_end", "cost_basis": "modeled",
        "marks": [{"at": GRID[0], "available_at": GRID[0], "net_nav": "100"}], "allocations": [],
    }
    nav = Decimal(100)
    for i, (opening, closing) in enumerate(zip(closes, closes[1:])):
        cost, inflow = (1, 20) if i == 0 else (0, 0)
        gain = (Decimal(closing) - Decimal(opening)) / 2
        nav += gain - cost + inflow
        accounting["allocations"].append({
            "decision_at": DECISION, "entry_at": GRID[0], "cash": "50" if i == 0 else "69",
            "positions": [{"id": held, "quantity": "0.5", "opening_price": opening,
                           "closing_price": closing, "dividend_per_share": 0}],
        })
        accounting["marks"].append({
            "at": GRID[i + 1], "available_at": GRID[i + 1], "net_nav": str(nav),
            "gross_pnl": str(gain), "costs": cost, "end_external_flow": inflow, "closed_trades": [],
        })
    benchmark = {
        "benchmark": "FICTIONAL-TR", "phase": "test", "currency": "USD",
        "basis": "reinvested_total_return_index",
        "marks": [{"at": t, "available_at": t, "level": level}
                  for t, level in zip(GRID, [100, 105, 110])],
    }
    protocol = {"schema_version": 1, "phase": "test", "currency": "USD", "benchmark": "FICTIONAL-TR",
                "expected_marks": GRID.copy(), "slot_count": 2}
    return {"attempt_id": attempt_id, "query": query, "accounting": accounting, "benchmark": benchmark,
            "protocol": protocol}


class CatalogPerformanceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.registry = Registry(self.home)
        self.left = document("left", "close-high-252", IDS[0], [100, 140, 150])
        self.right = document("right", "short-reversal-21", IDS[1], [100, 110, 135])

    def register(self, data):
        attempt = data["attempt_id"]
        measured = catalog.assess(data["query"])
        base = json.loads((ROOT / "examples/experiment-attempt.json").read_bytes())
        prompt = self.home / (attempt + ".txt")
        prompt.write_text("Fictional test; two equal slots and vacant slots in cash.", encoding="utf8")
        base.update(attempt_id=attempt, prompt_sha256=hashlib.sha256(prompt.read_bytes()).hexdigest(),
                    universe_sha256=measured["universe_sha256"], data_vintages=data["query"]["data_vintages"],
                    evaluation_start=DECISION, evaluation_end=GRID[-1], label_end=GRID[-1])
        if data["protocol"]["phase"] == "forward_paper":
            base["purpose"] = "forward_paper"
        base["conventions"]["benchmark"] = data["protocol"]["benchmark"]
        base["selection"] = {
            "catalog": measured["registration_binding"], "performance_protocol": data["protocol"],
            "portfolio_contract": {key: "Frozen fictional " + key for key in catalog.PORTFOLIO},
        }
        self.registry.register(base, prompt)
        return {"attempt_id": attempt, "assessment": data["query"]}

    def complete(self, data):
        return self.record(data, self.register(data))

    def record(self, data, request):
        result = {"catalog_assessment_sha256": catalog.assess(data["query"])["assessment_sha256"]}
        paths = []
        for role, contents in [("result", result), ("accounting", data["accounting"]),
                               ("benchmark", data["benchmark"])]:
            path = self.home / f'{data["attempt_id"]}-{role}.json'
            raw = contents if isinstance(contents, bytes) else json.dumps(contents, sort_keys=True).encode("utf8")
            path.write_bytes(raw)
            paths.append(path)
        self.registry.record_result(data["attempt_id"], "complete", *paths)
        return request

    def compare(self, **changes):
        request = {"as_of": GRID[-1], "runs": [self.complete(self.left), self.complete(self.right)]}
        request.update(changes)
        return catalog.compare_runs(request, self.home)

    def test_net_cash_flows_changing_benchmark_and_two_kinds_of_winner(self):
        compared = self.compare()
        self.assertEqual(compared["status"], "COMPARED")
        by_id = {item["attempt_id"]: item for item in compared["strategies"]}
        left = by_id["left"]
        facts = left["calculated"]
        expected = Decimal("1.19") * Decimal(144) / Decimal(139) - 1
        self.assertAlmostEqual(Decimal(facts["portfolio_net_total_return"]), expected, places=12)
        self.assertEqual(Decimal(facts["benchmark_total_return"]), Decimal("0.10"))
        self.assertAlmostEqual(Decimal(facts["net_excess_return_vs_matched_benchmark"]),
                               expected - Decimal("0.10"), places=12)
        self.assertEqual(Decimal(facts["costs_in_portfolio_bridges"]), Decimal(1))
        days = compared["by_date"]
        self.assertEqual([day["interval_winners"] for day in days], [["left"], ["right"]])
        self.assertEqual([day["cumulative_winners"] for day in days], [["left"], ["left"]])
        self.assertEqual(left["persistence"]["interval_wins"], 1)
        self.assertEqual(left["persistence"]["cumulative_wins"], 2)
        self.assertEqual(left["persistence"]["intervals_beating_benchmark"], 1)
        self.assertEqual(left["persistence"]["cumulative_dates_beating_benchmark"], 2)

        clock_summary = [day["benchmark_comparison"] for day in days]
        self.assertEqual(clock_summary[0]["interval_outperformers"], {"attempt_ids": ["left"], "count": 1})
        self.assertEqual(clock_summary[1]["interval_outperformers"], {"attempt_ids": ["right"], "count": 1})
        self.assertEqual(clock_summary[1]["beat_every_interval_to_date"], {"attempt_ids": [], "count": 0})
        self.assertEqual(clock_summary[1]["ahead_at_every_close_to_date"], {"attempt_ids": ["left"], "count": 1})
        self.assertEqual(compared["benchmark_persistence"], clock_summary[-1])

    def test_best_of_peers_can_lose_to_benchmark_every_day(self):
        for doc in (self.left, self.right):
            for mark, level in zip(doc["benchmark"]["marks"], [100, 125, 160]):
                mark["level"] = level
        compared = self.compare()
        for day in compared["by_date"]:
            self.assertEqual(len(day["interval_winners"]), 1)
            check = day["benchmark_comparison"]
            self.assertEqual(check["compared_attempts"], 2)
            self.assertEqual(check["interval_outperformers"], {"attempt_ids": [], "count": 0})
            self.assertEqual(check["cumulative_outperformers"], {"attempt_ids": [], "count": 0})

    def test_ties_do_not_inflate_outright_wins(self):
        self.right = document("right", "short-reversal-21", IDS[1], [100, 140, 150])
        compared = self.compare()
        for d in compared["by_date"]:
            self.assertEqual(set(d["interval_winners"]), {"left", "right"})
            self.assertEqual(set(d["cumulative_winners"]), {"left", "right"})
        for row in compared["strategies"]:
            persistence = row["persistence"]
            self.assertEqual((persistence["interval_wins"], persistence["interval_ties"]), (0, 2))
            self.assertEqual((persistence["cumulative_wins"], persistence["cumulative_ties"]), (0, 2))

    def test_json_number_and_quoted_decimal_give_the_same_benchmark_win(self):
        # Opening equity is 100. The portfolio is worth 119 before the end-of-period deposit.
        near_119 = "118.99999999999999999"
        self.left["benchmark"]["marks"][1]["level"] = near_119
        numeric = deepcopy(self.left)
        numeric["attempt_id"] = "numeric-token"
        source = json.dumps(numeric["benchmark"])
        numeric["benchmark"] = source.replace(json.dumps(near_119), near_119).encode("utf8")
        request = {"as_of": GRID[-1], "runs": [self.complete(self.left), self.complete(numeric)]}
        output = catalog.compare_runs(request, self.home)
        first = output["by_date"][0]
        self.assertEqual(first["benchmark_comparison"]["cumulative_outperformers"]["count"], 2)
        for point in first["rows"]:
            self.assertEqual(Decimal(point["cumulative_excess_return"]), Decimal("1e-19"))

    def test_registration_cli_preserves_fractional_sizing_operands(self):
        source = json.loads((ROOT / "examples/experiment-attempt.json").read_bytes())
        prompt = self.home / "contract-prompt.txt"
        prompt.write_text("Freeze a precise sizing rule.", encoding="utf8")
        source["prompt_sha256"] = hashlib.sha256(prompt.read_bytes()).hexdigest()
        source["selection"]["performance_protocol"] = {"cash_reserve_fraction": "RESERVE", "quantity_step": "STEP"}
        path = self.home / "contract.json"
        raw = json.dumps(source).replace('"RESERVE"', "0.25000000000000001").replace('"STEP"', "1.00000000000000001")
        path.write_text(raw, encoding="utf8")
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/experiment_registry.py"), str(self.home),
                        "register", str(path), str(prompt)], check=True, capture_output=True)
        retained = self.registry.read()[0]["payload"]["contract"]["selection"]["performance_protocol"]
        self.assertEqual(retained, {"cash_reserve_fraction": "0.25000000000000001",
                                    "quantity_step": "1.00000000000000001"})

    def test_historical_result_cannot_precede_the_claimed_marks(self):
        with patch("experiment_registry.utcnow", return_value=GRID[1]):
            runs = [self.complete(self.left)]
        with self.assertRaisesRegex(ValueError, "RESULT_RECORDED_BEFORE_MARKS_AVAILABLE"):
            catalog.compare_runs({"as_of": GRID[-1], "runs": runs}, self.home)

    def test_historical_comparison_rejects_future_as_of(self):
        runs = [self.complete(self.left)]
        with self.assertRaisesRegex(ValueError, "CUTOFF_IN_FUTURE"):
            catalog.compare_runs({"as_of": "9999-01-01T00:00:00Z", "runs": runs}, self.home)

    def test_forged_benchmark_with_same_name_and_terminal_level(self):
        self.right["benchmark"]["marks"][1]["level"] = 102
        with self.assertRaises(ValueError):
            self.compare()

    def test_reject_future_unavailable_benchmark_observation(self):
        self.left["benchmark"]["marks"][-1]["available_at"] = "2025-02-05T21:01:00Z"
        with self.assertRaises(ValueError):
            self.compare()

    def test_missing_or_duplicate_valuations_do_not_receive_a_comparison(self):
        self.left["accounting"]["marks"][1] = deepcopy(self.left["accounting"]["marks"][-1])
        with self.assertRaises(ValueError):
            self.compare()

    def test_missing_cost_does_not_default_to_zero(self):
        self.right["accounting"]["marks"][2]["costs"] = None
        with self.assertRaises(ValueError):
            self.compare()

    def test_vacant_slots_cannot_be_redistributed_even_with_consistent_nav(self):
        account = self.left["accounting"]
        for row in account["allocations"]:
            row["positions"][0]["quantity"] = 1
        account["allocations"][0]["cash"] = 0
        account["allocations"][1]["cash"] = 19
        account["marks"][1].update(gross_pnl=40, net_nav=159)
        account["marks"][2].update(gross_pnl=10, net_nav=169)
        with self.assertRaises(ValueError):
            self.compare()

    def test_interim_quote_must_start_at_previous_mark(self):
        self.right["accounting"]["allocations"][1]["positions"][0].update(opening_price=109, closing_price=134)
        self.right["accounting"]["allocations"][1]["cash"] = "69.5"
        with self.assertRaises(ValueError):
            self.compare()

    def test_future_decision_cannot_explain_an_earlier_entry(self):
        self.left["accounting"]["allocations"][0]["decision_at"] = GRID[0]
        with self.assertRaises(ValueError):
            self.compare()

    def test_allocation_requires_executable_identity(self):
        for row in self.left["accounting"]["allocations"]:
            row["positions"][0]["id"] = IDS[1]
        with self.assertRaises(ValueError):
            self.compare()

    def test_final_overdraft_is_rejected_even_with_positive_total_nav(self):
        terminal = self.left["accounting"]["marks"][-1]
        terminal.update(costs=70, net_nav=74)
        with self.assertRaisesRegex(ValueError, "CLOSING_CASH_OVERDRAWN"):
            self.compare()

    def test_quantity_rounds_down_after_cash_reserve(self):
        for data in (self.left, self.right):
            # A 7% reserve leaves a $46.50 target per slot. A $100 stock with
            # 0.1-share increments permits 0.4 shares and leaves $60 as cash.
            data["protocol"].update(cash_reserve_fraction="0.07", quantity_step="0.1")
            account = data["accounting"]
            nav = Decimal(100)
            for i, allocation in enumerate(account["allocations"]):
                pos = allocation["positions"][0]
                pos["quantity"] = "0.4"
                allocation["cash"] = [60, 79][i]
                gain = Decimal("0.4") * (pos["closing_price"] - pos["opening_price"])
                mark = account["marks"][i + 1]
                nav += gain - mark["costs"] + mark["end_external_flow"]
                mark.update(net_nav=str(nav), gross_pnl=str(gain))
        compared = self.compare()
        for s in compared["strategies"]:
            self.assertEqual(s["quantity_step"], "0.1")
            self.assertEqual(Decimal(s["allocations"][0]["opening_cash"]), Decimal(60))
            self.assertEqual(Decimal(s["allocations"][-1]["closing_cash"]), Decimal(79))

    def test_late_signal_vintage_prevents_ranking(self):
        self.left["query"]["data_vintages"][0]["available_at"] = GRID[0]
        with self.assertRaisesRegex(ValueError, "RETROSPECTIVE"):
            self.compare()

    def apply_filter(self, data, excluded):
        query = data["query"]
        query.update(population="preselected_subset",
                     upstream_selection={"id": "screen", "version": "1", "sha256": "5" * 64})
        session = query["sessions"][0]
        for name in excluded:
            if name not in session["members"]:
                session["members"].append(name)
            session["observations"] = [r for r in session["observations"] if r["id"] != name]
            session["observations"].append({"id": name, "state": "preselected_out", "reason": "Upstream"})

    def test_same_filter_hash_and_counts_do_not_prove_same_subset(self):
        self.apply_filter(self.left, [IDS[1]])
        self.apply_filter(self.right, [IDS[0]])
        with self.assertRaisesRegex(ValueError, "INCOMPARABLE_RUNS:preselected_out"):
            self.compare()

    def test_identical_filter_sets_allow_distinct_downstream_rules_and_order(self):
        self.apply_filter(self.left, ["OTHER-A", "OTHER-B"])
        self.apply_filter(self.right, ["OTHER-B", "OTHER-A"])
        self.assertTrue(self.compare()["peer_comparison_meaningful"])

    def cash_session(self, data, state):
        decision = "2025-02-04T20:55:00Z"
        query = data["query"]
        query["sessions"].append({"decision_at": decision, "members": IDS.copy(), "observations": [
            {"id": member, "state": state, "reason": "Fictional review"} for member in IDS]})
        portfolio = data["accounting"]
        nav = portfolio["marks"][1]["net_nav"]
        portfolio["allocations"][1].update(decision_at=decision, entry_at=GRID[1], positions=[], cash=nav)
        portfolio["marks"][2].update(net_nav=nav, gross_pnl=0)

    def test_missing_dynamic_membership_cannot_win_by_sitting_in_cash(self):
        self.cash_session(self.left, "not_attempted")
        query = self.left["query"]
        query["universe_policy"] = {"id": "roster", "version": "1", "sha256": "6" * 64}
        query["sessions"][0]["membership_evidence"] = {"sha256": "7" * 64, "available_at": DECISION}
        query["sessions"][1].update(members=[], observations=[], membership_evidence=None)
        with self.assertRaisesRegex(ValueError, "UNRANKABLE_CATALOG_SESSION:UNASSESSED"):
            self.compare()

    def test_wholly_unavailable_screen_is_blocked(self):
        self.cash_session(self.left, "unavailable")
        with self.assertRaisesRegex(ValueError, "UNRANKABLE_CATALOG_SESSION:BLOCKED"):
            self.compare()

    def test_assessed_no_eligible_members_can_stay_in_cash(self):
        for data in (self.left, self.right):
            self.cash_session(data, "rule_excluded")
        result = self.compare()
        for row in result["strategies"]:
            self.assertEqual(row["coverage"]["sessions"][1]["status"], "NO_ELIGIBLE_MEMBERS")
            self.assertEqual(row["allocations"][1]["funded_positions"], 0)

    def test_partial_screen_is_disclosed_and_cost_bases_must_match(self):
        self.left["query"]["sessions"][0]["observations"][1]["state"] = "unavailable"
        runs = [self.complete(self.left), self.complete(self.right)]
        compared = catalog.compare_runs({"as_of": GRID[-1], "runs": runs}, self.home)
        left = next(row for row in compared["strategies"] if row["attempt_id"] == "left")
        self.assertEqual(left["coverage"]["status"], "PARTIAL")
        self.assertEqual(left["coverage"]["sessions"][0]["fraction_of_known_eligible"], 0.5)
        self.right["accounting"]["cost_basis"] = "journaled"
        self.right["attempt_id"] = "journaled"
        runs[1] = self.complete(self.right)
        with self.assertRaisesRegex(ValueError, "INCOMPARABLE"):
            catalog.compare_runs({"as_of": GRID[-1], "runs": runs}, self.home)

    def test_forward_comparison_requires_terminal_evidence_after_observations(self):
        for doc in (self.left, self.right):
            for item in ("protocol", "accounting", "benchmark"):
                doc[item]["phase"] = "forward_paper"
            doc["accounting"].update(source_kind="forward_paper_journal", cost_basis="journaled")
        # Simulate local registration on Jan 30 and early result retention on
        # Feb 4, before the alleged Feb 5 valuations were published.
        with patch("experiment_registry.utcnow", return_value="2025-01-30T12:00:00Z"):
            runs = [self.register(self.left), self.register(self.right)]
        with patch("experiment_registry.utcnow", return_value=GRID[1]):
            self.record(self.left, runs[0])
        after = "2025-02-05T21:01:00Z"
        with patch("experiment_registry.utcnow", return_value=after):
            self.record(self.right, runs[1])
        with self.assertRaisesRegex(ValueError, "RESULT_RECORDED_BEFORE_MARKS_AVAILABLE"):
            catalog.compare_runs({"runs": runs, "as_of": after}, self.home)
        single = catalog.compare_runs({"runs": runs[1:], "as_of": after}, self.home)
        self.assertEqual(single["strategies"][0]["source_kind"], "forward_paper_journal")
        with self.assertRaisesRegex(ValueError, "CUTOFF_IN_FUTURE"):
            catalog.compare_runs({"runs": runs[1:], "as_of": "2999-02-05T21:00:00Z"}, self.home)

    def test_single_strategy_has_benchmark_evidence_without_peer_victory(self):
        run = self.complete(self.left)
        result = catalog.compare_runs({"runs": [run], "as_of": GRID[-1]}, self.home)
        self.assertFalse(result["peer_comparison_meaningful"])
        self.assertEqual(result["benchmark_persistence"]["compared_attempts"], 1)
        self.assertEqual(result["benchmark_persistence"]["ahead_at_every_close_to_date"]["attempt_ids"], ["left"])
        with self.assertRaises(ValueError):
            catalog.compare_runs({"runs": [], "as_of": GRID[-1]}, self.home)

    def test_wrong_attempt_and_tampered_retained_bytes(self):
        runs = [self.complete(self.left), self.complete(self.right)]
        changed = deepcopy(runs)
        changed[0]["assessment"] = changed[1]["assessment"]
        with self.assertRaises(ValueError):
            catalog.compare_runs({"runs": changed, "as_of": GRID[-1]}, self.home)
        account = self.home / "left-accounting.json"
        hashed = self.registry.blobs / hashlib.sha256(account.read_bytes()).hexdigest()
        hashed.write_bytes(hashed.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "ARTIFACT_HASH_MISMATCH"):
            catalog.compare_runs({"runs": runs, "as_of": GRID[-1]}, self.home)

    def test_open_attempt_cannot_enter_ranking(self):
        runs = [self.complete(self.left), self.register(self.right)]
        with self.assertRaises(ValueError):
            catalog.compare_runs({"runs": runs, "as_of": GRID[-1]}, self.home)

    @unittest.skipUnless(os.name == "nt" and not os.environ.get("CATALOG_PERFORMANCE_SHORT_TEMP_CHILD"),
                         "Windows short TEMP alias qualification")
    def test_full_module_with_real_windows_short_temp(self):
        import ctypes
        from ctypes import wintypes
        owned = self.home / "Long directory for catalog comparison temporary fixtures"
        owned.mkdir()
        get_short = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
        get_short.argtypes = (wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD)
        get_short.restype = wintypes.DWORD
        buffer = ctypes.create_unicode_buffer(32768)
        self.assertTrue(0 < get_short(str(owned), buffer, len(buffer)) < len(buffer))
        alias = Path(buffer.value)
        if alias == owned:
            self.skipTest("No distinct filesystem short name")
        self.assertEqual(alias.resolve(), owned)
        for temp_root in (owned, alias):
            with self.subTest(temp_root=str(temp_root)):
                env = dict(os.environ, TEMP=str(temp_root), TMP=str(temp_root), TMPDIR=str(temp_root),
                           CATALOG_PERFORMANCE_SHORT_TEMP_CHILD="1")
                proc = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve())],
                                      env=env, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()

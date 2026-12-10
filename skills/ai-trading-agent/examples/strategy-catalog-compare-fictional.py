"""Create a local catalog comparison using two invented selections and price paths."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from experiment_registry import Registry
from strategy_catalog import assess, compare_runs

DECISION = "2025-01-02T21:00:00Z"
MARKS = ["2025-01-03T14:30:00Z", "2025-01-03T21:00:00Z", "2025-01-06T21:00:00Z"]
INDEX = "EXAMPLE-TR"
SYMBOLS = ["EXAMPLE-A", "EXAMPLE-B"]


def save(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
    return path


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_attempt(directory, registry, rule, prices, vintage, signals):
    symbol = signals[rule]
    prompt = directory / (rule + "-mandate.txt")
    prompt.write_text("Illustrate two equal cash slots with one available fictional holding.", encoding="utf-8")
    session = {"decision_at": DECISION, "members": SYMBOLS, "observations": []}
    request = {"strategy_id": rule, "strategy_version": "1.0.0", "population": "declared_universe",
               "eligibility_rule": "Both fictional issuers are eligible.", "upstream_selection": None,
               "data_vintages": [vintage], "sessions": [session]}
    prior = assess(request)
    contract = json.loads((SKILL / "examples/experiment-attempt.json").read_bytes())
    contract.update(attempt_id=rule, evaluation_start=DECISION, evaluation_end=MARKS[-1],
                    label_end=MARKS[-1], data_vintages=[vintage], universe_sha256=prior["universe_sha256"],
                    prompt_sha256=file_hash(prompt), package_sha256=file_hash(SKILL / "PACKAGE-MANIFEST.json"),
                    runtime_sha256=hashlib.sha256(sys.version.encode()).hexdigest(),
                    constraints={"max_weight_at_entry": 0.5})
    contract["conventions"] = {"benchmark": INDEX, "cash": "Zero interest", "costs": "One unit on entry",
                               "dividends": "One unit per held share in the first interval; retain as cash",
                               "accounting": "Mark the same share through both intervals; no external flows"}
    contract["selection"] = {"catalog": prior["registration_binding"], "portfolio_contract": {
        "depth": "Up to two names", "weighting": "Two equal slots with unfilled slots held in cash",
        "rebalance": "One entry", "entry_exit": "Enter at first regular open; mark through the final close",
        "settlement": "Funded with settled cash", "corporate_actions": "Cash dividends only",
        "evaluation_metric": "Net return in excess of EXAMPLE-TR", "validation_method": "Fictional replay"},
        "performance_protocol": {"schema_version": 1, "phase": "test", "currency": "USD", "benchmark": INDEX,
                                 "expected_marks": MARKS, "slot_count": 2}}
    registry.register(contract, prompt)

    session["observations"] = [
        {"id": name, "state": "executable" if name == symbol else "unavailable",
         "reason": "Assigned synthetic score and opening quote." if name == symbol else "No synthetic score supplied."}
        for name in SYMBOLS
    ]
    marks = [{"at": MARKS[0], "available_at": MARKS[0], "net_nav": 100}]
    allocations = []
    for number, (opening, closing) in enumerate(zip(prices, prices[1:])):
        at = MARKS[number + 1]
        dividend = cost = 1 if number == 0 else 0
        marks.append({"at": at, "available_at": at, "net_nav": 50 + closing, "gross_pnl": closing - opening + dividend,
                      "costs": cost, "end_external_flow": 0, "closed_trades": []})
        allocations.append({"decision_at": DECISION, "entry_at": MARKS[0], "cash": 50,
                            "positions": [{"id": symbol, "quantity": 1, "opening_price": opening,
                                           "closing_price": closing, "dividend_per_share": dividend}]})
    accounting = save(directory / (rule + "-accounting.json"), {
        "setup": rule, "version": "1.0.0", "phase": "test", "currency": "USD",
        "source_kind": "historical_reconstruction", "cost_basis": "modeled",
        "flow_basis": "all_external_flows_at_period_end", "marks": marks, "allocations": allocations})
    benchmark = directory / "benchmark.json"
    result = save(directory / (rule + "-result.json"), {"catalog_assessment_sha256": assess(request)["assessment_sha256"]})
    registry.record_result(rule, "complete", result, accounting, benchmark)
    return {"attempt_id": rule, "assessment": request}


def run(directory):
    directory = directory.resolve()
    if directory.is_relative_to(SKILL):
        raise ValueError("Choose a fresh directory outside the installed skill")
    directory.mkdir()
    registry = Registry(directory)
    signals = {"close-high-252": SYMBOLS[0], "short-reversal-21": SYMBOLS[1]}
    observations = save(directory / "fictional-observations.json", {
        "decision_at": DECISION, "members": SYMBOLS, "assigned_selection": signals,
        "description": "One selectable issuer per rule; the other issuer's score is missing. All inputs are invented."})
    vintage = {"id": "fictional-observations", "sha256": file_hash(observations), "available_at": DECISION}
    save(directory / "benchmark.json", {"benchmark": INDEX, "phase": "test", "currency": "USD",
         "basis": "reinvested_total_return_index", "marks": [
             {"at": at, "available_at": at, "level": level} for at, level in zip(MARKS, [100, 104, 106])]})
    trials = [make_attempt(directory, registry, "close-high-252", [50, 56, 54], vintage, signals),
              make_attempt(directory, registry, "short-reversal-21", [50, 52, 60], vintage, signals)]
    comparison = {"as_of": datetime.now(timezone.utc).isoformat(), "runs": trials}
    save(directory / "compare.json", comparison)
    print(json.dumps(compare_runs(comparison, directory), indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    run(parser.parse_args().new_directory)

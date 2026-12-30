"""Promotion-evidence checks against explicit user-approved quantitative criteria.

Passing criteria is an operational eligibility decision, not proof of future profit.
Reports must be generated from retained market data and forward-paper journals.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import json
from pathlib import Path
from datetime import datetime, timezone

from research_analytics import number
from risk_engine import canonical_hash
from quant_data_contracts import instant


def evaluate_evidence(report, criteria, setup, version, now=None, *, evidence_root=None):
    try:
        if not isinstance(report, dict) or not isinstance(criteria, dict):
            raise TypeError('Evidence and criteria must be objects')
        result = _evaluate_evidence(report, criteria, setup, version, now)
    except (KeyError, TypeError, IndexError) as exc:
        result = {'eligible_for_promotion_review': False,
                'reasons': ['MALFORMED_STRATEGY_EVIDENCE_OR_CRITERIA:'+type(exc).__name__],
                'quantitative_review': None, 'report_hash': canonical_hash(report),
                'criteria_hash': canonical_hash(criteria), 'setup': setup, 'version': version,
                'caveat': 'Malformed retained evidence cannot establish eligibility; repair the report before review'}

    result["metric_basis"] = "SUPPLIED_REPORT_METRICS"
    result["observed_performance_verified"] = False
    result["artifact_verification"] = "NOT_REQUESTED"
    if evidence_root is not None:
        from institutional_acceptance import _path
        result["artifact_verification"] = "FAILED"
        try:
            hashes, refs = report["input_hashes"], report["evidence_refs"]
            if not _valid_hashes(hashes) or not isinstance(refs, list) or not refs or not all(
                    isinstance(ref, str) and ref in hashes for ref in refs):
                raise ValueError("ALL_EVIDENCE_REFS_REQUIRE_REGISTERED_FILE_HASHES")
            for name, expected in hashes.items():
                with _path(evidence_root, name).open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != expected.lower():
                        raise ValueError("RETAINED_ARTIFACT_HASH_MISMATCH")
            result["artifact_verification"] = "ALL_REGISTERED_BYTES_MATCH"
        except (KeyError, TypeError, OSError, ValueError) as error:
            result["eligible_for_promotion_review"] = False
            result["reasons"].append("RETAINED_ARTIFACT_CHECK_FAILED:" + str(error))
    if isinstance(criteria, dict) and "performance_reconciliation" in criteria:
        from strategy_performance import reconcile
        reconciliation = reconcile(report, criteria, evidence_root, now)
        result["performance_reconciliation"] = reconciliation
        result["metric_basis"] = "SUPPLIED_CLAIMS_WITH_REGISTERED_MARK_RECONCILIATION"
        if not reconciliation["all_claims_and_criteria_met"]:
            result["eligible_for_promotion_review"] = False
            result["reasons"].extend(reconciliation["issues"])
    return result


def _valid_hashes(hashes):
    return isinstance(hashes, dict) and bool(hashes) and all(
        isinstance(k, str) and k.strip() and isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{64}", v)
        for k, v in hashes.items())


def _evaluate_evidence(report, criteria, setup, version, now=None):
    now = now or datetime.now(timezone.utc)
    for key in ("test_min_trades", "forward_paper_min_trades"):
        value = number(criteria[key])
        if value < 1 or value != int(value):
            raise ValueError("Positive integer minimum trade counts required")
    if not 0 < number(criteria["max_drawdown"]) < 1:
        raise ValueError("Drawdown criterion must be between zero and one")
    if number(criteria["minimum_stress_cost_multiplier"]) < 1:
        raise ValueError("Cost stress cannot reduce assumed costs")
    if number(criteria["min_net_expectancy_per_trade"]) < 0:
        raise ValueError("Positive net expectancy is required for promotion")
    reasons = []
    if report.get("setup") != setup or report.get("version") != version:
        reasons.append("STRATEGY_VERSION_MISMATCH")
    if report.get("data_kind") != "market" or not report.get("input_hashes"):
        reasons.append("REAL_MARKET_DATA_EVIDENCE_REQUIRED")
    if not _valid_hashes(report.get("input_hashes")):
        reasons.append("MARKET_INPUT_SHA256_MAP_REQUIRED")
    if report.get("data_audit_passed") is not True:
        reasons.append("STRATEGY_DATA_AUDIT_INCOMPLETE")
    windows = report["windows"]
    previous_end = None
    for name in ("development", "validation", "test", "forward_paper"):
        window = windows[name]
        try:
            start, end = instant(window["start"]), instant(window["end"])
        except ValueError:
            reasons.append("INVALID_STRATEGY_WINDOW_TIMESTAMP:" + name)
            continue
        if start >= end or (previous_end is not None and start <= previous_end):
            reasons.append("STRATEGY_WINDOWS_OVERLAP_OR_INVALID")
        if end > now:
            reasons.append("STRATEGY_EVIDENCE_FROM_FUTURE")
        previous_end = end
    if report.get("test_was_used_for_selection") is not False or not report.get("variants_tried"):
        reasons.append("UNTOUCHED_TEST_OR_VARIANT_HISTORY_MISSING")
    for field in ("costs_included", "delisted_universe_handled", "no_lookahead_audit", "operational_failure_drills_passed"):
        if report.get(field) is not True:
            reasons.append(field.upper() + "_REQUIRED")
    if not report.get("benchmark") or not report.get("evidence_refs"):
        reasons.append("BENCHMARK_AND_RETAINED_REPORTS_REQUIRED")
    for phase, prefix in (("test_metrics", "test"), ("forward_paper_metrics", "forward_paper")):
        metrics = report[phase]
        trades = number(metrics["trades"])
        if trades < 0 or trades != int(trades) or not 0 <= number(metrics["max_drawdown"]) <= 1:
            raise ValueError("Invalid observed trade count/drawdown")
        if number(metrics["trades"]) < number(criteria[prefix + "_min_trades"]):
            reasons.append(prefix.upper() + "_TOO_FEW_TRADES")
        if number(metrics["max_drawdown"]) > number(criteria["max_drawdown"]):
            reasons.append(prefix.upper() + "_DRAWDOWN_EXCEEDS_CRITERION")
        if number(metrics["net_expectancy_per_trade"]) <= number(criteria["min_net_expectancy_per_trade"]):
            reasons.append(prefix.upper() + "_EXPECTANCY_INSUFFICIENT")
        if number(metrics["net_excess_return_vs_matched_benchmark"]) < number(criteria["min_excess_return"]):
            reasons.append(prefix.upper() + "_BENCHMARK_CRITERION_FAILED")
    if number(report["stress_cost_multiplier"]) < number(criteria["minimum_stress_cost_multiplier"]):
        reasons.append("INSUFFICIENT_COST_STRESS")
    if report.get("cost_stress_survived") is not True:
        reasons.append("COST_STRESS_FAILED")
    quantitative = None
    if criteria.get('quant_controls') is not None:
        from quant_validation import promotion_evidence
        try:
            raw = report['quant_evidence']
            if raw.get('strategy_setup') != setup or raw.get('strategy_version') != version:
                reasons.append('QUANT_STRATEGY_IDENTITY_MISMATCH')
            if sorted(t['id'] for t in raw['trials']) != sorted(report['variants_tried']):
                reasons.append('QUANT_VARIANT_REGISTRY_MISMATCH')
            retained_hashes = report['input_hashes']
            if (not isinstance(retained_hashes, dict) or not raw.get('input_data_hashes')
                    or not set(raw['input_data_hashes']).issubset(set(retained_hashes.values()))):
                reasons.append('QUANT_MARKET_DATA_BINDING_MISMATCH')
            if (instant(raw['test_start']) != instant(windows['test']['start'])
                    or instant(raw['test_end']) != instant(windows['test']['end'])):
                reasons.append('QUANT_AND_STRATEGY_WINDOWS_MISMATCH')
            quantitative = promotion_evidence(raw, criteria['quant_controls'])
            reasons.extend(quantitative['reasons'])
        except (ValueError, KeyError, TypeError) as exc:
            reasons.append('QUANT_EVIDENCE_INCOMPLETE:' + str(exc))
    return {"eligible_for_promotion_review": not reasons, "reasons": sorted(set(reasons)),
            "quantitative_review": quantitative,
            "report_hash": canonical_hash(report), "criteria_hash": canonical_hash(criteria),
            "setup": setup, "version": version,
            "caveat": "Host must verify retained evidence; thresholds and passing results do not prove an investment edge"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("criteria", type=Path)
    parser.add_argument("--evidence-root", type=Path, help="Verify each input_hashes path and require every evidence_ref to be hash-registered")
    parser.add_argument("--as-of", help="Evaluate evidence available by this timestamp, up to the current time")
    args = parser.parse_args()
    from report_facts import strict_json
    try:
        cutoff = instant(args.as_of) if args.as_of else datetime.now(timezone.utc)
    except ValueError as error:
        parser.error(str(error))
    if cutoff > datetime.now(timezone.utc):
        parser.error("--as-of cannot be in the future")
    report_raw, criteria_raw = args.report.read_bytes(), args.criteria.read_bytes()
    report, criteria = strict_json(report_raw), strict_json(criteria_raw)
    if isinstance(criteria, dict) and "performance_reconciliation" in criteria:
        # Preserve the submitted decimal thresholds and claims on this route.
        # Other optional scientific controls retain their ordinary numeric types.
        exact_report = json.loads(report_raw.decode("utf-8-sig"), parse_float=str)
        exact_criteria = json.loads(criteria_raw.decode("utf-8-sig"), parse_float=str)
        for phase in ("test_metrics", "forward_paper_metrics"):
            if phase in report:
                report[phase] = exact_report[phase]
        for key in ("min_excess_return", "max_drawdown", "min_net_expectancy_per_trade",
                    "test_min_trades", "forward_paper_min_trades"):
            if key in criteria:
                criteria[key] = exact_criteria[key]
    result = evaluate_evidence(report, criteria, report["setup"], report["version"], now=cutoff, evidence_root=args.evidence_root)
    result.update(report_file_sha256=hashlib.sha256(report_raw).hexdigest(),
                  criteria_file_sha256=hashlib.sha256(criteria_raw).hexdigest())
    print(json.dumps(result, indent=2))
    return 0 if result["eligible_for_promotion_review"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

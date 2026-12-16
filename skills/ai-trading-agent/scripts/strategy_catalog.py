"""Discover strategy definitions, assess a dated population and link an existing experiment."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from experiment_registry import Registry, hash_value
from point_in_time_data import strict_load, timestamp
from quant_data_contracts import digest, finite, instant, require, text
from quant_identity import implementation_hash

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/strategy-catalog-v1.json"
STATES = {"scored", "executable", "unavailable", "not_attempted", "eligibility_unknown",
          "rule_excluded", "preselected_out"}
PORTFOLIO = {"depth", "weighting", "rebalance", "entry_exit", "settlement",
             "corporate_actions", "evaluation_metric", "validation_method"}


def fields(obj, expected, name):
    require(isinstance(obj, dict) and set(obj) == set(expected), "INVALID_" + name + "_FIELDS")


def array(value, name):
    require(isinstance(value, list), name + "_LIST_REQUIRED")
    return value


def definition_index(document):
    fields(document, {"schema_version", "data_contracts", "definitions"}, "CATALOG")
    require(type(document["schema_version"]) is int and document["schema_version"] == 1, "CATALOG_VERSION")
    contracts = document["data_contracts"]
    require(isinstance(contracts, dict) and contracts, "DATA_CONTRACTS_REQUIRED")
    for contract in contracts.values():
        fields(contract, {"universe", "required_inputs", "vintage", "missing", "portfolio"}, "DATA_CONTRACT")
        for value in contract.values():
            text(value, "DATA_CONTRACT_TEXT_REQUIRED")
    definitions = {}
    for entry in array(document["definitions"], "DEFINITION"):
        fields(entry, {"strategy_id", "strategy_version", "family", "name", "kind", "status", "aliases",
                       "hypothesis", "rule", "data_contract", "entrypoint", "reference"}, "DEFINITION")
        for key in ("family", "name", "rule", "hypothesis"):
            text(entry[key], "NONEMPTY_" + key)
        sid, version = entry["strategy_id"], entry["strategy_version"]
        require(isinstance(sid, str) and re.fullmatch(r"[a-z][a-z0-9-]*", sid), "INVALID_STRATEGY_ID")
        require(isinstance(version, str) and re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version),
                "INVALID_STRATEGY_VERSION")
        require((sid, version) not in definitions, "DUPLICATE_STRATEGY_VERSION")
        require(entry["kind"] in {"signal", "component", "screen", "portfolio", "policy", "benchmark"}, "UNKNOWN_KIND")
        require(entry["status"] in {"implemented", "specified", "draft"}, "UNKNOWN_STATUS")
        require(isinstance(entry["data_contract"], str) and entry["data_contract"] in contracts, "UNKNOWN_DATA_CONTRACT")
        aliases = [text(a, "ALIAS_TEXT") for a in array(entry["aliases"], "ALIAS")]
        require(len(set(aliases)) == len(aliases), "DUPLICATE_ALIAS")
        require(isinstance(entry["reference"], str) and re.fullmatch(r"references/[a-z0-9-]+\.md", entry["reference"]),
                "GUIDE_PATH_REQUIRED")
        impl = entry["entrypoint"]
        if entry["status"] == "implemented":
            fields(impl, {"script", "operation", "resources"}, "ENTRYPOINT")
            require(isinstance(impl["script"], str) and re.fullmatch(r"scripts/[a-z0-9_]+\.py", impl["script"]),
                    "SCRIPT_PATH_REQUIRED")
            text(impl["operation"], "OPERATION_REQUIRED")
            require(isinstance(impl["resources"], dict), "PROFILE_PIN_MAP_REQUIRED")
            for item, pin in impl["resources"].items():
                require(isinstance(item, str) and re.fullmatch(r"profiles/[a-z0-9-]+\.json", item),
                        "PROFILE_PATH_REQUIRED")
                hash_value(pin)
        else:
            require(impl is None, "UNIMPLEMENTED_ENTRYPOINT")
        definitions[sid, version] = dict(entry, data_contract=contracts[entry["data_contract"]])
    require(bool(definitions), "EMPTY_CATALOG")
    return definitions


def read_catalog():
    return definition_index(strict_load(PROFILE.read_bytes()))


def current_definitions(index):
    """Select the newest numeric version per ID for discovery only."""
    latest = {}
    for (sid, version), entry in index.items():
        if sid not in latest or tuple(map(int, version.split("."))) > tuple(
                map(int, latest[sid]["strategy_version"].split("."))):
            latest[sid] = entry
    return latest


def verify_resources(definition):
    require((ROOT / definition["reference"]).is_file(), "MISSING_STRATEGY_GUIDE")
    if definition["entrypoint"]:
        entry = definition["entrypoint"]
        require((ROOT / entry["script"]).is_file(), "MISSING_IMPLEMENTATION")
        for resource, pin in entry["resources"].items():
            require(digest(strict_load((ROOT / resource).read_bytes())) == pin, "VERSIONED_PROFILE_CHANGED:" + resource)


def identity(definition):
    verify_resources(definition)
    return {"strategy_id": definition["strategy_id"], "strategy_version": definition["strategy_version"],
            "definition_sha256": digest(definition), "implementation_sha256":
            implementation_hash(ROOT) if definition["status"] == "implemented" else None}


def select(index, sid, version=None):
    matches = [entry for (name, ver), entry in index.items()
               if name == sid and (version is None or version == ver)]
    require(len(matches) == 1, "UNKNOWN_OR_AMBIGUOUS_STRATEGY_VERSION")
    return matches[0]


def history(before, after):
    old, new = definition_index(before), definition_index(after)
    for key, definition in old.items():
        require(key in new and digest(new[key]) == digest(definition), "CHANGED_OR_REMOVED_VERSION:" + "@".join(key))
    return {"status": "PRESERVED", "previous_versions": len(old), "added_versions": len(new) - len(old)}


def assess_session(session, subset, dynamic):
    expected = {"decision_at", "members", "observations"}
    fields(session, expected | ({"membership_evidence"} if dynamic else set()), "SESSION")
    decision = timestamp(session["decision_at"])
    members = sorted(text(m, "MEMBER_ID") for m in array(session["members"], "MEMBER"))
    require(len(set(members)) == len(members), "DUPLICATE_MEMBER")
    inventory = {m: {"id": m, "state": "not_attempted", "reason": "No observation supplied"} for m in members}
    seen = set()
    for row in array(session["observations"], "OBSERVATION"):
        fields(row, {"id", "state", "reason"}, "OBSERVATION")
        name, state = text(row["id"], "MEMBER_ID"), text(row["state"], "STATE_REQUIRED")
        text(row["reason"], "ROW_REASON_REQUIRED")
        require(name in inventory and name not in seen, "UNKNOWN_OR_DUPLICATE_OBSERVATION")
        require(state in STATES and (subset or state != "preselected_out"), "INVALID_ROW_STATE")
        inventory[name] = dict(row)
        seen.add(name)
    counts = {key: 0 for key in sorted(STATES)}
    for item in inventory.values():
        counts[item["state"]] += 1
    scored = counts["scored"] + counts["executable"]
    eligible = scored + counts["unavailable"]
    unknown = counts["not_attempted"] + counts["eligibility_unknown"]
    membership = session.get("membership_evidence")
    if dynamic and membership is not None:
        fields(membership, {"sha256", "available_at"}, "MEMBERSHIP_EVIDENCE")
        hash_value(membership["sha256"])
        timestamp(membership["available_at"])
    if dynamic and membership is None:
        require(not members, "DYNAMIC_MEMBERS_NEED_DATED_EVIDENCE")
        status = "UNASSESSED"
    elif scored:
        status = "PARTIAL" if unknown or counts["unavailable"] else "COMPLETE"
    elif counts["not_attempted"] == len(members) and members:
        status = "UNASSESSED"
    elif eligible or counts["eligibility_unknown"] or unknown:
        status = "BLOCKED"
    else:
        status = "NO_ELIGIBLE_MEMBERS"
    return {"decision_at": decision, "membership_evidence": membership, "status": status, "members": len(members),
            "attempted": len(members) - counts["not_attempted"] - counts["preselected_out"],
            "known_eligible": eligible, "eligibility_unknown": unknown,
            "ranked_within": scored, "executable_observed": counts["executable"],
            "fraction_of_declared_members": scored / len(members) if members else None,
            "fraction_of_known_eligible": scored / eligible if eligible else None,
            "state_counts": counts, "rows": list(inventory.values())}


def assess(request):
    required = {"strategy_id", "strategy_version", "population", "eligibility_rule",
                "upstream_selection", "data_vintages", "sessions"}
    require(isinstance(request, dict) and required <= request.keys() <= required | {"workflow_evidence", "universe_policy"},
            "INVALID_ASSESSMENT_REQUEST_FIELDS")
    text(request["strategy_version"], "EXACT_VERSION_REQUIRED")
    definition = select(read_catalog(), request["strategy_id"], request["strategy_version"])
    require(request["population"] in {"declared_universe", "preselected_subset"}, "UNKNOWN_POPULATION")
    subset = request["population"] == "preselected_subset"
    text(request["eligibility_rule"], "ELIGIBILITY_RULE_REQUIRED")
    upstream = request["upstream_selection"]
    if subset:
        fields(upstream, {"id", "version", "sha256"}, "UPSTREAM_SELECTION")
        text(upstream["id"], "UPSTREAM_ID")
        text(upstream["version"], "UPSTREAM_VERSION")
        hash_value(upstream["sha256"])
    else:
        require(upstream is None, "UNDECLARED_PRESELECTION")
    vintages = array(request["data_vintages"], "VINTAGE")
    for row in vintages:
        fields(row, {"id", "sha256", "available_at"}, "VINTAGE")
        text(row["id"], "VINTAGE_ID")
        hash_value(row["sha256"])
        timestamp(row["available_at"])
    require(len({v["id"] for v in vintages}) == len(vintages), "DUPLICATE_VINTAGE")
    policy = request.get("universe_policy")
    if policy is not None:
        fields(policy, {"id", "version", "sha256"}, "UNIVERSE_POLICY")
        text(policy["id"], "UNIVERSE_POLICY_ID")
        text(policy["version"], "UNIVERSE_POLICY_VERSION")
        hash_value(policy["sha256"])
    sessions = [assess_session(s, subset, policy is not None) for s in array(request["sessions"], "SESSION")]
    require(sessions, "EXPECTED_DECISION_GRID_REQUIRED")
    times = [instant(s["decision_at"]) for s in sessions]
    require(all(a < b for a, b in zip(times, times[1:])), "ORDERED_UNIQUE_DECISIONS_REQUIRED")
    ranked = sum(s["ranked_within"] for s in sessions)
    require(not ranked or (vintages and definition["status"] == "implemented"), "RANKS_REQUIRE_IMPLEMENTATION_AND_VINTAGE")
    for session, decision in zip(sessions, times):
        late = [v["id"] for v in vintages if instant(v["available_at"]) > decision]
        member_source = session["membership_evidence"]
        if member_source and instant(member_source["available_at"]) > decision:
            late.append("membership:" + member_source["sha256"])
        session["later_declared_vintages"] = late
        session["input_timing"] = ("RETROSPECTIVE_INPUTS" if late else
                                   "DECLARED_AVAILABLE" if vintages else "UNASSESSED")
    statuses = {s["status"] for s in sessions}
    if statuses.issubset({"COMPLETE", "NO_ELIGIBLE_MEMBERS"}) and ranked:
        status = "COMPLETE"
    elif ranked:
        status = "PARTIAL"
    elif statuses == {"NO_ELIGIBLE_MEMBERS"}:
        status = "NO_ELIGIBLE_MEMBERS"
    elif statuses == {"UNASSESSED"}:
        status = "UNASSESSED"
    else:
        status = "BLOCKED"
    binding = identity(definition)
    membership = [{"decision_at": s["decision_at"], "members": [r["id"] for r in s["rows"]]} for s in sessions]
    binding.update(population=request["population"], upstream_selection=upstream,
                   eligibility_rule=request["eligibility_rule"], decision_grid_sha256=digest([s["decision_at"] for s in sessions]))
    if policy:
        binding["universe_policy"] = policy
    evidence = request.get("workflow_evidence", [])
    emitted_dates = set()
    for item in array(evidence, "WORKFLOW_EVIDENCE"):
        fields(item, {"sha256", "scope", "decision_at"}, "WORKFLOW_EVIDENCE")
        hash_value(item["sha256"])
        scope = item["scope"]
        check_workflow_scope(request["strategy_id"], scope)
        for stamp in array(item["decision_at"], "WORKFLOW_CUTOFF"):
            cutoff = timestamp(stamp)
            require(cutoff not in emitted_dates, "DUPLICATE_WORKFLOW_CUTOFF")
            emitted_dates.add(cutoff)
    require(not evidence or emitted_dates == {s["decision_at"] for s in sessions}, "WORKFLOW_CUTOFF_MISMATCH")
    reported_dates = {timestamp(t) for e in evidence if e["scope"].get("timing_basis") == "reported_filing_day"
                      for t in e["decision_at"]}
    for s in sessions:
        if s["decision_at"] in reported_dates:
            s["input_timing"] = "REPORTED_DATE_RECONSTRUCTION"
    retrospective = bool(reported_dates) or any(s["later_declared_vintages"] for s in sessions)
    return {"status": status, "comparison_scope": "PRESELECTED_SUBSET_ONLY" if subset else status + "_DECLARED_SCOPE",
            "contains_retrospective_inputs": retrospective,
            "universe_sha256": policy["sha256"] if policy else digest(membership),
            "dated_membership_sha256": digest(membership), "registration_binding": binding, "data_vintages": vintages,
            "sessions": sessions, "assessment_sha256": digest(request), "workflow_evidence": evidence,
            "source_coverage_independently_verified": False, "performance_evaluated": False}


def check_workflow_scope(sid, scope):
    if sid == "insider-net-breadth":
        fields(scope, {"universe_id", "timing_basis"}, "FORM4_SCOPE")
        text(scope["universe_id"], "UNIVERSE_ID")
        require(scope["timing_basis"] in {"reported_filing_day", "witnessed"}, "UNKNOWN_TIMING_BASIS")
    else:
        require(sid in {"news-headline-sentiment", "news-excerpt-sentiment", "news-fulltext-sentiment"},
                "UNSUPPORTED_WORKFLOW")
        fields(scope, {"input_sha256", "coverage_scope"}, "NEWS_SCOPE")
        hash_value(scope["input_sha256"])
        require(scope["coverage_scope"] == "configured sources and observed items only", "UNKNOWN_NEWS_SCOPE")


def workflow_sessions(sid, output):
    if sid == "insider-net-breadth":
        observations = []
        ranked = []
        for row in array(output["coverage"], "FORM4_COVERAGE"):
            name, score = text(row["symbol"], "SECURITY_ID"), row["score"]
            issues = [text(i, "ISSUE") for i in array(row["issues"], "ISSUE")]
            reason = text(row["status"], "FORM4_STATUS")
            if score is None:
                require(reason == "partial" and issues, "FORM4_UNKNOWN_NEEDS_ISSUES")
                unknown = {"issuer_identity_unresolved", "stale_or_unavailable_identity"}.intersection(issues)
                state = "eligibility_unknown" if unknown else "unavailable"
            else:
                require(type(score) is int and not issues and reason in {"scored", "no_filings",
                        "no_qualifying_transactions"}, "FORM4_SCORE_STATUS_CONFLICT")
                require(reason == "scored" or score == 0, "EXPECTED_ZERO_FORM4_SCORE")
                state = "scored"
                ranked.append({"symbol": name, "score": score})
            observations.append({"id": name, "state": state, "reason": "; ".join([reason, *issues])})
        require(output["rankings"] == sorted(ranked, key=lambda r: (-r["score"], r["symbol"])), "FORM4_RANK_MISMATCH")
        yield output["as_of"], observations
    else:
        for block in array(output["results"], "NEWS_RESULT"):
            observations = []
            ranked = []
            for row in array(block["members"], "NEWS_MEMBER"):
                name, score = text(row["id"], "SECURITY_ID"), row["score"]
                require(score is None or finite(score), "INVALID_SENTIMENT_SCORE")
                counts = row["coverage"]
                require(isinstance(counts, dict) and all(isinstance(k,str) and type(v) is int and v >= 0
                        for k,v in counts.items()), "INVALID_NEWS_COUNTS")
                reason = ("No scorable observed event" if score is None else "Scored observed events")
                if counts:
                    reason += ": " + ", ".join(f"{k}={v}" for k,v in sorted(counts.items()))
                observations.append({"id": name, "state": "unavailable" if score is None else "scored", "reason": reason})
                if score is not None:
                    ranked.append(row)
            require(block["rankings"] == sorted(ranked, key=lambda r: (-r["score"], r["id"])), "NEWS_RANK_MISMATCH")
            for name in array(block["unknown_membership_ids"], "UNKNOWN_MEMBERSHIP"):
                observations.append({"id": text(name, "SECURITY_ID"), "state": "eligibility_unknown",
                                     "reason": "Membership identity was unavailable at the decision"})
            yield block["cutoff"], observations


def import_workflow(plan, paths):
    fields(plan, {"assessment", "sources"}, "WORKFLOW_IMPORT")
    request = deepcopy(plan["assessment"])
    require("workflow_evidence" not in request, "FRESH_IMPORT_REQUIRED")
    declared = assess(request)
    sessions = {timestamp(s["decision_at"]): s for s in request["sessions"]}
    require(all(r["state"] in {"preselected_out", "rule_excluded"} for s in sessions.values()
                for r in s["observations"]), "FRESH_WORKFLOW_ROWS_REQUIRED")
    sources = array(plan["sources"], "WORKFLOW_SOURCE")
    require(len(paths) == len(sources) and paths, "ONE_PATH_PER_PIN_REQUIRED")
    seen = set()
    evidence = []
    for ref, path in zip(sources, paths):
        fields(ref, {"sha256", "scope"}, "WORKFLOW_SOURCE")
        hash_value(ref["sha256"])
        raw = Path(path).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == ref["sha256"], "WORKFLOW_FILE_HASH_MISMATCH")
        out = strict_load(raw)
        for key in ("strategy_id", "strategy_version"):
            require(out[key] == declared["registration_binding"][key], "WORKFLOW_STRATEGY_MISMATCH")
        sid, scope = out["strategy_id"], ref["scope"]
        check_workflow_scope(sid, scope)
        require(all(out[k] == v for k,v in scope.items()), "WORKFLOW_SCOPE_MISMATCH")
        cutoffs = []
        for when, rows in workflow_sessions(sid, out):
            date = timestamp(when)
            require(date in sessions and date not in seen, "WORKFLOW_CUTOFF_MISMATCH")
            seen.add(date)
            cutoffs.append(date)
            session = sessions[date]
            excluded = {r["id"] for r in session["observations"]}
            require({r["id"] for r in rows} == set(session["members"]) - excluded, "WORKFLOW_MEMBER_MISMATCH")
            session["observations"].extend(rows)
        evidence.append(dict(ref, decision_at=cutoffs))
    require(seen == sessions.keys(), "MISSING_WORKFLOW_CUTOFF")
    request["workflow_evidence"] = evidence
    return {"assessment_request": request, "assessment": assess(request)}


def link_run(request, directory):
    registry = Registry(directory)
    return _link_from_registry(request, registry, registry.read(), registry.audit())


def _link_from_registry(request, registry, rows, audit):
    fields(request, {"attempt_id", "assessment"}, "LINK_REQUEST")
    assessment = assess(request["assessment"])
    attempt_id = text(request["attempt_id"], "ATTEMPT_ID_REQUIRED")
    matches = [r for r in rows if r["kind"] == "registered" and r["payload"]["contract"]["attempt_id"] == attempt_id]
    require(len(matches) == 1, "SINGLE_REGISTERED_ATTEMPT_REQUIRED")
    registered = matches[0]
    contract = registered["payload"]["contract"]
    require(contract["selection"].get("catalog") == assessment["registration_binding"], "DEFINITION_OR_SCOPE_MISMATCH")
    require(contract["universe_sha256"] == assessment["universe_sha256"], "REGISTERED_UNIVERSE_MISMATCH")
    require(contract["data_vintages"] == assessment["data_vintages"], "REGISTERED_VINTAGES_MISMATCH")
    policy = contract["selection"].get("portfolio_contract")
    fields(policy, PORTFOLIO, "PORTFOLIO_CONTRACT")
    for field in PORTFOLIO:
        text(policy[field], "PORTFOLIO_TERM_REQUIRED")
    start, end = instant(contract["evaluation_start"]), instant(contract["evaluation_end"])
    require(all(start <= instant(s["decision_at"]) <= end for s in assessment["sessions"]),
            "DECISION_OUTSIDE_EVALUATION")
    result = next((r for r in rows if r["kind"] == "result" and r["payload"]["attempt_id"] == attempt_id), None)
    state = result["payload"]["status"] if result else "open"
    if state == "complete":
        require(assessment["status"] in {"COMPLETE", "PARTIAL"}, "COMPLETED_TEST_REQUIRES_COVERAGE")
        artifacts = [a for a in result["payload"]["artifacts"] if a["role"] == "result_or_error"]
        require(len(artifacts) == 1, "SINGLE_RESULT_REQUIRED")
        terminal = strict_load((registry.blobs / artifacts[0]["sha256"]).read_bytes())
        require(isinstance(terminal, dict) and terminal.get("catalog_assessment_sha256") == assessment["assessment_sha256"],
                "RETAINED_RESULT_ASSESSMENT_MISMATCH")
    return {"attempt_id": attempt_id, "attempt_status": state, "registered_at": registered["recorded_at"],
            "registered_event_sha256": registered["sha256"], "result_event_sha256": result["sha256"] if result else None,
            "result_artifacts": result["payload"]["artifacts"] if result else [],
            "registered_contract": contract, "coverage": assessment,
            "registration_timing": next(v for v in audit["holdout_assessments"] if v["attempt_id"] == attempt_id),
            "performance_independently_replayed": False}


def compare_runs(request, directory):
    from catalog_performance import compare
    fields(request, {"as_of", "runs"}, "COMPARISON")
    cutoff = instant(request["as_of"])
    runs = array(request["runs"], "RUN")
    require(runs, "AT_LEAST_ONE_RUN_REQUIRED")
    registry = Registry(directory)
    rows, audit = registry.read(), registry.audit()
    linked = [_link_from_registry(run, registry, rows, audit) for run in runs]
    completions = {r["payload"]["attempt_id"]: r["recorded_at"] for r in rows if r["kind"] == "result"}
    for link in linked:
        link["result_recorded_at"] = completions.get(link["attempt_id"])
    return compare(linked, registry, cutoff)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list")
    listing.add_argument("--current", action="store_true", help="Show only the highest version of each ID")
    sub.add_parser("verify")
    show = sub.add_parser("show")
    show.add_argument("id")
    show.add_argument("--version")
    for command in ["assess", "link-run", "compare-runs", "check-history", "import-workflow"]:
        cmd = sub.add_parser(command)
        cmd.add_argument("input", type=Path)
        if command in {"link-run", "compare-runs"}:
            cmd.add_argument("--registry", required=True, type=Path)
        if command == "import-workflow":
            cmd.add_argument("--result", required=True, action="append", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "list":
            index = read_catalog()
            if args.current:
                index = current_definitions(index)
            result = [{k: d[k] for k in ("strategy_id", "strategy_version", "family", "kind", "status", "name", "aliases")}
                      for d in index.values()]
        elif args.command == "verify":
            index = read_catalog()
            for item in index.values():
                verify_resources(item)
            current = current_definitions(index)
            result = {"status": "VERIFIED", "versions": len(index), "distinct_ids": len(current),
                      "current_implemented": sum(d["status"] == "implemented" for d in current.values()),
                      "implementation_sha256": implementation_hash(ROOT)}
        elif args.command == "show":
            definition = select(read_catalog(), args.id, args.version)
            result = {"definition": definition, **identity(definition)}
        else:
            request = strict_load(args.input.read_bytes())
            if args.command == "check-history":
                result = history(request, strict_load(PROFILE.read_bytes()))
            elif args.command == "link-run":
                result = link_run(request, args.registry)
            elif args.command == "compare-runs":
                result = compare_runs(request, args.registry)
            elif args.command == "import-workflow":
                result = import_workflow(request, args.result)
            else:
                result = assess(request)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()

"""Sample three offline skill capabilities and report the limits of the evidence."""
import re
import subprocess
import sys
from pathlib import Path


# Each probe names one shipped test that uses only fictional local inputs.
SAMPLES = (
    ("research", "Cash planning", "references/settled-cash-planning.md",
     "scripts/planning_alignment.py", "test_trade_cash_schedule.py",
     "test_buy_settlement_releases_only_that_trades_commitment",
     "Settlement and cash postings for a supplied hypothetical schedule"),
    ("paper_replay", "Paper event replay", "references/paper-exchange.md",
     "scripts/paper_exchange.py", "test_paper_exchange.py",
     "test_funded_purchase_and_nav",
     "Supplied fictional fill, cash postings and marked NAV"),
    ("account_handoff", "Native account and broker handoff", "references/broker-integration.md",
     "scripts/execution_handoff.py", "test_execution_handoff.py",
     "test_exact_native_dollar_payload_preserved_without_synthesized_limit",
     "Local handoff preserves a fictional dollar request and submits no order"),
)

EXTERNAL_EVIDENCE = (
    ("data_rights", "Market-data owner or license administrator",
     "Provider entitlement and permitted use, retention and redistribution for the actual feeds and deployment."),
    ("data_coverage", "Research data owner",
     "Dated universe and instrument coverage, point-in-time history, freshness, missing observations and source receipts."),
    ("host_and_account_coverage", "Host integration owner and account administrator",
     "Native tool inventory for the selected host and account, supported assets and order schemas, permission and observed status or reconciliation receipts."),
    ("operational_ownership", "Designated deployment operator",
     "Named owner, monitoring, incident escalation and recovery or reconciliation evidence for the deployed workflow."),
)


def inventory(root):
    rows = []
    for key, title, guide, implementation, test, method, scope in SAMPLES:
        test_path = "tests/" + test
        members = {"documentation": guide, "implementation": implementation, "test": test_path}
        rows.append(dict(capability=key, title=title, files=members,
                         files_present={role: (root / name).is_file() for role, name in members.items()},
                         test_method=method, local_scope=scope, execution={"status": "NOT_RUN"}))
    return {
        "sampled_capabilities": rows,
        "external_prerequisites": [
            {"topic": topic, "status": "NOT_ASSESSED", "role_to_confirm": owner, "evidence_needed": needed}
            for topic, owner, needed in EXTERNAL_EVIDENCE
        ],
        "investment_effectiveness": {
            "status": "UNESTABLISHED_BY_SOFTWARE_CHECKS",
            "evidence_needed": "Independent dated out-of-sample or prospective results against an appropriate benchmark, including costs and realistic execution.",
        },
        "assessment_command": "python -B scripts/research_preflight.py --assess-deployment",
        "scope": "Shipped source and tests, local sample execution when requested, and outstanding external evidence. A role identifies whom to consult; actual ownership remains unverified.",
    }


def sample(root, row):
    files = row["files"]
    if not (row["files_present"]["implementation"] and row["files_present"]["test"]):
        return {"status": "MISSING_LOCAL_FILE"}
    argv = [sys.executable, "-B", "-X", "utf8", "-m", "unittest", "discover",
            "-s", str(root / "tests"), "-p", Path(files["test"]).name, "-k", row["test_method"], "-v"]
    try:
        child = subprocess.run(argv, cwd=root, capture_output=True, timeout=90, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "UNAVAILABLE", "argv": argv, "reason": str(exc)}
    stdout = child.stdout.decode("utf-8", errors="replace")
    stderr = child.stderr.decode("utf-8", errors="replace")
    count = re.search(r"^Ran (\d+) tests? in ", stderr, re.MULTILINE)
    ran = int(count.group(1)) if count else None
    # Count and exact method guard against an empty discovery, skipped test, or a
    # different single passing test on a host with an unexpected test layout.
    method = re.escape(row["test_method"])
    named_success = re.search(r"^" + method + r" \([^\n]+\) \.\.\. ok\s*$", stderr, re.MULTILINE)
    passed = child.returncode == 0 and ran == 1 and named_success and stderr.rstrip().endswith("OK")
    return {"status": "PASSED_LOCAL_SAMPLE" if passed else "NOT_VERIFIED",
            "argv": argv, "cwd": str(root), "exit_code": child.returncode,
            "tests_run": ran, "stdout": stdout, "stderr": stderr}


def assess(root, report):
    assessment = report["deployment_assessment"]
    for row in assessment["sampled_capabilities"]:
        row["execution"] = sample(root, row)
    return report

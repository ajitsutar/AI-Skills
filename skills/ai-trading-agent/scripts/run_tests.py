"""Discover installed tests from any directory. Emit a JSON receipt on stdout and logs on stderr."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def collect(pattern, verbose, receipt):
    tests = Path(__file__).resolve().parents[1] / "tests"
    suite = unittest.defaultTestLoader.discover(str(tests), pattern=pattern, top_level_dir=str(tests))
    result = unittest.TextTestRunner(verbosity=2 if verbose else 1).run(suite)
    passed = result.wasSuccessful() and result.testsRun > len(result.skipped)
    report = {"status": "PASS" if passed else "NOT_VERIFIED", "tests_run": result.testsRun,
              "skipped": [{"test": t.id(), "reason": why} for t, why in result.skipped],
              "failures": [t.id() for t, _ in result.failures], "errors": [t.id() for t, _ in result.errors],
              "expected_failures": [t.id() for t, _ in result.expectedFailures],
              "unexpected_successes": [t.id() for t in result.unexpectedSuccesses]}
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern", default="test*.py", help="Discovery filename pattern under the installed tests directory")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--collect-receipt", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.collect_receipt:
        return collect(args.pattern, args.verbose, args.collect_receipt)

    # Use a canonical temp path for no-symlink tests, including their subprocesses.
    # Route the whole worker's stdout to the log: children can bypass Python streams.
    with tempfile.TemporaryDirectory(prefix="ata-", dir=Path(tempfile.gettempdir()).resolve()) as scratch:
        receipt = Path(scratch) / "suite.json"
        argv = [sys.executable, "-B", str(Path(__file__).resolve()), "--pattern", args.pattern, "--collect-receipt", str(receipt)]
        if args.verbose:
            argv.append("--verbose")
        worker = subprocess.run(argv, stdout=sys.stderr, env=dict(os.environ, TMPDIR=scratch, TMP=scratch, TEMP=scratch))
        if receipt.exists():
            print(receipt.read_text(encoding="utf-8"))
        else:
            print(json.dumps({"status": "NOT_VERIFIED", "tests_run": None, "worker_exit_code": worker.returncode}))
            return 1
        return worker.returncode


if __name__ == "__main__":
    sys.exit(main())

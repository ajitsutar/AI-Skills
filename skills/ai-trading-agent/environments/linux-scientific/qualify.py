"""Qualify the bounded scientific profile against two shipped fictional cases."""

import hashlib
import json
import math
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path


PROFILE = Path(__file__).resolve().parent
ROOT = PROFILE.parent.parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run_script(name, *arguments):
    output = subprocess.check_output(
        [sys.executable, "-B", str(ROOT / "scripts" / name), *arguments],
        cwd=ROOT,
        text=True,
    )
    return json.loads(output)


def qualify_calculations():
    portfolio = run_script("benchmark_portfolio.py", "examples/fictional-benchmark-portfolio.json")
    require(portfolio["status"] == "RESEARCH_PROPOSAL" and portfolio["execution_authorized"] is False,
            "Benchmark allocation did not return a research proposal")
    # With the supplied costs and covariance, the unconstrained tilt is 0.2375.
    # The per-issuer and turnover caps reduce it to 0.20.
    weights = portfolio["weights"]
    require(set(weights) == {"A", "B"} and abs(weights["A"] - 0.7) < 1e-6
            and abs(weights["B"] - 0.3) < 1e-6, "Unexpected constrained allocation")
    require(abs(portfolio["modeled_cost"] - 0.0004) < 1e-8
            and abs(portfolio["tracking_volatility"] - math.sqrt(0.0032)) < 1e-6
            and portfolio["max_constraint_violation"] < 1e-7, "Unexpected cost, risk or feasibility")

    garch = run_script("garch_volatility.py", "examples/fictional-daily.csv",
                       "--data-audit", "examples/fictional-daily.audit.json",
                       "--model", "garch", "--horizon", "3")
    require(garch["fit_success"] is True and garch["run_specification"]["backend"] == "arch"
            and garch["data_quality"]["status"] == "FICTIONAL"
            and garch["eligible_as_sizing_input"] is False, "Expected a fitted model on fictional bars")
    holdout = garch["validation"]["garch"]
    require(garch["observations"] == 329 and holdout["status"] == "ok" and holdout["n"] == 40
            and garch["residual_diagnostics"]["status"] == "COMPUTED", "Missing holdout or residual tests")
    require(abs(holdout["qlike"] - 1.1881) < 0.005
            and abs(garch["log_likelihood"] + 533.0103) < 0.05, "Unexpected fit or holdout loss")
    require(garch["parameter_names"] == ["omega", "alpha[1]", "beta[1]"], "Expected GARCH(1,1)")
    omega, alpha, beta = garch["parameters"]
    variance = garch["forecast_variance_percent_squared"]
    require(len(variance) == 3 and abs(variance[0] - 1.9635) < 0.01, "Unexpected one-step variance")
    for previous, predicted in zip(variance, variance[1:]):
        expected = omega + (alpha + beta) * previous
        require(math.isclose(predicted, expected, rel_tol=1e-7), "Forecast failed GARCH variance recursion")
    return {"allocation": {"weights": weights, "tracking_volatility": portfolio["tracking_volatility"],
                           "input_sha256": portfolio["input_sha256"]},
            "garch": {"returns": garch["observations"], "holdout_returns": holdout["n"],
                      "qlike": holdout["qlike"], "forecast_variance_percent_squared": variance,
                      "csv_sha256": garch["data_quality"]["csv_sha256"]}}


def main():
    target = (platform.system(), platform.machine(), platform.python_implementation(), platform.python_version())
    require(target == ("Linux", "x86_64", "CPython", "3.12.16"), "Expected Linux amd64 CPython 3.12.16")
    lock = (PROFILE / "requirements.lock.txt").read_bytes()
    packages = {}
    for line in lock.decode("utf-8").splitlines():
        if line and not line.startswith("#"):
            name, expected = line.split()[0].split("==")
            packages[name] = version(name)
            require(packages[name] == expected, f"Version mismatch for {name}")
    calculations = qualify_calculations()
    print(json.dumps({"status": "QUALIFIED", "platform": list(target), "versions": packages,
                      "lock_sha256": hashlib.sha256(lock).hexdigest(), **calculations,
                      "execution_authorized": False}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

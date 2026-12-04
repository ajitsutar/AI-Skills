# One-shot Linux scientific runtime

Use this profile for two qualified research calculations on Linux x86-64. The benchmark allocation helper solves a long-only constrained portfolio with NumPy and SciPy. The volatility helper uses arch to fit GARCH(1,1), score a chronological holdout, run statsmodels residual diagnostics and forecast three periods. Both qualification inputs are bundled fictional examples. A pass establishes calculation reproducibility for these cases. A strategy's predictive value requires separate evidence.

## Build and qualify

From the standalone skill root, use an OCI-compatible Docker installation with Linux amd64 support. Building requires the pinned Python base from Docker Hub and the exact CPython wheels from PyPI. The lock lists one wheel filename and SHA-256 per dependency, including transitive dependencies. The builder verifies the bytes and installs using only those downloaded wheels. The base image digest pins CPython 3.12.16 and Debian bookworm. Rebuild and rerun qualification after changing the base, lock or calculation code.

```sh
docker build --platform=linux/amd64 -f environments/linux-scientific/Dockerfile -t trading-scientific .
docker run --rm --platform=linux/amd64 --network=none --read-only --cap-drop=ALL \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m trading-scientific
```

The unprivileged process exits after printing its JSON receipt. Expect `QUALIFIED`, all locked versions, the lock digest, the calculation input digests, weights of 0.70 and 0.30, and the fitted GARCH forecast on 329 returns with a 40-return holdout. The check compares allocation, cost, tracking volatility, likelihood, holdout loss and the variance recurrence using numerical tolerances. A mismatch exits nonzero. Retain stdout with the skill commit and image ID for the run. Physical ARM machines require amd64 emulation or an amd64 runner.

## Calculate with retained inputs

Mount a directory containing research inputs read-only and select a shipped helper. Both commands print results on stdout.

```sh
docker run --rm --platform=linux/amd64 --network=none --read-only --cap-drop=ALL \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m -v "$PWD/inputs:/inputs:ro" trading-scientific \
  scripts/benchmark_portfolio.py /inputs/portfolio.json

docker run --rm --platform=linux/amd64 --network=none --read-only --cap-drop=ALL \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m -v "$PWD/inputs:/inputs:ro" trading-scientific \
  scripts/garch_volatility.py /inputs/prices.csv --data-audit /inputs/prices.audit.json \
  --model garch --horizon 3
```

Use the schemas in `examples/fictional-benchmark-portfolio.json` and `examples/fictional-daily.audit.json`. Supply horizon-matched forecasts and covariance for allocation, and reviewed prices and corporate-action evidence for volatility. An allocation proposal records the status of its declared calibration. Inspect the volatility diagnostics and data-quality status before interpreting a forecast. This profile covers the two calculations above. Live acquisition, external feeds, other models, other architectures and execution require their own capability evidence.

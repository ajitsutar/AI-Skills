# Portable research replay

Run `python -B scripts/research_preflight.py` in the installed skill. Read the package integrity result, top-level capability statuses and `research_routes`. A verified installation can still lack optional dependencies. Successful imports do not establish access to a market-data provider.

| Research task | Command from the skill directory | Required inputs and limits |
|---|---|---|
| Native value, quality and momentum (VQM) ranking | `python -B scripts/vqm_research.py examples/fictional-normalized-snapshot.json` | The example is fictional. A real run requires a supported snapshot with its dated universe, financial disclosures, adjusted price history, action review and cutoff. Preserve exclusions and partial results. |
| Public VQM discovery from retained data | `python -B scripts/public_research.py rank snapshot.json bundle.json --count 10`, then `python -B scripts/public_research.py verify bundle.json` | Supply a complete public-research snapshot. A matching replay verifies the recorded calculation. Provider proxies and later-retrieved financial data retain their original limitations. |
| Price-export coverage | `python -B scripts/market_sources.py parse --input metadata.json --raw-file bars.csv --output parsed.json` | Use the [daily bars adapter](market-sources.md#explicit-ohlcv-exports) on a permitted export. Include the independently requested inclusive range, for example `"expected_xnys_range": {"start":"2026-11-23","end":"2026-11-27"}` in `bar_context`. The output distinguishes missing/invalid sessions, unexpected dates, incomplete sessions, structural coverage and sessions eligible at the research cutoff. Read both the coverage and source eligibility. Raw closes, adjusted closes and executable quotes have different meanings. |
| Volatility without arch | `python -B scripts/volatility_baselines.py examples/fictional-daily.csv --data-audit examples/fictional-daily.audit.json` | Computes constant-variance and EWMA benchmarks on the supplied price path. Use `research_preflight.py --require-garch` when a fitted GARCH model is required. |
| Numerical workbench and source-bound alignment | `python -B scripts/quant_workbench.py operations`, `python -B scripts/research_workflow.py schema` | Core operations need NumPy and SciPy. Individual operations may also need a particular parser, calendar, time zone, model or source. Retain the result and verification for the operation actually used. |

The installed calendar library remains the primary backend. When it or its required time-zone database is unavailable, historical regular-session lookup can use 6,771 pinned XNYS rows from January 1, 2000 through December 3, 2026 inclusive. The upstream XNAS and NASDAQ aliases use the same regular-session schedule. It includes unscheduled closures, early closes and UTC offset changes recorded by exchange_calendars 4.13.2. The public discovery scorer requires its entire 550-calendar-day lookup inside that range. Native VQM requires 253 completed sessions. Queries outside the supported exchange or date range require the calendar dependency. The archive is a retrospective schedule, with no live exchange-status or point-in-time revision guarantee.

The included Eastern time-zone data and UTC support selected US research paths when an OS has no time-zone database. Other named zones and methods may still need system IANA data or the tzdata package. If a data source is denied or capped, retain the attempted query, response status, dates and recovered rows. Identify the uncovered issuers, sessions or filing periods against an independent roster before using a full-universe or point-in-time claim. A price file alone cannot complete a VQM financial snapshot or establish redistribution rights.

## One-shot Linux replay

Build the optional runtime from a clean, verified standalone skill directory. It uses a digest-pinned official Python image and runs one command as an unprivileged user. Building requires initial access to the base image. The default replay runs without a network or any Python site packages.

```sh
docker build --network=none -f environments/linux-offline-replay/Dockerfile -t trading-replay .
docker run --rm --network=none --read-only --cap-drop=ALL trading-replay
```

For a buyer-supplied snapshot, mount the input directory read-only and pass its path explicitly. Capture the JSON and process exit status outside the container. The image covers standard-library replay. NumPy/SciPy workbench jobs and fitted volatility require a separately qualified scientific runtime. The buyer owns source entitlements, input mounts, host controls and operational deployment.

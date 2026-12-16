# Rank companies using dated annual filings

These three [catalog signals](strategy-catalog.md) use the same issuer snapshot. Choose one method per request. All three are version 2.0.0. Each produces a ranked list. Portfolio weights, risk checks, position sizing and trading schedules remain separate decisions.

## Run the fictional example

From the skill directory, run the example as supplied for the blend.

```sh
python -B scripts/company_factors.py examples/company-factors-fictional.json
```

To compare all three methods, run this Python code from the same directory. It uses the [same fictional reports](../examples/company-factors-fictional.json) in memory.

```python
import json
from pathlib import Path
import sys
sys.path.insert(0, "scripts")
from company_factors import evaluate

job = json.loads(Path("examples/company-factors-fictional.json").read_bytes())
for method, parameters in [
    ("quality-value-blend", job["parameters"]),
    ("growth", {"top_k": 2, "min_base_usd": 1000000}),
    ("gross-profitability", {"top_k": 2}),
]:
    result = evaluate(dict(job, strategy_id=method, parameters=parameters))
    print(method, result["selected"])
```

| Method | First two selections | Calculation |
|---|---|---|
| Quality and value | Demo-C 0.65, Demo-A 0.45 | C and A tie on quality with a normalized rank of 0.75. Their normalized value ranks are 0.50 and 0.00. B scores 0.40. |
| Growth | Demo-B 0.50, Demo-A 0.20 | B grew revenue from 200 million to 300 million, A from 100 million to 120 million. |
| Gross profitability | Demo-A 0.40, Demo-B 0.40 | Gross profit divided by assets gives 40/100 and 80/200. The symbols settle the tie. |

## Rules and parameters

Specify `top_k` from 1 to 50,000. Each parameter takes an integer. Only supply the parameters for the selected method. All three prefer larger scores. Exact ties sort by ascending, case-sensitive symbol. Scores use exact fractions until conversion to display numbers. Distinct scores may print alike.

- **quality-value-blend**. Quality is annual operating cash flow divided by closing total assets. Value is closing common book equity divided by the issuer’s common market capitalization at the decision close. Use positive assets, common equity and market cap. Keep negative operating cash flow. This version defines its own two ratios independently of the VQM components. Group complete observations by the first `sic_digits` digits of SIC, from 2 to 4. Require at least `min_group_size` complete issuers per group, from 2 to 50,000 including the company itself. For each ratio, rank from low to high starting at one, average tied ranks and calculate (rank − 1) / (group size − 1). Set w = `quality_bps` / 10,000 with `quality_bps` from 1 to 9,999. The score is w times normalized quality plus (1 − w) times normalized value. Rank all eligible companies together by this single score. The two inputs do not have separate capital budgets. A small peer group can exaggerate minor differences. Peer ranks alone do not ensure diversified sector weights.
- **growth**. Use latest annual revenue divided by the previous year's revenue minus one. Require a strictly positive base of at least `min_base_usd`, from 1 to 10^18 USD. Choose the floor before ranking. A negative latest revenue is ineligible. Zero latest revenue gives −1. The two fiscal years must meet without overlap or gap, differ in length by at most seven days and share a known `series_id`. Use the same ID only for a comparable revenue definition and reporting scope within the issuer. Changes in acquisitions, fiscal calendars and reporting scope can dominate growth. This signal measures one year of reported growth and does not establish persistence.
- **gross-profitability**. Use the latest reported annual consolidated gross profit divided by positive total assets at that fiscal year end. Keep signed gross losses. Do not substitute gross margin, operating income or a value derived from incomplete expense tags. Review accounting consistency across issuers before comparing scores.

## Prepare the input

Use a single market time zone and YYYY-MM-DD dates. `as_of` is the decision close. The caller confirms it is an actual trading session. `source` is a nonempty label for retained evidence. The helper uses supplied records offline. It cannot check source accuracy, completeness, licensing, vintage history or membership. Keep the historical universe, issuer mapping and dated source extracts for review.

1. Supply 1–50,000 `stocks` with one unique representative `symbol` per unique `issuer_id`, each compared without regard to case for duplicate detection. Supply `identity_on` for the identity and SIC observation 1–365 calendar days before the decision. Use a four-digit string for `sic`. Exclude financial SIC 6000–6999, codes below 0100, 9999 and missing observations. Map other unknown or invalid codes to null before submitting.
2. For the blend also supply `common_cap_usd` and `cap_on`. Use the closing USD market value of all common share classes known at the decision close. The date must equal `as_of`. Keep the capitalization denominator consistent with the common equity numerator. Stale or missing capitalization excludes the issuer from its peer group.
3. Supply `reports` with all relevant annual filings and revisions, including an empty list if none are known. Each needs matching `issuer_id`, `accession`, inclusive `period_start` and `period_end` spanning 330–400 days, `filed_on` on or after that end, and `available_on` no earlier than filing, dissemination and any required data delay. An accession may cover multiple years for the same issuer and filing date, once per fiscal end. Require `basis` equal to `US-GAAP-consolidated-USD` for selected observations.
4. Use monetary amounts in dollars, with no thousands or millions scaling. Supply `assets`, `operating_cash_flow`, `common_equity`, `revenue` and `gross_profit` as needed. For growth also supply `series_id` on each year. Amounts must be finite numbers with at most 30 coefficient digits, decimal exponent from −24 to 24 and absolute value at most 10^24. The command reads decimals exactly. The Python interface accepts integers, decimals and floats via their string representation.
5. Use null for missing identity dates, SIC, basis, amounts and series IDs. Optional amounts, market cap fields and series IDs can also be omitted. Missing required observations leave that issuer unscored. Malformed structures, duplicate identifiers, invalid dates and invalid numbers invalidate the request, including in unused reports.

Only reports available **strictly before** the decision date qualify. For each required fiscal end use the latest qualifying filing by filing date. An unresolved latest-date tie excludes the issuer. Each version must be complete for the inputs it supplies. A newer missing value never falls back to a superseded value. The most recent eligible fiscal end can be at most 550 days old.

Inspect `coverage` for every supplied security, including reasons for exclusions and the selected filing evidence where available. `ranking` contains scored names only. `selected` can be shorter than requested or empty. The command adds `request_sha256` over the exact input bytes. A file hash identifies an input without authenticating the source. Any execution study must start at the next session or later. This tool has no broker access or trading authority.

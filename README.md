# Data Quality Monitor

A lightweight tool that checks every new batch of data **before** it reaches a dashboard or a model: schema, missing values, ranges, allowed categories, uniqueness and formats, plus **distribution drift** against a trusted reference (Population Stability Index, Kolmogorov-Smirnov and chi-square tests). It writes a Markdown or JSON report and returns a non-zero exit code on failure, so it can stop a pipeline.

In BI work, most wrong numbers on a dashboard are not modelling errors: they are a renamed column, a new category nobody mapped, or a price field that silently changed. This tool catches those.

## Checks

| Check | Example rule | Fails when |
|---|---|---|
| Row count | `"row_count": {"min": 1000}` | batch too small or too large |
| Schema | spec columns | a column is missing (error) or unexpected (warning) |
| Type | `"type": "int"` | values are not numeric, with a count of bad values |
| Missing values | `"nullable": false`, `"max_null_rate": 0.01` | null share above the allowance |
| Range | `"min": 0, "max": 120` | values outside the range |
| Allowed values | `"allowed": ["Month-to-month", ...]` | unseen category appears |
| Uniqueness | `"unique": true` | duplicate keys |
| Format | `"regex": "^\\d{4}-[A-Z]{5}$"` | malformed identifiers |
| Drift | reference batch | PSI ≥ 0.25 (significant); 0.1 to 0.25 is reported as moderate |

`infer` drafts a spec from a reference batch; you then tighten it by hand (formats, business limits).

## Usage

```bash
pip install -r requirements.txt
python -m dqm infer reference.csv -o spec.json        # draft spec, review before use
python -m dqm check new_batch.csv --spec spec.json --reference reference.csv -o report.md --json report.json
echo $?                                               # 1 if errors or significant drift
```

## Demonstration on public data

`examples/telco_demo.py` uses the [IBM Telco churn sample](https://github.com/IBM/telco-customer-churn-on-icp4d) (7,043 customers; published by IBM under the Apache License 2.0, downloaded at run time and not committed here). The file is shuffled and split in half: the first half is the reference, the second half is a "new batch" from the same source. A corrupted copy of the new half is then made with five known problems:

| Injected problem | Rows |
|---|---|
| Missing `MonthlyCharges` | 100 |
| Negative `tenure` | 5 |
| Unknown `PaymentMethod` "Crypto wallet" | 70 |
| Duplicated `customerID` | 20 |
| 15% price rise for all fibre customers | 1,553 |

Results (spec inferred from the reference with a 5% range margin, plus an ID format rule):

| Batch | Result | Errors found |
|---|---|---|
| Clean half | **PASS** | none; all 7 drift checks stable (PSI ≤ 0.005) |
| Corrupted half | **FAIL** | 20 duplicate IDs, 5 negative tenures, 70 unknown payment methods, 100 missing prices, 163 prices above the expected maximum |

All five injected problems were caught. The price rise showed up twice: as out-of-range values and as drift in `MonthlyCharges` (PSI 0.216, KS p < 10⁻³⁸).

One lesson from building it: with **no** margin on the inferred ranges, the clean half failed with 3 false alarms (a handful of values just outside the reference's minimum and maximum). Inferred limits need slack or business review.

Reports: [`results/clean_half.md`](results/clean_half.md), [`results/corrupted_half.md`](results/corrupted_half.md).

## Tests

```bash
pip install pytest && pytest -q    # 7 tests
```

Every rule is triggered on purpose, PSI levels are checked on known shifts, identifier columns are excluded from drift, and the CLI exit codes are verified.

## Limitations

* PSI thresholds (0.1, 0.25) are conventions from credit scoring, not universal truths; tune them per column.
* With very large batches, KS and chi-square p-values become tiny for trivial shifts. Read them together with PSI, which measures size of change.
* Runs in memory with pandas; for very large tables the same checks would be pushed down to SQL.

## License

MIT

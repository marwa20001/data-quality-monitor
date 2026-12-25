# Data quality report: clean_half

**PASS**: 3522 rows, 0 errors, 0 warnings.

## Drift against reference

| Column | PSI | Level | Test | p-value |
|---|---|---|---|---|
| tenure | 0.005 | stable | KS | 0.162 |
| MonthlyCharges | 0.004 | stable | KS | 0.689 |
| Contract | 0.002 | stable | chi-square | 0.197 |
| TotalCharges | 0.002 | stable | KS | 0.676 |
| PaymentMethod | 0.001 | stable | chi-square | 0.582 |
| InternetService | 0.000 | stable | chi-square | 0.937 |
| Churn | 0.000 | stable | chi-square | 0.793 |


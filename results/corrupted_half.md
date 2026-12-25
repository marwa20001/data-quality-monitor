# Data quality report: corrupted_half

**FAIL**: 3522 rows, 5 errors, 0 warnings.

| Column | Check | Severity | Detail |
|---|---|---|---|
| customerID | unique | error | 20 duplicate values |
| tenure | min | error | 5 values below 0 |
| PaymentMethod | allowed | error | 70 values outside the allowed set (e.g. Crypto wallet) |
| MonthlyCharges | nulls | error | 100 nulls (2.8%) |
| MonthlyCharges | max | error | 163 values above 123.7475 |

## Drift against reference

| Column | PSI | Level | Test | p-value |
|---|---|---|---|---|
| MonthlyCharges | 0.216 | moderate | KS | 4.64e-39 |
| PaymentMethod | 0.106 | moderate | chi-square | 5.7e-15 |
| tenure | 0.005 | stable | KS | 0.137 |
| Contract | 0.002 | stable | chi-square | 0.197 |
| TotalCharges | 0.002 | stable | KS | 0.676 |
| InternetService | 0.000 | stable | chi-square | 0.937 |
| Churn | 0.000 | stable | chi-square | 0.793 |


"""Rule-based validation of a batch against a column specification.

A spec is a plain dict (store it as JSON next to the pipeline):

    {"row_count": {"min": 1000},
     "columns": {
        "tenure": {"type": "int", "nullable": false, "min": 0, "max": 100},
        "Contract": {"type": "str", "allowed": ["Month-to-month", "One year", "Two year"]},
        "customerID": {"type": "str", "unique": true, "regex": "^\\\\d{4}-[A-Z]{5}$"}}}
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

TYPE_CHECK = {
    "int": pd.api.types.is_integer_dtype,
    "float": pd.api.types.is_numeric_dtype,
    "str": lambda s: pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s),
    "bool": pd.api.types.is_bool_dtype,
}


@dataclass
class Issue:
    column: str
    check: str
    severity: str  # error | warning
    detail: str
    failing_rows: int = 0


def validate(df: pd.DataFrame, spec: dict, max_null_rate: float = 0.0) -> list[Issue]:
    issues: list[Issue] = []
    cols = spec.get("columns", {})
    rc = spec.get("row_count", {})
    if "min" in rc and len(df) < rc["min"]:
        issues.append(Issue("*", "row_count", "error", f"{len(df)} rows, expected at least {rc['min']}"))
    if "max" in rc and len(df) > rc["max"]:
        issues.append(Issue("*", "row_count", "error", f"{len(df)} rows, expected at most {rc['max']}"))
    for c in sorted(set(cols) - set(df.columns)):
        issues.append(Issue(c, "missing_column", "error", "column is in the spec but not in the data"))
    for c in sorted(set(df.columns) - set(cols)):
        issues.append(Issue(c, "unexpected_column", "warning", "column is not in the spec"))

    for name, rule in cols.items():
        if name not in df.columns:
            continue
        s = df[name]
        nulls = int(s.isna().sum())
        allowed_null = rule.get("max_null_rate", max_null_rate if not rule.get("nullable") else 1.0)
        if len(s) and nulls / len(s) > allowed_null:
            issues.append(Issue(name, "nulls", "error", f"{nulls} nulls ({nulls / len(s):.1%})", nulls))
        present = s.dropna()
        t = rule.get("type")
        if t and len(present) and not TYPE_CHECK[t](present):
            if t in ("int", "float"):
                bad = int(pd.to_numeric(present, errors="coerce").isna().sum())
                issues.append(Issue(name, "type", "error", f"expected {t}; {bad} values are not numeric", bad))
                present = pd.to_numeric(present, errors="coerce").dropna()
            else:
                issues.append(Issue(name, "type", "error", f"expected {t}, got {present.dtype}"))
        if "min" in rule and len(present):
            bad = int((pd.to_numeric(present, errors="coerce") < rule["min"]).sum())
            if bad:
                issues.append(Issue(name, "min", "error", f"{bad} values below {rule['min']}", bad))
        if "max" in rule and len(present):
            bad = int((pd.to_numeric(present, errors="coerce") > rule["max"]).sum())
            if bad:
                issues.append(Issue(name, "max", "error", f"{bad} values above {rule['max']}", bad))
        if "allowed" in rule:
            unknown = present[~present.astype(str).isin([str(v) for v in rule["allowed"]])]
            if len(unknown):
                examples = ", ".join(map(str, unknown.unique()[:3]))
                issues.append(Issue(name, "allowed", "error", f"{len(unknown)} values outside the allowed set (e.g. {examples})", len(unknown)))
        if rule.get("unique"):
            dup = int(present.duplicated().sum())
            if dup:
                issues.append(Issue(name, "unique", "error", f"{dup} duplicate values", dup))
        if "regex" in rule:
            bad = int((~present.astype(str).str.fullmatch(rule["regex"])).sum())
            if bad:
                issues.append(Issue(name, "regex", "error", f"{bad} values do not match {rule['regex']}", bad))
    return issues


def infer_spec(reference: pd.DataFrame, max_categories: int = 20, margin: float = 0.0) -> dict:
    """Draft a spec from a trusted reference batch. Review it before use."""
    cols = {}
    for c in reference.columns:
        s = reference[c]
        rule: dict = {"nullable": bool(s.isna().any())}
        if pd.api.types.is_bool_dtype(s):
            rule["type"] = "bool"
        elif pd.api.types.is_integer_dtype(s):
            rule.update(type="int", min=int(s.min()), max=int(s.max()))
        elif pd.api.types.is_numeric_dtype(s):
            span = float(s.max() - s.min())
            rule.update(type="float", min=float(s.min() - margin * span), max=float(s.max() + margin * span))
        else:
            rule["type"] = "str"
            uniq = s.dropna().unique()
            if len(uniq) <= max_categories:
                rule["allowed"] = sorted(map(str, uniq))
            elif s.dropna().is_unique:
                rule["unique"] = True
        cols[c] = rule
    return {"row_count": {"min": 1}, "columns": cols}

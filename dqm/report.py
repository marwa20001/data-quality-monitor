"""Markdown and JSON reports."""

from __future__ import annotations

import json

import pandas as pd

from .checks import Issue


def to_markdown(name: str, n_rows: int, issues: list[Issue], drift: pd.DataFrame | None) -> str:
    errors = [i for i in issues if i.severity == "error"]
    status = "FAIL" if errors else "PASS"
    lines = [f"# Data quality report: {name}", "", f"**{status}**: {n_rows} rows, {len(errors)} errors, "
             f"{len(issues) - len(errors)} warnings.", ""]
    if issues:
        lines += ["| Column | Check | Severity | Detail |", "|---|---|---|---|"]
        lines += [f"| {i.column} | {i.check} | {i.severity} | {i.detail} |" for i in issues]
        lines.append("")
    if drift is not None and len(drift):
        lines += ["## Drift against reference", "", "| Column | PSI | Level | Test | p-value |", "|---|---|---|---|---|"]
        for r in drift.itertuples():
            lines.append(f"| {r.column} | {r.psi:.3f} | {r.level} | {r.test} | {r.p_value:.3g} |")
        lines.append("")
    return "\n".join(lines)


def to_json(issues: list[Issue], drift: pd.DataFrame | None) -> str:
    return json.dumps({
        "issues": [i.__dict__ for i in issues],
        "drift": [] if drift is None else json.loads(drift.to_json(orient="records")),
    }, indent=2)

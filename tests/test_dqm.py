import json

import numpy as np
import pandas as pd
import pytest

from dqm.checks import infer_spec, validate
from dqm.cli import main
from dqm.drift import categorical_psi, drift_report, level, numeric_psi


@pytest.fixture
def ref():
    rng = np.random.default_rng(0)
    n = 2000
    return pd.DataFrame({
        "id": [f"{i:04d}-ABCDE" for i in range(n)],
        "age": rng.integers(18, 80, n),
        "spend": rng.gamma(2.0, 50.0, n),
        "plan": rng.choice(["basic", "pro", "team"], n, p=[0.6, 0.3, 0.1]),
    })


def checks(issues):
    return {(i.column, i.check) for i in issues}


def test_clean_batch_passes(ref):
    spec = infer_spec(ref, margin=0.05)
    spec["columns"]["id"]["regex"] = r"^\d{4}-[A-Z]{5}$"
    assert validate(ref.sample(500, random_state=1), spec) == []


def test_each_rule_fires(ref):
    spec = infer_spec(ref)
    spec["columns"]["id"]["regex"] = r"^\d{4}-[A-Z]{5}$"
    spec["row_count"] = {"min": 10}
    bad = ref.head(50).copy()
    bad.loc[0, "age"] = -3
    bad.loc[1, "age"] = 200
    bad.loc[2, "plan"] = "enterprise"
    bad.loc[3, "id"] = bad.loc[4, "id"]
    bad.loc[5, "id"] = "bad id"
    bad.loc[6, "spend"] = np.nan
    bad["extra"] = 1
    found = checks(validate(bad, spec))
    assert {("age", "min"), ("age", "max"), ("plan", "allowed"), ("id", "unique"), ("id", "regex"),
            ("spend", "nulls"), ("extra", "unexpected_column")} <= found
    missing = checks(validate(bad.drop(columns=["plan"]).head(5), spec))
    assert ("plan", "missing_column") in missing and ("*", "row_count") in missing


def test_type_check(ref):
    spec = infer_spec(ref)
    bad = ref.head(10).copy()
    bad["age"] = bad["age"].astype(str)
    bad.loc[0, "age"] = "unknown"
    issues = [i for i in validate(bad, spec) if i.check == "type"]
    assert issues and issues[0].failing_rows == 1


def test_nullable_and_max_null_rate(ref):
    spec = {"columns": {"spend": {"type": "float", "nullable": True}, "age": {"type": "int", "max_null_rate": 0.1}}}
    df = ref[["spend", "age"]].head(100).astype({"age": "float"}).copy()
    df.loc[:4, "spend"] = np.nan
    df.loc[:4, "age"] = np.nan  # 5% nulls, under the 10% allowance
    assert not any(i.check == "nulls" for i in validate(df, spec))


def test_psi_levels(ref):
    same = ref.sample(1000, random_state=2)
    assert numeric_psi(ref["spend"], same["spend"]) < 0.1
    assert numeric_psi(ref["spend"], same["spend"] * 1.5) > 0.25
    shifted = pd.Series(["team"] * 600 + ["basic"] * 400)
    assert categorical_psi(ref["plan"], shifted) > 0.25
    assert [level(x) for x in (0.05, 0.2, 0.5)] == ["stable", "moderate", "significant"]


def test_drift_report(ref):
    new = ref.copy()
    new["spend"] = new["spend"] * 1.8
    rep = drift_report(ref, new)
    top = rep.iloc[0]
    assert top["column"] == "spend" and top["level"] == "significant" and top["p_value"] < 1e-6
    assert "id" not in set(rep["column"])  # identifier column skipped


def test_cli(ref, tmp_path):
    r, b = tmp_path / "ref.csv", tmp_path / "batch.csv"
    ref.to_csv(r, index=False)
    ref.sample(300, random_state=3).to_csv(b, index=False)
    spec = tmp_path / "spec.json"
    assert main(["infer", str(r), "-o", str(spec)]) == 0
    s = json.loads(spec.read_text())
    s["columns"]["spend"]["max"] *= 1.1
    spec.write_text(json.dumps(s))
    out = tmp_path / "r.md"
    assert main(["check", str(b), "--spec", str(spec), "--reference", str(r), "-o", str(out), "--json", str(tmp_path / "r.json")]) == 0
    assert "PASS" in out.read_text()
    bad = ref.head(300).copy()
    bad["plan"] = "enterprise"
    bad.to_csv(b, index=False)
    assert main(["check", str(b), "--spec", str(spec), "--reference", str(r), "-o", str(out)]) == 1

"""Demonstration on the IBM Telco churn sample data.

1. Split the public file into a reference half and a new half (same source,
   so no real drift is expected).
2. Make a corrupted copy of the new half with known, documented problems.
3. Run the checks on both and write reports to results/.

    python examples/telco_demo.py
"""

import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dqm.checks import infer_spec, validate  # noqa: E402
from dqm.drift import drift_report  # noqa: E402
from dqm.report import to_markdown  # noqa: E402

URL = "https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv"
RAW = Path("data/raw/Telco-Customer-Churn.csv")


def load():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, RAW)
    df = pd.read_csv(RAW)
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    return df


def corrupt(df, rng):
    """Inject the problems listed in the README, each in a known number of rows."""
    df = df.copy()
    n = len(df)
    idx = rng.choice(n, size=n, replace=False)
    df.loc[df.index[idx[:100]], "MonthlyCharges"] = np.nan                       # 100 missing prices
    df.loc[df.index[idx[100:105]], "tenure"] = -1                                 # 5 negative tenures
    df.loc[df.index[idx[105:175]], "PaymentMethod"] = "Crypto wallet"             # 70 unknown category
    df.loc[df.index[idx[175:195]], "customerID"] = df["customerID"].iloc[:20].to_numpy()  # 20 duplicates
    fiber = df["InternetService"] == "Fiber optic"
    df.loc[fiber, "MonthlyCharges"] *= 1.15                                       # 15% fibre price rise
    return df


def main(margin=0.05):
    rng = np.random.default_rng(7)
    df = load()
    shuffled = df.sample(frac=1, random_state=7).reset_index(drop=True)
    ref, new = shuffled.iloc[: len(df) // 2], shuffled.iloc[len(df) // 2 :]
    spec = infer_spec(ref, margin=margin)
    spec["columns"]["customerID"]["regex"] = r"^\d{4}-[A-Z]{5}$"
    spec["columns"]["TotalCharges"]["max_null_rate"] = 0.01  # blanks for brand-new customers are expected
    spec["columns"]["tenure"]["min"] = 0
    spec["columns"]["tenure"]["max"] = 120
    out = Path("results")
    out.mkdir(exist_ok=True)
    for name, batch in [("clean_half", new), ("corrupted_half", corrupt(new, rng))]:
        issues = validate(batch, spec)
        drift = drift_report(ref, batch, columns=["tenure", "MonthlyCharges", "TotalCharges", "Contract",
                                                  "PaymentMethod", "InternetService", "Churn"])
        md = to_markdown(name, len(batch), issues, drift)
        (out / f"{name}.md").write_text(md + "\n")
        print(md, "\n")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.05)

"""Distribution drift between a reference batch and a new batch.

Population Stability Index (PSI) rule of thumb used in credit scoring:
below 0.1 stable, 0.1 to 0.25 moderate shift, above 0.25 significant shift.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

EPS = 1e-4


def psi_from_shares(ref: np.ndarray, new: np.ndarray) -> float:
    ref = np.clip(ref, EPS, None)
    new = np.clip(new, EPS, None)
    return float(np.sum((new - ref) * np.log(new / ref)))


def numeric_psi(ref: pd.Series, new: pd.Series, bins: int = 10) -> float:
    ref, new = ref.dropna().astype(float), new.dropna().astype(float)
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:  # nearly constant column
        edges = np.array([-np.inf, ref.median(), np.inf])
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref)
    n = np.histogram(new, edges)[0] / max(len(new), 1)
    return psi_from_shares(r, n)


def categorical_psi(ref: pd.Series, new: pd.Series) -> float:
    cats = sorted(set(ref.dropna().astype(str)) | set(new.dropna().astype(str)))
    r = ref.dropna().astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    n = new.dropna().astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    return psi_from_shares(r, n)


def level(psi: float) -> str:
    return "stable" if psi < 0.1 else "moderate" if psi < 0.25 else "significant"


def drift_report(reference: pd.DataFrame, new: pd.DataFrame, columns=None) -> pd.DataFrame:
    rows = []
    if columns is None:  # skip identifier-like columns: their "distribution" carries no meaning
        columns = [c for c in reference.columns if c in new.columns
                   and not (not pd.api.types.is_numeric_dtype(reference[c]) and reference[c].nunique() > 0.5 * len(reference))]
    for c in columns:
        r, n = reference[c], new[c]
        if pd.api.types.is_numeric_dtype(r) and pd.api.types.is_numeric_dtype(n) and r.nunique() > 10:
            psi = numeric_psi(r, n)
            test = stats.ks_2samp(r.dropna(), n.dropna())
            rows.append({"column": c, "kind": "numeric", "psi": psi, "test": "KS",
                         "statistic": float(test.statistic), "p_value": float(test.pvalue),
                         "ref_mean": float(r.mean()), "new_mean": float(n.mean())})
        else:
            psi = categorical_psi(r, n)
            cats = sorted(set(r.dropna().astype(str)) | set(n.dropna().astype(str)))
            table = np.array([r.astype(str).value_counts().reindex(cats, fill_value=0),
                              n.astype(str).value_counts().reindex(cats, fill_value=0)])
            table = table[:, table.sum(axis=0) > 0]
            chi2, p, _, _ = stats.chi2_contingency(table) if table.shape[1] > 1 else (0.0, 1.0, 0, 0)
            rows.append({"column": c, "kind": "categorical", "psi": psi, "test": "chi-square",
                         "statistic": float(chi2), "p_value": float(p), "ref_mean": None, "new_mean": None})
    out = pd.DataFrame(rows)
    out["level"] = out["psi"].map(level)
    return out.sort_values("psi", ascending=False).reset_index(drop=True)

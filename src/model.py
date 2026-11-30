"""Cross-sell propensity model: one regularized logistic regression per line of
business (LOB), implemented in plain numpy (IRLS / Newton steps).

Model for LOB j:  P(owns j | profile, owns the other LOBs)

Explanations: every feature is standardized against the training population,
so  weight * z-value  is that feature's push on the log-odds *relative to an
average customer*. That is exactly the "why" we show to the broker.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import LOBS, LOB_LABEL

FEATURE_SETS = {
    # v1 (popularity) needs no features; see backtest.py
    "demographics": ["age", "age_sq", "tenure", "educ", "log_salary", "children", "area_2", "area_3", "area_4"],
    "full": ["age", "age_sq", "tenure", "educ", "log_salary", "children", "area_2", "area_3", "area_4", "OWN"],
}

FEATURE_LABEL = {
    "age": "Age",
    "age_sq": "Life stage (age curve)",
    "tenure": "Years as client",
    "educ": "Education level",
    "log_salary": "Income",
    "children": "Has children",
    "area_2": "Lives in region 2",
    "area_3": "Lives in region 3",
    "area_4": "Lives in region 4",
}


def base_features(df: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=df.index)
    X["age"] = df["age"].astype(float)
    X["age_sq"] = (df["age"].astype(float) - 45.0) ** 2
    X["tenure"] = df["tenure"].astype(float)
    X["educ"] = df["educ"].astype(float)
    X["log_salary"] = np.log(df["salary"].astype(float).clip(lower=100))
    X["children"] = df["children"].astype(float)
    for a in (2, 3, 4):
        X[f"area_{a}"] = (df["area"] == a).astype(float)
    return X


def _irls(X: np.ndarray, y: np.ndarray, l2: float = 1.0, iters: int = 30) -> np.ndarray:
    Xb = np.hstack([np.ones((len(X), 1)), X])
    w = np.zeros(Xb.shape[1])
    pen = np.full(Xb.shape[1], l2)
    pen[0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(Xb @ w, -30, 30)))
        W = p * (1 - p) + 1e-9
        H = Xb.T @ (Xb * W[:, None]) + np.diag(pen)
        g = Xb.T @ (p - y) + pen * w
        step = np.linalg.solve(H, g)
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return w


class CrossSellModel:
    def __init__(self, feature_set: str = "full", l2: float = 1.0):
        self.feature_set = feature_set
        self.l2 = l2
        self.models: dict[str, dict] = {}

    def _design(self, base: pd.DataFrame, own: pd.DataFrame, lob: str) -> tuple[np.ndarray, list[str]]:
        cols, names = [], []
        for f in FEATURE_SETS[self.feature_set]:
            if f == "OWN":
                for other in LOBS:
                    if other != lob:
                        cols.append(own[f"own_{other}"].to_numpy(float))
                        names.append(f"own_{other}")
            else:
                cols.append(base[f].to_numpy(float))
                names.append(f)
        return np.column_stack(cols), names

    def fit(self, df: pd.DataFrame) -> "CrossSellModel":
        base = base_features(df)
        own = df[[f"own_{l}" for l in LOBS]]
        for lob in LOBS:
            X, names = self._design(base, own, lob)
            mu, sd = X.mean(0), X.std(0)
            sd[sd == 0] = 1.0
            y = df[f"own_{lob}"].to_numpy(float)
            w = _irls((X - mu) / sd, y, self.l2)
            self.models[lob] = {"w": w, "mu": mu, "sd": sd, "names": names}
        return self

    def predict_proba(self, df: pd.DataFrame, own: pd.DataFrame | None = None) -> pd.DataFrame:
        """own: optional (masked) ownership matrix to use as input features."""
        base = base_features(df)
        own = df[[f"own_{l}" for l in LOBS]] if own is None else own
        out = {}
        for lob, m in self.models.items():
            X, _ = self._design(base, own, lob)
            z = m["w"][0] + ((X - m["mu"]) / m["sd"]) @ m["w"][1:]
            out[lob] = 1 / (1 + np.exp(-z))
        return pd.DataFrame(out, index=df.index)

    def explain(self, row: pd.Series, lob: str, top: int = 5) -> list[dict]:
        """Top drivers (log-odds contributions vs. average customer) for one customer."""
        m = self.models[lob]
        df1 = row.to_frame().T
        for c in ["age", "tenure", "educ", "area", "children"]:
            df1[c] = df1[c].astype(int)
        X, names = self._design(base_features(df1), df1[[f"own_{l}" for l in LOBS]].astype(float), lob)
        contrib = m["w"][1:] * ((X[0] - m["mu"]) / m["sd"])
        # age + age curve are one concept for the broker -> merge into one driver
        cmap = dict(zip(names, contrib))
        if "age" in cmap and "age_sq" in cmap:
            cmap["age"] += cmap.pop("age_sq")
        xmap = dict(zip(names, X[0]))
        educ = {1: "Basic", 2: "High school", 3: "BSc/MSc", 4: "PhD"}
        value_label = {
            "age": f"Age {int(row['age'])}",
            "tenure": f"Client for {int(row['tenure'])} years",
            "educ": f"Education: {educ.get(int(row['educ']), '-')}",
            "log_salary": f"Income €{int(row['salary']):,}/month",
        }
        items = []
        for name, c in cmap.items():
            x = xmap[name]
            if name in value_label:
                items.append({"feature": name, "label": value_label[name], "contribution": round(float(c), 3)})
                continue
            if name.startswith("own_"):
                other = name[4:]
                label = f"Already has {LOB_LABEL[other]}" if x > 0.5 else f"Does not have {LOB_LABEL[other]}"
            elif name.startswith("area_") and x < 0.5:
                continue  # "not in region k" is noise for the broker
            else:
                label = FEATURE_LABEL.get(name, name)
                if name == "children":
                    label = "Has children" if x > 0.5 else "No children"
            items.append({"feature": name, "label": label, "contribution": round(float(c), 3)})
        items.sort(key=lambda d: -abs(d["contribution"]))
        return items[:top]

    def coefficients(self) -> dict:
        res = {}
        for lob, m in self.models.items():
            res[lob] = {n: round(float(w), 3) for n, w in zip(m["names"], m["w"][1:])}
        return res

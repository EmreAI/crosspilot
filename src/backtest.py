"""Hide-one backtest: for every test customer we hide one product they really
own and ask: does the model rank the hidden product first among the products
the customer (apparently) does not have?

Lines the app never suggests (Motor) are neither hidden nor candidates; they stay
visible to the model as part of the portfolio. Customers who own all remaining lines
are skipped: after hiding one there would be only a single candidate, which would
inflate the score. Not covered: broker rules and the self-employed filter for Work
(no CRM fields in the data).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import LOBS
from .model import CrossSellModel
from .rules import NEVER_SUGGESTED

OWN = [f"own_{l}" for l in LOBS]
CAND = np.array([l not in NEVER_SUGGESTED for l in LOBS])


def make_tasks(test: pd.DataFrame, seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Returns (customers, masked ownership, index of hidden LOB)."""
    rng = np.random.default_rng(seed)
    own = test[OWN].to_numpy()
    n_own = own[:, CAND].sum(axis=1)
    keep = (n_own >= 1) & (n_own < CAND.sum())
    cust = test[keep]
    own = own[keep]
    hidden = np.array([rng.choice(np.flatnonzero(r & CAND)) for r in own])
    masked = own.copy()
    masked[np.arange(len(own)), hidden] = 0
    return cust, pd.DataFrame(masked, columns=OWN, index=cust.index), hidden


def _hits(scores: np.ndarray, masked: np.ndarray, hidden: np.ndarray, k: int) -> float:
    s = np.where((masked == 1) | ~CAND, -np.inf, scores)  # only suggestable products not owned are candidates
    topk = np.argsort(-s, axis=1)[:, :k]
    return float((topk == hidden[:, None]).any(1).mean())


def evaluate(model: CrossSellModel | None, train: pd.DataFrame, tasks, ks=(1, 2)) -> dict:
    cust, masked, hidden = tasks
    m = masked.to_numpy()
    if model is None:  # popularity baseline
        pop = train[OWN].mean().to_numpy()
        scores = np.tile(pop, (len(cust), 1))
    else:
        scores = model.predict_proba(cust, own=masked)[LOBS].to_numpy()
    return {f"hit@{k}": _hits(scores, m, hidden, k) for k in ks}


def random_baseline(tasks, ks=(1, 2)) -> dict:
    _, masked, _ = tasks
    n_cand = (CAND.sum() - masked.to_numpy()[:, CAND].sum(axis=1)).astype(float)
    return {f"hit@{k}": float(np.minimum(k / n_cand, 1).mean()) for k in ks}


def split(df: pd.DataFrame, test_frac: float = 0.25, seed: int = 42):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(df))
    n_test = int(len(df) * test_frac)
    return df.iloc[idx[n_test:]].reset_index(drop=True), df.iloc[idx[:n_test]].reset_index(drop=True)


def run_all(df: pd.DataFrame, repeats: int = 5) -> dict:
    train, test = split(df)
    tasks = make_tasks(test)

    versions = [
        {"name": "Random guess", "key": "random", **random_baseline(tasks)},
        {"name": "v1 · Most popular product", "key": "popularity", **evaluate(None, train, tasks)},
        {"name": "v2 · ML on demographics", "key": "demographics",
         **evaluate(CrossSellModel("demographics").fit(train), train, tasks)},
        {"name": "v3 · ML on demographics + current portfolio", "key": "full",
         **evaluate(CrossSellModel("full").fit(train), train, tasks)},
    ]

    sizes = [s for s in [50, 100, 250, 500, 1000, 2500, 5000] if s < len(train)] + [len(train)]
    curve = []
    for size in sizes:
        row = {"train_size": int(size)}
        for fs in ["demographics", "full"]:
            vals = []
            for r in range(repeats if size < len(train) else 1):
                sub = train.sample(n=size, random_state=r) if size < len(train) else train
                vals.append(evaluate(CrossSellModel(fs).fit(sub), sub, tasks)["hit@1"])
            row[fs] = float(np.mean(vals))
        curve.append(row)

    return {
        "n_train": int(len(train)),
        "n_test_tasks": int(len(tasks[0])),
        "versions": versions,
        "learning_curve": curve,
        "train": train,
        "test": test,
    }

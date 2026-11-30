"""Numbers for the pitch that are not in the UI. Reads only, writes nothing.

    python3 pitch_numbers.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.backtest import CAND, OWN, evaluate, make_tasks, split
from src.data import LOBS, find_raw_file, load
from src.model import CrossSellModel

df, meta = load()
assert not meta["synthetic"], "needs the real A2Z file"

# 1) hide-one backtest: spread over 20 random splits (Motor excluded, see src/backtest.py)
hits, lift = [], {l: [] for l in LOBS}
for s in range(20):
    train, test = split(df, seed=s)
    tasks = make_tasks(test, seed=s)
    assert CAND[tasks[2]].all(), "a never-suggested line was hidden"
    model = CrossSellModel("full").fit(train)
    hits.append([evaluate(m, train, tasks)["hit@1"] for m in (model, None)])
    # 2) lift: share of real holders among the 20% of test clients with the highest score
    probs = model.predict_proba(test)
    for l in LOBS:
        top = np.argsort(-probs[l].to_numpy())[: len(test) // 5]
        y = test[f"own_{l}"].to_numpy()
        lift[l].append((y[top].mean(), y.mean()))
hits = np.array(hits)
gain = hits[:, 0] - hits[:, 1]
print(f"hit@1 over 20 splits: model {hits[:, 0].mean():.3f}, most popular {hits[:, 1].mean():.3f}, "
      f"gain {gain.mean():+.3f} (min {gain.min():+.3f}, max {gain.max():+.3f})")
for l in LOBS:
    top, base = np.mean(lift[l], axis=0)
    print(f"  {l:<10} top 20%: {top:.1%} hold it, all: {base:.1%}, lift {top / base:.2f}")

# 3) customer value by number of policies. CustMonVal / ClaimsRate are analysis only, never features.
raw = pd.read_sas(find_raw_file(), encoding="latin-1")
raw["cust_id"] = raw["CustID"].astype(int)
d = df.merge(raw[["cust_id", "CustMonVal", "ClaimsRate"]], on="cust_id")
d["policies"] = d[OWN].sum(axis=1)
print(d.groupby("policies").agg(clients=("cust_id", "size"), median_value=("CustMonVal", "median"),
                                median_claims_rate=("ClaimsRate", "median"),
                                median_tenure=("tenure", "median")).round(2))

# 4) demo book
clients = json.loads((Path(__file__).parent / "app/data/clients.json").read_text())
recs = [r for c in clients for r in c["recommendations"]]
premium = sum(c["premium_total"] for c in clients)
potential = sum(r["score"] * r["expected_premium"] for r in recs)
print(f"{len(clients)} clients, {len(recs)} suggestions, premium {premium:.0f}, "
      f"score-weighted {potential:.0f} ({potential / premium:.1%}), all sold {sum(r['expected_premium'] for r in recs):.0f}")

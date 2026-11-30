"""Train, backtest and export everything the dashboard needs.

    python3 build.py          -> writes app/data/meta.json and app/data/clients.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.backtest import run_all
from src.data import LOB_LABEL, LOBS, load
from src.model import CrossSellModel
from src.products import load_catalog, match
from src.rules import applicable, apply_rules, suggest_level

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "app" / "data"
N_CLIENTS = 60

FIRST = ["Ana", "João", "Maria", "Pedro", "Inês", "Tiago", "Sofia", "Miguel", "Beatriz", "Rui",
         "Carolina", "Diogo", "Marta", "Nuno", "Rita", "Bruno", "Catarina", "Luís", "Joana", "André",
         "Helena", "Ricardo", "Teresa", "Filipe", "Leonor", "Gonçalo", "Mariana", "Hugo", "Patrícia", "Vasco"]
LAST = ["Silva", "Santos", "Ferreira", "Pereira", "Oliveira", "Costa", "Rodrigues", "Martins", "Sousa",
        "Fernandes", "Gonçalves", "Gomes", "Lopes", "Marques", "Alves", "Almeida", "Ribeiro", "Pinto",
        "Carvalho", "Teixeira", "Moreira", "Correia", "Mendes", "Nunes", "Soares", "Vieira"]


def main() -> None:
    df, meta = load()
    print(f"Data: {meta['source']}  ({meta['n_customers']} customers)")
    print("Ownership rate per LOB:", meta["ownership_rate"])

    res = run_all(df)
    train, test = res.pop("train"), res.pop("test")
    for v in res["versions"]:
        print(f"  {v['name']:<48} hit@1={v['hit@1']:.3f}  hit@2={v['hit@2']:.3f}")

    model = CrossSellModel("full").fit(train)
    med_prem = {l: float(train.loc[train[f"own_{l}"] == 1, f"prem_{l}"].median()) for l in LOBS}

    # --- demo book of the broker: real (held-out) profiles, fictional names + CRM fields
    rng = np.random.default_rng(3)
    n_own = test[[f"own_{l}" for l in LOBS]].sum(axis=1)
    pool = test[(n_own >= 1) & (n_own <= 4)]
    book = pool.sample(n=min(N_CLIENTS, len(pool)), random_state=11).reset_index(drop=True)
    probs = model.predict_proba(book)
    catalog = load_catalog()

    clients = []
    for i, row in book.iterrows():
        age = int(row["age"])
        has_house = bool(row["own_Household"])
        c = {
            "id": int(row["cust_id"]),
            "name": f"{FIRST[rng.integers(len(FIRST))]} {LAST[rng.integers(len(LAST))]}",
            "age": age, "tenure": int(row["tenure"]), "educ": int(row["educ"]),
            "salary": float(row["salary"]), "area": int(row["area"]), "children": int(row["children"]),
            # demo CRM fields (not in training data, used by broker rules only)
            "has_mortgage": bool(28 <= age <= 58 and rng.random() < (0.45 if has_house else 0.2)),
            "self_employed": bool(rng.random() < 0.15 and age < 67),
            "owns_home": bool(age >= 30 and rng.random() < 0.6),
        }
        c["products"] = [
            {"lob": l, "label": LOB_LABEL[l], "premium": round(float(row[f"prem_{l}"]), 2)}
            for l in LOBS if row[f"own_{l}"] == 1
        ]
        recs = []
        for l in LOBS:
            if row[f"own_{l}"] == 1 or not applicable(c, l):
                continue
            p = float(probs.loc[i, l])
            boost, rule_texts = apply_rules(c, l)
            score = 1 - (1 - p) * (1 - boost)
            # better than the average client = net push of all drivers is positive
            profile_fits = bool(np.log(p / (1 - p)) > model.models[l]["w"][0])
            products = match(c, l, catalog)
            sellable = bool(products["best"]) or not products["has_catalog"]
            level = suggest_level(score, profile_fits, bool(rule_texts), sellable)
            if not level:
                continue
            drivers = [d for d in model.explain(row, l, top=99)
                       if d["contribution"] >= 0.03 and not d["label"].startswith("Does not have")]
            recs.append({
                "lob": l, "label": LOB_LABEL[l],
                "ml_prob": round(p, 3), "rule_boost": round(boost, 3), "score": round(score, 3), "fit": level,
                "expected_premium": round(med_prem[l], 0),
                "drivers": drivers[:4] if profile_fits else [],
                "rules": rule_texts,
                "products": products,
            })
        recs.sort(key=lambda r: -r["score"])
        c["recommendations"] = recs
        c["n_products"] = len(c["products"])
        c["premium_total"] = round(sum(p["premium"] for p in c["products"]), 2)
        c["potential"] = round(sum(r["score"] * r["expected_premium"] for r in recs), 0)
        clients.append(c)
    clients.sort(key=lambda c: -c["potential"])

    meta.update({
        "backtest": res,
        "coefficients": model.coefficients(),
        "lob_labels": LOB_LABEL,
        "median_premium": med_prem,
        "book": {
            "n_clients": len(clients),
            "products_per_client": round(float(np.mean([c["n_products"] for c in clients])), 2),
            "expected_products_per_client_after": round(float(np.mean(
                [c["n_products"] + sum(r["score"] for r in c["recommendations"])
                 for c in clients])), 2),
            "premium_volume": round(sum(c["premium_total"] for c in clients), 0),
            "expected_uplift": round(sum(c["potential"] for c in clients), 0),
        },
    })
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    (OUT / "clients.json").write_text(json.dumps(clients, indent=1, ensure_ascii=False))
    print(f"Wrote {OUT}/meta.json and clients.json ({len(clients)} clients)")


if __name__ == "__main__":
    main()

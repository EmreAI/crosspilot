"""Recommendations for one client. Used by build.py and, after a broker edits a profile, by server.py.
Standard library only, so the server starts fast.

model (data/model.json): per line w0 and weights w, shared mu and sd of the features.
client["ml"]: model probability per line for the profile as exported.
"""
from __future__ import annotations

import math

from .products import match
from .rules import applicable, apply_rules, suggest_level

LOBS = ["Motor", "Household", "Health", "Life", "Work"]
LABEL = {"Motor": "Motor Insurance", "Household": "Home Insurance", "Health": "Health Insurance",
         "Life": "Life Insurance", "Work": "Work Accident Insurance"}
EDUC = {1: "Basic", 2: "High school", 3: "BSc/MSc", 4: "PhD"}
CRM = ["has_mortgage", "owns_home", "self_employed"]  # None = not known yet


def features(c: dict) -> dict:
    own = {p["lob"] for p in c["products"]}
    return {"age": c["age"], "age_sq": (c["age"] - 45) ** 2, "tenure": c["tenure"], "educ": c["educ"],
            "log_salary": math.log(max(c["salary"], 100)), "children": c["children"],
            **{f"area_{a}": float(c["area"] == a) for a in (2, 3, 4)}, **{f"own_{l}": float(l in own) for l in LOBS}}


def contributions(c: dict, lob: str, model: dict) -> dict:
    """Push of every feature on the log-odds, relative to the average client."""
    x = features(c)
    return {f: w * (x[f] - model["mu"][f]) / model["sd"][f] for f, w in model["w"][lob].items()}


def drivers(c: dict, lob: str, model: dict) -> list[dict]:
    con, x, out = contributions(c, lob, model), features(c), []
    con["age"] += con.pop("age_sq")  # one concept for the broker
    for f, v in con.items():
        if v < 0.03 or (f.startswith(("own_", "area_")) and x[f] < 0.5):
            continue  # only what speaks for the cover
        label = {"age": f"Age {c['age']}", "tenure": f"Client for {c['tenure']} years", "educ": f"Education: {EDUC.get(c['educ'], '-')}",
                 "log_salary": f"Income €{int(c['salary']):,}/month", "children": "Has children" if c["children"] else "No children"}.get(f)
        label = label or (f"Already has {LABEL[f[4:]]}" if f.startswith("own_") else f"Lives in region {f[5:]}")
        out.append({"feature": f, "label": label, "contribution": round(v, 3)})
    return sorted(out, key=lambda d: -d["contribution"])[:4]


def recommend(c: dict, model: dict, catalog: list[dict], base: dict | None = None) -> dict:
    """Fills recommendations and totals of c. base = profile that c["ml"] belongs to (default: c itself)."""
    own, recs = {p["lob"] for p in c["products"]}, []
    for lob in LOBS:
        if lob in own or not applicable(c, lob) or lob not in c["ml"]:
            continue
        p = min(max(c["ml"][lob], 1e-6), 1 - 1e-6)
        z = math.log(p / (1 - p))
        if base is not None:  # shift the known probability by what the edits change
            z += sum(contributions(c, lob, model).values()) - sum(contributions(base, lob, model).values())
        p = 1 / (1 + math.exp(-z))
        boost, texts = apply_rules(c, lob)
        score = 1 - (1 - p) * (1 - boost)
        # better than the average client = net push of all drivers is positive
        fits = z > model["w0"][lob]
        products = match(c, lob, catalog)
        level = suggest_level(score, fits, bool(texts), bool(products["best"]) or not products["has_catalog"])
        if not level:
            continue
        recs.append({"lob": lob, "label": LABEL[lob], "ml_prob": round(p, 3), "rule_boost": round(boost, 3), "score": round(score, 3), "fit": level,
                     "expected_premium": round(model["median_premium"][lob], 0), "drivers": drivers(c, lob, model) if fits else [],
                     "rules": texts, "products": products})
    recs.sort(key=lambda r: -r["score"])
    c["recommendations"] = recs
    c["n_products"] = len(c["products"])
    c["premium_total"] = round(sum(p["premium"] for p in c["products"]), 2)
    c["potential"] = round(sum(r["score"] * r["expected_premium"] for r in recs), 0)
    return c


def missing(c: dict, model: dict, catalog: list[dict], base: dict) -> list[dict]:
    """Unknown CRM fields, with the lines that would be new or a better fit if the answer is yes."""
    now = {r["lob"]: r["fit"] for r in c["recommendations"]}
    out = []
    for f in CRM:
        if c[f] is None:
            then = recommend({**c, f: True}, model, catalog, base)["recommendations"]
            out.append({"field": f, "improves": [r["lob"] for r in then if r["fit"] > now.get(r["lob"], 0)]})
    return out


def blank_unknown(c: dict) -> None:
    """Demo data: some CRM fields are not filled in yet. Only fields that no rule relies on, so the
    recommendations of the exported book stay as they are. Fixed per client."""
    for i, f in enumerate(CRM):
        possible = {"has_mortgage": 25 <= c["age"] <= 65, "owns_home": True, "self_employed": c["age"] < 67}[f]
        if c[f] is False and possible and (c["id"] * 7 + i * 5) % 10 < 4:
            c[f] = None

"""Product matching: for a recommended line of business, which concrete products
can this client actually get (joining-age limits), and which one fits best?

Ranking among eligible products:
  1. senior-specific products first for clients 55+ (built for them, usually
     cheaper, no medical questionnaire); general products first below 55
  2. cheaper indicative premium at the client's age first
  3. products without a published price last, alphabetically by insurer
"""
from __future__ import annotations

import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parent.parent / "data" / "products_pt.json"


def load_catalog() -> list[dict]:
    return json.loads(CATALOG.read_text())["products"]


def price_at(p: dict, age: int) -> float | None:
    a, b = p.get("price_60"), p.get("price_70")
    if a is None and b is None:
        return None
    if a is None or b is None:
        return float(a if a is not None else b)
    t = min(max((age - 60) / 10, 0.0), 1.0)  # clamp outside 60-70
    return round(a + t * (b - a))


def match(client: dict, lob: str, catalog: list[dict]) -> dict:
    age = int(client["age"])
    eligible, excluded = [], []
    for p in catalog:
        if p["lob"] != lob:
            continue
        item = {k: p.get(k) for k in ("id", "insurer", "product", "segment", "note", "source", "url", "min_age", "max_age")}
        if p["min_age"] is not None and age < p["min_age"]:
            item["reason"] = f"Joining from age {p['min_age']}; client is {age}"
            excluded.append(item)
        elif p["max_age"] is not None and age > p["max_age"]:
            item["reason"] = f"Joining only up to age {p['max_age']}; client is {age}"
            excluded.append(item)
        else:
            item["price"] = price_at(p, age)
            item["price_approx"] = item["price"] is not None and not (60 <= age <= 70)
            eligible.append(item)

    senior = age >= 55
    eligible.sort(key=lambda x: (
        0 if (x["segment"] == "senior") == senior else 1,
        x["price"] is None,
        x["price"] or 0,
        x["insurer"],
    ))
    return {
        "has_catalog": any(p["lob"] == lob for p in catalog),
        "best": eligible[0] if eligible else None,
        "eligible": eligible,
        "excluded": excluded,
    }

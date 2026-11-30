"""Data loading: real A2Z Insurance data (Portuguese insurer) or a synthetic fallback
with the same schema. Everything downstream works on the normalized frame:

    cust_id, age, tenure, educ (1-4), salary, area (1-4), children (0/1),
    prem_<LOB> (annual premium, EUR), own_<LOB> (0/1)
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

LOBS = ["Motor", "Household", "Health", "Life", "Work"]
LOB_LABEL = {
    "Motor": "Motor",
    "Household": "Household (Multirriscos Habitação)",
    "Health": "Health (Saúde)",
    "Life": "Life (Vida)",
    "Work": "Work Compensation (Acidentes de Trabalho)",
}
REF_YEAR = 2016  # A2Z snapshot year

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _find(df: pd.DataFrame, *cands: str) -> str | None:
    lookup = {_norm(c): c for c in df.columns}
    for c in cands:
        if c in lookup:
            return lookup[c]
    # fallback: substring match
    for c in cands:
        for k, orig in lookup.items():
            if c in k:
                return orig
    return None


def _decode(x):
    return x.decode("latin-1") if isinstance(x, bytes) else x


def find_raw_file() -> Path | None:
    for d in (RAW_DIR, RAW_DIR.parent.parent):  # data/raw/ or repo root
        if not d.exists():
            continue
        for pat in ("*.sas7bdat", "*.csv", "*.xlsx"):
            files = sorted(d.glob(pat))
            if files:
                return files[0]
    return None


def load_a2z(path: Path) -> pd.DataFrame:
    if path.suffix == ".sas7bdat":
        df = pd.read_sas(path, encoding="latin-1")
    elif path.suffix == ".xlsx":
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)
    df = df.apply(lambda s: s.map(_decode) if s.dtype == object else s)

    c = {
        "id": _find(df, "custid", "customeridentity", "id"),
        "birth": _find(df, "birthyear", "brthyear", "birthday"),
        "first": _find(df, "firstpolyear", "firstpolicyyear", "firstpolicy"),
        "educ": _find(df, "educdeg", "educationaldegree", "education"),
        "salary": _find(df, "monthsal", "grossmonthlysalary", "salary"),
        "area": _find(df, "geolivarea", "geographiclivingarea", "livingarea"),
        "children": _find(df, "children", "haschildren"),
    }
    for lob, cands in {
        "Motor": ("premmotor", "motor"),
        "Household": ("premhousehold", "household"),
        "Health": ("premhealth", "health"),
        "Life": ("premlife", "life"),
        "Work": ("premwork", "workcompensation", "work"),
    }.items():
        c[lob] = _find(df, *cands)
    missing = [k for k, v in c.items() if v is None and k != "id"]
    if missing:
        raise ValueError(f"Columns not found in {path.name}: {missing}. Found: {list(df.columns)}")

    out = pd.DataFrame()
    out["cust_id"] = df[c["id"]].astype(int) if c["id"] else np.arange(len(df)) + 1
    birth = pd.to_numeric(df[c["birth"]], errors="coerce")
    first = pd.to_numeric(df[c["first"]], errors="coerce")
    out["age"] = REF_YEAR - birth
    out["tenure"] = REF_YEAR - first
    out["educ"] = df[c["educ"]].astype(str).str.extract(r"(\d)")[0].astype(float)
    out["salary"] = pd.to_numeric(df[c["salary"]], errors="coerce")
    out["area"] = pd.to_numeric(df[c["area"]], errors="coerce")
    out["children"] = pd.to_numeric(df[c["children"]], errors="coerce")
    for lob in LOBS:
        p = pd.to_numeric(df[c[lob]], errors="coerce").fillna(0.0)
        out[f"prem_{lob}"] = p.clip(lower=0)  # negative = reversal -> no active premium

    # cleaning (A2Z has known data-entry errors)
    ok = (
        out["age"].between(18, 100)
        & out["tenure"].between(0, 80)
        # NOTE: ~4.7k rows have first policy year before age 16 / before birth (known A2Z
        # data-entry issue). We keep them; tenure is just a noisy feature there.
        & out["salary"].between(300, 30000)
        & out["educ"].between(1, 4)
        & out["area"].between(1, 4)
        & out["children"].isin([0, 1])
    )
    out = out[ok].reset_index(drop=True)
    for col in ["age", "tenure", "educ", "area", "children"]:
        out[col] = out[col].astype(int)
    for lob in LOBS:
        out[f"own_{lob}"] = (out[f"prem_{lob}"] >= ownership_threshold(out, lob)).astype(int)
    return out


# In A2Z almost every customer has a premium > 0 in every line, often only a
# few euros (adjustments, riders). A policy only counts as "held" above a
# realistic minimum annual premium (EUR). Documented in README / pitch.
MIN_PREMIUM = {"Motor": 150, "Household": 100, "Health": 120, "Life": 30, "Work": 30}


def ownership_threshold(df: pd.DataFrame, lob: str) -> float:
    return float(MIN_PREMIUM[lob])


def synthetic(n: int = 10000, seed: int = 7) -> pd.DataFrame:
    """Synthetic customers with A2Z-like schema and plausible co-ownership
    structure. ONLY for development until the real file is in data/raw/."""
    rng = np.random.default_rng(seed)
    sig = lambda z: 1 / (1 + np.exp(-z))
    age = rng.integers(19, 82, n)
    tenure = np.minimum(rng.integers(0, 35, n), age - 18)
    educ = rng.choice([1, 2, 3, 4], n, p=[0.1, 0.35, 0.45, 0.1])
    salary = np.round(np.exp(rng.normal(7.45 + 0.15 * educ + 0.004 * np.minimum(age, 60), 0.3)))
    area = rng.choice([1, 2, 3, 4], n, p=[0.3, 0.1, 0.2, 0.4])
    children = (rng.random(n) < np.where((age > 28) & (age < 58), 0.7, 0.25)).astype(int)
    a = (age - 45) / 15
    t = (tenure - 12) / 8
    s = (np.log(salary) - 8) / 0.4

    motor = rng.random(n) < sig(1.6 - 0.6 * a**2 + 0.3 * (area == 4) + 0.2 * s)
    house = rng.random(n) < sig(-0.6 + 0.6 * a + 0.5 * s + 0.6 * motor + 0.4 * t + 0.3 * children)
    health = rng.random(n) < sig(-0.9 + 0.7 * s + 0.6 * children + 0.5 * house + 0.2 * (educ - 2))
    life = rng.random(n) < sig(-1.6 + 1.1 * children + 0.5 * house + 0.4 * health + 0.3 * s - 0.4 * a**2)
    work = rng.random(n) < sig(-1.8 + 0.6 * motor + 0.3 * t - 0.5 * (a > 1.2) + 0.3 * (area != 1))
    owns = {"Motor": motor, "Household": house, "Health": health, "Life": life, "Work": work}
    med = {"Motor": 300, "Household": 210, "Health": 170, "Life": 45, "Work": 45}

    df = pd.DataFrame({
        "cust_id": np.arange(1, n + 1), "age": age, "tenure": tenure, "educ": educ,
        "salary": salary, "area": area, "children": children,
    })
    for lob in LOBS:
        prem = np.exp(rng.normal(np.log(med[lob]), 0.35, n))
        df[f"prem_{lob}"] = np.where(owns[lob], np.round(prem, 2), 0.0)
        df[f"own_{lob}"] = owns[lob].astype(int)
    return df


def load() -> tuple[pd.DataFrame, dict]:
    raw = find_raw_file()
    if raw is not None:
        df = load_a2z(raw)
        meta = {"source": "A2Z Insurance (Portuguese insurer, 2016)", "file": raw.name, "synthetic": False}
    else:
        df = synthetic()
        meta = {"source": "SYNTHETIC development data (same schema as A2Z)", "file": None, "synthetic": True}
    meta["n_customers"] = int(len(df))
    meta["ownership_rate"] = {lob: round(float(df[f"own_{lob}"].mean()), 3) for lob in LOBS}
    meta["products_per_customer"] = round(float(df[[f"own_{l}" for l in LOBS]].sum(axis=1).mean()), 2)
    return df, meta

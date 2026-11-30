"""Broker rules for the Portuguese market. These use CRM fields a broker knows
but the training data does not have (mortgage, self-employment, home ownership).
They are shown separately from the ML score so the broker sees what is learned
and what is expert knowledge.

Combined score = 1 - (1 - ml_prob) * (1 - rule_strength)
"""
from __future__ import annotations

NEVER_SUGGESTED = ["Motor"]  # also left out of the backtest

RULES = [
    {
        "id": "mortgage_life", "lob": "Life", "strength": 0.5,
        "when": lambda c: c["has_mortgage"],
        "text": "Has a mortgage (crédito habitação): banks normally require life cover",
    },
    {
        "id": "mortgage_household", "lob": "Household", "strength": 0.5,
        "when": lambda c: c["has_mortgage"],
        "text": "Has a mortgage: banks normally require multirriscos habitação",
    },
    {
        "id": "self_employed_work", "lob": "Work", "strength": 0.6,
        "when": lambda c: c["self_employed"],
        "text": "Self-employed: acidentes de trabalho cover is mandatory for trabalhadores independentes",
    },
    {
        "id": "children_life", "lob": "Life", "strength": 0.3,
        "when": lambda c: c["children"] == 1,
        "text": "Dependants: protect family income",
    },
    {
        "id": "homeowner_household", "lob": "Household", "strength": 0.4,
        "when": lambda c: c["owns_home"],
        "text": "Owns their home without home insurance on file",
    },
]


def apply_rules(client: dict, lob: str) -> tuple[float, list[str]]:
    keep, texts = 1.0, []
    for r in RULES:
        if r["lob"] == lob and r["when"](client):
            keep *= 1 - r["strength"]
            texts.append(r["text"])
    return 1 - keep, texts


def applicable(client: dict, lob: str) -> bool:
    """Lines we never suggest, whatever the model says."""
    if lob in NEVER_SUGGESTED:
        return False
    # employees are insured through their employer; only the self-employed buy this themselves
    return lob != "Work" or client["self_employed"]


def suggest_level(score: float, profile_fits: bool, has_rule: bool, sellable: bool) -> int:
    """Fit on a 1-5 scale as shown to the broker; 0 = do not suggest this line at all."""
    if score < 0.5 or not (profile_fits or has_rule) or not sellable:
        return 0
    return 5 if score >= 0.8 else 4 if score >= 0.65 else 3


if __name__ == "__main__":  # python3 -m src.rules
    assert not applicable({"self_employed": True}, "Motor")
    assert applicable({"self_employed": True}, "Work") and not applicable({"self_employed": False}, "Work")
    assert applicable({"self_employed": False}, "Health")
    assert suggest_level(0.88, True, False, True) == 5
    assert suggest_level(0.56, False, False, True) == 0  # all drivers negative, no rule
    assert suggest_level(0.66, False, True, True) == 4  # broker rule carries it
    assert suggest_level(0.40, True, True, True) == 0
    assert suggest_level(0.88, True, False, False) == 0  # no product accepts the client
    print("ok")

# CLAUDE.md – hackathon_ml (Cross-Sell Copilot)

Hackathon demo: next-best-policy recommendations for insurance brokers (Portuguese market),
meant to plug into Frank's broker dashboard (client table → click → iframe with upsell potential).

- Run: `python3 build.py && python3 server.py` (port 8000). Only pandas + numpy. No sklearn, so keep it that way.
- Data: `a2z_insurance.sas7bdat` (A2Z, Portuguese insurer, 2016). Ownership = premium ≥ MIN_PREMIUM (src/data.py).
- Never use CustMonVal / ClaimsRate as features (leakage).
- Demo client names and CRM fields (mortgage, self-employed, home owner) are fictional; profiles come from the held-out test set.
- The pitch numbers are a hide-one backtest (Hit@1/2), not real conversion rates. Say so.
- UI language: English. `app/customer.html?id=<id>` must stay embeddable as an iframe.

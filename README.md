# Crosspilot for insurance brokers (hackathon demo)

Recommends the next policy for each client of an insurance broker (Portuguese
market), explains why, and shows which insurer offers it. Clients get as many
suggestions as make sense: several, one or none.

**Why it matters:** 50 policies on 5 clients are worth more than 50 policies on
50 clients. Every additional policy deepens the relationship and makes the
client less likely to leave (lock-in). Brokers usually don't know *which*
client to approach with *which* product.

## Run

```bash
python3 build.py     # train + backtest + export app/data/*.json  (~5 s)
python3 server.py    # http://localhost:8000
```
Only needs `pandas` and `numpy`. The model is plain-numpy logistic regression.

## Data

`a2z_insurance.sas7bdat` (repo root or `data/raw/`): A2Z Insurance, about 10k
customers of a Portuguese insurer (2016), used in NOVA IMS teaching. Profile:
age, tenure, education, salary, region, children. Annual premiums in five lines:
Motor, Household, Health, Life, Work Compensation.
Without the file, `build.py` falls back to **synthetic** data and the UI shows a warning banner.

**Ownership definition:** in A2Z almost every customer has a premium > 0 in
every line, often only a few euros. A policy counts as *held* above a
realistic minimum annual premium: Motor €150, Household €100, Health €120,
Life €30, Work €30 (`src/data.py: MIN_PREMIUM`).

Not used as features: `CustMonVal`, `ClaimsRate`. Both are derived from the
premiums, so they would leak the answer.

## Model

* One logistic regression per product line: `P(holds X | profile, other policies held)`.
* Explanations = standardized weight × feature value = push on the log-odds vs. an average client.
* Broker rules for Portugal (mortgage → Vida/Multirriscos, self-employed → Acidentes de Trabalho, …),
  shown separately from the ML score: `score = 1 − (1 − p_ml)(1 − rule_boost)`.

* A line is only suggested if its score is at least 0.5, **and** the profile speaks for it (net push of
  all drivers above the average client) or a broker rule applies, **and** a catalogue product accepts the
  client (if the line has a catalogue). The broker sees a 1-5 fit (3: ≥0.5, 4: ≥0.65, 5: ≥0.8), never the
  probability, because the score is P(holds), not P(buys). Check: `python3 -m src.rules`.

## Product matching

`data/products_pt.json` is a hand-curated catalogue of Portuguese products with joining-age
limits and indicative premiums (sources: DECO Proteste comparison of senior health
insurance, insurer/bank product sheets; every entry links its source). For each
recommendation `src/products.py` excludes products the client is too old/young for
(with the reason) and ranks the rest: senior products first for 55+, then cheapest.
Motor is never suggested, and Work only to the self-employed (employees are insured through their
employer): `src/rules.py: applicable`. Products without a price are listed alphabetically by insurer. In production this is the
broker's own partner catalogue. Prices are indicative. Check them before quoting.

## UI and profile edits

Crosspilot uses the look of [Sailboat UI](https://sailboatui.com) (MIT) as plain CSS, without Tailwind or Alpine.
Insurers unfold into hard facts (`app/checks.js`): met, not met, open. Logos in `app/logos` belong to the insurers.
Profiles can be edited. Some demo CRM fields are deliberately unknown and highlighted when an answer could improve a
recommendation. `src/recommend.py` recalculates after every edit (edits: `data/profiles.jsonl`). The committed
`data/model.json` was recovered from the exported explanations (within 0.1 percentage points); `build.py` writes exact values.

## Evaluation (hide-one backtest)

25 % of clients are held out. For each of them one held policy is hidden, and the
model must rank it among all products the client (apparently) doesn't hold. Motor is left
out, because the app never suggests it (it stays visible as part of the portfolio).
Hit@1 / Hit@2 are reported against these baselines: random and "most popular product".
Clients holding all 4 other lines are excluded (after hiding one, only one candidate would be left).
Learning curve: hit@1 vs. number of training clients.

The results are in the dashboard under `http://localhost:8000/#model` (hidden from brokers).

What this does **not** show: real conversion. "I will try" unfolds three short talking points
for the client (`app/points.js`, hand-written, untested on real calls) and logs the result: worked, didn't work or
new reminder (callback or contract end), plus a note (`/api/feedback`, `data/feedback.jsonl`).

## Structure

```
build.py            train, backtest, export JSON for the UI
server.py           stdlib web server + /api/feedback
pitch_numbers.py    prints pitch numbers that are not in the UI (lift, 20 splits, value per policy count)
src/data.py         A2Z loader, cleaning, ownership definition, synthetic fallback
src/model.py        numpy logistic regression, explanations
src/rules.py        Portuguese broker rules
src/backtest.py     hide-one evaluation + learning curve
app/index.html      broker dashboard (client table; model performance tab with #model)
app/calendar.js     month view of the reminders ("Calendar" tab)
src/recommend.py    recommendations for one client (build and server)
app/customer.html   client widget (embeddable as iframe): suggestions, insurers, why
```

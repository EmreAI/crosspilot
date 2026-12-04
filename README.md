# Crosspilot

Recommends the next insurance policy for each client of a Portuguese insurance broker, explains why, and names the insurer that offers it. Built to sit inside FRANK's broker dashboard as an iframe.

**Live demo:** <https://crosspilot-demo-brown.vercel.app/> · **Pitch video (2 min):** <https://emreayalp.com/projects/frank-crosspilot/> · **Backtest tab:** <https://crosspilot-demo-brown.vercel.app/#model>

![The broker dashboard: 60 clients sorted by yearly upsell potential, with the policies each client is missing](docs/screenshots/dashboard.png)

## What it does

A broker's goal is to sell as many policies as possible, and the next sale is usually already in the client list. Crosspilot reads a client's profile (age, income, region, children) and the policies they already hold, then ranks what is missing. For every suggestion the broker sees:

- a 1-5 fit (never the raw probability: the model predicts P(holds), not P(buys)),
- the reasons, with model drivers and Portuguese broker rules shown separately,
- a concrete product the client can actually join: filtered by joining-age limits, ranked for the client's age and by price, with the insurer's logo and a link to the source,
- the hard facts that still need checking, such as a medical questionnaire or a price quote.

Clients get as many suggestions as make sense: several, one, or none. The broker can accept, mark it sold or not sold, or set a reminder, and each decision is appended to `data/feedback.jsonl` as the training signal for a next model version.

![Clicking a client opens the widget in a panel: current cover, fit per missing policy, eligible products per insurer, and one button to log the outcome](docs/screenshots/embed.png)

## Why cross-selling

50 policies on 5 clients are worth more than 50 policies on 50 clients. Each extra policy deepens the relationship and makes the client less likely to leave. Brokers usually do not know which client to approach with which product, and FRANK's upselling view is static. Crosspilot turns it into an ordered list of calls to make.

## How it works

```
 client data                 per-LOB model
 (age, income, region,   ┌──────────────────┐
  children, portfolio)──►│ logistic         │──► P(holds each LOB)
                         │ regression × 5   │
 broker rules            └──────────────────┘
 (mortgage, self-        ┌──────────────────┐
  employed, home owner)─►│ rule boost       │──► score = 1 − (1−p)(1−rule)
  not in training data   └──────────────────┘
                                                        │
 product catalogue                                     ▼
 (joining-age limits,  ┌──────────────────┐   filter out products the
  indicative prices)──►│ match + rank     │──► client can't join, then
                       └──────────────────┘   rank by age and price
                                                        │
                                                        ▼
                                              broker sees 1-5 fit,
                                              reasons, product, price
```

- One plain-numpy logistic regression per line of business (Motor, Household, Health, Life, Work), fitted with IRLS/Newton steps. No sklearn.
- A line is only suggested if its score is at least 0.5, the profile speaks for it (net push of all drivers above an average client) or a broker rule applies, and a catalogue product accepts the client.
- Explanations are standardized weight × feature value: the feature's push on the log-odds relative to an average client.
- Broker rules for Portugal (mortgage → life and home cover, self-employed → work accident, children → life, home owner → household) are shown separately from the model score.
- `CustMonVal` and `ClaimsRate` are never features; both are derived from the premiums, so they would leak the answer.
- Motor is never suggested, and Work only to the self-employed, because employees are covered through their employer.

`data/products_pt.json` holds 29 products (15 health, 6 life, 5 household, 3 work accident) with joining-age limits, indicative annual prices at 60 and 70 where the source publishes them, and a source link for each. In production this would be the broker's own partner catalogue; the prices here are indicative and checked against the linked source before quoting.

## Backtest

A hide-one backtest: for every held-out client, one policy they really hold is hidden, and the model must rank it first among all policies the client (apparently) does not hold. Motor is excluded because the app never suggests it. Hit@1 = the hidden policy is the top recommendation.

| Model | Hit@1 | Hit@2 |
| --- | --- | --- |
| Random guess | 38.7 % | 77.4 % |
| Best-seller rule (most popular product) | 63.8 % | 92.9 % |
| ML on demographics only | 64.3 % | 92.5 % |
| ML on demographics + current portfolio | **65.4 %** | **93.0 %** |

7,563 clients for training, 1,597 test cases. The full model beats the best-seller rule by 1.6 points and demographics alone by 1.1 points.

Learning curve (Hit@1 against training size): the full model first beats the best-seller rule somewhere between 250 and 500 clients (62.8 % at 250, 64.5 % at 500), then levels off around 65 % at 1,000 clients. More rows alone do not raise it. That is the argument for FRANK: one agency's book is small; its network's is not.

`pitch_numbers.py` prints the numbers used in the pitch that are not in the UI: the same backtest over 20 random splits, the lift (share of real holders among the highest-scoring 20 % of clients; for Life, 81 % vs 45 % overall, a 1.8× lift), and the demo book's premium and score-weighted potential. It needs the real dataset.

**These are not conversion rates.** The backtest measures whether the model can find a policy the client actually holds, not whether a suggestion leads to a sale.

![The model tab, hidden from brokers: backtest against the best-seller rule, learning curve, and the strongest signals per product](docs/screenshots/model.png)

## Tech stack

Python 3 (standard library + `pandas` + `numpy`) and vanilla JavaScript and CSS (look based on [Sailboat UI](https://sailboatui.com), MIT). No sklearn, no frontend build step, no framework. The demo server is `http.server` from the standard library.

## Run locally

```bash
pip install -r requirements.txt   # once: pandas + numpy
python3 build.py    # train + backtest + export app/data/*.json (about 2 s)
python3 server.py   # http://localhost:8000
```

Two commands after the dependencies are installed. The committed exports mean `python3 server.py` alone also runs, using the A2Z-derived data from the hackathon run.

- <http://localhost:8000/> — the broker dashboard (client table, filters, sort, calendar).
- <http://localhost:8000/customer.html?id=4836> — the client widget on its own, embeddable as an iframe.
- <http://localhost:8000/#model> — the backtest and model tab (hidden from brokers in the UI).

To put the widget inside another dashboard, point an iframe at it:

```html
<iframe src="https://crosspilot-demo-brown.vercel.app/customer.html?id=4836"
        width="640" height="900" title="Crosspilot recommendations"></iframe>
```

Without `a2z_insurance.sas7bdat` in `data/raw/` (or the repo root), `build.py` falls back to synthetic data with the same schema and the UI shows a yellow "Synthetic data" banner. The synthetic numbers are for development only. Running `build.py` without the real file replaces the committed exports in `app/data/` and `data/model.json`; `git restore app/data data/model.json` brings them back.

## Tests

```bash
python3 -m src.rules    # broker rules, applicability and the 1-5 fit logic; prints ok
```

That is the only test suite right now. There is no automated test for the model, the backtest or the server.

## Data and licence

The model is trained on the A2Z Insurance dataset: about 10,000 customers of a Portuguese insurer (2016), used in NOVA IMS teaching. **The dataset is not in this repository.** The team could not confirm that it may be redistributed, so it is gitignored (`*.sas7bdat`, `data/raw/`).

- The committed `app/data/meta.json`, `app/data/clients.json` and `data/model.json` were produced from the A2Z dataset during the hackathon, and the backtest numbers above come from that run.
- To reproduce them, place `a2z_insurance.sas7bdat` in `data/raw/` and rerun `build.py`.
- The demo client names and the CRM fields (mortgage, self-employment, home ownership) are fictional. The profiles come from the held-out test set; the CRM fields are generated because the dataset has none, and are labelled as demo data in `build.py`.

Check the dataset's terms before publishing anything derived from it.

## Deploy

The live demo is a static copy of `app/` plus a serverless function that recalculates recommendations after a profile edit. The setup is in `deploy/vercel/`:

```bash
bash deploy/vercel/build.sh            # assembles deploy/vercel/crosspilot-demo/
cd deploy/vercel/crosspilot-demo && npx vercel deploy --prod
```

`shim.js` keeps feedback and profile edits in the browser's localStorage, because serverless functions cannot hold the file state the local server keeps.

## Project status

Working demo, built in about two hours on the last evening of the FRANK insurance hackathon (Lisbon, 30 Nov 2026). Honest limits:

- The backtest shows the model can find held policies, not that it converts them. A pilot with real broker decisions is the next test.
- The catalogue has no Motor products (Motor is never suggested). Health and Life are the most detailed; Household and Work have a few products each.
- The "I will try" talking points are hand-written drafts, untested on real calls.
- Feedback is logged locally (`data/feedback.jsonl`); there is no training loop on it yet.
- Profile edits are stored in JSON lines; there is no authentication, so run it locally or behind the host's access control.

## Team

Built at the FRANK insurance hackathon (Lisbon, 30 Nov 2026) by Félix Lick, Emre Ayalp and Karl Frederik Feldmann. This tool was built by Félix and Emre after the team pivoted from the claims-intake app (see the case study, part 2).

**My part (Emre):** the broker dashboard and the client widget: the redesign with filters, sorting, insurer facts and editable profiles, the talking points, the result buttons ("worked / didn't work / reminder"), the reminder calendar, and the insurer fact checks. Félix built the model, the backtest, the data loading and synthetic fallback, the product catalogue and matching, and the broker rules.

## License

MIT, see `LICENSE`. Copyright Félix Lick, Emre Ayalp and Karl Frederik Feldmann.

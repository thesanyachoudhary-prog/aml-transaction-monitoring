# AML Transaction Monitoring System

A portfolio-ready prototype of a bank-style **Anti-Money-Laundering (AML) Transaction Monitoring** tool, built in Python and deployed as an interactive Streamlit web app.

The system ingests a batch of transactions, runs a rule-based detection engine inspired by real AML typologies, assigns a weighted risk score per transaction, and surfaces suspicious activity through an analyst-friendly dashboard.

> Built as a hands-on demonstration of how rule-based AML monitoring is wired together in production banking environments — simplified for clarity and reproducibility.

---

## Features

- **Rule-based detection engine** covering five common AML typologies:
  - Structuring (clusters of transactions just under the USD 10,000 CTR threshold)
  - Rapid in-and-out movement of funds (pass-through / layering)
  - High-risk country exposure (FATF high-risk and sanctioned jurisdictions)
  - Unusual volume spikes vs the customer's own baseline
  - High-risk customer profile (PEP combined with High customer risk rating)
- **Weighted risk scoring model** that aggregates red flags into a single score (0-100+) and classifies each transaction as Clean / Low / Medium / High.
- **Streamlit dashboard** with CSV upload, KPI cards, risk-distribution and country-exposure charts, filterable flagged-transactions table, and CSV export of full screening results.
- **Realistic synthetic dataset** (~850 transactions across 60 customers) with deliberately injected suspicious patterns so the engine has something meaningful to find out of the box.
- **Modular, tunable code** — all thresholds and weights live at the top of `aml_engine.py`.

---

## Project structure

```
.
├── main.py                    # Streamlit web app
├── aml_engine.py              # Rule engine + risk scoring (pure pandas)
├── generate_sample_data.py    # Synthetic data generator
├── sample_transactions.csv    # 850+ row sample dataset (regenerable)
├── requirements.txt           # Python dependencies
├── .gitignore
└── README.md
```

---

## Detection rules and scoring

| Rule | What it looks for | Weight |
|---|---|---|
| Structuring | Three or more transactions between USD 9,000 and 9,999 by the same customer within a 7-day rolling window | 30 |
| Rapid movement | Deposit followed by a withdrawal/transfer of within ±15% of the inbound amount inside 72 hours | 25 |
| High-risk country | Either side of the transaction touches an FATF high-risk or sanctioned jurisdiction | 20 |
| Volume spike | Customer's daily volume reaches at least 3× their median daily volume (with a minimum baseline) | 15 |
| High-risk profile | Customer is a PEP **and** rated High risk | 25 |
| PEP high-amount | Customer is a PEP and the transaction is at least USD 5,000 | 10 |

Risk classification: **Clean** = 0, **Low** = 1-29, **Medium** = 30-59, **High** ≥ 60.

All thresholds and weights are configurable at the top of `aml_engine.py`.

---

## Required CSV schema

The screening engine expects the following columns:

```
TransactionID, CustomerID, Date, Amount, TransactionType,
Country, CounterpartyCountry, CustomerRiskLevel, PEPStatus
```

- `Date` — any pandas-parseable datetime (e.g. `YYYY-MM-DD HH:MM:SS`)
- `TransactionType` — `deposit`, `withdrawal`, or `transfer`
- `CustomerRiskLevel` — `Low`, `Medium`, or `High`
- `PEPStatus` — `Yes` or `No`

A working example is provided in `sample_transactions.csv`.

---

## Run locally

```bash
git clone https://github.com/<your-username>/aml-transaction-monitoring.git
cd aml-transaction-monitoring

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run main.py
```

The app will open at <http://localhost:8501>. Upload your own CSV or click **Use sample dataset** to try it with the bundled data.

To regenerate the sample dataset:

```bash
python generate_sample_data.py
```

---

## Deploy to Streamlit Community Cloud

1. Push this repository to GitHub (public or private — Streamlit Cloud supports both for personal accounts).
2. Go to <https://share.streamlit.io> and sign in with GitHub.
3. Click **New app** and select your repository, branch (`main`), and main file (`main.py`).
4. Click **Deploy**. Streamlit will install `requirements.txt` and start the app — typically live in 1–2 minutes.
5. Streamlit gives you a public URL like `https://<your-app>.streamlit.app` — paste that into your CV / LinkedIn / portfolio.

No secrets are required since the app uses only the uploaded CSV or the bundled sample.

---

## Screenshots (suggested)

When you run the app and capture screenshots for your portfolio, the dashboard naturally surfaces four views worth showing:

1. **Landing screen** — file uploader, sidebar with rule descriptions, "Use sample dataset" button.
2. **KPI strip** — total transactions, flagged count, high-risk count, total dollars flagged, immediately after running screening.
3. **Charts row** — risk-distribution bar chart (Clean / Low / Medium / High) alongside the top-counterparty-country exposure chart.
4. **Flagged transactions table** — sortable, filterable table with risk score, risk category, and human-readable flag descriptions per transaction.

Save them as `docs/screenshot_*.png` and embed them here once captured.

---

## Limitations and next steps

This is a prototype. In a real bank-grade system you would also expect:

- Customer- and account-level aggregation rules (cumulative flow, network analysis).
- Alert triage workflow with case management and SAR filing audit trail.
- Sanctions list screening (OFAC, UN, EU consolidated) on names and counterparties.
- ML-based anomaly detection layered on top of the rules.
- Backtesting framework with labelled alerts and analyst feedback.

The code is structured so each rule is its own pure function over a DataFrame — extending the engine is straightforward.

---

## Disclaimer

This project is for educational and portfolio purposes only. It is **not** intended for production AML decisioning and should not be relied on for regulatory compliance.

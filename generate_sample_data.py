"""
Generate a realistic synthetic AML dataset.

The script intentionally injects suspicious patterns (structuring, rapid
in-and-out movement, high-risk-country flows, volume spikes) so that the
rule engine has something to find when run against the sample CSV.
"""

import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

NUM_CUSTOMERS = 60
NUM_BASE_TRANSACTIONS = 800

LOW_RISK_COUNTRIES = [
    "United States", "United Kingdom", "Germany", "France", "Canada",
    "Japan", "Australia", "Netherlands", "Sweden", "Singapore",
]
MEDIUM_RISK_COUNTRIES = [
    "UAE", "Turkey", "Brazil", "India", "South Africa", "Mexico",
]
HIGH_RISK_COUNTRIES = [
    "Iran", "North Korea", "Myanmar", "Syria", "Cayman Islands",
    "Panama", "British Virgin Islands", "Russia", "Belarus",
]

TRANSACTION_TYPES = ["deposit", "withdrawal", "transfer"]
RISK_LEVELS = ["Low", "Medium", "High"]


def build_customers():
    customers = []
    for i in range(NUM_CUSTOMERS):
        cid = f"CUST{1000 + i:04d}"
        risk = np.random.choice(RISK_LEVELS, p=[0.70, 0.22, 0.08])
        pep = "Yes" if (risk == "High" and random.random() < 0.4) or random.random() < 0.04 else "No"
        home_pool = LOW_RISK_COUNTRIES + MEDIUM_RISK_COUNTRIES
        weights = [0.07] * len(LOW_RISK_COUNTRIES) + [0.05] * len(MEDIUM_RISK_COUNTRIES)
        weights = np.array(weights) / sum(weights)
        home = np.random.choice(home_pool, p=weights)
        customers.append({
            "CustomerID": cid,
            "RiskLevel": risk,
            "PEP": pep,
            "HomeCountry": home,
        })
    return customers


def build_transactions(customers, start_date):
    rows = []
    txn_id = 1

    # Baseline activity per customer
    for c in customers:
        n = max(2, int(np.random.normal(13, 5)))
        for _ in range(n):
            d = start_date + timedelta(
                days=random.randint(0, 180),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            amount = round(min(np.random.lognormal(mean=7, sigma=1.2), 50_000), 2)

            r = random.random()
            if r < 0.10:
                cp = random.choice(HIGH_RISK_COUNTRIES)
            elif r < 0.35:
                cp = random.choice(MEDIUM_RISK_COUNTRIES)
            else:
                cp = random.choice(LOW_RISK_COUNTRIES)

            rows.append({
                "TransactionID": f"TXN{txn_id:06d}",
                "CustomerID": c["CustomerID"],
                "Date": d,
                "Amount": amount,
                "TransactionType": random.choice(TRANSACTION_TYPES),
                "Country": c["HomeCountry"],
                "CounterpartyCountry": cp,
                "CustomerRiskLevel": c["RiskLevel"],
                "PEPStatus": c["PEP"],
            })
            txn_id += 1

    # Inject structuring patterns for ~5 customers
    for sc in random.sample(customers, 5):
        base = start_date + timedelta(days=random.randint(20, 150))
        for j in range(random.randint(3, 6)):
            rows.append({
                "TransactionID": f"TXN{txn_id:06d}",
                "CustomerID": sc["CustomerID"],
                "Date": base + timedelta(days=j, hours=random.randint(8, 18)),
                "Amount": round(random.uniform(9000, 9999), 2),
                "TransactionType": "deposit",
                "Country": sc["HomeCountry"],
                "CounterpartyCountry": sc["HomeCountry"],
                "CustomerRiskLevel": sc["RiskLevel"],
                "PEPStatus": sc["PEP"],
            })
            txn_id += 1

    # Inject rapid in-and-out for ~5 customers
    for rc in random.sample(customers, 5):
        base = start_date + timedelta(days=random.randint(20, 150))
        amount = round(random.uniform(20_000, 80_000), 2)
        rows.append({
            "TransactionID": f"TXN{txn_id:06d}",
            "CustomerID": rc["CustomerID"],
            "Date": base,
            "Amount": amount,
            "TransactionType": "deposit",
            "Country": rc["HomeCountry"],
            "CounterpartyCountry": random.choice(LOW_RISK_COUNTRIES),
            "CustomerRiskLevel": rc["RiskLevel"],
            "PEPStatus": rc["PEP"],
        })
        txn_id += 1
        rows.append({
            "TransactionID": f"TXN{txn_id:06d}",
            "CustomerID": rc["CustomerID"],
            "Date": base + timedelta(hours=random.randint(2, 36)),
            "Amount": round(amount * random.uniform(0.92, 0.99), 2),
            "TransactionType": "transfer",
            "Country": rc["HomeCountry"],
            "CounterpartyCountry": random.choice(HIGH_RISK_COUNTRIES + MEDIUM_RISK_COUNTRIES),
            "CustomerRiskLevel": rc["RiskLevel"],
            "PEPStatus": rc["PEP"],
        })
        txn_id += 1

    # Inject volume-spike days for ~3 customers (one big day each)
    for sc in random.sample(customers, 3):
        spike_day = start_date + timedelta(days=random.randint(20, 150))
        for _ in range(random.randint(4, 6)):
            rows.append({
                "TransactionID": f"TXN{txn_id:06d}",
                "CustomerID": sc["CustomerID"],
                "Date": spike_day + timedelta(hours=random.randint(0, 23)),
                "Amount": round(random.uniform(8_000, 25_000), 2),
                "TransactionType": random.choice(TRANSACTION_TYPES),
                "Country": sc["HomeCountry"],
                "CounterpartyCountry": random.choice(MEDIUM_RISK_COUNTRIES + LOW_RISK_COUNTRIES),
                "CustomerRiskLevel": sc["RiskLevel"],
                "PEPStatus": sc["PEP"],
            })
            txn_id += 1

    return rows


def main(output_path: str = "sample_transactions.csv") -> str:
    customers = build_customers()
    start_date = datetime(2025, 11, 1)
    rows = build_transactions(customers, start_date)

    df = pd.DataFrame(rows).sort_values("Date").reset_index(drop=True)
    df["Date"] = df["Date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df.to_csv(output_path, index=False)
    print(f"Wrote {len(df)} rows to {output_path}")
    return output_path


if __name__ == "__main__":
    main()

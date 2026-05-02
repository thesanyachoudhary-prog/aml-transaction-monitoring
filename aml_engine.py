"""
AML Transaction Monitoring - Rule Engine and Risk Scoring
----------------------------------------------------------
Implements rule-based detection patterns commonly used in bank AML monitoring
systems, plus a weighted risk scoring model.

Rules implemented:
    1. Structuring (smurfing) - clusters of transactions just below the CTR
       reporting threshold (USD 10,000).
    2. Rapid in-and-out movement of funds - deposit followed shortly by an
       outflow of similar amount (pass-through / layering signal).
    3. High-risk country exposure - transactions touching FATF high-risk or
       sanctioned jurisdictions.
    4. Unusual volume spikes - daily transaction volume well above the
       customer's own historical baseline.
    5. High-risk customer profile - PEP status combined with a High customer
       risk rating.
"""

import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# Configuration - can be tuned without changing the code
# ---------------------------------------------------------------------------

HIGH_RISK_COUNTRIES = [
    "Iran", "North Korea", "Myanmar", "Syria",
    "Cayman Islands", "Panama", "British Virgin Islands",
    "Russia", "Belarus",
]

# Currency Transaction Report (CTR) threshold in the US is USD 10,000.
CTR_THRESHOLD = 10_000
STRUCTURING_LOWER = 9_000
STRUCTURING_UPPER = 9_999.99
STRUCTURING_WINDOW_DAYS = 7
STRUCTURING_MIN_COUNT = 3

# Rapid pass-through window
RAPID_MOVEMENT_HOURS = 72
RAPID_MOVEMENT_AMOUNT_TOL = 0.15   # within +/- 15% of the inbound amount

# Volume spike: customer-level daily volume vs their own median
VOLUME_SPIKE_MULTIPLIER = 3.0
VOLUME_SPIKE_MIN_BASELINE = 5_000   # ignore tiny baselines

# Weighted risk score per red flag
WEIGHTS = {
    "structuring":         30,
    "rapid_movement":      25,
    "high_risk_country":   20,
    "volume_spike":        15,
    "high_risk_profile":   25,
    "pep_high_amount":     10,
}

REQUIRED_COLUMNS = [
    "TransactionID", "CustomerID", "Date", "Amount", "TransactionType",
    "Country", "CounterpartyCountry", "CustomerRiskLevel", "PEPStatus",
]


# ---------------------------------------------------------------------------
# Detection rules
# ---------------------------------------------------------------------------

def detect_structuring(df: pd.DataFrame) -> pd.DataFrame:
    """Flag transactions sitting just below the CTR threshold that appear in
    clusters of >= STRUCTURING_MIN_COUNT within a rolling window."""
    df = df.copy()
    df["flag_structuring"] = False

    mask = (df["Amount"] >= STRUCTURING_LOWER) & (df["Amount"] <= STRUCTURING_UPPER)
    candidates = df.loc[mask]

    for _, group in candidates.groupby("CustomerID"):
        group = group.sort_values("Date")
        for idx, row in group.iterrows():
            window_start = row["Date"] - pd.Timedelta(days=STRUCTURING_WINDOW_DAYS)
            window_end = row["Date"] + pd.Timedelta(days=STRUCTURING_WINDOW_DAYS)
            count = (
                (group["Date"] >= window_start) & (group["Date"] <= window_end)
            ).sum()
            if count >= STRUCTURING_MIN_COUNT:
                df.at[idx, "flag_structuring"] = True
    return df


def detect_rapid_movement(df: pd.DataFrame) -> pd.DataFrame:
    """Flag deposit followed by withdrawal/transfer of a similar amount within
    RAPID_MOVEMENT_HOURS - classic pass-through / layering pattern."""
    df = df.copy()
    df["flag_rapid_movement"] = False

    for _, group in df.groupby("CustomerID"):
        group = group.sort_values("Date")
        deposits = group[group["TransactionType"] == "deposit"]
        outflows = group[group["TransactionType"].isin(["withdrawal", "transfer"])]

        for di, drow in deposits.iterrows():
            window_end = drow["Date"] + pd.Timedelta(hours=RAPID_MOVEMENT_HOURS)
            matches = outflows[
                (outflows["Date"] > drow["Date"]) & (outflows["Date"] <= window_end)
            ]
            if drow["Amount"] <= 0:
                continue
            for oi, orow in matches.iterrows():
                diff = abs(orow["Amount"] - drow["Amount"]) / drow["Amount"]
                if diff <= RAPID_MOVEMENT_AMOUNT_TOL:
                    df.at[di, "flag_rapid_movement"] = True
                    df.at[oi, "flag_rapid_movement"] = True
    return df


def detect_high_risk_country(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["flag_high_risk_country"] = (
        df["Country"].isin(HIGH_RISK_COUNTRIES)
        | df["CounterpartyCountry"].isin(HIGH_RISK_COUNTRIES)
    )
    return df


def detect_volume_spike(df: pd.DataFrame) -> pd.DataFrame:
    """Flag any transaction occurring on a day where the customer's total
    volume is >= VOLUME_SPIKE_MULTIPLIER x their median daily volume."""
    df = df.copy()
    df["flag_volume_spike"] = False
    df["_date_only"] = df["Date"].dt.date

    for _, group in df.groupby("CustomerID"):
        daily = group.groupby("_date_only")["Amount"].sum()
        if len(daily) < 2:
            continue
        baseline = max(daily.median(), VOLUME_SPIKE_MIN_BASELINE)
        spike_days = daily[daily >= VOLUME_SPIKE_MULTIPLIER * baseline].index
        spike_idx = group[group["_date_only"].isin(spike_days)].index
        df.loc[spike_idx, "flag_volume_spike"] = True

    return df.drop(columns=["_date_only"])


def detect_high_risk_profile(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["flag_high_risk_profile"] = (
        (df["PEPStatus"] == "Yes") & (df["CustomerRiskLevel"] == "High")
    )
    df["flag_pep_high_amount"] = (
        (df["PEPStatus"] == "Yes") & (df["Amount"] >= 5_000)
    )
    return df


# ---------------------------------------------------------------------------
# Risk scoring and orchestration
# ---------------------------------------------------------------------------

def compute_risk_score(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["RiskScore"] = 0
    for flag, weight in WEIGHTS.items():
        col = f"flag_{flag}"
        if col in df.columns:
            df["RiskScore"] = df["RiskScore"] + df[col].astype(int) * weight

    def classify(score: int) -> str:
        if score >= 60:
            return "High"
        if score >= 30:
            return "Medium"
        if score > 0:
            return "Low"
        return "Clean"

    df["RiskCategory"] = df["RiskScore"].apply(classify)
    return df


def _summarise_flags(row, flag_cols):
    triggered = []
    for c in flag_cols:
        if row[c]:
            triggered.append(c.replace("flag_", "").replace("_", " ").title())
    return ", ".join(triggered)


def run_aml_screening(df: pd.DataFrame) -> pd.DataFrame:
    """End-to-end pipeline: validate input, run all rules, compute risk score."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce")
    df = df.dropna(subset=["Amount"]).reset_index(drop=True)

    df = detect_structuring(df)
    df = detect_rapid_movement(df)
    df = detect_high_risk_country(df)
    df = detect_volume_spike(df)
    df = detect_high_risk_profile(df)
    df = compute_risk_score(df)

    flag_cols = [c for c in df.columns if c.startswith("flag_")]
    df["Flags"] = df.apply(lambda r: _summarise_flags(r, flag_cols), axis=1)
    return df

"""
AML Transaction Monitoring - Streamlit Web App
==============================================
Upload a CSV of transactions, run rule-based AML screening, and explore
flagged activity, risk scores, and country exposure.

Run locally:
    streamlit run main.py
"""

import os

import pandas as pd
import plotly.express as px
import streamlit as st

from aml_engine import REQUIRED_COLUMNS, run_aml_screening

SAMPLE_PATH = "sample_transactions.csv"
RISK_COLOR_MAP = {
    "Clean":  "#4caf50",
    "Low":    "#ffeb3b",
    "Medium": "#ff9800",
    "High":   "#f44336",
}

st.set_page_config(
    page_title="AML Transaction Monitoring",
    page_icon="🛡️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🛡️ AML Monitor")
    st.caption("Rule-based transaction monitoring prototype")
    st.markdown("---")
    st.subheader("Detection rules")
    st.markdown(
        """
- **Structuring** — clusters of transactions just below the
  USD 10,000 CTR threshold.
- **Rapid in-and-out** — deposit followed by an outflow of similar
  size within 72 hours.
- **High-risk country** — flows touching FATF high-risk or sanctioned
  jurisdictions.
- **Volume spike** — daily volume far above the customer's baseline.
- **High-risk profile** — PEP combined with a High customer risk rating.
        """
    )
    st.markdown("---")
    st.subheader("Sample dataset")
    if os.path.exists(SAMPLE_PATH):
        with open(SAMPLE_PATH, "rb") as f:
            st.download_button(
                "Download sample CSV",
                f,
                file_name="sample_transactions.csv",
                mime="text/csv",
            )

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("AML Transaction Monitoring System")
st.write(
    "Upload a transactions CSV (or use the bundled sample), run the AML "
    "screening engine, and review flagged activity, risk scores, and "
    "country exposure."
)

with st.expander("Required CSV columns", expanded=False):
    st.code(", ".join(REQUIRED_COLUMNS), language="text")

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
upload_col, sample_col = st.columns([3, 1])
with upload_col:
    uploaded = st.file_uploader("Upload transaction CSV", type=["csv"])
with sample_col:
    st.write("")
    st.write("")
    if st.button("Use sample dataset", use_container_width=True):
        st.session_state["use_sample"] = True

df_in = None
if uploaded is not None:
    df_in = pd.read_csv(uploaded)
    st.session_state["use_sample"] = False
elif st.session_state.get("use_sample") and os.path.exists(SAMPLE_PATH):
    df_in = pd.read_csv(SAMPLE_PATH)

if df_in is None:
    st.info("Upload a CSV or click **Use sample dataset** to get started.")
    st.stop()

missing = [c for c in REQUIRED_COLUMNS if c not in df_in.columns]
if missing:
    st.error(f"Missing required columns: {missing}")
    st.stop()

st.subheader("Loaded transactions")
st.caption(f"{len(df_in):,} rows")
st.dataframe(df_in.head(20), use_container_width=True)

# ---------------------------------------------------------------------------
# Run screening
# ---------------------------------------------------------------------------
if not st.button("🔍 Run AML Screening", type="primary"):
    st.stop()

with st.spinner("Running AML screening..."):
    results = run_aml_screening(df_in)

st.success(f"Screening complete on {len(results):,} transactions.")

# KPIs
flagged_mask = results["RiskScore"] > 0
high_mask = results["RiskCategory"] == "High"

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total transactions", f"{len(results):,}")
c2.metric("Flagged", f"{flagged_mask.sum():,}")
c3.metric("High risk", f"{high_mask.sum():,}")
c4.metric(
    "Total $ flagged",
    f"${results.loc[flagged_mask, 'Amount'].sum():,.0f}",
)

# Charts
chart_col1, chart_col2 = st.columns(2)
with chart_col1:
    st.subheader("Risk distribution")
    cat_counts = (
        results["RiskCategory"]
        .value_counts()
        .reindex(["Clean", "Low", "Medium", "High"])
        .fillna(0)
        .reset_index()
    )
    cat_counts.columns = ["RiskCategory", "Count"]
    fig = px.bar(
        cat_counts,
        x="RiskCategory",
        y="Count",
        color="RiskCategory",
        color_discrete_map=RISK_COLOR_MAP,
        text="Count",
    )
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with chart_col2:
    st.subheader("Top counterparty country exposure (flagged)")
    flagged = results[flagged_mask]
    if len(flagged):
        country_counts = (
            flagged["CounterpartyCountry"].value_counts().head(10).reset_index()
        )
        country_counts.columns = ["Country", "Flagged Transactions"]
        fig2 = px.bar(
            country_counts,
            x="Country",
            y="Flagged Transactions",
            color="Flagged Transactions",
            color_continuous_scale="Reds",
        )
        fig2.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No flagged transactions found.")

# Flagged table with filtering
st.subheader("Flagged transactions")
filter_col1, filter_col2 = st.columns(2)
with filter_col1:
    cat_filter = st.multiselect(
        "Filter by risk category",
        options=["Low", "Medium", "High"],
        default=["Medium", "High"],
    )
with filter_col2:
    min_score = st.slider("Minimum risk score", 0, 100, 0, step=5)

filtered = results[
    results["RiskCategory"].isin(cat_filter) & (results["RiskScore"] >= min_score)
].sort_values("RiskScore", ascending=False)

display_cols = [
    "TransactionID", "CustomerID", "Date", "Amount", "TransactionType",
    "Country", "CounterpartyCountry", "CustomerRiskLevel", "PEPStatus",
    "RiskScore", "RiskCategory", "Flags",
]
st.dataframe(filtered[display_cols], use_container_width=True, height=420)

st.download_button(
    "Download full screening results (CSV)",
    results.to_csv(index=False).encode("utf-8"),
    file_name="aml_screening_results.csv",
    mime="text/csv",
)

st.caption(
    "Prototype only - not intended for production AML decisioning. "
    "Tune thresholds and rules in `aml_engine.py`."
)

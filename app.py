import streamlit as st
import pandas as pd
import plotly.express as px
import os
import sys

# Add the src directory to the path so we can import our metrics
sys.path.append(os.path.abspath("src"))
import fairness_metrics as fm

# Page configuration
st.set_page_config(page_title="FairCheck SA", page_icon="⚖️", layout="wide")

st.title("⚖️ FairCheck SA")
st.markdown("### An open-source fairness auditor for insurance pricing")
st.markdown("Aligned to South Africa's **Treating Customers Fairly (TCF)** framework.")

# Load data
data_path = "data/synthetic_insurance_pricing.csv"
if not os.path.exists(data_path):
    st.error("Data file not found. Please run `generate_data.py` first.")
    st.stop()

df = pd.read_csv(data_path)

# Generate Report
report = fm.generate_full_report(df)

st.markdown("---")

# 1. Top-level Metrics
col1, col2, col3 = st.columns(3)

with col1:
    st.metric(
        label="Adverse Outcome Ratio (AOR)", 
        value=f"{report['primary_metrics']['adverse_outcome_ratio']:.2f}x",
        delta="FLAGGED" if report['primary_metrics']['verdict'] == "FLAG" else "PASS",
        delta_color="inverse"
    )

with col2:
    st.metric(
        label="Matched-Risk Premium Gap", 
        value=f"{report['commercial_impact']['matched_risk_gap_percentage']}%",
        help="The extra premium paid by Township vs Urban applicants with the same risk score."
    )

with col3:
    st.metric(
        label="Proxy Leakage AOR", 
        value=f"{report['proxy_leakage']['proxy_aor']:.2f}x",
        help="Township vs Urban adverse outcome ratio. Higher = stronger proxy leakage."
    )

# 2. Verdict Alert
if report['primary_metrics']['verdict'] == "FLAG":
    st.error(f"🚨 **FLAGGED:** The pricing model shows significant disparate impact. African applicants are {report['primary_metrics']['adverse_outcome_ratio']:.2f}x more likely to be charged a high premium compared to White applicants.")
elif report['primary_metrics']['verdict'] == "REVIEW":
    st.warning("⚠️ **REVIEW:** The pricing model shows moderate disparate impact.")
else:
    st.success("✅ **PASS:** No significant disparate impact detected.")

# 3. Charts
st.markdown("### Flag Rates by Population Group")
st.markdown("This chart shows the percentage of each group that falls into the top 25% of premiums (the 'adverse outcome').")

# Calculate flag rates for the chart
flag_rates = df.groupby('population_group')['premium_threshold_flag'].mean().reset_index()
flag_rates['premium_threshold_flag'] = flag_rates['premium_threshold_flag'] * 100

fig = px.bar(
    flag_rates, 
    x='population_group', 
    y='premium_threshold_flag',
    color='population_group',
    labels={'population_group': 'Population Group', 'premium_threshold_flag': 'Flag Rate (%)'},
    text_auto='.1f'
)
fig.update_layout(showlegend=False)
st.plotly_chart(fig, use_container_width=True)

st.markdown("---")
st.caption("⚠️ All data in this demonstration is synthetic. This tool is a decision-support aid, not a determination of unlawful discrimination.")
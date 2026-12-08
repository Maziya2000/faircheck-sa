# ⚖️ FairCheck SA

**An open-source fairness auditor for insurance pricing, aligned to South Africa's Treating Customers Fairly (TCF) framework.**

## 📖 The Problem
Algorithmic pricing can reproduce historical disadvantage. In South Africa, where apartheid-era geography still correlates with income and risk, proxy variables (like area type or income band) can carry a discriminatory signal. FSCA's TCF principles require insurers to demonstrate fair treatment of customers, but most lack a lightweight, transparent way to test their pricing for disparate impact.

## 🛠️ What this tool does
This tool acts as a decision-support aid for compliance and pricing teams. By uploading a sample pricing dataset, it computes:
*   **Adverse Outcome Ratio (AOR):** Are protected groups disproportionately charged high premiums?
*   **Proxy Leakage Check:** Does the disparity survive when we exclude race and look only at geography?
*   **Matched-Risk Premium Gap:** How much extra do disadvantaged groups pay for the *exact same* risk score?

## 💻 Tech Stack
*   **Python** (pandas, numpy)
*   **Streamlit** (Web UI)
*   **Plotly** (Data Visualisation)

## 🚀 How to run this locally
1. Clone this repository.
2. Install dependencies: `pip install -r requirements.txt` *(Note to self: we need to make this file)*
3. Generate the synthetic data: `python generate_data.py`
4. Run the app: `streamlit run app.py`

## ⚠️ Disclaimer
All data in this repository is **synthetic** and generated for demonstration. This tool assesses models; it does not accuse any insurer. It is a portfolio project demonstrating data analytics, business analysis, and risk governance concepts.
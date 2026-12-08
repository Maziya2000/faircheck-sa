# Business Requirements Document (BRD)
**Project Name:** FairCheck SA – Insurance Pricing Fairness Auditor  
**Document Status:** Draft for MVP Approval  
**Author:** Mpumelelo Sibeko (Business Analyst)  
**Date:** December 2026

---

## 1. Executive Summary
South Africa’s insurance industry is governed by the FSCA’s Treating Customers Fairly (TCF) framework. However, algorithmic pricing models can inadvertently reproduce historical disadvantages by using proxy variables (such as area type or income band) that strongly correlate with race. 

**FairCheck SA** is an open-source, decision-support tool designed to help compliance officers and pricing managers run a lightweight fairness audit on their pricing models. It does not replace legal or actuarial review; rather, it acts as an early-warning system to flag potential disparate impact before models go live.

## 2. Business Problem
Currently, auditing insurance pricing models for algorithmic bias requires heavy data science involvement. There is a gap for a lightweight, transparent, and easily explainable tool that allows non-technical compliance stakeholders to evaluate pricing data against TCF principles without needing to write code.

## 3. Project Objectives
*   Provide a web-based interface for uploading pricing datasets.
*   Calculate key fairness metrics (Adverse Outcome Ratio, Disparate Impact).
*   Identify "proxy leakage" (e.g., bias flowing through geography rather than race).
*   Output a clear **PASS / REVIEW / FLAG** verdict based on configurable thresholds.
*   Ensure strict POPIA compliance (no data persistence).

## 4. Scope
**In-Scope (MVP):**
*   CSV file ingestion with strict schema validation.
*   Calculation of: Adverse Outcome Ratio (AOR), Favourable-Outcome DIR, and Statistical Parity Difference.
*   Matched-risk premium gap analysis.
*   Visual dashboard (bar charts) displaying flag rates by population group.
*   Exportable audit report.

**Out-of-Scope (Future Phases):**
*   Automated remediation (fixing the models).
*   Live API integration with insurer databases (MVP is file-based).
*   Actuarial survival analysis or claims forecasting.

## 5. Stakeholder Analysis
| Stakeholder | Role | Primary Interest |
| :--- | :--- | :--- |
| **Compliance Officer** | Primary User | Ensuring pricing models align with FSCA TCF principles. Needs clear, exportable reports. |
| **Pricing Manager** | Secondary User | Understanding *why* a model was flagged so they can adjust risk factors. |
| **Data Scientist** | Contributor | Ensuring the mathematical thresholds (e.g., AOR > 1.25) are statistically sound. |
| **Regulator (FSCA)** | External | Proof of fair treatment of customers. |

## 6. Functional Requirements (FR)
*   **FR-01:** The system must accept a CSV dataset containing pricing variables (risk score, premium quoted, demographic data).
*   **FR-02:** The system must calculate the Adverse Outcome Ratio (AOR) of the protected group (e.g., African) vs the reference group (e.g., White) on the adverse outcome (high premium).
*   **FR-03:** The system must execute a Proxy Leakage Check by substituting the protected attribute with a proxy variable (e.g., Township vs Urban).
*   **FR-04:** The system must generate a visual bar chart showing the percentage of each group falling into the high-premium tier.
*   **FR-05:** The system must generate a verdict (PASS/REVIEW/FLAG) based on the AOR result.

## 7. Non-Functional Requirements (NFR)
*   **NFR-01 (Usability):** The interface must be intuitive enough for a non-technical compliance user to navigate without training.
*   **NFR-02 (Performance):** The analysis of a 10,000-row dataset must complete in under 10 seconds.
*   **NFR-03 (Privacy/POPIA):** The application must not persist uploaded data to any server or database. (State must be session-only).
*   **NFR-04 (Explainability):** Every verdict must be traceable to a stated mathematical threshold (e.g., AOR > 1.25).

## 8. Business Rules
*   **BR-01:** An Adverse Outcome Ratio (AOR) greater than **1.25** constitutes a **FLAG** (reciprocal of the four-fifths rule).
*   **BR-02:** An AOR between **1.10 and 1.25** constitutes a **REVIEW**.
*   **BR-03:** Matched-risk premium gaps must be calculated using a window of **±5 risk score points**.
*   **BR-04:** The overall premium flag threshold is set at the **75th percentile (P75)** of the dataset.

## 9. Risks & Mitigations
| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Small group sizes** produce unreliable metrics. | High | System asserts a minimum of 30 rows per group before calculating metrics. |
| **Data misinterpretation** (Users think the tool proves illegal discrimination). | Medium | Prominent disclaimer on the UI and in all exports: "Decision-support aid, not legal determination." |
| **False positives** due to model complexity. | Medium | Tool provides the AOR alongside raw Rand-value premium gaps for human context. |
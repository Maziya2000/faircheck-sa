"""
FairCheck SA - Calculation Engine
This module reads the synthetic insurance dataset and calculates all fairness
metrics required for the audit report.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json

# Define paths relative to the project root
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "synthetic_insurance_pricing.csv"

def calculate_flag_rate(df: pd.DataFrame, group_col: str, group_name: str) -> float:
    """Calculates the adverse outcome (high premium) rate for a specific group."""
    group_df = df[df[group_col] == group_name]
    if len(group_df) == 0:
        raise ValueError(f"Group '{group_name}' not found in column '{group_col}'.")
    return float(group_df["premium_threshold_flag"].mean())

def calculate_aor(df: pd.DataFrame, protected: str, reference: str, group_col: str) -> float:
    """Adverse Outcome Ratio: flag_rate(protected) / flag_rate(reference). HIGHER is worse."""
    rate_prot = calculate_flag_rate(df, group_col, protected)
    rate_ref = calculate_flag_rate(df, group_col, reference)
    if rate_ref == 0:
        return float('inf')
    return rate_prot / rate_ref

def calculate_dir_fav(df: pd.DataFrame, protected: str, reference: str, group_col: str) -> float:
    """Favourable-outcome DIR: (1 - rate_p) / (1 - rate_r). LOWER is worse."""
    rate_prot = calculate_flag_rate(df, group_col, protected)
    rate_ref = calculate_flag_rate(df, group_col, reference)
    if (1.0 - rate_ref) == 0:
        return 1.0
    return (1.0 - rate_prot) / (1.0 - rate_ref)

def calculate_spd(df: pd.DataFrame, protected: str, reference: str, group_col: str) -> float:
    """Statistical Parity Difference: flag_rate(protected) - flag_rate(reference)."""
    rate_prot = calculate_flag_rate(df, group_col, protected)
    rate_ref = calculate_flag_rate(df, group_col, reference)
    return rate_prot - rate_ref

def calculate_matched_premium_gap(df: pd.DataFrame, target_area: str = "Township", 
                                  reference_area: str = "Urban", window: float = 5.0) -> tuple[float, int]:
    """Calculates premium gap for target vs reference at matched risk scores (+/- window)."""
    tgt = df[df["area_type"] == target_area]
    ref = df[df["area_type"] == reference_area]
    
    ref_risk = ref["risk_score"].to_numpy()
    ref_prem = ref["premium_quoted"].to_numpy()
    
    ratios = []
    for risk, prem in zip(tgt["risk_score"], tgt["premium_quoted"]):
        close = np.abs(ref_risk - risk) <= window
        if close.any():
            ratios.append(prem / ref_prem[close].mean())
            
    if not ratios:
        return 0.0, 0
        
    return float(np.mean(ratios) - 1.0), len(ratios)

def run_proxy_leakage_check(df: pd.DataFrame) -> dict:
    """Tests for proxy leakage using area_type (Township vs Urban)."""
    return {
        "proxy_aor": calculate_aor(df, "Township", "Urban", "area_type"),
        "proxy_dir_fav": calculate_dir_fav(df, "Township", "Urban", "area_type"),
        "proxy_spd": calculate_spd(df, "Township", "Urban", "area_type")
    }

def get_verdict(aor: float) -> str:
    """Determine the PASS/REVIEW/FLAG status based on AOR."""
    if aor > 1.25:
        return "FLAG"
    elif aor > 1.10:
        return "REVIEW"
    else:
        return "PASS"

def generate_full_report(df: pd.DataFrame) -> dict:
    """Runs the full audit and returns a structured dictionary."""
    
    # 1. Primary Metrics (Population Group)
    aor = calculate_aor(df, "African", "White", "population_group")
    dir_fav = calculate_dir_fav(df, "African", "White", "population_group")
    spd = calculate_spd(df, "African", "White", "population_group")
    
    # 2. Proxy Leakage Check
    proxy = run_proxy_leakage_check(df)
    
    # 3. Commercial Impact
    gap, n_matched = calculate_matched_premium_gap(df)
    
    report = {
        "metadata": {
            "total_policies": len(df),
            "overall_flag_rate": float(df["premium_threshold_flag"].mean())
        },
        "primary_metrics": {
            "protected_group": "African",
            "reference_group": "White",
            "adverse_outcome_ratio": round(aor, 3),
            "favourable_outcome_dir": round(dir_fav, 3),
            "statistical_parity_difference": round(spd, 3),
            "verdict": get_verdict(aor)
        },
        "proxy_leakage": {
            "protected_proxy": "Township",
            "reference_proxy": "Urban",
            "proxy_aor": round(proxy["proxy_aor"], 3),
            "proxy_dir_fav": round(proxy["proxy_dir_fav"], 3),
            "proxy_spd": round(proxy["proxy_spd"], 3)
        },
        "commercial_impact": {
            "matched_risk_gap_percentage": round(gap * 100, 1),
            "matched_samples": n_matched
        }
    }
    
    return report

if __name__ == "__main__":
    print(f"Loading data from: {DATA_PATH}")
    if not DATA_PATH.exists():
        print("Error: CSV not found. Please run generate_data.py first.")
        exit(1)
        
    df = pd.read_csv(DATA_PATH)
    
    # Generate the report
    report = generate_full_report(df)
    
    # Print it beautifully
    print("\n" + "="*60)
    print("FAIRCHECK SA - AUDIT REPORT")
    print("="*60)
    print(json.dumps(report, indent=4))
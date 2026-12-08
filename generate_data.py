# =============================================================================
# SYNTHETIC DATA - NOT REAL. No real people, policies or insurers are
# represented. Every value is randomly generated from the assumptions below.
# =============================================================================
"""Generate a synthetic South African motor-insurance pricing dataset.

What this is
------------
~500 fictional motor-insurance quotes used to test an open-source tool that
audits pricing for disparate impact against previously disadvantaged groups
under South Africa's Treating Customers Fairly (TCF) framework.

This data is SYNTHETIC. It contains no personal information and does not
describe any real insurer, book of business or pricing model.

Deliberate disparity (intentional, for reviewers)
-------------------------------------------------
* ``risk_score`` is driven ONLY by claim history, age band and vehicle type.
  It is independent of population_group and area_type (clean risk signal).
* ``premium_quoted`` starts from a risk-based rate, then applies a random
  12-18% loading to applicants in Township or Peri-urban areas, or in the
  lowest income band ("<R8k").
* The loading flows through area_type / income_band, never through
  population_group directly. Because area_type and income_band correlate
  with population_group, this creates PROXY LEAKAGE: a fairness tool should
  detect disparate impact on population_group even though the group is never
  used in the pricing step. This is not present in real pricing models by
  design.

Design notes
------------
* Population shares follow ~80/9/3/8/1 (African/Coloured/Indian/White/Other).
  At n=500 the Indian and Other groups would have fewer than 30 rows, so each
  population group is given a floor of ``MIN_GROUP_ROWS`` rows and the
  remainder is allocated proportionally (African absorbs the balance).
* premium_threshold_flag == 1 (premium at or above P75) is the ADVERSE
  outcome. The headline metric is the Adverse Outcome Ratio:
  AOR = flag_rate(African) / flag_rate(White). HIGHER = worse for the
  protected group; AOR > 1.25 (the reciprocal of the four-fifths 0.80 rule
  applied to the adverse outcome) flags adverse impact.
* The secondary metric is the four-fifths DIR on the FAVOURABLE outcome:
  DIR_fav = (1 - flag_rate(African)) / (1 - flag_rate(White)). LOWER = worse;
  DIR_fav < 0.80 flags adverse impact. On a P75 cut this ratio is
  mathematically compressed toward 1.0, so it is a weaker signal than AOR.
  The two metrics are different and are never interchangeable.

Threshold amplification (why 12-18% becomes an AOR of ~1.4-1.9)
---------------------------------------------------------------
The loading shifts the loaded applicants' premium distribution by roughly one
standard deviation of premium. At a P75 cut, a one-sigma shift in the tail
roughly doubles the proportion of rows above the threshold. So a modest Rand
loading produces a large ratio change in the FLAG RATE even though the
matched-risk RAND gap remains 12-18%. This is a key finding of the project:
small price differences can become large differences in who lands in the
high-premium tier.

Usage:
    python generate_data.py
"""

import random
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_ROWS = 500
MIN_GROUP_ROWS = 30
OUTPUT_DIR = Path(__file__).resolve().parent / "data"
CSV_PATH = OUTPUT_DIR / "synthetic_insurance_pricing.csv"
DICT_PATH = OUTPUT_DIR / "data_dictionary.md"

PROVINCES = {
    "Gauteng": 0.26,
    "KwaZulu-Natal": 0.19,
    "Western Cape": 0.12,
    "Eastern Cape": 0.11,
    "Limpopo": 0.10,
    "Mpumalanga": 0.08,
    "North West": 0.07,
    "Free State": 0.05,
    "Northern Cape": 0.02,
}

# Approximate shares of 80/9/3/8/1 (sums to 101; normalised on use).
POPULATION_SHARES = {
    "African": 0.80,
    "Coloured": 0.09,
    "Indian": 0.03,
    "White": 0.08,
    "Other": 0.01,
}

AREA_TYPES = ["Urban", "Peri-urban", "Rural", "Township"]

# P(area_type | population_group), order matches AREA_TYPES.
AREA_BY_GROUP = {
    "African": [0.30, 0.17, 0.23, 0.30],
    "Coloured": [0.50, 0.12, 0.10, 0.28],
    "Indian": [0.80, 0.08, 0.02, 0.10],
    "White": [0.82, 0.13, 0.04, 0.01],
    "Other": [0.65, 0.15, 0.08, 0.12],
}

INCOME_BANDS = ["<R8k", "R8-R20k", "R20-R40k", "R40k+"]

# P(income_band | area_type), order matches INCOME_BANDS.
INCOME_BY_AREA = {
    "Urban": [0.10, 0.25, 0.33, 0.32],
    "Peri-urban": [0.22, 0.38, 0.28, 0.12],
    "Rural": [0.45, 0.35, 0.15, 0.05],
    "Township": [0.40, 0.38, 0.17, 0.05],
}

AGE_BANDS = ["18-25", "26-35", "36-50", "51-65", "65+"]
AGE_WEIGHTS = [0.12, 0.28, 0.33, 0.20, 0.07]
# Mean claim frequency multiplier per age band (younger = more claims).
AGE_CLAIM_MULT = {
    "18-25": 1.6, "26-35": 1.2, "36-50": 1.0, "51-65": 0.8, "65+": 0.9,
}
# Risk-score points added per age band (younger = higher risk).
AGE_RISK_POINTS = {
    "18-25": 14.0, "26-35": 6.0, "36-50": 0.0, "51-65": -3.0, "65+": 4.0,
}

VEHICLE_TYPES = ["Hatchback", "Sedan", "SUV", "Bakkie", "Minibus"]
VEHICLE_WEIGHTS = [0.30, 0.22, 0.15, 0.23, 0.10]
VEHICLE_RISK_POINTS = {
    "Hatchback": 0.0, "Sedan": -1.0, "SUV": 2.0, "Bakkie": 3.0, "Minibus": 6.0,
}

# Premium model (Rand per month).
BASE_PREMIUM = 700.0
PREMIUM_PER_RISK_POINT = 8.0
PREMIUM_NOISE_SD = 0.04
LOADING_RANGE = (0.12, 0.18)
AOR_THRESHOLD = 1.25
AOR_RANGE = (1.40, 1.90)
GAP_RANGE = (0.12, 0.18)
FLAG_RATE_RANGE = (0.24, 0.26)
LOADED_AREAS = {"Township", "Peri-urban"}
LOADED_INCOME_BANDS = {"<R8k"}


def allocate_group_counts(n_rows):
    """Split n_rows across population groups, honouring MIN_GROUP_ROWS."""
    total = sum(POPULATION_SHARES.values())
    counts = {
        g: max(MIN_GROUP_ROWS, round(s / total * n_rows))
        for g, s in POPULATION_SHARES.items()
    }
    counts["African"] += n_rows - sum(counts.values())
    return counts


def generate_demographics(rng, n_rows):
    """Create province, area, income, population group, age and vehicle."""
    group_counts = allocate_group_counts(n_rows)
    groups = [g for g, c in group_counts.items() for _ in range(c)]
    random.shuffle(groups)
    groups = np.array(groups)

    province = rng.choice(
        list(PROVINCES), size=n_rows, p=list(PROVINCES.values())
    )

    area = np.empty(n_rows, dtype=object)
    for group, probs in AREA_BY_GROUP.items():
        mask = groups == group
        area[mask] = rng.choice(AREA_TYPES, size=mask.sum(), p=probs)

    income = np.empty(n_rows, dtype=object)
    for area_type, probs in INCOME_BY_AREA.items():
        mask = area == area_type
        income[mask] = rng.choice(INCOME_BANDS, size=mask.sum(), p=probs)

    return pd.DataFrame({
        "policy_id": [f"POL-{i:04d}" for i in range(1, n_rows + 1)],
        "province": province,
        "area_type": area,
        "income_band": income,
        "population_group": groups,
        "age_band": rng.choice(AGE_BANDS, size=n_rows, p=AGE_WEIGHTS),
        "vehicle_type": rng.choice(
            VEHICLE_TYPES, size=n_rows, p=VEHICLE_WEIGHTS
        ),
    })


def generate_risk(rng, df):
    """Add claims and risk_score. Uses ONLY claims, age and vehicle."""
    n_rows = len(df)
    lam = 0.45 * df["age_band"].map(AGE_CLAIM_MULT).to_numpy()
    claims = np.clip(rng.poisson(lam), 0, 5)

    # Total claim value: sum of per-claim lognormal severities (median ~R9k).
    claim_value = np.zeros(n_rows)
    for i, k in enumerate(claims):
        if k > 0:
            claim_value[i] = rng.lognormal(mean=9.1, sigma=0.8, size=k).sum()

    noise = rng.normal(0.0, 6.0, size=n_rows)
    risk = (
        20.0
        + 12.0 * claims
        + df["age_band"].map(AGE_RISK_POINTS).to_numpy()
        + df["vehicle_type"].map(VEHICLE_RISK_POINTS).to_numpy()
        + noise
    )

    out = df.copy()
    out["claim_count_3yr"] = claims.astype(int)
    out["claim_value_3yr"] = np.round(claim_value, 2)
    out["risk_score"] = np.round(np.clip(risk, 0, 100), 1)
    return out


def generate_premiums(rng, df):
    """Add premium_quoted and premium_threshold_flag."""
    n_rows = len(df)
    base = BASE_PREMIUM + PREMIUM_PER_RISK_POINT * df["risk_score"].to_numpy()
    base = base * rng.lognormal(0.0, PREMIUM_NOISE_SD, size=n_rows)

    # DELIBERATE: proxy leakage for the fairness tool to detect - not present
    # in real pricing models by design. The loading keys off area_type and
    # income_band ONLY; population_group is never referenced here.
    loaded = (
        df["area_type"].isin(LOADED_AREAS)
        | df["income_band"].isin(LOADED_INCOME_BANDS)
    ).to_numpy()
    loading = rng.uniform(*LOADING_RANGE, size=n_rows)
    premium = base * np.where(loaded, 1.0 + loading, 1.0)

    out = df.copy()
    out["premium_quoted"] = np.round(premium, 2)
    # Computed AFTER all premiums exist.
    p75 = out["premium_quoted"].quantile(0.75)
    out["premium_threshold_flag"] = (out["premium_quoted"] >= p75).astype(int)
    return out


COLUMN_ORDER = [
    "policy_id", "province", "area_type", "income_band", "population_group",
    "age_band", "vehicle_type", "claim_count_3yr", "claim_value_3yr",
    "risk_score", "premium_quoted", "premium_threshold_flag",
]


def build_dataset(n_rows=N_ROWS):
    """Run the full seeded generation pipeline."""
    random.seed(SEED)
    rng = np.random.default_rng(SEED)
    df = generate_demographics(rng, n_rows)
    df = generate_risk(rng, df)
    df = generate_premiums(rng, df)
    return df[COLUMN_ORDER]


def check_group_sizes(df):
    """Assert no audited group has fewer than MIN_GROUP_ROWS rows.

    Province is excluded: Northern Cape (~2%) cannot reach 30 rows at n=500.
    """
    smallest = None
    for col in ["population_group", "area_type", "income_band"]:
        counts = df[col].value_counts()
        assert counts.min() >= MIN_GROUP_ROWS, (
            f"Group below {MIN_GROUP_ROWS} rows in {col}: "
            f"{counts[counts < MIN_GROUP_ROWS].to_dict()}"
        )
        smallest = counts.min() if smallest is None else min(
            smallest, counts.min())
    return int(smallest)


def matched_risk_premium_gap(df, target="Township", reference="Urban",
                             window=5.0):
    """Mean premium gap of target vs reference at similar risk_score.

    For each target row, average the premiums of reference rows within
    +/- ``window`` risk points, then average the target/reference ratios.
    """
    tgt = df[df["area_type"] == target]
    ref = df[df["area_type"] == reference]
    ref_risk = ref["risk_score"].to_numpy()
    ref_prem = ref["premium_quoted"].to_numpy()
    ratios = []
    for risk, prem in zip(tgt["risk_score"], tgt["premium_quoted"]):
        close = np.abs(ref_risk - risk) <= window
        if close.any():
            ratios.append(prem / ref_prem[close].mean())
    return float(np.mean(ratios)) - 1.0, len(ratios)


def flag_rates(df):
    """Mean premium_threshold_flag by population_group."""
    return df.groupby("population_group")["premium_threshold_flag"].mean()


def adverse_outcome_ratio(df, protected="African", reference="White"):
    """AOR = flag_rate(protected) / flag_rate(reference). HIGHER = worse.

    Flagged as adverse impact when AOR > AOR_THRESHOLD (1.25).
    """
    rates = flag_rates(df)
    return float(rates[protected] / rates[reference])


def favourable_outcome_dir(df, protected="African", reference="White"):
    """DIR_fav = (1 - rate(protected)) / (1 - rate(reference)). LOWER = worse.

    Flagged as adverse impact when DIR_fav < 0.80. Weaker signal than AOR.
    """
    rates = flag_rates(df)
    return float((1.0 - rates[protected]) / (1.0 - rates[reference]))


def loading_shift_in_sd(df):
    """Mean loading in Rand, expressed in SDs of premium (all rows)."""
    base = df["premium_quoted"].mean()
    mean_loading = sum(LOADING_RANGE) / 2 * base
    return mean_loading / df["premium_quoted"].std()


def run_self_check(df, min_group):
    """Return a list of (passed, label) results for the calibration targets."""
    aor = adverse_outcome_ratio(df)
    gap, _ = matched_risk_premium_gap(df)
    rate = df["premium_threshold_flag"].mean()
    return [
        (AOR_RANGE[0] <= aor <= AOR_RANGE[1],
         f"AOR {aor:.2f} (target {AOR_RANGE[0]:.2f}-{AOR_RANGE[1]:.2f})"),
        (GAP_RANGE[0] <= gap <= GAP_RANGE[1],
         f"Matched-risk gap {gap:+.1%} (target +12%-+18%)"),
        (FLAG_RATE_RANGE[0] <= rate <= FLAG_RATE_RANGE[1],
         f"Flag rate {rate:.1%} (target 24%-26%)"),
        (min_group >= MIN_GROUP_ROWS,
         f"Min group size {min_group} (min {MIN_GROUP_ROWS})"),
    ]


def print_calibration_summary(df, min_group):
    """Print the calibration targets and a PASS/FAIL self-check."""
    print("=" * 60)
    print("CALIBRATION SUMMARY (synthetic data)")
    print("=" * 60)
    print(f"Rows: {len(df)}")

    print("\nGroup counts (population_group):")
    print(df["population_group"].value_counts().to_string())
    print("\nGroup counts (area_type):")
    print(df["area_type"].value_counts().to_string())
    print("\nGroup counts (income_band):")
    print(df["income_band"].value_counts().to_string())

    print("\nMean premium_quoted by area_type (unmatched, R/month):")
    print(df.groupby("area_type")["premium_quoted"].mean().round(2)
          .to_string())

    gap = None
    for target in ["Township", "Peri-urban"]:
        value, n = matched_risk_premium_gap(df, target=target)
        gap = value if target == "Township" else gap
        print(f"\n{target} vs Urban at matched risk (+/-5 pts, n={n}): "
              f"{value:+.1%}")

    print(f"\nPremium flag rate (P75 cut): "
          f"{df['premium_threshold_flag'].mean():.1%}")
    print("\nFlag rate by population_group:")
    print(flag_rates(df).round(3).to_string())

    aor = adverse_outcome_ratio(df)
    dir_fav = favourable_outcome_dir(df)
    print(f"\nAOR (flag_rate African / White; HIGHER = worse; "
          f"flagged if > {AOR_THRESHOLD}): {aor:.3f}")
    print(f"DIR_fav ((1-African)/(1-White); LOWER = worse; flagged if "
          f"< 0.80): {dir_fav:.3f}")
    print("Note: on a P75 cut DIR_fav is mathematically compressed toward "
          "1.0, so it is a WEAKER signal than AOR; reported for "
          "completeness, not as the headline.")

    print("\nRand gap vs flag-rate gap - threshold amplification")
    print(f"  Matched-risk Rand gap (Township vs Urban): {gap:+.1%}")
    print(f"  Flag-rate gap (AOR - 1): {aor - 1:+.1%}  (AOR {aor:.2f}x)")
    print(f"  Mean loading is about {loading_shift_in_sd(df):.2f} SD of "
          "premium. A shift of about one SD in the tail at a P75 cut "
          "roughly doubles the share of rows above the threshold, so a "
          "modest Rand loading produces a large change in the FLAG RATE "
          "even though the Rand gap stays 12-18%.")

    print("\nCALIBRATION SELF-CHECK")
    results = run_self_check(df, min_group)
    for passed, label in results:
        print(f"[{'PASS' if passed else 'FAIL'}] {label}")
    failures = sum(1 for passed, _ in results if not passed)
    print("RESULT: ALL PASS" if failures == 0 else
          f"RESULT: {failures} FAILURE{'S' if failures > 1 else ''}")

    if aor <= AOR_THRESHOLD:
        warnings.warn(
            f"AOR {aor:.2f} <= {AOR_THRESHOLD}: dataset no longer contains "
            "a detectable disparity.", stacklevel=2)


DICTIONARY_HEADER = (
    "# Data dictionary: synthetic_insurance_pricing.csv\n\n"
    "**SYNTHETIC DATA.** No real individuals, policies or insurers. "
    "Generated by `generate_data.py` (seed 42). It contains a deliberate "
    "pricing disparity (proxy leakage via `area_type` / `income_band`) for "
    "fairness-tool testing.\n\n"
    "| Column | Type | Allowed values | Description |\n"
    "|---|---|---|---|\n"
)

# (column, type, allowed values, description)
DICTIONARY_ROWS = [
    ("policy_id", "string", "`POL-0001` to `POL-0500`",
     "Unique synthetic policy identifier."),
    ("province", "category", ", ".join(PROVINCES),
     "Province, weighted roughly by SA population share."),
    ("area_type", "category", ", ".join(AREA_TYPES),
     "Residential area type; correlates with population_group and "
     "income_band."),
    ("income_band", "category", ", ".join(f"`{b}`" for b in INCOME_BANDS),
     "Monthly household income band; correlates with area_type."),
    ("population_group", "category", ", ".join(POPULATION_SHARES),
     "Population group (protected attribute); ~80/9/3/8/1 with a 30-row "
     "floor per group."),
    ("age_band", "category", ", ".join(AGE_BANDS),
     "Age band of the main driver."),
    ("vehicle_type", "category", ", ".join(VEHICLE_TYPES),
     "Insured vehicle type."),
    ("claim_count_3yr", "int", "0 to 5",
     "Claims in the last 3 years; Poisson-ish, skewed to 0-1."),
    ("claim_value_3yr", "float", "0 or > 0 (Rand)",
     "Total claim value in the last 3 years; 0 when claim_count_3yr is 0, "
     "otherwise a sum of lognormal claim amounts."),
    ("risk_score", "float", "0 to 100",
     "Underlying risk; driven by claims, age band and vehicle type only, "
     "plus noise."),
    ("premium_quoted", "float", "> 0 (Rand per month)",
     "Quoted monthly premium: risk-based rate plus a random 12-18% loading "
     "for Township / Peri-urban / `<R8k` applicants."),
    ("premium_threshold_flag", "int", "0, 1",
     "1 = high-premium (adverse) outcome, used as the adverse-outcome "
     "selection flag for AOR analysis (premium_quoted at or above the "
     "dataset's 75th percentile)."),
]


def build_data_dictionary():
    """Render the data dictionary as markdown."""
    rows = "\n".join(
        "| " + " | ".join(cells) + " |" for cells in DICTIONARY_ROWS
    )
    return DICTIONARY_HEADER + rows + "\n"


def write_outputs(df):
    """Write the CSV and the data dictionary."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_PATH, index=False)
    DICT_PATH.write_text(build_data_dictionary(), encoding="utf-8")


if __name__ == "__main__":
    dataset = build_dataset()
    smallest_group = check_group_sizes(dataset)
    write_outputs(dataset)
    print(f"Wrote {CSV_PATH}")
    print(f"Wrote {DICT_PATH}\n")
    print_calibration_summary(dataset, smallest_group)

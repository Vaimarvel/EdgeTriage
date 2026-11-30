"""Loading the MIMIC-IV-ED tables and building the adult study cohort (thesis Sections 3.5.3 to 3.5.7).

The same functions run on the real MIMIC files (which you must obtain yourself from PhysioNet) and on the synthetic
sample in data/synthetic/, which has the same column names but contains no real patient data.
"""
import os

import numpy as np
import pandas as pd

from .complaints import categorize_complaint
from .config import BOUNDS, CONTINUOUS_COLS, ESI_TO_CATEGORY, MAX_MISSING_VITALS, MIN_AGE


def load_tables(data_dir):
    """Reads triage.csv.gz (MIMIC-IV-ED) and patients.csv.gz (MIMIC-IV, for age) from data_dir."""
    triage = pd.read_csv(os.path.join(data_dir, "triage.csv.gz"), compression="gzip")
    patients = pd.read_csv(os.path.join(data_dir, "patients.csv.gz"), compression="gzip")
    return triage, patients


def build_cohort(triage, patients, verbose=True):
    """Applies the study's filters in the thesis order and returns one row per eligible ED visit.

    Steps: temperature to Celsius; at most one of the six vital signs missing; a valid ESI level (1-5); adults only;
    chief complaint cleaned and categorised; ESI mapped to the four triage categories; physiologically impossible
    values removed (Table 3.2). Missing values that remain are filled later, from the training set only.
    """
    def report(step, df):
        if verbose:
            print(f"{step:<45} {len(df):>9,} rows")

    df = triage.copy()
    report("triage table", df)
    df["temperature_c"] = (df["temperature"] - 32) * 5 / 9                    # recorded in Fahrenheit

    df = df[df[CONTINUOUS_COLS].isna().sum(axis=1) <= MAX_MISSING_VITALS].copy()
    report(f"at most {MAX_MISSING_VITALS} vital sign missing", df)

    df = df[df["acuity"].between(1, 5)].copy()
    report("valid ESI level (1-5)", df)

    df = df.merge(patients[["subject_id", "anchor_age"]], on="subject_id", how="left")
    df = df[df["anchor_age"] >= MIN_AGE].copy()
    report(f"adults (age {MIN_AGE} or over)", df)

    # MIMIC replaces protected information inside free text with "___"; treat it as no complaint recorded.
    df["chiefcomplaint_clean"] = df["chiefcomplaint"].str.strip().str.lower().replace("___", np.nan)
    df["chiefcomplaint_category"] = df["chiefcomplaint_clean"].apply(categorize_complaint)

    df["urgency_category"] = df["acuity"].astype(int).map(ESI_TO_CATEGORY)

    for col, (low, high) in BOUNDS.items():
        outside = df[col].notna() & ((df[col] < low) | (df[col] > high))
        df = df[~outside]
    report("within physiological limits", df)
    return df.reset_index(drop=True)

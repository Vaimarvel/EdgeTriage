"""Generates a small SYNTHETIC dataset with the same columns as the MIMIC-IV-ED 'triage' table and the MIMIC-IV
'patients' table, so the whole pipeline can be run without credentialed access.

Nothing here comes from MIMIC. Values are drawn from simple, hand-set distributions (shifted by triage level so the
model has something to learn) and the complaint phrases are generic clinical shorthand. The class mix only roughly
follows the shape reported in the thesis. A model trained on this data is for demonstration only and has no clinical
meaning. A few deliberately faulty rows (too many missing vitals, children, impossible values, the '___' redaction
marker) are included so every filtering step is exercised.

Usage:  python scripts/make_synthetic_data.py --rows 8000 --out data/synthetic
"""
import argparse
import os

import numpy as np
import pandas as pd

# ESI level -> share of visits (ESI 4 and 5 together are the 'Routine' category).
ESI_SHARE = {1: 0.04, 2: 0.34, 3: 0.55, 4: 0.06, 5: 0.01}

# Mean shift per ESI level for each vital sign: (resp rate, heart rate, systolic, diastolic, temperature in F, SpO2).
BASE = np.array([17.0, 84.0, 134.0, 78.0, 98.1, 98.0])
SPREAD = np.array([2.5, 14.0, 19.0, 11.0, 0.7, 1.6])
SHIFT = {1: [7, 28, -22, -12, 0.9, -7.0], 2: [2.5, 12, 4, 2, 0.4, -1.5], 3: [0.5, 2, 2, 1, 0.1, -0.3],
         4: [-0.5, -4, -2, -1, 0.0, 0.3], 5: [-1, -6, -4, -2, 0.0, 0.4]}

# Generic complaint phrases, weighted differently by ESI level.
PHRASES = {
    "high": ["chest pain", "dyspnea", "altered mental status", "seizure", "syncope", "sob", "cp", "hypotension",
             "head injury", "gi bleed", "overdose", "weakness"],
    "mid": ["abd pain", "abd pain, n/v", "s/p fall", "fever", "headache", "dizziness", "vomiting", "flank pain",
            "palpitations", "cough", "vaginal bleeding", "si", "etoh", "generalized weakness", "hypertension"],
    "low": ["back pain", "r knee pain", "l ankle pain", "rash", "dysuria", "wound eval", "laceration", "sore throat",
            "dental pain", "neck pain", "anxiety", "transfer", "abnormal labs", "medication refill"],
}
PHRASE_MIX = {1: (0.7, 0.25, 0.05), 2: (0.45, 0.45, 0.10), 3: (0.15, 0.6, 0.25), 4: (0.05, 0.3, 0.65),
              5: (0.02, 0.18, 0.8)}
COLS = ["resprate", "heartrate", "sbp", "dbp", "temperature", "o2sat"]


def make(rows, seed):
    rng = np.random.default_rng(seed)
    acuity = rng.choice(list(ESI_SHARE), size=rows, p=list(ESI_SHARE.values()))
    vitals = BASE + rng.normal(size=(rows, 6)) * SPREAD + np.array([SHIFT[a] for a in acuity])
    vitals[:, 3] = np.minimum(vitals[:, 3], vitals[:, 2] - 15)                     # diastolic below systolic
    vitals[:, 5] = np.minimum(vitals[:, 5], 100)                                    # SpO2 cannot exceed 100
    vitals = np.round(vitals, 1)
    vitals[:, [0, 1, 2, 3, 5]] = np.round(vitals[:, [0, 1, 2, 3, 5]])
    triage = pd.DataFrame(vitals, columns=COLS)
    triage.insert(0, "stay_id", 90_000_000 + np.arange(rows))
    triage.insert(0, "subject_id", 80_000_000 + rng.integers(0, rows, rows))
    triage["pain"] = rng.integers(0, 11, rows).astype(str)
    triage["acuity"] = acuity.astype(float)

    complaints = []
    for a in acuity:
        group = rng.choice(["high", "mid", "low"], p=PHRASE_MIX[a])
        complaints.append(rng.choice(PHRASES[group]))
    triage["chiefcomplaint"] = complaints

    # Realistic imperfections, so every cleaning step has something to do.
    for col in COLS:                                                    # about 3% missing per vital sign
        triage.loc[rng.random(rows) < 0.03, col] = np.nan
    triage.loc[rng.random(rows) < 0.01, "acuity"] = np.nan             # no ESI level recorded
    triage.loc[rng.random(rows) < 0.01, "chiefcomplaint"] = "___"      # redaction marker
    triage.loc[rng.random(rows) < 0.005, "chiefcomplaint"] = np.nan
    bad = rng.random(rows) < 0.004                                     # data-entry errors outside the limits
    triage.loc[bad, "heartrate"] = 400

    subjects = np.unique(triage["subject_id"])
    patients = pd.DataFrame({"subject_id": subjects,
                             "gender": rng.choice(["F", "M"], len(subjects)),
                             "anchor_age": rng.integers(18, 91, len(subjects))})
    children = rng.random(len(subjects)) < 0.02                        # a few children, removed by the age filter
    patients.loc[children, "anchor_age"] = rng.integers(1, 18, children.sum())
    return triage, patients


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rows", type=int, default=8000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default="data/synthetic")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    triage, patients = make(args.rows, args.seed)
    triage.to_csv(os.path.join(args.out, "triage.csv.gz"), index=False, compression="gzip")
    patients.to_csv(os.path.join(args.out, "patients.csv.gz"), index=False, compression="gzip")
    print(f"wrote {len(triage):,} synthetic triage rows and {len(patients):,} synthetic patients to {args.out}/")


if __name__ == "__main__":
    main()

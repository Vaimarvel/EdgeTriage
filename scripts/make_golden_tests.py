"""Builds the golden test file that the phone's self-test (Settings > Run self-test) checks itself against.

Cases: the 28 researcher-written evaluation scenarios (data/scenarios/scenarios_28_inputs.csv) followed by 300 random
patients from a fixed seed, 40 of them pregnancy-related, exactly as in the project. The expected answers are the
laptop's own output for the chosen model, so a passing phone run proves the phone computes the same thing.

The file in this repository is made with the DEMO model (models/demo/ml_params.json). The project's real golden file
was made with the MIMIC-trained model and stays private with it.

Usage:  python scripts/make_golden_tests.py --ml models/demo/ml_params.json --out tests/golden_tests_demo.json
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
from pipeline import TriagePipeline  # noqa: E402


def cases_from_scenarios(path):
    out = []
    for _, r in pd.read_csv(path, keep_default_na=False).iterrows():
        out.append(dict(name=f"scenario {int(r['id'])}", resprate=float(r["resprate"]), heartrate=float(r["heartrate"]),
                        sbp=float(r["sbp"]), dbp=float(r["dbp"]), temperature_c=float(r["temperature_c"]),
                        o2sat=float(r["o2sat"]), avpu=float(r["avpu"]), mobility=float(r["mobility"]),
                        trauma=float(r["trauma"]), cc_cat=int(r["cc_cat"]), flag=(r["flag"] or None),
                        danger_sign=bool(int(r["danger_sign"]))))
    return out


def random_cases(n=300, seed=2026):
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n):
        v = dict(name=f"random {k + 1}", resprate=float(rng.uniform(4, 45)), heartrate=float(rng.uniform(25, 200)),
                 sbp=float(rng.uniform(50, 230)), dbp=float(rng.uniform(30, 140)), temperature_c=float(rng.uniform(33, 41)),
                 o2sat=float(rng.uniform(70, 100)), avpu=float(rng.integers(1, 5)), mobility=float(rng.integers(0, 3)),
                 trauma=float(rng.integers(0, 2)), cc_cat=int(rng.integers(0, 11)),
                 flag=str(rng.choice(["", "", "", "chest_pain", "headache", "abdominal_pain"])) or None,
                 danger_sign=bool(rng.integers(0, 2)))
        if k < 40:                                  # make sure pregnancy-related cases are well represented
            v.update(cc_cat=6, sbp=float(rng.uniform(100, 200)), dbp=float(rng.uniform(60, 130)))
        out.append(v)
    return out


def main():
    ap = argparse.ArgumentParser(description="Write the golden test file for the on-device self-test.")
    ap.add_argument("--ml", default="models/demo/ml_params.json")
    ap.add_argument("--fuzzy", default="engine/fuzzy_params.json")
    ap.add_argument("--scenarios", default="data/scenarios/scenarios_28_inputs.csv")
    ap.add_argument("--out", default="tests/golden_tests_demo.json")
    args = ap.parse_args()
    pipe = TriagePipeline(args.ml, args.fuzzy)
    cases = cases_from_scenarios(args.scenarios) + random_cases()
    for c in cases:
        out = pipe.decide(c)
        c["expected"] = dict(category=out["category"], severity=out["severity"], ml_score=out["ml_score"])
    with open(args.out, "w") as f:
        json.dump(cases, f)
    counts = pd.Series([c["expected"]["category"] for c in cases]).value_counts().to_dict()
    print(f"wrote {len(cases)} cases to {args.out}: {counts}")


if __name__ == "__main__":
    main()

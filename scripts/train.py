"""Runs the full EdgeTriage training pipeline and exports the model for the phone.

    cohort -> 70/15/15 split -> imputation, scaling, one-hot -> SMOTE -> XGBoost (weighted) -> Platt calibration
           -> test-set metrics -> ml_params.json for the NumPy engine

Usage (synthetic demo, no MIMIC access needed):
    python scripts/train.py --data-dir data/synthetic --out-dir models/demo

Usage (real data, after obtaining MIMIC-IV-ED and MIMIC-IV from PhysioNet yourself):
    python scripts/train.py --data-dir data/mimic --out-dir outputs/mimic
The real-data output is restricted by the PhysioNet licence: keep it out of git (outputs/ is ignored) and never
share it outside PhysioNet.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from edgetriage.config import CONTINUOUS_COLS                      # noqa: E402
from edgetriage.data import build_cohort, load_tables              # noqa: E402
from edgetriage.evaluate import evaluate                           # noqa: E402
from edgetriage.export import export_ml_params                     # noqa: E402
from edgetriage.features import FEATURE_COLS, oversample, prepare  # noqa: E402
from edgetriage.model import calibrate, train_xgboost             # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Train, calibrate, evaluate and export the EdgeTriage ML component.")
    ap.add_argument("--data-dir", default="data/synthetic", help="folder with triage.csv.gz and patients.csv.gz")
    ap.add_argument("--out-dir", default="outputs/run", help="where ml_params.json and metrics.json are written")
    args = ap.parse_args()
    synthetic = "synthetic" in os.path.abspath(args.data_dir)
    if not synthetic and os.path.abspath(args.out_dir).startswith(os.path.abspath(os.path.join(HERE, "..", "models"))):
        sys.exit("Refusing to write a model trained on real data into models/ (tracked by git). Use outputs/ instead.")

    triage, patients = load_tables(args.data_dir)
    cohort = build_cohort(triage, patients)
    data = prepare(cohort)
    print(f"\nsplit: train {len(data.y_train):,} | validation {len(data.y_val):,} | test {len(data.y_test):,}")
    X_bal, y_bal = oversample(data.X_train, data.y_train)
    print("training set after SMOTE:", y_bal.value_counts().to_dict())

    model, le = train_xgboost(X_bal, y_bal)
    calibrated = calibrate(model, data.X_val, data.y_val, le)
    metrics = dict(validation=evaluate(calibrated, data.X_val, data.y_val, le),
                   test=evaluate(calibrated, data.X_test, data.y_test, le),
                   data=("synthetic (demonstration only)" if synthetic else "MIMIC-IV-ED"))

    os.makedirs(args.out_dir, exist_ok=True)
    export_ml_params(model, calibrated, le, FEATURE_COLS, CONTINUOUS_COLS, data.scaler, data.train_medians,
                     os.path.join(args.out_dir, "ml_params.json"))
    with open(os.path.join(args.out_dir, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    t = metrics["test"]
    print(f"\ntest set (n = {t['n']:,}): accuracy {t['accuracy']}, macro F1 {t['macro_f1']}, "
          f"severe-versus-not AUC-ROC {t['severe_vs_not_auc_roc']}")
    print(f"wrote {args.out_dir}/ml_params.json and metrics.json")
    if not synthetic:
        print("REMINDER: this model was trained on MIMIC. Do not commit or share it (PhysioNet licence).")


if __name__ == "__main__":
    main()

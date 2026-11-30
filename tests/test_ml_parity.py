"""The exported model run by the NumPy engine gives the same calibrated probabilities as XGBoost + scikit-learn.

Trains the full pipeline on the synthetic sample (a few seconds), exports it, and compares on validation rows.
"""
import os

import numpy as np
import pytest

pytest.importorskip("xgboost")
pytest.importorskip("imblearn")

from edgetriage.config import CONTINUOUS_COLS          # noqa: E402
from edgetriage.data import build_cohort, load_tables  # noqa: E402
from edgetriage.export import export_ml_params         # noqa: E402
from edgetriage.features import FEATURE_COLS, oversample, prepare  # noqa: E402
from edgetriage.model import calibrate, train_xgboost  # noqa: E402
from ml_core import MLCore                             # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def test_numpy_engine_matches_library(tmp_path):
    triage, patients = load_tables(os.path.join(ROOT, "data", "synthetic"))
    data = prepare(build_cohort(triage, patients, verbose=False))
    X_bal, y_bal = oversample(data.X_train, data.y_train)
    model, le = train_xgboost(X_bal, y_bal)
    calibrated = calibrate(model, data.X_val, data.y_val, le)
    path = tmp_path / "ml_params.json"
    export_ml_params(model, calibrated, le, FEATURE_COLS, CONTINUOUS_COLS, data.scaler, data.train_medians, path)

    core = MLCore(str(path))
    X = data.X_val.iloc[:500]
    ref = calibrated.predict_proba(X)
    mine = np.array([core.predict_proba_scaled(x) for x in X.values])
    assert np.abs(ref - mine).max() < 1e-5
    assert (ref.argmax(1) == mine.argmax(1)).all()

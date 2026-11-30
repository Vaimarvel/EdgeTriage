"""Training and calibration of the machine-learning component (thesis Section 3.6).

The final model is XGBoost with default hyperparameters, trained on SMOTE-balanced data with per-class sample weights
(Immediate 6.0, Very Urgent 1.5), then Platt-calibrated (sigmoid) on the validation set.
"""
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from .config import CLASS_WEIGHTS, RANDOM_STATE


def train_xgboost(X_train, y_train):
    """Fits the final XGBoost model. Returns (model, label encoder).

    Labels are encoded alphabetically by LabelEncoder: Immediate, Routine, Urgent, Very Urgent.
    """
    le = LabelEncoder()
    y_enc = le.fit_transform(y_train)
    weights = np.array([CLASS_WEIGHTS[c] for c in le.inverse_transform(y_enc)])
    model = XGBClassifier(random_state=RANDOM_STATE, eval_metric="mlogloss", n_jobs=-1)
    model.fit(X_train, y_enc, sample_weight=weights)
    return model, le


def calibrate(model, X_val, y_val, le):
    """Platt scaling (one sigmoid per class) fitted on the validation set, never on training data.

    The project used CalibratedClassifierCV(model, method='sigmoid', cv='prefit'). Newer scikit-learn versions replace
    cv='prefit' with FrozenEstimator; both fit the same sigmoids on an already-trained model.
    """
    try:
        from sklearn.frozen import FrozenEstimator
        calibrated = CalibratedClassifierCV(FrozenEstimator(model), method="sigmoid")
    except ImportError:                                                     # scikit-learn older than 1.6
        calibrated = CalibratedClassifierCV(model, method="sigmoid", cv="prefit")
    calibrated.fit(X_val, le.transform(y_val))
    return calibrated


def support_score(proba, classes):
    """The ML concern score passed to the fuzzy layer: P(Immediate) + P(Very Urgent).

    A sum, not an average: an average caps at 0.5 and would make the fuzzy 'high' band unreachable.
    """
    classes = list(classes)
    return proba[:, classes.index("Immediate")] + proba[:, classes.index("Very Urgent")]

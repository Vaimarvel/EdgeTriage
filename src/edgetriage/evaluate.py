"""Evaluation of the machine-learning component on held-out data (thesis Section 3.6.9)."""
import numpy as np
from sklearn.metrics import (accuracy_score, brier_score_loss, f1_score, precision_recall_fscore_support,
                             roc_auc_score)

from .model import support_score


def evaluate(calibrated, X, y, le):
    """Accuracy, per-category precision/recall/F1 and one-vs-rest AUC-ROC, the severe-versus-not AUC-ROC
    (Immediate + Very Urgent against Urgent + Routine, scored with the ML concern score) and the Immediate Brier score."""
    y_enc = le.transform(y)
    proba = calibrated.predict_proba(X)
    pred = proba.argmax(axis=1)
    classes = list(le.classes_)
    pr, rc, f1, n = precision_recall_fscore_support(y_enc, pred, labels=range(len(classes)), zero_division=0)
    per_class = {c: dict(n=int(n[i]), precision=round(float(pr[i]), 3), recall=round(float(rc[i]), 3),
                         f1=round(float(f1[i]), 3), auc_roc=round(float(roc_auc_score(y_enc == i, proba[:, i])), 3))
                 for i, c in enumerate(classes)}
    severe = np.isin(np.asarray(y), ["Immediate", "Very Urgent"])
    imm = classes.index("Immediate")
    return dict(
        n=int(len(y)),
        accuracy=round(float(accuracy_score(y_enc, pred)), 3),
        macro_f1=round(float(f1_score(y_enc, pred, average="macro")), 3),
        severe_vs_not_auc_roc=round(float(roc_auc_score(severe, support_score(proba, classes))), 3),
        immediate_brier=round(float(brier_score_loss(y_enc == imm, proba[:, imm])), 4),
        per_class=per_class,
    )

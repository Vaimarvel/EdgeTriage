"""Exports the trained, calibrated model to the JSON file read by the NumPy-only engine (engine/ml_core.py).

The phone cannot run XGBoost or scikit-learn, so every tree, the per-class base scores, the Platt parameters, the
scaler and the training medians are written out as plain numbers. engine/ml_core.py then reproduces the library's
calibrated probabilities (differences around 1e-7 in the project's checks).

Note: a file exported from a model trained on MIMIC is itself restricted (see docs/data_access.md). Only the demo file
in models/demo/, trained on synthetic data, belongs in this repository.
"""
import json

import numpy as np


def _base_scores(booster, n_classes):
    """Per-class starting values. XGBoost 3.x stores one per class; older versions store one shared value."""
    cfg = json.loads(booster.save_raw(raw_format="json"))
    base = np.atleast_1d(np.array(json.loads(cfg["learner"]["learner_model_param"]["base_score"]), dtype=float))
    return np.repeat(base, n_classes) if base.size == 1 else base


def _tree_arrays(g, names):
    """One tree as flat arrays: feature index (-1 for a leaf), threshold, left/right child, leaf value."""
    g = g.sort_values("Node")
    n = len(g)
    feat = np.full(n, -1)
    thr = np.zeros(n, dtype=np.float32)
    left = np.full(n, -1)
    right = np.full(n, -1)
    val = np.zeros(n)
    for r in g.itertuples():
        i = int(r.Node)
        if r.Feature == "Leaf":
            val[i] = r.Gain                                   # for a leaf, 'Gain' holds the leaf value
        else:
            feat[i] = names.index(r.Feature)
            thr[i] = r.Split
            left[i] = int(r.Yes.split("-")[1])
            right[i] = int(r.No.split("-")[1])
    return feat, thr, left, right, val


def export_ml_params(model, calibrated, le, feature_cols, continuous_cols, scaler, train_medians, path):
    """Writes the engine's ml_params.json. Returns the dictionary that was written."""
    booster = model.get_booster()
    names = booster.feature_names or [f"f{i}" for i in range(len(feature_cols))]
    assert list(names) == list(feature_cols), "the model's feature order must match feature_cols"
    trees = []
    for _, g in booster.trees_to_dataframe().groupby("Tree"):
        feat, thr, left, right, val = _tree_arrays(g, list(names))
        trees.append(dict(cls=int(g["Target"].iloc[0]), feat=feat.tolist(), thr=thr.tolist(),
                          left=left.tolist(), right=right.tolist(), val=val.tolist()))
    cal = calibrated.calibrated_classifiers_[0]
    params = dict(
        base_score=_base_scores(booster, len(le.classes_)).tolist(),
        cal_a=[float(c.a_) for c in cal.calibrators],
        cal_b=[float(c.b_) for c in cal.calibrators],
        classes=[str(c) for c in le.classes_],
        feature_cols=list(feature_cols),
        continuous_cols=list(continuous_cols),
        scaler_mean=scaler.mean_.tolist(),
        scaler_scale=scaler.scale_.tolist(),
        train_medians={k: float(v) for k, v in train_medians.items()},
        trees=trees,
    )
    with open(path, "w") as f:
        json.dump(params, f)
    return params

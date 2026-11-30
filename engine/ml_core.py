"""Pure-NumPy copy of the EdgeTriage ML half: 400 XGBoost trees, softmax and sigmoid calibration.
Needs only NumPy (no xgboost, scikit-learn or SciPy)."""
import json
import numpy as np


class MLCore:
    def __init__(self, path):
        with open(path) as f:
            p = json.load(f)
        self.base = np.array(p['base_score'])
        self.a = np.array(p['cal_a'])
        self.b = np.array(p['cal_b'])
        self.classes = p['classes']
        self.cols = p['feature_cols']
        self.continuous = p['continuous_cols']
        self.cont_idx = [self.cols.index(c) for c in self.continuous]
        self.mean = np.array(p['scaler_mean'])
        self.scale = np.array(p['scaler_scale'])
        self.medians = p['train_medians']
        self.trees = [(t['cls'], np.array(t['feat']), np.array(t['thr'], dtype=np.float32),
                       np.array(t['left']), np.array(t['right']), np.array(t['val'])) for t in p['trees']]
        self.i_imm = self.classes.index('Immediate')
        self.i_vu = self.classes.index('Very Urgent')

    def predict_proba_scaled(self, x):
        x32 = np.asarray(x, dtype=float).astype(np.float32)      # compare in 32-bit, like XGBoost
        s = self.base.copy()
        for cls, feat, thr, left, right, val in self.trees:
            n = 0
            while feat[n] != -1:
                n = left[n] if x32[feat[n]] < thr[n] else right[n]
            s[cls] += val[n]
        e = np.exp(s - s.max())
        p = e / e.sum()
        q = 1.0 / (1.0 + np.exp(self.a * p + self.b))
        return q / q.sum()

    def predict_proba(self, raw_row):
        """raw_row: the 23 features in feature_cols order, vitals NOT yet scaled, temperature in Celsius."""
        x = np.array(raw_row, dtype=float)
        x[self.cont_idx] = (x[self.cont_idx] - self.mean) / self.scale
        return self.predict_proba_scaled(x)

    def support_score(self, raw_row):
        """The ML concern score that feeds the fuzzy layer: P(Immediate) + P(Very Urgent)."""
        q = self.predict_proba(raw_row)
        return float(q[self.i_imm] + q[self.i_vu])

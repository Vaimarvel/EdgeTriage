"""Pure-NumPy copy of the EdgeTriage Mamdani fuzzy system (no scikit-fuzzy, no SciPy)."""
import json
import numpy as np


def centroid(x, mfx):
    """Centre of gravity of a piecewise-linear membership curve (same arithmetic as scikit-fuzzy)."""
    sum_moment_area = 0.0
    sum_area = 0.0
    for i in range(1, len(x)):
        x1, x2, y1, y2 = x[i - 1], x[i], mfx[i - 1], mfx[i]
        if not (y1 == y2 == 0.0 or x1 == x2):
            if y1 == y2:
                moment, area = 0.5 * (x1 + x2), (x2 - x1) * y1
            elif y1 == 0.0 and y2 != 0.0:
                moment, area = 2.0 / 3.0 * (x2 - x1) + x1, 0.5 * (x2 - x1) * y2
            elif y2 == 0.0 and y1 != 0.0:
                moment, area = 1.0 / 3.0 * (x2 - x1) + x1, 0.5 * (x2 - x1) * y1
            else:
                moment = (2.0 / 3.0 * (x2 - x1) * (y2 + 0.5 * y1)) / (y1 + y2) + x1
                area = 0.5 * (x2 - x1) * (y1 + y2)
            sum_moment_area += moment * area
            sum_area += area
    return sum_moment_area / max(sum_area, np.finfo(float).eps)


class FuzzyEngine:
    def __init__(self, params):
        if isinstance(params, str):
            with open(params) as f:
                params = json.load(f)
        self.version = params["version"]
        self.inputs = {n: (np.array(v["universe"], dtype=float),
                           {t: np.array(m, dtype=float) for t, m in v["terms"].items()})
                       for n, v in params["inputs"].items()}
        self.out_x = np.array(params["output"]["universe"], dtype=float)
        self.out_terms = {t: np.array(m, dtype=float) for t, m in params["output"]["terms"].items()}
        self.rules = params["rules"]
        self.immediate_rule_indices = params["immediate_rule_indices"]

    def clip(self, inputs):
        """Keeps every input inside its variable's range, so a value just outside cannot lose its verdict."""
        return {n: float(min(max(v, self.inputs[n][0][0]), self.inputs[n][0][-1])) for n, v in inputs.items()}

    def _eval(self, node, member):
        if "term" in node:
            return member[tuple(node["term"])]
        a, b = self._eval(node["a"], member), self._eval(node["b"], member)
        return min(a, b) if node["op"] == "and" else max(a, b)

    def infer(self, inputs):
        """Returns (severity 0-100 or None when no rule fires, list of rule firing strengths)."""
        x = self.clip(inputs)
        member = {(n, t): float(np.interp(x[n], u, m)) for n, (u, terms) in self.inputs.items() for t, m in terms.items()}
        firing = [self._eval(r["if"], member) for r in self.rules]
        # Each output term is cut at the strongest rule pointing to it (as scikit-fuzzy does).
        cut = {}
        for r, f in zip(self.rules, firing):
            cut[r["then"]] = max(cut.get(r["then"], 0.0), f)
        # Add the points where each cut meets the edge of its term, so the centre of gravity is exact.
        extra = []
        for t, y in cut.items():
            m = self.out_terms[t]
            idx = np.where(np.diff(m > y))[0] if y == 0.0 else np.where(np.diff(m >= y))[0]
            extra.extend((self.out_x[idx] + (y - m[idx]) * (self.out_x[idx + 1] - self.out_x[idx]) / (m[idx + 1] - m[idx])).tolist())
        xs = np.union1d(self.out_x, extra)
        aggregate = np.zeros_like(xs)
        for t, y in cut.items():
            aggregate = np.maximum(aggregate, np.minimum(y, np.interp(xs, self.out_x, self.out_terms[t])))
        severity = float(centroid(xs, aggregate)) if aggregate.any() else None
        return severity, firing

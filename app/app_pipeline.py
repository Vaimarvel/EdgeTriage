"""EdgeTriage app pipeline: the frozen pipeline plus ONE addition. When SpO2 was not measured, the model is given the
training-set median with its 'was missing' flag set, exactly as training rows with a missing SpO2 were handled; the fuzzy
rules receive the substitute value chosen in the app. pipeline.py itself is not modified."""
from pipeline import TriagePipeline


class AppPipeline(TriagePipeline):
    def raw_row(self, v):
        row = super().raw_row(v if not v.get("o2sat_missing") else dict(v, o2sat=self._median()))
        if v.get("o2sat_missing"):
            try:
                row[self.ml.cols.index("o2sat_missing")] = 1.0
            except (AttributeError, ValueError):
                pass
        return row

    def _median(self):
        try:
            return float(self.ml.medians["o2sat"])
        except Exception:
            return 99.0

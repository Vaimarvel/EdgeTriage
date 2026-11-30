"""The NumPy engine reproduces the golden file, with the same pass rule as the phone's self-test."""
import json
import os

from pipeline import TriagePipeline

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def test_golden_demo():
    pipe = TriagePipeline(os.path.join(ROOT, "models", "demo", "ml_params.json"),
                          os.path.join(ROOT, "engine", "fuzzy_params.json"))
    cases = json.load(open(os.path.join(ROOT, "tests", "golden_tests_demo.json")))
    assert len(cases) == 328
    for c in cases:
        out, exp = pipe.decide(c), c["expected"]
        assert out["category"] == exp["category"], c["name"]
        assert abs(out["ml_score"] - exp["ml_score"]) < 1e-5
        if exp["severity"] is not None:
            assert abs(out["severity"] - exp["severity"]) < 1e-3

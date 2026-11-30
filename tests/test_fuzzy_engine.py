"""The NumPy fuzzy engine: safety behaviour, no silent gaps, and agreement with scikit-fuzzy (when installed)."""
import os

import numpy as np
import pytest

from fuzzy_engine import FuzzyEngine
from pipeline import TriagePipeline

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PARAMS = os.path.join(ROOT, "engine", "fuzzy_params.json")
NORMAL = dict(resprate=16.0, heartrate=80.0, sbp=118.0, dbp=76.0, temperature_c=36.8, o2sat=98.0,
              avpu=4.0, mobility=0.0, trauma=0.0, cc_cat=0, flag=None, danger_sign=False)


@pytest.fixture(scope="module")
def pipe():
    return TriagePipeline(os.path.join(ROOT, "models", "demo", "ml_params.json"), PARAMS)


def test_critical_oxygen_forces_immediate(pipe):
    out = pipe.decide(dict(NORMAL, o2sat=80.0))
    assert out["category"] == "Immediate" and out["mechanism"].startswith("override")


def test_unresponsive_forces_immediate(pipe):
    assert pipe.decide(dict(NORMAL, avpu=1.0))["category"] == "Immediate"


def test_complaint_floors(pipe):
    assert pipe.decide(dict(NORMAL, cc_cat=8))["category"] in ("Very Urgent", "Immediate")      # psychiatric
    assert pipe.decide(dict(NORMAL, flag="chest_pain"))["category"] != "Routine"
    preg = pipe.decide(dict(NORMAL, cc_cat=6, sbp=185.0, dbp=100.0))
    assert preg["category"] == "Immediate"


def random_inputs(n, seed):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        yield dict(resprate=rng.uniform(0, 60), heartrate=rng.uniform(0, 250), sbp=rng.uniform(0, 300),
                   dbp=rng.uniform(0, 200), temperature=rng.uniform(28, 43), spo2=rng.uniform(50, 100),
                   avpu=float(rng.integers(1, 5)), mobility=float(rng.integers(0, 3)), trauma=float(rng.integers(0, 2)),
                   ml_score=rng.uniform(0, 1))


def test_no_input_is_left_without_a_verdict():
    engine = FuzzyEngine(PARAMS)
    silent = [x for x in random_inputs(3000, 1) if engine.infer(x)[0] is None]
    assert not silent, f"{len(silent)} inputs fired no rule, e.g. {silent[0]}"


def test_matches_scikit_fuzzy():
    ctrl = pytest.importorskip("skfuzzy.control")
    engine = FuzzyEngine(PARAMS)
    ants = {}
    for name, (u, terms) in engine.inputs.items():
        a = ctrl.Antecedent(u, name)
        for t, m in terms.items():
            a[t] = m
        ants[name] = a
    sev = ctrl.Consequent(engine.out_x, "severity", defuzzify_method="centroid")
    for t, m in engine.out_terms.items():
        sev[t] = m

    def expr(node):
        if "term" in node:
            v, t = node["term"]
            return ants[v][t]
        a, b = expr(node["a"]), expr(node["b"])
        return a & b if node["op"] == "and" else a | b

    system = ctrl.ControlSystem([ctrl.Rule(expr(r["if"]), sev[r["then"]]) for r in engine.rules])
    worst = 0.0
    for x in random_inputs(300, 7):
        x = engine.clip(x)
        mine, _ = engine.infer(x)
        sim = ctrl.ControlSystemSimulation(system)
        for k, v in x.items():
            sim.input[k] = v
        sim.compute()
        worst = max(worst, abs(mine - sim.output["severity"]))
    assert worst < 1e-6, worst

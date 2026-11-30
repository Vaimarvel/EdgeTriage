# engine/: the on-device runtime (NumPy only)

These four files are the exact runtime that ships in the Android app (version frozen-1). They need only NumPy.

| File | Role |
|---|---|
| `ml_core.py` | XGBoost trees, per-class base scores, softmax and Platt calibration, compared in 32-bit like XGBoost |
| `fuzzy_engine.py` | Mamdani inference with centroid defuzzification, matching scikit-fuzzy |
| `pipeline.py` | concern score, fuzzy blend, safety override, complaint floors, pregnancy floor |
| `fuzzy_params.json` | the frozen rule base: 10 inputs, 54 rules (see `docs/rules.md`) |

`ml_params.json` (the trained model) is not here: use `models/demo/ml_params.json` (synthetic) or train your own with
`scripts/train.py`.

```python
from pipeline import TriagePipeline
pipe = TriagePipeline("../models/demo/ml_params.json", "fuzzy_params.json")
pipe.decide(dict(resprate=24, heartrate=118, sbp=96, dbp=60, temperature_c=38.6, o2sat=91,
                 avpu=4, mobility=1, trauma=0, cc_cat=1))
```

SHA-256 of the frozen files, matching the versions used on the phone:

```
31e9541d98317b13b263767a983fa0c26cd59bd3ed92982e8a1ce39a11a3328e  ml_core.py
09d385153bb22efbff4dc3b1449add1115dca7feb3f9d4e99d49d87d5204aa6f  fuzzy_engine.py
ba3da2d30b916951c6bba6488f656e46cc819eb314e15fb64306a0c94ae27407  pipeline.py
45ce7022916728d7db04343d309e987fccd8ec32b407b09fb33250ac557bd53c  fuzzy_params.json
```

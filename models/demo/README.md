# Demo model (synthetic data, not clinically meaningful)

`ml_params.json` was produced by

    python scripts/make_synthetic_data.py --rows 8000 --out data/synthetic
    python scripts/train.py --data-dir data/synthetic --out-dir models/demo

It has the same format as the project's real model, so the engine, the tests and the app run end to end. Its metrics
(`metrics.json`) describe the synthetic sample only. The project's model was trained on MIMIC-IV-ED and is not shared
(see `docs/data_access.md`).

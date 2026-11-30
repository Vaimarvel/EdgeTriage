# data/

- `synthetic/`: invented records with the MIMIC-IV-ED `triage` and MIMIC-IV `patients` column names, made by
  `python scripts/make_synthetic_data.py`. Not real patients; for running the pipeline only.
- `scenarios/scenarios_28_inputs.csv`: inputs of the 28 researcher-written evaluation scenarios (no ratings).
- `mimic/` (create it yourself, ignored by git): put `triage.csv.gz` and `patients.csv.gz` here if you have
  PhysioNet access. Never commit it.

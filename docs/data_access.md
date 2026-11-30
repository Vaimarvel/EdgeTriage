# Data access, and what is deliberately not in this repository

## MIMIC-IV-ED

The model was trained on MIMIC-IV-ED (version 2.2), with age from the MIMIC-IV `patients` table. Both are available
only to credentialed PhysioNet users who have completed human-subjects research training and signed the data use
agreement. The agreement forbids sharing the data with anyone else.

## Not published, and why

| Item | Why it is not here |
|---|---|
| MIMIC files, extracts and intermediate tables | Data use agreement: the data may not be shared. |
| The trained model (`ml_params.json`, XGBoost, calibrator, scaler and medians files) | PhysioNet asks that models trained on MIMIC be treated as containing sensitive information and shared, if at all, only on PhysioNet under the same agreement. |
| The project's APK and its golden test file | The APK contains the trained model; the golden file's expected answers come from it. |
| The original research notebook | It embeds the clinicians' ratings and answers, which belong to them. |
| Clinicians' ratings, answers and names; hospital observation notes and photos | Shared with the researcher for the project only. |

## What is published instead

- `data/synthetic/`: invented records with the MIMIC column names, made by `scripts/make_synthetic_data.py`.
- `models/demo/ml_params.json`: a model trained on that synthetic sample. It shows the format and lets the app and the
  tests run; it has no clinical meaning.
- `data/scenarios/scenarios_28_inputs.csv`: the inputs of the 28 evaluation scenarios, written by the researcher (no
  patient data and no ratings).
- `engine/fuzzy_params.json`: the rule base. It was designed with clinicians and contains no data-derived values.

## The licence asks for the code

The PhysioNet licence asks users to contribute the code behind publications to a repository open to the research
community. This repository is that code.

## Using MIMIC with AI tools

PhysioNet's guidance says MIMIC data must not be sent to online AI services that retain it. Share code with AI
tools, not data or outputs that contain data.

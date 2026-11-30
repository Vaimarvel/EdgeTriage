# EdgeTriage

**Offline emergency-department triage on an Android phone: a calibrated XGBoost model and a 54-rule fuzzy-logic layer
give each patient a priority category and a place in the waiting queue, with no internet connection.**

EdgeTriage targets emergency departments in low-resource settings, where a patient can be given the right triage
category and still wait, because nothing turns that category into a queue position. It was built as my final-year
project in Industrial and Production Engineering at the University of Ibadan, Nigeria, with clinical input from two
clinicians at University College Hospital (UCH), Ibadan.

> **Research prototype, not a medical device.** No patient has been triaged with EdgeTriage and it has not been used
> by triage nurses. Do not use it for clinical decisions.

---

## Contents
- [How it works](#how-it-works)
- [Data](#data)
- [Results](#results)
- [Offline Android deployment](#offline-android-deployment)
- [Design decisions](#design-decisions)
- [Quick start](#quick-start)
- [Repository layout](#repository-layout)
- [Limitations and next steps](#limitations-and-next-steps)
- [How I used AI tools](#how-i-used-ai-tools)
- [Citation](#citation) · [Acknowledgements](#acknowledgements) · [Licence](#licence)

## How it works

```mermaid
flowchart LR
    A["Triage inputs<br/>6 vital signs, chief complaint,<br/>level of response (AVPU),<br/>mobility, injury"] --> B["XGBoost, 400 trees<br/>+ Platt calibration"]
    B -- "concern score =<br/>P(Immediate) + P(Very Urgent)" --> C["Mamdani fuzzy layer<br/>54 rules, 10 inputs"]
    A --> C
    C --> D["Safety layers<br/>Immediate override,<br/>complaint floors,<br/>pregnancy BP floor"]
    D --> E["Category, severity 0-100<br/>and the rules that fired"]
    E --> F["Queue position<br/>category, then severity,<br/>then arrival time"]
```

1. **Machine-learning component.** XGBoost (default hyperparameters, 400 trees) trained on SMOTE-balanced data with
   per-class sample weights (Immediate 6.0, Very Urgent 1.5). Its probabilities are Platt-calibrated on the
   validation set with `CalibratedClassifierCV(method="sigmoid")`. The fuzzy layer receives one number from it: the
   concern score, P(Immediate) + P(Very Urgent). Inputs: six vital signs, six "was missing" flags and 11 one-hot
   chief-complaint categories (23 features).
2. **Fuzzy layer.** A 54-rule Mamdani system over 10 inputs: the six vital signs, the concern score, level of response
   (AVPU), mobility on arrival and injury. AVPU, mobility and injury are not recorded in MIMIC, so they enter through
   the rules only. The rules and membership bands were shaped with advice from the two clinicians; they are listed in plain words in
   [docs/rules.md](docs/rules.md). The output is a severity score from 0 to 100, cut into four categories.
3. **Safety layers.** Any Immediate-tier rule firing at 0.5 or more forces Immediate, whatever the blended score.
   Then come complaint floors (a psychiatric complaint is at least Very Urgent; chest pain, headache and abdominal pain
   are at least Urgent) and a pregnancy blood-pressure floor.
4. **Queue.** Waiting patients are ordered by category, then severity, then arrival time.

More detail: [docs/architecture.md](docs/architecture.md). The reasons behind each choice are under
[Design decisions](#design-decisions).

## Data

The model was trained on **MIMIC-IV-ED**, a de-identified database of emergency-department visits at Beth Israel
Deaconess Medical Center, Boston, using its `triage` table (vital signs, chief complaint and the ESI acuity label),
with age taken from the MIMIC-IV `patients` table. After the filters (at most one vital sign missing, a valid ESI level,
adults only, physiologically possible values), **403,583 adult visits** remained, split 70/15/15 with stratification.
The five ESI levels were mapped to four triage categories (ESI 4 and 5 both become Routine).

**This repository contains no MIMIC data and no model trained on it.** MIMIC is available only to credentialed users:

1. Create a PhysioNet account and complete the required human-subjects research training (CITI).
2. Request credentialed access and sign the data use agreement for
   [MIMIC-IV-ED](https://physionet.org/content/mimic-iv-ed/) (version 2.2) and
   [MIMIC-IV](https://physionet.org/content/mimiciv/) (for the `patients` table).
3. Put `triage.csv.gz` and `patients.csv.gz` in `data/mimic/` (ignored by git) and run
   `python scripts/train.py --data-dir data/mimic --out-dir outputs/mimic`.

To run everything without access, use the synthetic sample in `data/synthetic/`. It has the same columns, but its
values are invented, so models trained on it are for demonstration only. Why the trained model is not shared, and what
is safe to publish: [docs/data_access.md](docs/data_access.md).

## Results

All figures below were measured in the project and are reported in the thesis. Test conditions matter, so each one is
stated.

**Machine-learning component alone** (held-out MIMIC-IV-ED test set, 60,538 adult visits):

| Measure | Result |
|---|---|
| Severe-versus-not AUC-ROC (Immediate + Very Urgent against the rest) | 0.751 |
| Best per-category F1 | 0.659 (below the project's 0.85 target) |

**Hybrid system against clinicians** (28 researcher-written scenarios, each rated independently by two clinicians; the
system was frozen and run once; reference = the senior consultant):

| Method | Agreement with the senior consultant |
|---|---|
| EdgeTriage hybrid | **71%** (95% interval 53 to 85%), weighted kappa 0.83 |
| Paper Triage Early Warning Score (TEWS) | 50% |
| Machine-learning model alone | 43% |

The hybrid's severe-versus-not AUC-ROC on these scenarios was 0.96 and its F1 for Immediate was 0.93. One severe
scenario was under-triaged. The 0.85 target was met for Immediate and for severe-versus-not, not for the other
categories.

**On the phone:**

| Measure | Result |
|---|---|
| NumPy engine against the original notebook | 328 of 328 test cases identical, on two phones |
| Inference time | mean 6.85 ms per patient |
| Time from pressing *Assess patient* to the result | mean 336 ms (1.2 s on a lower-cost phone) |
| Timed comparison on 10 scenarios, one junior resident | paper median 18 s against the app's 68 s, because the readings had to be typed in |

On 60,538 MIMIC test visits with mobility, response level and injury set to neutral values, the hybrid performed worse
than the model alone. MIMIC does not record those three inputs, so this run handicaps the fuzzy layer, but it is
reported because it was measured.

## Offline Android deployment

SciPy, scikit-learn and XGBoost could not be packaged for Android with python-for-android, so the runtime was rewritten
in plain NumPy (`engine/`):

- `ml_core.py` walks the 400 exported trees, adds the per-class base scores, applies softmax and then the Platt
  parameters. Thresholds are compared in 32-bit floats, as XGBoost does; with 64-bit comparisons, values lying exactly
  on a split went down the wrong branch.
- `fuzzy_engine.py` re-implements Mamdani inference and centroid defuzzification. The tests check it against
  scikit-fuzzy to within 10<sup>-6</sup>.
- `pipeline.py` chains the two and applies the safety layers.

The app (`app/`, Python + Kivy, built with Buildozer) has five screens: patient input, result, queue, log and settings.
Everything stays on the phone: decisions and the log are stored in SQLite, CSV export goes to the phone's Download
folder, and no names or hospital numbers are recorded. *Settings > Run self-test* replays a golden file of 328 cases
on the device and must report `SELF-TEST PASSED`. The build environment, the two fixes python-for-android needed and
the step-by-step build are in [app/BUILD.md](app/BUILD.md).

## Design decisions

**Why combine machine learning and fuzzy logic?** Each covers the other's blind spot. The model learns from 403,583
real visits, but only from what MIMIC records (vital signs and the complaint), it learned from US data with US labels,
and its trees split at hard cut-offs that no clinician chose. Fuzzy logic cannot learn from data, but it represents
the gradual slide between clinical bands: a breathing rate of 22 is partly "borderline" and partly "high", not
suddenly abnormal at one cut-off. It also encodes clinicians' rules and takes inputs MIMIC does not have (level of
response, mobility and injury). The two are joined in series: the model's concern score is one of the fuzzy layer's
ten inputs, so it shapes the final severity without deciding it alone. Every decision can also be explained, because
the result screen lists the rules that fired. On the 28 scenarios, the hybrid agreed with the senior consultant on
71% of cases; the model alone agreed on 43%.

**Why a safety override?** Centroid defuzzification averages every rule that fires. One dangerous finding, such as a
critically low oxygen saturation, can be pulled down by several normal readings that fire milder rules, and the
patient ends up Urgent. Triage scales such as SATS handle this with discriminators that override the total score;
the override does the same here. Any Immediate-tier rule firing at 0.5 or more gives Immediate. The 0.5 threshold
sat in the gap between the firing strengths of the development scenarios rated Immediate and those that were not. In
development testing, adding the override raised agreement with the clinician's ratings on 12 scenarios from 5 to 8.

**Why rewrite the runtime in NumPy?** SciPy, scikit-learn and XGBoost could not be packaged for Android, and
scikit-fuzzy depends on SciPy (see [app/BUILD.md](app/BUILD.md)). So the trained model was exported to JSON and both
halves were rewritten in plain NumPy. Two details mattered. XGBoost 3 stores a separate starting value for each
class, which must be added. And XGBoost compares inputs with split thresholds in 32-bit floats: with 64-bit
comparisons, a value lying exactly on a split went down the wrong branch. The NumPy model matched the library to
3.5 × 10<sup>-7</sup> on 5,000 validation patients, and the full pipeline gave identical categories on 328 of 328
cases on two phones.

**Why calibrate, and why on the validation set?** The fuzzy layer reads the concern score against fixed bands (low,
moderate, high), so the probabilities have to mean what they say. SMOTE and the class weights deliberately push the
rare classes' raw probabilities up. Calibrating on the training data would fit to predictions the model has already
learned, so it would understate uncertainty. Calibrating on the test set would leak into the final evaluation. The
validation set is unseen in training and kept apart from the test set, so the test results remain an honest
measure. Platt (sigmoid) scaling fits only two numbers per class.

**Other choices**
- *No leakage anywhere:* medians, the most common complaint, the scaler and SMOTE are all learned from the training
  set only, then applied unchanged to validation and test.
- *SMOTE only up to the Very Urgent count:* the two rare classes (Immediate and Routine) were raised to the Very
  Urgent count, not to the majority class, to limit how much synthetic data the model learns from.
- *Class weights 6.0 and 1.5:* a 12-pair weight grid showed a trade-off between Immediate and Very Urgent recall.
  This pair protected Immediate recall without collapsing Very Urgent.
- *Default hyperparameters:* a tuned model (learning rate 0.2, depth 9, 400 boosting rounds) was tried and rejected because it
  lowered Immediate and Very Urgent recall on the validation set.
- *Concern score as a sum:* P(Immediate) + P(Very Urgent), not their average. An average cannot exceed 0.5, so the
  fuzzy "high" band would be unreachable.
- *One-hot complaints:* a single integer code would imply a false order between categories such as "Respiratory" and
  "Trauma".

## Quick start

```bash
git clone https://github.com/<your-username>/EdgeTriage.git
cd EdgeTriage
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/train.py --data-dir data/synthetic --out-dir outputs/demo   # whole pipeline, about 5 s
pytest                                                                       # 26 tests
```

Or open [notebooks/EdgeTriage_walkthrough.ipynb](notebooks/EdgeTriage_walkthrough.ipynb), which runs every step on
the synthetic sample with explanations. The repository's tests were run with Python 3.13, NumPy 2.5, pandas 3.0,
scikit-learn 1.9, XGBoost 3.4, imbalanced-learn 0.14 and scikit-fuzzy 0.5.

## Repository layout

```
engine/      NumPy-only runtime that ships on the phone (ml_core, fuzzy_engine, pipeline, fuzzy_params.json)
src/         training pipeline: cohort, complaint categories, preprocessing, XGBoost, calibration, export
scripts/     command-line entry points: synthetic data, training, golden tests, rules document, app staging
app/         Kivy Android app (UI, local database, CSV export) and its assets
models/demo/ demonstration model trained on synthetic data (not clinically meaningful)
data/        synthetic sample and the 28 evaluation scenario inputs; real data goes in data/mimic/ (ignored)
tests/       pytest suite, including parity with XGBoost and scikit-fuzzy
notebooks/   walkthrough notebook on synthetic data
docs/        architecture, rule base, data access
```

## Limitations and next steps

- **No patient was involved.** The evaluation used 28 written scenarios, so clinical efficacy is not established.
- **The model learned from US data.** MIMIC-IV-ED comes from one Boston hospital and uses ESI labels; UCH patients and
  triage practice differ.
- **The ML component is below target** (best per-category F1 0.659), and its errors concentrate on the Urgent versus
  Very Urgent boundary.
- **Data entry is slow.** Typing readings made the app slower than paper in the timed test.
- **Age is recorded but not used by the model** (added to the app in version 1.3).

Next steps: a rule that adds up several moderately abnormal findings (asked for by the senior consultant);
retraining and recalibrating on UCH records; adding age, symptom history and examination findings; faster input (for
example, readings taken straight from a connected device); and a prospective shadow-mode study after ethical
clearance. Clinical use in Nigeria would also need registration with NAFDAC as software as a medical device.

## How I used AI tools

I designed EdgeTriage and made its design and clinical-rule decisions with input from two clinicians. I ran every
experiment in Google Colab and on my phone, and I checked and validated every result reported here. I used AI tools
as collaborators: Claude (Anthropic) drafted much of the code, including the NumPy runtime, the Android app and the
scripts in this repository, and helped with analysis and writing. TRAE, an AI coding agent, ran the Android build
steps. I reviewed and tested all of the code.

## Citation

If you refer to this work, please cite the thesis:

> Adeoye, O.A. 2026. *Development of an offline edge-based triage decision support system for emergency departments
> using hybrid fuzzy logic and machine learning.* B.Sc. project, Department of Industrial and Production Engineering,
> University of Ibadan.

A machine-readable version is in [CITATION.cff](CITATION.cff). If you use MIMIC, cite it as PhysioNet asks:

- Johnson, A., Bulgarelli, L., Pollard, T., Celi, L.A., Mark, R. and Horng, S. 2023. MIMIC-IV-ED (version 2.2).
  PhysioNet. https://doi.org/10.13026/5ntk-km72
- Johnson, A.E.W. et al. 2023. MIMIC-IV, a freely accessible electronic health record dataset. *Scientific Data* 10: 1.
- Pollard, T. et al. 2026. PhysioNet as a global platform for biomedical research. *Nature Health*.
  https://doi.org/10.1038/s44360-026-00096-z

## Acknowledgements

Supervised by Prof. Victor Oladokun, Department of Industrial and Production Engineering, University of Ibadan. The
rule base and the evaluation ratings came from two clinicians at UCH, Ibadan. Icons: Material Symbols by Google
(Apache License 2.0).

## Licence

No licence has been chosen yet, so all rights are reserved for now. You are welcome to read the code; please ask
before reusing it.

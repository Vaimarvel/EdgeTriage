# Architecture

## From inputs to a queue position

```mermaid
flowchart TD
    subgraph Inputs["Entered at triage"]
        V["6 vital signs<br/>resp rate, pulse, systolic, diastolic, temperature, SpO2"]
        C["Chief complaint<br/>(list of 44, mapped to 11 categories)"]
        Q["Level of response (AVPU), mobility, injury"]
    end
    V --> F23["23 model features<br/>scaled vitals + missing flags + one-hot complaint"]
    C --> F23
    F23 --> X["XGBoost, 400 trees<br/>softmax over 4 classes"]
    X --> P["Platt calibration<br/>one sigmoid per class"]
    P --> S["Concern score = P(Immediate) + P(Very Urgent)"]
    V --> FZ["Mamdani fuzzy layer, 54 rules<br/>min for AND, max for OR, centroid"]
    Q --> FZ
    S --> FZ
    FZ --> SEV["Severity 0-100<br/>Routine &lt;25, Urgent &lt;50, Very Urgent &lt;75, Immediate"]
    SEV --> OV{"Any Immediate-tier rule<br/>firing at 0.5 or more?"}
    OV -- yes --> IMM["Immediate"]
    OV -- no --> CAT["Category from severity"]
    IMM --> FL["Floors: psychiatric, named complaint,<br/>pregnancy blood pressure"]
    CAT --> FL
    FL --> OUT["Category, severity, reasons"]
    OUT --> QU["Queue: category, then severity, then arrival"]
```

## Why a hybrid

The ML component learns from 403,583 real visits but sees only what MIMIC records: vital signs and the complaint.
Level of response, mobility and injury, which matter at the bedside and in the paper TEWS, are not in MIMIC, so they
can only enter through rules. The fuzzy layer also makes the decision explainable: the result screen shows the rules
that fired, in plain words.

## Why the safety layers

Centroid defuzzification blends every rule that fires, so one critical finding can be averaged down by several normal
ones. In triage scales such as SATS, a single discriminator overrides the general score. The override restores that:
a critical rule firing at 0.5 or more gives Immediate whatever the blend. The 0.5 threshold separated the confirmed
Immediate and non-Immediate development scenarios. The complaint and pregnancy floors came from the clinicians'
written answers.

## Training pipeline (src/edgetriage)

| Step | Module | What it does |
|---|---|---|
| Cohort | `data.py` | Celsius, at most 1 vital missing, ESI 1-5, adults, complaint categories, ESI to 4 classes, physiological limits |
| Complaints | `complaints.py` | keyword rules, first match wins; whole-word matching |
| Features | `features.py` | 70/15/15 stratified split; training-set medians and mode; scaling; one-hot; SMOTE on train only |
| Model | `model.py` | XGBoost with class weights (Immediate 6.0, Very Urgent 1.5); sigmoid calibration on validation |
| Export | `export.py` | trees, base scores, Platt parameters, scaler and medians to JSON for the NumPy engine |
| Evaluation | `evaluate.py` | accuracy, per-class F1 and AUC-ROC, severe-versus-not AUC-ROC, Immediate Brier score |

## On the phone (engine/)

`engine/` holds the exact runtime that ships in the app: `ml_core.py`, `fuzzy_engine.py`, `pipeline.py` and the frozen
rule base `fuzzy_params.json` (version frozen-1). It needs only NumPy. The tests check it against XGBoost with
scikit-learn and against scikit-fuzzy.

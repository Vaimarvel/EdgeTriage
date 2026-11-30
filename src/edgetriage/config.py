"""Constants shared by the EdgeTriage training pipeline.

Every value here is the one used in the final-year project (thesis Sections 3.5 and 3.6). Change them only on purpose:
the frozen on-device model and the reported results depend on them.
"""

# The six vital signs the machine-learning model is trained on (Section 3.4.4). Temperature is converted to Celsius.
CONTINUOUS_COLS = ["resprate", "heartrate", "sbp", "dbp", "temperature_c", "o2sat"]

# A record is kept only if at most this many of the six vital signs are missing (Section 3.5.4).
MAX_MISSING_VITALS = 1

# Adults only: the age comes from the MIMIC-IV 'patients' table (anchor_age).
MIN_AGE = 18

# Hard physiological limits (thesis Table 3.2). Values outside them are treated as data-entry errors and the record
# is dropped. They are deliberately wider than the fuzzy 'critical' bands, which handle real but extreme values.
BOUNDS = {
    "resprate": (4, 60),
    "heartrate": (20, 250),
    "sbp": (40, 300),
    "dbp": (20, 200),
    "temperature_c": (28, 43),
    "o2sat": (50, 100),
}

# ESI (5 levels, MIMIC-IV-ED 'acuity') mapped to the 4-level TEWS-equivalent categories used at triage (Section 3.5.5).
ESI_TO_CATEGORY = {1: "Immediate", 2: "Very Urgent", 3: "Urgent", 4: "Routine", 5: "Routine"}
CATEGORIES = ["Routine", "Urgent", "Very Urgent", "Immediate"]

# Chief-complaint categories (one-hot encoded; the order carries no meaning). -1 means "no complaint recorded".
COMPLAINT_CATEGORIES = list(range(11))
COMPLAINT_NAMES = {
    0: "Others", 1: "Respiratory", 2: "Cardiovascular", 3: "Neurological", 4: "Gastrointestinal", 5: "Trauma",
    6: "Obstetric or gynaecological", 7: "Genitourinary", 8: "Psychiatric", 9: "Musculoskeletal",
    10: "Systemic or metabolic",
}

# Data partitioning (Section 3.5.10): 70 / 15 / 15, stratified on the category.
TEST_AND_VAL_SHARE = 0.30
RANDOM_STATE = 42

# Final model (Section 3.6): default XGBoost hyperparameters, SMOTE-balanced training data and these per-class sample
# weights. Tuned hyperparameters were tried and rejected because they lowered Immediate and Very Urgent recall.
CLASS_WEIGHTS = {"Immediate": 6.0, "Very Urgent": 1.5, "Urgent": 1.0, "Routine": 1.0}

"""Splitting and preprocessing (thesis Sections 3.5.6 to 3.5.10).

Rule throughout: anything learned from data (medians, the most common complaint, the scaler, SMOTE) is learned from
the training set only and then applied unchanged to validation and test, so no information leaks from held-out data.
"""
from dataclasses import dataclass

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from .config import COMPLAINT_CATEGORIES, CONTINUOUS_COLS, RANDOM_STATE, TEST_AND_VAL_SHARE

MISSING_FLAG_COLS = [f"{c}_missing" for c in CONTINUOUS_COLS]
CC_DUMMY_COLS = [f"cc_cat_{k}" for k in COMPLAINT_CATEGORIES]
FEATURE_COLS = CONTINUOUS_COLS + MISSING_FLAG_COLS + CC_DUMMY_COLS          # 23 model inputs, in this order


@dataclass
class Prepared:
    """Model-ready data plus everything learned from the training set."""
    X_train: pd.DataFrame
    y_train: pd.Series
    X_val: pd.DataFrame
    y_val: pd.Series
    X_test: pd.DataFrame
    y_test: pd.Series
    scaler: StandardScaler
    train_medians: pd.Series
    train_mode_complaint: int


def split(cohort):
    """70 / 15 / 15 split, stratified on the triage category, with a fixed seed."""
    train, temp = train_test_split(cohort, test_size=TEST_AND_VAL_SHARE, stratify=cohort["urgency_category"],
                                   random_state=RANDOM_STATE)
    val, test = train_test_split(temp, test_size=0.50, stratify=temp["urgency_category"], random_state=RANDOM_STATE)
    return train.copy(), val.copy(), test.copy()


def prepare(cohort):
    """Split, then: missing-value flags, median imputation, complaint-mode imputation, scaling, one-hot encoding."""
    train, val, test = split(cohort)
    sets = (train, val, test)

    for df in sets:                                              # "was this value missing?" is a fact about the row
        for col in CONTINUOUS_COLS:
            df[f"{col}_missing"] = df[col].isna().astype(int)

    train_medians = train[CONTINUOUS_COLS].median()
    for df in sets:
        df[CONTINUOUS_COLS] = df[CONTINUOUS_COLS].fillna(train_medians)

    recorded = train.loc[train["chiefcomplaint_category"] != -1, "chiefcomplaint_category"]
    train_mode_complaint = int(recorded.mode()[0])
    for df in sets:
        df["chiefcomplaint_category"] = df["chiefcomplaint_category"].replace(-1, train_mode_complaint)

    scaler = StandardScaler()
    train[CONTINUOUS_COLS] = scaler.fit_transform(train[CONTINUOUS_COLS])
    val[CONTINUOUS_COLS] = scaler.transform(val[CONTINUOUS_COLS])
    test[CONTINUOUS_COLS] = scaler.transform(test[CONTINUOUS_COLS])

    out = []
    for df in sets:                       # the same fixed category list, so every set gets all 11 columns
        dummies = pd.get_dummies(df["chiefcomplaint_category"].astype(pd.CategoricalDtype(COMPLAINT_CATEGORIES)),
                                 prefix="cc_cat")
        df = pd.concat([df, dummies], axis=1)
        out.append((df[FEATURE_COLS].astype(float), df["urgency_category"]))
    (X_train, y_train), (X_val, y_val), (X_test, y_test) = out
    return Prepared(X_train, y_train, X_val, y_val, X_test, y_test, scaler, train_medians, train_mode_complaint)


def oversample(X_train, y_train):
    """SMOTE on the training set only: Immediate and Routine (the rare classes) are raised to the Very Urgent count.

    This is a deliberate middle ground, not full balance with Urgent (the majority class).
    """
    from imblearn.over_sampling import SMOTE

    target = int(y_train.value_counts()["Very Urgent"])
    smote = SMOTE(sampling_strategy={"Immediate": target, "Routine": target}, random_state=RANDOM_STATE)
    return smote.fit_resample(X_train, y_train)

"""The chief-complaint keyword rules sort free text into the 11 categories, first match winning."""
import numpy as np
import pytest

from edgetriage.complaints import categorize_complaint


@pytest.mark.parametrize("text, code", [
    ("chest pain", 2), ("CP", 2), ("dyspnea", 1), ("abd pain, n/v", 4), ("s/p fall", 5), ("headache", 3),
    ("weakness", 3),                      # unqualified weakness stays neurological (recall first for stroke)
    ("generalized weakness", 10),         # whole-body weakness is systemic, checked before category 3
    ("vaginal bleeding", 6), ("dysuria", 7), ("si", 8), ("r knee pain", 9), ("fever", 10),
    ("hyperglycemia", 0),                 # a diagnosis name, deliberately not matched
    ("rash", 0), ("transfer", 0),
])
def test_examples(text, code):
    assert categorize_complaint(text) == code


def test_short_terms_need_whole_words():
    assert categorize_complaint("cpr") == 0          # 'cp' must not match inside 'cpr'
    assert categorize_complaint("sinus pain") == 0   # 'si' must not match inside 'sinus'


def test_missing_complaint_is_minus_one():
    assert categorize_complaint(np.nan) == -1
    assert categorize_complaint(None) == -1

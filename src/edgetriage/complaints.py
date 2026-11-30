"""Chief-complaint categorisation (thesis Section 3.4.5).

MIMIC-IV-ED records the chief complaint as short free text ("abd pain, n/v", "s/p fall", "cp"). These keyword rules
sort it into 11 categories. The order of the checks matters: the first match wins, and the more urgent groups are
checked first. Whole-word matching (\\b) stops short terms such as "si" or "cp" matching inside longer words.
"""
import re

import pandas as pd

# Each entry: (category code, pattern). Checked from top to bottom.
_RULES = [
    # 10 Systemic: checked first so that whole-body weakness is not caught by the bare "weakness" term in category 3.
    (10, r"\b(?:generalized weakness|weakness all over|diffuse weakness|global weakness|bilateral weakness|"
         r"body weakness|weak all over)\b"),
    # 2 Cardiovascular (checked early for its high acuity)
    (2, r"\b(?:chest pain|cp|palpitation|palp|syncope|presyncope|tachycardia|hypotension|hypertension)\b"),
    # 1 Respiratory
    (1, r"\b(?:dyspnea|sob|shortness of breath|asthma|cough|wheezing|stridor|hypoxia)\b"),
    # 3 Neurological. Unqualified or one-sided weakness stays here on purpose (recall first for stroke).
    (3, r"\b(?:headache|seizure|stroke|altered mental status|ams|confusion|dizziness|numbness|weakness|focal deficit)\b"),
    # 4 Gastrointestinal
    (4, r"\b(?:abd pain|abdominal pain|n/v|n/v/d|nausea|vomiting|diarrhea|brbpr|rectal pain|epigastric|gi bleed)\b"),
    # 5 Trauma
    (5, r"\b(?:fall|s/p fall|mvc|accident|assault|laceration|head injury|wound|trauma|burn|stab|gunshot)\b"),
    # 6 Obstetric or gynaecological
    (6, r"\b(?:vaginal bleeding|pregnancy|pregnant|pelvic pain|cramping|spotting|ob/gyn)\b"),
    # 7 Genitourinary
    (7, r"\b(?:dysuria|hematuria|urinary retention|uti|flank pain|foley|kidney stone)\b"),
    # 8 Psychiatric
    (8, r"\b(?:si|suicidal|anxiety|depression|psych|etoh|substance|overdose|hallucinations|agitation)\b"),
    # 9 Musculoskeletal
    (9, r"\b(?:knee|shoulder|ankle|hip|arm|leg|foot|toe|back|neck)\b.*\bpain\b|\b(?:arthralgia|myalgia|back pain|neck pain)\b"),
    # 10 Systemic or metabolic. "hyperglycemia" and "hypoglycemia" are left out on clinical advice: they are diagnosis
    # names, not the words a patient or triage nurse uses for a presenting complaint.
    (10, r"\b(?:fever|chills|ili|anemia|fatigue|dehydration|malaise)\b"),
]
_COMPILED = [(code, re.compile(p)) for code, p in _RULES]


def categorize_complaint(complaint):
    """Returns the category code (0-10) for one chief-complaint text, or -1 when no complaint was recorded.

    Text that matches no rule is category 0 (Others).
    """
    if complaint is None or pd.isna(complaint):
        return -1
    c = str(complaint).lower()
    for code, pattern in _COMPILED:
        if pattern.search(c):
            return code
    return 0

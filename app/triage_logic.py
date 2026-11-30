"""EdgeTriage app logic: pure Python, no Kivy, so it can be tested on a laptop.
Complaint list, input checks, display-only blood-pressure labels, queue ordering, CSV text and the on-device self-test."""
import csv
import io
import json

APP_VERSION = "1.3.0"
CATEGORIES = ["Routine", "Urgent", "Very Urgent", "Immediate"]
RANK = {c: i for i, c in enumerate(CATEGORIES)}

# Complaint list shown to the nurse (DRAFT: for clinician review).
# (label, model category code, named complaint flag or None)
# Codes: 0 Others, 1 Respiratory, 2 Cardiovascular, 3 Neurological, 4 Gastrointestinal, 5 Trauma,
# 6 Pregnancy-related, 7 Genitourinary, 8 Psychiatric, 9 Musculoskeletal, 10 Systemic/Metabolic
COMPLAINTS = [
    ("Difficulty breathing", 1, None),
    ("Cough", 1, None),
    ("Asthma attack / wheeze", 1, None),
    ("Chest pain", 2, "chest_pain"),
    ("Palpitations", 2, None),
    ("Fainting / collapse", 2, None),
    ("High blood pressure / BP check", 2, None),
    ("Headache", 3, "headache"),
    ("Seizure / convulsion", 3, None),
    ("Weakness of arm or leg / stroke symptoms", 3, None),
    ("Confusion / reduced responsiveness", 3, None),
    ("Dizziness", 3, None),
    ("Abdominal pain", 4, "abdominal_pain"),
    ("Vomiting / diarrhoea", 4, None),
    ("Vomiting blood / rectal bleeding", 4, None),
    ("Unable to pass stool", 4, None),
    ("Road traffic collision", 5, None),
    ("Fall", 5, None),
    ("Burns", 5, None),
    ("Wound / laceration", 5, None),
    ("Assault / gunshot / stab", 5, None),
    ("Animal (dog) bite", 5, None),
    ("Pregnancy: antenatal review / other", 6, None),
    ("Pregnancy: headache", 6, "headache"),
    ("Pregnancy: abdominal pain", 6, "abdominal_pain"),
    ("Pregnancy: convulsion", 6, None),
    ("Pregnancy: vaginal bleeding", 6, None),
    ("Unable to pass urine", 7, None),
    ("Flank / loin pain", 7, None),
    ("Blood in urine", 7, None),
    ("Agitation / aggression", 8, None),
    ("Thoughts of self-harm", 8, None),
    ("Anxiety / low mood", 8, None),
    ("Hallucinations", 8, None),
    ("Alcohol or substance intoxication", 8, None),
    ("Back pain", 9, None),
    ("Limb or joint pain", 9, None),
    ("Neck pain", 9, None),
    ("Fever", 10, None),
    ("Generalised weakness / fatigue", 10, None),
    ("Suspected poisoning / overdose", 0, None),
    ("Medication refill / follow-up review", 0, None),
    ("Other gynaecological problem (not pregnant)", 0, None),
    ("Other complaint", 0, None),
]
OTHER_COMPLAINT = "Other complaint"
# Alphabetical in the list, except "Other complaint", which always comes last (clinician feedback, 19 Nov 2026).
COMPLAINTS = sorted(COMPLAINTS, key=lambda c: (c[0] == OTHER_COMPLAINT, c[0].lower()))
COMPLAINT_LABELS = [c[0] for c in COMPLAINTS]
_BY_LABEL = {c[0]: c for c in COMPLAINTS}

# Extra words the search box also matches (abbreviations and everyday terms used at triage).
# They only help the nurse find an entry; they never change which category a complaint belongs to.
SEARCH_WORDS = {
    "Difficulty breathing": "shortness of breath sob breathless dyspnoea dyspnea respiratory distress",
    "Asthma attack / wheeze": "wheezing",
    "Chest pain": "chest tightness",
    "Fainting / collapse": "syncope faint collapsed passed out",
    "High blood pressure / BP check": "hypertension bp",
    "Seizure / convulsion": "fit fits epilepsy",
    "Weakness of arm or leg / stroke symptoms": "stroke cva paralysis hemiplegia",
    "Confusion / reduced responsiveness": "altered consciousness unconscious drowsy",
    "Abdominal pain": "stomach ache belly",
    "Vomiting / diarrhoea": "diarrhea stooling gastroenteritis",
    "Vomiting blood / rectal bleeding": "haematemesis hematemesis melaena gi bleed",
    "Unable to pass stool": "constipation",
    "Road traffic collision": "rtc rta accident crash okada motorcycle",
    "Assault / gunshot / stab": "gsw stab wound violence",
    "Animal (dog) bite": "dog bite snake",
    "Pregnancy: vaginal bleeding": "pv bleeding",
    "Pregnancy: convulsion": "eclampsia fit",
    "Unable to pass urine": "urinary retention",
    "Blood in urine": "haematuria hematuria",
    "Agitation / aggression": "violent psychiatric",
    "Thoughts of self-harm": "suicidal",
    "Anxiety / low mood": "depression",
    "Alcohol or substance intoxication": "drunk drugs",
    "Fever": "pyrexia temperature malaria",
    "Generalised weakness / fatigue": "tired",
    "Suspected poisoning / overdose": "poison",
    "Medication refill / follow-up review": "drugs review",
}


def search_complaints(query):
    """Complaint labels matching every word typed (in the label or its search words), in list order.
    'Other complaint' is always offered last, so the nurse is never left without a choice."""
    words = query.lower().split()
    hits = [lab for lab in COMPLAINT_LABELS
            if lab != OTHER_COMPLAINT and all(w in (lab + " " + SEARCH_WORDS.get(lab, "")).lower() for w in words)]
    return hits + [OTHER_COMPLAINT]


# Age: recorded for the clinician and the log only. The model and the rules do not use it in this version.
AGE_MIN, AGE_MAX = 18, 120
AGE_CHILD_MESSAGE = ("EdgeTriage is for adults aged 18 and over: its model was built from adult records only. "
                     "Triage this patient with the paediatric process.")


def check_age(text, unknown=False):
    """Returns (age as an int, or None when not known; error message or None)."""
    if unknown:
        return None, None
    t = str(text).strip()
    if t == "":
        return None, "Enter the patient's age in years, or tap 'Not known'."
    if not t.isdigit():
        return None, "Age must be a whole number of years."
    a = int(t)
    if a < AGE_MIN:
        return None, AGE_CHILD_MESSAGE
    if a > AGE_MAX:
        return None, f"Age must be between {AGE_MIN} and {AGE_MAX} years. Check the entry."
    return a, None


def age_text(age):
    return "age not known" if age is None else f"{age} years"


# Clinician override: the nurse or doctor may change the category; the system's own category is always kept.
OVERRIDE_REASONS = [
    "History or examination findings",
    "Age or another risk factor",
    "Reading taken again or corrected",
    "Clinical judgement",
    "Other (write a short note)",
]
NOTE_MAX = 120


def check_override(system_category, chosen, reason, note):
    """Validates an override. Returns (fields to save, error message or None).
    Choosing the system's own category removes any override (no reason needed)."""
    note = (note or "").strip()[:NOTE_MAX]
    if chosen not in RANK:
        return None, "Choose a category."
    if chosen == system_category:
        return {"category": system_category, "override_category": None, "override_reason": None,
                "override_note": None}, None
    if reason not in OVERRIDE_REASONS:
        return None, "Choose a reason for the override."
    if reason.startswith("Other") and not note:
        return None, "Write a short note for 'Other'."
    return {"category": chosen, "override_category": chosen, "override_reason": reason, "override_note": note or None}, None


def override_line(e):
    """One line for the result screen, or '' when the system's category stands."""
    if not e.get("override_category"):
        return ""
    sys_cat = e.get("system_category") or "?"
    text = f"Clinician override: {sys_cat} changed to {e['override_category']}. Reason: {e.get('override_reason') or '-'}"
    if e.get("override_note"):
        text += f" ({e['override_note']})"
    return text + "."

AVPU_OPTIONS = [("Alert", 4), ("Voice", 3), ("Pain", 2), ("Unresponsive", 1)]
MOBILITY_OPTIONS = [("Walking", 0), ("Assisted", 1), ("Stretcher", 2)]
INJURY_OPTIONS = [("No", 0), ("Yes", 1)]
DANGER_OPTIONS = [("No", 0), ("Yes", 1)]

# key, caption, unit, lowest and highest possible value (the physiological bounds used in the thesis, Section 3.5.7)
FIELDS = [
    ("resprate", "Resp rate", "breaths/min", 4, 60),
    ("heartrate", "Pulse rate", "beats/min", 20, 250),
    ("sbp", "Systolic BP", "mmHg", 40, 300),
    ("dbp", "Diastolic BP", "mmHg", 20, 200),
    ("temperature_c", "Temperature", "°C", 28, 43),
    ("o2sat", "SpO2", "%", 50, 100),
]


def is_pregnancy_complaint(label):
    entry = _BY_LABEL.get(label)
    return bool(entry and entry[1] == 6)


# SpO2 unavailable (no pulse oximeter). DRAFT values pending clinician confirmation.
# With signs of low oxygen (visible blueness, severe breathing difficulty, confusion) the rules are given a critically low
# value; without signs, the training-set median is used. Either way the model is told the value was missing.
SPO2_IF_SIGNS = 84.0
SPO2_MEDIAN_DEFAULT = 99.0


def build_inputs(complaint_label, avpu, mobility, trauma, danger, raw, spo2_unavailable=False, spo2_signs=None,
                 spo2_median=SPO2_MEDIAN_DEFAULT):
    """Checks the form. Returns (values for the pipeline, list of error messages)."""
    errors = []
    if complaint_label not in _BY_LABEL:
        errors.append("Choose the presenting complaint.")
    if avpu is None:
        errors.append("Choose the level of response (Alert, Voice, Pain, Unresponsive).")
    if mobility is None:
        errors.append("Choose how the patient arrived (Walking, Assisted, Stretcher).")
    if trauma is None:
        errors.append("Say whether there is an injury.")
    pregnancy = is_pregnancy_complaint(complaint_label)
    if pregnancy and danger is None:
        errors.append("Say whether a pregnancy danger sign is present.")
    values = {}
    for key, caption, unit, lo, hi in FIELDS:
        if key == "o2sat" and spo2_unavailable:
            if spo2_signs is None:
                errors.append("SpO2 is not available: say whether there are signs of low oxygen.")
            continue
        text = str(raw.get(key, "")).strip().replace(",", ".")
        if text == "":
            errors.append(f"Enter {caption}.")
            continue
        try:
            v = float(text)
        except ValueError:
            errors.append(f"{caption} is not a number.")
            continue
        if not (lo <= v <= hi):
            errors.append(f"{caption} must be between {lo} and {hi} {unit}. Check the reading.")
            continue
        values[key] = v
    if "sbp" in values and "dbp" in values and values["dbp"] >= values["sbp"]:
        errors.append("Diastolic BP must be lower than systolic BP.")
    if errors:
        return None, errors
    if spo2_unavailable:
        values["o2sat"] = SPO2_IF_SIGNS if spo2_signs else float(spo2_median)
        values["o2sat_missing"] = True
        values["o2sat_source"] = ("estimated: signs of low oxygen present" if spo2_signs
                                  else "estimated: no signs of low oxygen")
    else:
        values["o2sat_missing"] = False
        values["o2sat_source"] = "measured"
    _, cc_cat, flag = _BY_LABEL[complaint_label]
    values.update(avpu=float(avpu), mobility=float(mobility), trauma=float(trauma), cc_cat=int(cc_cat),
                  flag=flag, danger_sign=bool(danger) if pregnancy else False)
    return values, []


def fix_temperature(text):
    """Some keyboards have no decimal point. A whole number from 280 to 430 cannot be a temperature in °C,
    so it is read as tenths (366 -> 36.6). Anything else is left as typed."""
    t = str(text).strip().replace(",", ".")
    if t.isdigit() and 280 <= int(t) <= 430:
        return f"{int(t) / 10:.1f}"
    return t


def keypad_apply(text, key, max_len=6):
    """The in-app number pad (the phone's own keyboard has no reliable decimal point). Returns the new text."""
    if key == "DEL":
        return text[:-1]
    if key == "CLR":
        return ""
    if key == ".":
        if "." in text:
            return text
        return "0." if text == "" else (text if len(text) >= max_len else text + ".")
    if key.isdigit():
        if len(text) >= max_len:
            return text
        if text == "0":
            return key
        return text + key
    return text


# Display-only extra rule layered on top of the frozen pipeline (NOT part of the evaluated system, pending clinician confirmation)
APP_FLAG_FLOOR = {}   # no app-only floors: the category is exactly the evaluated system's output


def apply_app_floor(category, flag):
    floor = APP_FLAG_FLOOR.get(flag)
    if floor and RANK[floor] > RANK[category]:
        return floor, "Hypoglycaemia and hyperglycaemia are rated at least Very Urgent in this app version (clinician confirmation pending)."
    return category, None


def bp_labels(sbp, dbp, avpu):
    """Display-only information for the clinician. These labels never change the category."""
    if sbp >= 180 or dbp >= 120:
        if avpu >= 4:
            return ["Severely high blood pressure (hypertensive urgency range, patient alert). Shown for information; it does not change the category."]
        return ["Severely high blood pressure with reduced responsiveness (possible hypertensive emergency). Shown for information; it does not change the category."]
    if sbp >= 140 or dbp >= 90:
        return ["High blood pressure (hypertension). Shown for information; it does not change the category."]
    if sbp >= 121 or dbp >= 81:
        return ["Mildly raised blood pressure (borderline hypertension). Shown for information; it does not change the category."]
    if sbp < 90 or dbp < 60:
        return ["Low blood pressure (hypotension). Shown for information; the rules have already weighed it."]
    return []


VAR_WORDS = {"resprate": "respiratory rate", "heartrate": "pulse rate", "sbp": "systolic BP", "dbp": "diastolic BP",
             "temperature": "temperature", "spo2": "SpO2", "avpu": "level of response", "mobility": "arrival",
             "trauma": "injury", "ml_score": "the model's concern score"}


def sentence(text):
    return text[:1].upper() + text[1:]
UNITS = {"resprate": "/min", "heartrate": "/min", "sbp": " mmHg", "dbp": " mmHg", "temperature": " C", "spo2": "%"}
TERM_WORDS = {"critical": "critical", "critical_low": "critically low", "critical_high": "critically high",
              "very_low": "very low", "low": "low", "borderline": "borderline", "normal": "normal", "high": "high",
              "elevated": "elevated", "accept": "acceptable", "accept_low": "normal or slightly low", "severe": "severely raised",
              "mild_low": "mildly low", "hypothermic": "hypothermic (below 35 C)", "unresponsive": "unresponsive",
              "pain": "responding to pain only", "voice": "responding to voice only", "alert": "alert", "walking": "walking",
              "assisted": "assisted", "stretcher": "on a stretcher", "absent": "absent", "present": "present",
              "moderate": "moderate", "routine": "Routine", "urgent": "Urgent", "very_urgent": "Very Urgent",
              "immediate": "Immediate"}
VITALS = ("resprate", "heartrate", "sbp", "dbp", "spo2", "temperature")
NORMALISH = ("normal", "accept", "accept_low")


def _chain(node, op):
    """Flattens nested AND (or OR) nodes into a list of nodes."""
    if "term" in node or node["op"] != op:
        return [node]
    return _chain(node["a"], op) + _chain(node["b"], op)


def _term_text(var, label, reading):
    word = TERM_WORDS.get(label, label.replace("_", " "))
    name = VAR_WORDS.get(var, var)
    if var in UNITS and reading.get(var) is not None:
        v = reading[var]
        shown = f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
        return f"{name} ({shown}{UNITS[var]}) is {word}"
    if var == "ml_score" and reading.get(var) is not None:
        return f"{name} ({reading[var]:.2f}) is {word}"
    return f"{name} is {word}"


def condition_text(node, reading):
    """Turns a rule's IF part into a plain sentence fragment."""
    if "term" in node:
        return _term_text(node["term"][0], node["term"][1], reading)
    if node["op"] == "or":
        parts = _chain(node, "or")
        terms = [p["term"] for p in parts if "term" in p]
        if len(terms) == len(parts) and len({t[0] for t in terms}) == 1:
            var = terms[0][0]
            words = [TERM_WORDS.get(t[1], t[1]) for t in terms]
            return f"{VAR_WORDS.get(var, var)} is " + ", ".join(words[:-1]) + (" or " if len(words) > 1 else "") + words[-1]
        return " or ".join(condition_text(p, reading) for p in parts)
    parts = _chain(node, "and")
    def normalish(p):
        if "term" in p:
            return p["term"][0] in VITALS and p["term"][1] in NORMALISH
        return p["op"] == "or" and all(normalish(q) for q in _chain(p, "or"))
    normal_vitals = [p for p in parts if normalish(p)]
    rest = [p for p in parts if p not in normal_vitals]
    texts = []
    if len(normal_vitals) >= 3:
        texts.append("all the measured vital signs are normal")
    else:
        rest = parts
    texts += [condition_text(p, reading) for p in rest]
    return " and ".join(texts)


def strength_word(s):
    return "strong" if s >= 0.8 else ("moderate" if s >= 0.5 else "weak")


def reading_dict(v, ml_score):
    return {"resprate": v["resprate"], "heartrate": v["heartrate"], "sbp": v["sbp"], "dbp": v["dbp"],
            "temperature": v["temperature_c"], "spo2": v["o2sat"], "ml_score": ml_score}


def fuzzy_inputs(v, ml_score):
    return dict(resprate=v["resprate"], heartrate=v["heartrate"], sbp=v["sbp"], dbp=v["dbp"], temperature=v["temperature_c"],
                spo2=v["o2sat"], avpu=v["avpu"], mobility=v["mobility"], trauma=v["trauma"], ml_score=ml_score)


def explain(rules, firing, v, result):
    """Plain-language explanation. Returns lines tagged T (headline), B (bullet), N (note), S (scale)."""
    reading = reading_dict(v, result["ml_score"])
    cat = result["category"]
    lines = []
    mech = result.get("mechanism", "")
    ranked_rules = sorted(((f, i) for i, f in enumerate(firing) if f >= 0.2), reverse=True)
    if mech.startswith("override"):
        idx = result.get("override_indices") or []
        if idx:
            strongest = max((firing[i], i) for i in idx)
            text = condition_text(rules[strongest[1]]["if"], reading)
        else:
            text = mech[len("override: "):]
        lines.append(f"T:Immediate, because a safety rule fired: {text}. Safety rules always raise the category to Immediate "
                     "when a critical finding is present, whatever else looks reassuring.")
    else:
        lines.append(f"T:{cat}, because the rules that fired most strongly point to it. Their conclusions are blended into "
                     f"one severity score of {result['severity']:.0f} out of 100.")
    strong = [(f, i) for f, i in ranked_rules if f >= 0.3][:3] or ranked_rules[:1]
    for f, i in strong:
        r = rules[i]
        lines.append(f"B:{sentence(condition_text(r['if'], reading))}: this points to {TERM_WORDS.get(r['then'], r['then'])} "
                     f"({strength_word(f)} match).")
    for note in result.get("notes", []):
        lines.append("N:" + note)
    if v.get("o2sat_missing"):
        lines.append(f"N:SpO2 was not measured. A substitute of {v['o2sat']:.0f}% was used ({v['o2sat_source'].replace('estimated: ', '')}). "
                     "This substitute is provisional pending clinician confirmation.")
    for label in bp_labels(v["sbp"], v["dbp"], int(v["avpu"])):
        lines.append("N:" + label)
    lines.append(f"N:The model's concern score is {result['ml_score']:.2f} (0 is low concern, 1 is high concern). It is one input to the rules.")
    lines.append("S:Severity scale: Routine below 25, Urgent 25 to 49, Very Urgent 50 to 74, Immediate 75 and above.")
    return lines


def readings_text(e):
    avpu = {4: "Alert", 3: "Voice", 2: "Pain", 1: "Unresponsive"}.get(int(e["avpu"]), "?")
    arr = {0: "Walking", 1: "Assisted", 2: "Stretcher"}.get(int(e["mobility"]), "?")
    inj = "Injury" if e["injury"] else "No injury"
    spo = f"SpO2 {e['o2sat']:.0f}%" + (" (estimated)" if e.get("o2sat_source", "measured") != "measured" else "")
    return (f"{age_text(e.get('age')).capitalize()}. Resp rate {e['resprate']:g}, pulse {e['heartrate']:g}, BP {e['sbp']:g}/{e['dbp']:g}, temp {e['temperature_c']:g}, {spo}. "
            f"{avpu}, {arr}, {inj}.")


def queue_key(entry):
    """Sort key: higher category first, then higher severity, then earlier arrival."""
    return (-RANK[entry["category"]], -(entry.get("severity") or 0.0), entry["arrival_ts"])


def ranked(entries):
    return sorted(entries, key=queue_key)


def position_if_added(new_entry, waiting):
    k = queue_key(new_entry)
    return sum(1 for e in waiting if queue_key(e) < k) + 1


CSV_COLUMNS = ["session_no", "seq", "arrival", "age", "complaint", "avpu", "mobility", "injury", "danger_sign", "resprate",
               "heartrate", "sbp", "dbp", "temperature_c", "o2sat", "o2sat_source", "system_category", "category", "overridden",
               "override_reason", "override_note", "override_at", "severity", "ml_score", "mechanism", "notes", "status", "seen_at",
               "decision_ms", "tap_to_result_ms", "model_version", "explanation"]


def csv_text(entries):
    """'system_category' is what EdgeTriage decided; 'category' is the final one (the clinician's, if overridden).
    Records from before version 1.3 have no system_category or age saved, so those cells are filled or left blank."""
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=CSV_COLUMNS, extrasaction="ignore")
    w.writeheader()
    for e in entries:
        row = dict(e)
        row["system_category"] = row.get("system_category") or row.get("category")
        row["overridden"] = "yes" if row.get("override_category") else "no"
        row["age"] = "" if row.get("age") is None else row["age"]
        row["explanation"] = (row.get("explanation") or "").replace("\n", " | ")
        w.writerow(row)
    return out.getvalue()


def self_test(pipe, golden_path):
    """Runs the 328 golden cases through the pipeline on this device. Returns (passed, report lines)."""
    with open(golden_path) as f:
        cases = json.load(f)
    bad, worst_sev, worst_ml, first28 = [], 0.0, 0.0, 0
    for i, c in enumerate(cases):
        out = pipe.decide(c)
        exp = c["expected"]
        same = out["category"] == exp["category"]
        if i < 28 and same:
            first28 += 1
        if not same:
            bad.append((c.get("name", i), out["category"], exp["category"]))
        if out["severity"] is not None and exp.get("severity") is not None:
            worst_sev = max(worst_sev, abs(out["severity"] - exp["severity"]))
        worst_ml = max(worst_ml, abs(out["ml_score"] - exp["ml_score"]))
    passed = not bad and worst_ml < 1e-5 and worst_sev < 1e-3
    lines = [f"cases run: {len(cases)}", f"category mismatches: {len(bad)}",
             f"largest severity difference: {worst_sev:.2e}", f"largest ML score difference: {worst_ml:.2e}",
             f"28 formal scenarios identical: {first28} of 28"]
    lines += [f"  mismatch: {n}: app {a}, expected {e}" for n, a, e in bad[:5]]
    lines.append("SELF-TEST PASSED" if passed else "SELF-TEST NEEDS ATTENTION")
    return passed, lines

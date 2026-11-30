"""EdgeTriage on-device pipeline (NumPy only):
ML concern score -> fuzzy blend -> safety override -> psychiatric floor -> named-complaint floor -> pregnancy floor."""
from ml_core import MLCore
from fuzzy_engine import FuzzyEngine

RANK = {"Routine": 0, "Urgent": 1, "Very Urgent": 2, "Immediate": 3}
OVERRIDE_THRESHOLD = 0.5
COMPLAINT_FLOOR = {8: "Very Urgent"}                                             # psychiatric complaint
COMPLAINT_FLAG_FLOOR = {"chest_pain": "Urgent", "headache": "Urgent", "abdominal_pain": "Urgent"}
OB = dict(very_urgent_sbp=160, very_urgent_dbp=110, immediate_sbp=180)           # pregnancy-related complaint


def category_of(severity):
    return "Immediate" if severity >= 75 else "Very Urgent" if severity >= 50 else "Urgent" if severity >= 25 else "Routine"


def rule_text(node):
    """Turns a rule's IF part into plain words, such as 'sbp is critical high AND avpu is alert'."""
    if "term" in node:
        var, label = node["term"]
        return f"{var} is {label.replace('_', ' ')}"
    return f"({rule_text(node['a'])} {node['op'].upper()} {rule_text(node['b'])})"


class TriagePipeline:
    def __init__(self, ml_path="ml_params.json", fuzzy_path="fuzzy_params.json"):
        self.ml = MLCore(ml_path)
        self.fuzzy = FuzzyEngine(fuzzy_path)

    def raw_row(self, v):
        """The 23 model features in the saved order. 'Was this missing?' flags are 0 because every input is entered."""
        row = []
        for c in self.ml.cols:
            if c in self.ml.continuous:
                row.append(float(v[c]))
            elif c.startswith("cc_cat_"):
                row.append(1.0 if c == f"cc_cat_{int(v['cc_cat'])}" else 0.0)
            else:
                row.append(0.0)
        return row

    def decide(self, v):
        """v: resprate, heartrate, sbp, dbp, temperature_c, o2sat, avpu (1-4), mobility (0-2), trauma (0/1),
        cc_cat (0-10), and optionally flag ('chest_pain', 'headache', 'abdominal_pain') and danger_sign (True/False)."""
        ml = self.ml.support_score(self.raw_row(v))
        fuzzy_in = dict(resprate=v["resprate"], heartrate=v["heartrate"], sbp=v["sbp"], dbp=v["dbp"],
                        temperature=v["temperature_c"], spo2=v["o2sat"], avpu=v["avpu"], mobility=v["mobility"],
                        trauma=v["trauma"], ml_score=ml)
        severity, firing = self.fuzzy.infer(fuzzy_in)
        notes = []
        strongest, which = 0.0, None
        for i in self.fuzzy.immediate_rule_indices:
            if firing[i] > strongest:
                strongest, which = firing[i], i
        if strongest >= OVERRIDE_THRESHOLD:
            cat, mechanism = "Immediate", f"override: {rule_text(self.fuzzy.rules[which]['if'])} (strength {strongest:.2f})"
        elif severity is None:
            return dict(category="NO VERDICT", severity=None, ml_score=ml, mechanism="no rule fired", notes=notes, top_rules=[])
        else:
            cat, mechanism = category_of(severity), "blended"
        floor = COMPLAINT_FLOOR.get(int(v["cc_cat"]))
        if floor and RANK[floor] > RANK[cat]:
            cat = floor; notes.append("psychiatric complaint floor")
        floor = COMPLAINT_FLAG_FLOOR.get(v.get("flag") or None)
        if floor and RANK[floor] > RANK[cat]:
            cat = floor; notes.append("named complaint floor")
        if int(v["cc_cat"]) == 6:
            severe = v["sbp"] >= OB["very_urgent_sbp"] or v["dbp"] >= OB["very_urgent_dbp"]
            if v["sbp"] >= OB["immediate_sbp"] or (severe and v.get("danger_sign")):
                if cat != "Immediate":
                    notes.append("pregnancy blood pressure floor")
                cat = "Immediate"
            elif severe and RANK[cat] < RANK["Very Urgent"]:
                cat = "Very Urgent"; notes.append("pregnancy blood pressure floor")
        top = sorted(((f, i) for i, f in enumerate(firing) if f > 0.05), reverse=True)[:3]
        top_rules = [(round(f, 2), f"IF {rule_text(self.fuzzy.rules[i]['if'])} THEN {self.fuzzy.rules[i]['then'].replace('_', ' ')}")
                     for f, i in top]
        return dict(category=cat, severity=severity, ml_score=ml, mechanism=mechanism, notes=notes, top_rules=top_rules)

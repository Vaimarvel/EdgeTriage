"""EdgeTriage local storage (sqlite3, standard library). No names, hospital numbers or any identifier are stored."""
import sqlite3
import time
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, started TEXT);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, seq INTEGER, arrival_ts REAL, arrival TEXT,
  complaint TEXT, cc_cat INTEGER, flag TEXT, danger_sign INTEGER, avpu INTEGER, mobility INTEGER, injury INTEGER,
  resprate REAL, heartrate REAL, sbp REAL, dbp REAL, temperature_c REAL, o2sat REAL,
  category TEXT, severity REAL, ml_score REAL, mechanism TEXT, notes TEXT,
  status TEXT, seen_ts REAL, seen_at TEXT, decision_ms REAL, tap_to_result_ms REAL, model_version TEXT,
  o2sat_source TEXT, explanation TEXT,
  age INTEGER, system_category TEXT, override_category TEXT, override_reason TEXT, override_note TEXT, override_at TEXT);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self._migrate()
        self.db.commit()
        self.session_id = self._latest_session() or self.new_session()

    def _migrate(self):
        """Older databases lack some columns (1.0: SpO2 source and explanation; before 1.3: age and the override fields).
        Add them, keeping every existing record. Old records get no age and no override."""
        have = {r["name"] for r in self.db.execute("PRAGMA table_info(entries)").fetchall()}
        for col, kind in (("o2sat_source", "TEXT"), ("explanation", "TEXT"), ("age", "INTEGER"), ("system_category", "TEXT"),
                          ("override_category", "TEXT"), ("override_reason", "TEXT"), ("override_note", "TEXT"),
                          ("override_at", "TEXT")):
            if col not in have:
                self.db.execute(f"ALTER TABLE entries ADD COLUMN {col} {kind}")

    def _latest_session(self):
        r = self.db.execute("SELECT id FROM sessions ORDER BY id DESC LIMIT 1").fetchone()
        return r["id"] if r else None

    def new_session(self):
        cur = self.db.execute("INSERT INTO sessions (started) VALUES (?)", (datetime.now().isoformat(timespec="seconds"),))
        self.db.commit()
        self.session_id = cur.lastrowid
        return self.session_id

    def get_setting(self, key, default=""):
        r = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_setting(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        self.db.commit()

    def add_entry(self, v, result, complaint, decision_ms, tap_ms, model_version, explanation="", age=None, override=None):
        """result["category"] is the system's category. override (optional) holds the clinician's change made before logging."""
        seq = self.db.execute("SELECT COUNT(*) AS n FROM entries WHERE session_id=?", (self.session_id,)).fetchone()["n"] + 1
        now = time.time()
        stamp = datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S")
        ov = override or {}
        final = ov.get("category") or result["category"]
        self.db.execute(
            """INSERT INTO entries (session_id, seq, arrival_ts, arrival, complaint, cc_cat, flag, danger_sign, avpu, mobility, injury,
               resprate, heartrate, sbp, dbp, temperature_c, o2sat, category, severity, ml_score, mechanism, notes, status,
               decision_ms, tap_to_result_ms, model_version, o2sat_source, explanation, age, system_category,
               override_category, override_reason, override_note, override_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (self.session_id, seq, now, stamp, complaint, v["cc_cat"],
             v.get("flag"), int(bool(v.get("danger_sign"))), int(v["avpu"]), int(v["mobility"]), int(v["trauma"]),
             v["resprate"], v["heartrate"], v["sbp"], v["dbp"], v["temperature_c"], v["o2sat"], final,
             result["severity"], result["ml_score"], result["mechanism"], "; ".join(result.get("notes", [])), "waiting",
             decision_ms, tap_ms, model_version, v.get("o2sat_source", "measured"), explanation, age, result["category"],
             ov.get("override_category"), ov.get("override_reason"), ov.get("override_note"),
             stamp if ov.get("override_category") else None))
        self.db.commit()
        return seq

    def set_override(self, entry_id, fields):
        """Applies a checked override (triage_logic.check_override) to a logged record. The system's category is kept."""
        e = self.get_entry(entry_id)
        if not e:
            return
        system = e.get("system_category") or e["category"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.db.execute("""UPDATE entries SET category=?, system_category=?, override_category=?, override_reason=?,
                           override_note=?, override_at=? WHERE id=?""",
                        (fields["category"], system, fields["override_category"], fields["override_reason"],
                         fields["override_note"], now if fields["override_category"] else None, entry_id))
        self.db.commit()

    def _rows(self, where, args=()):
        rows = self.db.execute(
            f"""SELECT e.*, s.id AS session_no FROM entries e JOIN sessions s ON s.id = e.session_id {where}""", args).fetchall()
        return [dict(r) for r in rows]

    def waiting(self):
        return self._rows("WHERE e.session_id=? AND e.status='waiting'", (self.session_id,))

    def session_entries(self):
        return sorted(self._rows("WHERE e.session_id=?", (self.session_id,)), key=lambda e: -e["arrival_ts"])

    def all_entries(self):
        return sorted(self._rows(""), key=lambda e: (e["session_id"], e["seq"]))

    def mark_seen(self, entry_id):
        now = time.time()
        self.db.execute("UPDATE entries SET status='seen', seen_ts=?, seen_at=? WHERE id=?",
                        (now, datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S"), entry_id))
        self.db.commit()

    def clear_session(self):
        self.db.execute("DELETE FROM entries WHERE session_id=?", (self.session_id,))
        self.db.commit()

    def get_entry(self, entry_id):
        rows = self._rows("WHERE e.id=?", (entry_id,))
        return rows[0] if rows else None

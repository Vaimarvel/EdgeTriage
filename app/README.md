# app/: the EdgeTriage Android app (Python + Kivy)

Five screens: patient input, result, queue, log and settings. Everything runs offline on the phone.

| File | Role |
|---|---|
| `main.py` | the Kivy user interface |
| `triage_logic.py` | complaint list, input checks, age check, override rules, queue ordering, CSV text, on-device self-test (no Kivy, testable on a laptop) |
| `store.py` | local SQLite log; no names or hospital numbers are stored |
| `app_pipeline.py` | the engine plus one addition: when SpO2 could not be measured, the model is given its "missing" flag |
| `icons/`, `logo_*.png`, `presplash.png` | assets (icons: Material Symbols, Apache License 2.0) |

Version 1.3 adds an age field (recorded and shown, not used by the model), a searchable complaint list, and a clinician
override with a reason; the log keeps both the system's category and the clinician's.

## Run it

1. Stage the engine and a model inside `app/` (the copies are ignored by git):

       python scripts/prepare_app.py                       # demo model, synthetic data

2. Desktop preview: `pip install kivy` then `cd app && python main.py`.
3. Android: `buildozer -v android debug` in this folder, using `buildozer.spec`. The build needed two edits to
   python-for-android; the versions, the edits and every step are in [BUILD.md](BUILD.md).

After installing, open *Settings > Run self-test*: it replays `golden_tests.json` on the phone and must print
`SELF-TEST PASSED`.

> The demo model was trained on synthetic data. An APK built with it is for demonstration only. An APK built with a
> model trained on MIMIC contains that model and must not be shared publicly.

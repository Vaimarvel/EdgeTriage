# Building the Android app

The APK is built with Buildozer on Linux (WSL2, Ubuntu 22.04). The working build needed two small edits to
python-for-android, described below. Without them, even a plain Kivy + NumPy build failed.

## Versions that produced the working APK

| Component | Version |
|---|---|
| Host | WSL2, Ubuntu 22.04.5 LTS, host Python 3.10.12 (runs Buildozer) |
| Buildozer | 1.6.0 (`pip install --user buildozer`) |
| python-for-android | 2026.05.09, commit `58d21141f17c889bf8585f5665921d72028f8831` |
| Python inside the APK | 3.14.2 (python-for-android recipe) |
| Kivy | 2.3.1 (SDL2 bootstrap) |
| Android NDK | r28c (python-for-android needs 25 or newer; r23b is rejected) |
| Android SDK | platform android-33, build-tools 37.0.0 |
| Apache Ant | 1.10.12 from Ubuntu (`sudo apt install ant`); Buildozer's own Ant download was blocked on the build network |
| Target / minimum API | 33 / 24 |
| Architectures | arm64-v8a, armeabi-v7a |

`buildozer.spec` in this folder is the spec used for version 1.3.0 (requirements `python3,kivy,numpy,sqlite3`).

## The two edits to python-for-android

Both are in `pythonforandroid/build.py` inside `.buildozer/android/platform/python-for-android/`
(1 file changed, 17 insertions, 3 deletions).

1. **Virtual environment creation** (around line 868):
   `shprint(host_python, '-m', 'venv', 'venv')` becomes `shprint(host_python, '-m', 'venv', '--clear', 'venv')`.
   The venv is shared by the two architectures. Re-creating it without `--clear` re-seeded the bundled pip over the
   upgraded pip and left a broken, half-mixed pip.
2. **Installing the pure-Python requirements** (`run_pymodules_install`, around line 927): add
   `--platform=<android tag>`, `--python-version=<version>` and `--only-binary=:all:` to the pip install.
   python-for-android resolved dependencies with Android wheel tags but installed them with plain host pip, which
   rejected the Android wheels (for example `charset_normalizer-...-android_24_arm64_v8a.whl is not a supported wheel
   on this platform`). charset-normalizer arrives through Kivy's recipe, which is why even Kivy + NumPy failed.

## Steps

```bash
# 0. System packages: follow https://buildozer.readthedocs.io/en/stable/installation/ for Ubuntu 22.04, then
sudo apt install -y ant
python3 -m pip install --user buildozer

# 1. Stage the engine, a model and the golden test file inside app/ (from the repository root)
python scripts/prepare_app.py                 # demo model trained on synthetic data
cd app

# 2. Start one build so Buildozer clones python-for-android and downloads the SDK and NDK r28c (it may fail here)
buildozer -v android debug

# 3. Pin python-for-android and apply the two edits above
cd .buildozer/android/platform/python-for-android
git checkout 58d21141f17c889bf8585f5665921d72028f8831
#    ...edit pythonforandroid/build.py as described, then check:
git diff --stat                               # 1 file changed, 17 insertions(+), 3 deletions(-)
cd -

# 4. After any failed build, delete the shared build venv (a failed run can leave it broken)
rm -rf .buildozer/android/platform/build-arm64-v8a_armeabi-v7a/build/venv

# 5. Build
buildozer -v android debug                    # APK appears in app/bin/
```

Success ends with `# Android packaging done!`. Install the APK, open *Settings > Run self-test* and check that it
prints `SELF-TEST PASSED`.

## What could and could not be packaged

Nine probe builds were made before the app:

| Library | Packaged | Reason |
|---|---|---|
| Kivy, NumPy | Yes | python-for-android recipes exist |
| sqlite3 | Yes | added in a later probe; the local log uses it |
| SciPy | No | no Android wheel, and building from source failed against CPython 3.14 / NumPy 2.x |
| scikit-learn | No | no python-for-android recipe and no Android wheel |
| XGBoost | No | no python-for-android recipe and no Android wheel |

Because scikit-fuzzy also needs SciPy, both the model and the fuzzy system were rewritten in NumPy (`engine/`).

## Checklist

- [ ] `ant` installed and `android.ant_path = /usr/share/ant` in the spec
- [ ] `android.ndk = 28c` (not 23b)
- [ ] `android.accept_sdk_license = True`
- [ ] python-for-android at commit `58d21141` with both edits (`git diff --stat` shows 17+/3-)
- [ ] stale build venv deleted before rebuilding
- [ ] `scripts/prepare_app.py` run, so the engine and parameter files are inside `app/`

> An APK built with a model trained on MIMIC contains that model. Keep it private (see `docs/data_access.md`).

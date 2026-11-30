"""Copies the engine, the parameter files and the golden test file into app/, ready for a Buildozer build.

The copies are ignored by git (see .gitignore), so app/ in the repository holds only the app's own code and assets.

Usage (demo model):  python scripts/prepare_app.py
Usage (your private model, never committed):
    python scripts/prepare_app.py --ml outputs/mimic/ml_params.json --golden outputs/mimic/golden_tests.json
"""
import argparse
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))


def main():
    ap = argparse.ArgumentParser(description="Stage the engine and parameter files inside app/.")
    ap.add_argument("--ml", default=os.path.join(ROOT, "models", "demo", "ml_params.json"))
    ap.add_argument("--golden", default=os.path.join(ROOT, "tests", "golden_tests_demo.json"))
    args = ap.parse_args()
    app = os.path.join(ROOT, "app")
    for f in ("ml_core.py", "fuzzy_engine.py", "pipeline.py", "fuzzy_params.json"):
        shutil.copy(os.path.join(ROOT, "engine", f), os.path.join(app, f))
    shutil.copy(args.ml, os.path.join(app, "ml_params.json"))
    shutil.copy(args.golden, os.path.join(app, "golden_tests.json"))
    print(f"staged the engine, {os.path.relpath(args.ml, ROOT)} and {os.path.relpath(args.golden, ROOT)} in app/")


if __name__ == "__main__":
    main()

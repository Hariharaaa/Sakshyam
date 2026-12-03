"""Loads Guru's locations and analytics modules from the analytics folder.

The folder sits next to sakshyam_trust; set SAKSHYAM_ANALYTICS to use another one. Only the batch
run needs it. The API (api.py, passport.py) does not, so it deploys without it.
A missing folder stops the run: it never falls back silently to something else.
"""
import importlib
import os
import sys
from pathlib import Path


def load(name: str):
    folder = Path(os.environ.get("SAKSHYAM_ANALYTICS") or Path(__file__).resolve().parent.parent / "analytics")
    if not (folder / f"{name}.py").exists():
        raise SystemExit(f"Guru's analytics folder not found at {folder} (set SAKSHYAM_ANALYTICS).")
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
    return importlib.import_module(name)

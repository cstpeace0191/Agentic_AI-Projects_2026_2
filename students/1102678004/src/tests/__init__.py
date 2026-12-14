"""Keyless tests. Run from the project folder:  .venv/bin/python -m unittest discover -s tests -v"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "experiments"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

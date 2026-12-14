"""Paths and the frozen experiment settings."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RUNS_DIR = ROOT / "runs"
SMOKE_DIR = ROOT / "runs_smoke"
RESULTS_DIR = ROOT / "results"
SETTINGS_PATH = ROOT / "settings.json"


def load_settings() -> dict:
    return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def model_name(backup: bool | None = None) -> str:
    """The main model, or the backup model when backup=True (or, if backup is None, when GORILLA_BACKUP=1)."""
    s = load_settings()
    if backup is None:
        backup = os.environ.get("GORILLA_BACKUP") == "1"
    return s["backup_model"] if backup else s["model"]

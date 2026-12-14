"""Model and revision settings for both ADK apps."""
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

from .review_validation import ReviewError

GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_MAX_REVISIONS = 10
DEFAULT_EXPERIMENT_REVISIONS = 3


def _env_directories(pilot):
    app_dir = Path(__file__).resolve().parent
    pilot_dir = app_dir.parent / "partner_privacy_agent"
    return (pilot_dir, app_dir) if pilot else (app_dir, pilot_dir)


def load_model_env(*, pilot=False):
    for directory in _env_directories(pilot):
        load_dotenv(directory / ".env", override=False)


def revision_limit(override=None, *, pilot=False, experiment=False):
    """Resolve the rewrite budget; version zero is the initial draft."""
    key = "LINKEDIN_MAX_REVISIONS"
    value = override if override is not None else os.getenv(key)
    if value is None:
        # ADK constructs the graph before the first chat request loads the model settings.
        for directory in _env_directories(pilot):
            value = dotenv_values(directory / ".env").get(key)
            if value is not None:
                break
    if value is None:
        return DEFAULT_EXPERIMENT_REVISIONS if pilot or experiment else DEFAULT_MAX_REVISIONS
    raw = str(value).strip()
    if not raw.isdecimal():
        raise ReviewError(f"{key} must be a nonnegative integer (0 reviews the initial draft only).")
    return int(raw)

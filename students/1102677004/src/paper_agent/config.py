"""Shared settings: model, retry limit, talk-length targets."""
import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.models.google_llm import Gemini
from google.genai import types

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

MODEL_NAME = os.getenv("ADK_MODEL", "gemini-flash-latest")
MAX_RETRIES = 2
WORDS_PER_MINUTE = 130
RUNS_DIR = ROOT / "runs"


def make_model() -> Gemini:
    """Gemini model that waits and retries on rate limits (429) and transient 5xx errors."""
    return Gemini(
        model=MODEL_NAME,
        retry_options=types.HttpRetryOptions(
            attempts=4, initial_delay=10, max_delay=40, exp_base=2,
            http_status_codes=[429, 500, 502, 503, 504]))

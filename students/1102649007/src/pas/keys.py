"""Where the Google AI Studio API keys come from.

Keys are never stored in the code. They are read from environment variables:
  GOOGLE_API_KEY    the first key (required for real model calls)
  GOOGLE_API_KEY_2  an optional second key, used by run_experiment.py only
                    after the first has reached its daily cap
If a file named .env exists in src/, it is loaded first; variables already set
in the shell take precedence. See .env.example.

The values are read once, at import, because run_experiment.py later
overwrites GOOGLE_API_KEY when it switches keys.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

SRC = Path(__file__).resolve().parent.parent
load_dotenv(SRC / ".env", override=False)

# (label used in the call ledger, environment variable). Labels, never the keys
# themselves, are written to any file.
KEY_VARS = [("key1", "GOOGLE_API_KEY"), ("key2", "GOOGLE_API_KEY_2")]
KEYS = {label: os.environ.get(var, "").strip() for label, var in KEY_VARS}


def first_key() -> str:
    """The first key, or a clear error if it is not set."""
    if not KEYS["key1"]:
        raise SystemExit("GOOGLE_API_KEY is not set. Copy .env.example to .env and fill it in.")
    return KEYS["key1"]

"""Entry point for the ADK web interface (the live demo).

Run from the code folder:  .venv/bin/adk web
Type a math word problem; the Graph and Events tabs show the reasoning call,
the routing decision, the optional answer call and the parsed answer.
The key is read from GOOGLE_API_KEY, or from src/.env (see pas/keys.py).
"""

import os
import sys
from pathlib import Path

from google.genai import types

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE))
from pas import agent, keys  # noqa: E402,F401  (importing keys loads src/.env)

os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "FALSE")

# Demo model and thinking level: the same as the study's main run (Flash Lite,
# thinking "minimal"), so the demo shows what the measured agent did.
# "or" rather than a get() default: .env.example leaves PAS_MODEL empty, and an
# empty value must also fall back to the default model.
MODEL = os.environ.get("PAS_MODEL", "").strip() or "gemini-3.5-flash-lite"
THINKING = types.ThinkingConfig(thinking_level="minimal")

root_agent = agent.build(
    MODEL,
    types.GenerateContentConfig(temperature=0, max_output_tokens=2048, thinking_config=THINKING),
    types.GenerateContentConfig(temperature=0, max_output_tokens=32, stop_sequences=["\n\n"],
                                thinking_config=THINKING),
)

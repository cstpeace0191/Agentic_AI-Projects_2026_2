"""Check the live LLM provider configured in .env (PROVIDER=opencode -> OpenCode Go, or gemini).
Run from this folder:  python test_opencode.py
Sends ONE tiny request through the same ADK adapter the demo uses; the key is never printed."""
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
sys.path.insert(0, str(HERE))

from mass.config import DEFAULT_MODEL, PROVIDER, live_key  # noqa: E402
from mass.llm import Runtime  # noqa: E402

if not live_key():
    sys.exit(f"No API key for provider '{PROVIDER}' in .env")


async def main():
    rt = Runtime("live", DEFAULT_MODEL, max_calls=2)
    out = await rt.ask("tester", "ROLE: tester\nReply with the single word: pong")
    print(f"OK  provider={PROVIDER} model={DEFAULT_MODEL} reply={out.strip()!r} requests={rt.gate.requests}")

try:
    asyncio.run(main())
except Exception as e:
    sys.exit(f"FAIL  {type(e).__name__}: {str(e)[:300]}")

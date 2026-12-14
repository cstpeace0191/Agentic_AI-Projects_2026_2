"""Thin async Gemini client used by the MASPO-lite judge and optimizer.

The MAS itself (``mas/pipeline.py``) is built from Google ADK agents.
The *optimizer's* meta-calls (pairwise judging, candidate-prompt
proposal) talk to Gemini directly through ``google-genai`` instead of
going through ADK, since they are plain single-turn LLM calls made many
times per search round and don't need ADK's session/tool machinery.
"""

from __future__ import annotations

import os
from typing import Optional

from google import genai
from google.genai import types

from retry_utils import throttle, with_retry

_client: Optional[genai.Client] = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ.get("GOOGLE_API_KEY"))
    return _client


async def generate(prompt: str, model: str, temperature: float = 0.0) -> str:
    await throttle()

    async def _call() -> str:
        client = get_client()
        response = await client.aio.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=temperature),
        )
        return (response.text or "").strip()

    return await with_retry(_call)

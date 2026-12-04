from __future__ import annotations
import os
import re
import json
from openai import OpenAI


def get_client(api_key: str) -> OpenAI:
    return OpenAI(
        api_key=api_key,
        base_url="https://integrate.api.nvidia.com/v1",
    )


def fetch_available_models(api_key: str) -> list[str]:
    """Fetches active chat/instruct models from NVIDIA NIM, filtering out embed/guard models."""
    if not api_key:
        return ["z-ai/glm-5.3-flash", "google/gemma-4-31b-it"]
    try:
        client = get_client(api_key)
        raw_ids = [m.id for m in client.models.list().data]
        blocked = ("embed", "rerank", "guard", "safety", "parse", "ocr", "detector", "nvclip", "translate", "embedqa")
        filtered = [m for m in raw_ids if not any(b in m.lower() for b in blocked)]
        # Put fast, reliable models near the top if present
        preferred = [
            "z-ai/glm-5.3-flash",
            "google/gemma-4-31b-it",
            "mistralai/mistral-large-4-1t-a52b",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "openai/gpt-oss-20b",
        ]
        ordered = [m for m in preferred if m in filtered] + [m for m in sorted(filtered) if m not in preferred]
        return ordered or raw_ids
    except Exception:
        return ["z-ai/glm-5.3-flash", "google/gemma-4-31b-it"]


def _strip_reasoning_and_fences(raw: str) -> str:
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.MULTILINE).strip()
    return cleaned


def call_llm_json(api_key: str, model: str, system_prompt: str, user_prompt: str) -> dict:
    client = get_client(api_key)
    response = client.chat.completions.create(
        model=model,
        temperature=0.0,
        top_p=0.95,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    raw = response.choices[0].message.content or "{}"
    cleaned = _strip_reasoning_and_fences(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise ValueError(f"Could not parse JSON from model output:\n{raw}")


def call_llm_text(api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    client = get_client(api_key)
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        top_p=0.95,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    raw = response.choices[0].message.content or ""
    return _strip_reasoning_and_fences(raw)

DEFAULT_MODEL = "z-ai/glm-5.3-flash"


def env_credentials() -> tuple[str, str]:
    """API key and model for the CLI tools, read from NVIDIA_API_KEY / NVIDIA_MODEL."""
    api_key = os.getenv("NVIDIA_API_KEY", "")
    if not api_key:
        raise SystemExit("Set NVIDIA_API_KEY first, e.g. export NVIDIA_API_KEY=nvapi-...")
    return api_key, os.getenv("NVIDIA_MODEL", DEFAULT_MODEL)

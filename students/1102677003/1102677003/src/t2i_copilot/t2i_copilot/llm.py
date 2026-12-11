"""Model backends.

``LLMBackend`` is the interface the agents use. ``GeminiBackend`` calls the Gemini
API through google-genai; tests use ``tests/fakes.py`` instead, so the control flow
can be checked without a key or network.
"""

from __future__ import annotations

import io
import time
from dataclasses import dataclass, field
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class Usage:
    """Running cost counters for one request (one prompt through the system)."""

    text_calls: int = 0
    image_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    events: list[dict] = field(default_factory=list)

    def add_text(self, tin: int, tout: int, secs: float, what: str) -> None:
        self.text_calls += 1
        self.tokens_in += tin
        self.tokens_out += tout
        self.seconds += secs
        self.events.append({"kind": "text", "what": what, "in": tin, "out": tout, "s": round(secs, 3)})

    def add_image(self, tin: int, tout: int, secs: float, what: str) -> None:
        self.image_calls += 1
        self.tokens_in += tin
        self.tokens_out += tout
        self.seconds += secs
        self.events.append({"kind": "image", "what": what, "in": tin, "out": tout, "s": round(secs, 3)})

    @property
    def total_tokens(self) -> int:
        return self.tokens_in + self.tokens_out

    def dollars(self, cfg) -> float:
        return (
            self.tokens_in / 1e6 * cfg.price_text_in_per_mtok
            + self.tokens_out / 1e6 * cfg.price_text_out_per_mtok
            + self.image_calls * cfg.price_per_image
        )

    def to_dict(self, cfg=None) -> dict:
        d = {
            "text_calls": self.text_calls,
            "image_calls": self.image_calls,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "total_tokens": self.total_tokens,
            "seconds": round(self.seconds, 2),
        }
        if cfg is not None:
            d["usd_estimate"] = round(self.dollars(cfg), 5)
        return d


class LLMBackend(Protocol):
    def structured(self, model: str, system: str, user: str, schema: type[T],
                   images: list[bytes] | None, usage: Usage, what: str) -> T: ...

    def generate_image(self, model: str, prompt: str, usage: Usage) -> bytes: ...

    def edit_image(self, model: str, image: bytes, instruction: str, usage: Usage) -> bytes: ...


def _usage_counts(resp) -> tuple[int, int]:
    um = getattr(resp, "usage_metadata", None)
    if um is None:
        return 0, 0
    tin = getattr(um, "prompt_token_count", 0) or 0
    tout = (getattr(um, "candidates_token_count", 0) or 0) + (getattr(um, "thoughts_token_count", 0) or 0)
    return int(tin), int(tout)


def _first_image(resp) -> bytes:
    for cand in getattr(resp, "candidates", None) or []:
        for part in getattr(cand.content, "parts", None) or []:
            data = getattr(getattr(part, "inline_data", None), "data", None)
            if data:
                return data
    raise RuntimeError("The image model returned no image (it may have refused the prompt).")


class GeminiBackend:
    """Gemini API backend (google-genai SDK). Reads the API key from the environment."""

    def __init__(self, max_retries: int = 3):
        from google import genai  # imported lazily so tests run without the SDK

        self._genai = genai
        self.client = genai.Client()
        self.max_retries = max_retries

    def _call(self, **kw):
        delay = 2.0
        for attempt in range(1, self.max_retries + 1):
            try:
                return self.client.models.generate_content(**kw)
            except Exception:  # rate limits and transient errors
                if attempt == self.max_retries:
                    raise
                time.sleep(delay)
                delay *= 2

    def structured(self, model, system, user, schema, images, usage, what):
        from google.genai import types

        parts: list = [user]
        for img in images or []:
            parts.append(types.Part.from_bytes(data=img, mime_type="image/png"))
        t0 = time.time()
        resp = self._call(
            model=model,
            contents=parts,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0.2,
            ),
        )
        usage.add_text(*_usage_counts(resp), time.time() - t0, what)
        parsed = getattr(resp, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        return schema.model_validate_json(resp.text)

    def generate_image(self, model, prompt, usage):
        from google.genai import types

        t0 = time.time()
        resp = self._call(model=model, contents=[prompt],
                          config=types.GenerateContentConfig(response_modalities=["IMAGE"]))
        usage.add_image(*_usage_counts(resp), time.time() - t0, "generate")
        return _first_image(resp)

    def edit_image(self, model, image, instruction, usage):
        from google.genai import types

        t0 = time.time()
        resp = self._call(
            model=model,
            contents=[instruction, types.Part.from_bytes(data=image, mime_type="image/png")],
            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
        )
        usage.add_image(*_usage_counts(resp), time.time() - t0, "edit")
        return _first_image(resp)


def to_png(data: bytes) -> bytes:
    """Normalise any returned image bytes to PNG (the evaluator and editor expect PNG)."""
    from PIL import Image

    im = Image.open(io.BytesIO(data))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()

"""Offline ADK model: lets the *real* ADK agent tree run with no API key.

It is a BaseLlm subclass, so every ADK feature (SequentialAgent / ParallelAgent / state / Runner)
is exercised exactly as with Gemini; only the text generation is simulated.
Quality is simulated by markers: ⟦L<n>⟧ = processing depth, ⟦O<n>⟧ = number of optimized prompts upstream.
"""
import asyncio
import hashlib
import json
import re
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from . import mock_rich


def _system_text(req: LlmRequest) -> str:
    si = req.config.system_instruction if req.config else None
    if si is None:
        return ""
    if isinstance(si, str):
        return si
    parts = getattr(si, "parts", None)
    if parts:
        return "\n".join(p.text or "" for p in parts)
    return str(si)


def _noise(text: str) -> float:
    h = int(hashlib.md5(text.encode()).hexdigest()[:6], 16)
    return (h % 1000) / 1000 * 0.08 - 0.04


class MockLlm(BaseLlm):
    model: str = "mock-llm"

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"mock-llm"]

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        text = _system_text(llm_request)
        await asyncio.sleep(0.12)
        role = (re.match(r"ROLE:\s*(\w+)", text) or [None, "predictor"])[1]
        levels = [int(x) for x in re.findall(r"⟦L(\d+)⟧", text)]
        opts = [int(x) for x in re.findall(r"⟦O(\d+)⟧", text)]
        lvl, opt = max(levels, default=0), max(opts, default=0)
        # only the instruction head (before the input block) carries the prompt-optimization marker
        head = text.split("### Input")[0]
        opt += 1 if "(opt)" in head else 0

        if role == "judge" and "[kw:" in text:
            out = mock_rich.judge(text)
        elif role in ("summarizer", "predictor", "critic", "refiner", "debator", "aggregator") and mock_rich.is_rich(text):
            out = mock_rich.generate(role, text)
        elif role == "judge":
            n = len(re.findall(r"^THEME \d+:", text, re.M)) or 4
            s = min(0.97, max(0.2, 0.42 + 0.07 * lvl + 0.035 * opt + _noise(text)))
            out = json.dumps({
                "covered": [1 if (i + 0.5) / n < s else 0 for i in range(n)],
                "prioritized": round(s, 2), "specific": round(s, 2)})
        elif role == "verifier":
            n = len(re.findall(r"^\s*\d+\.\s", text.split("BRIEF:")[-1], re.M))
            out = json.dumps({"supported": n, "total": n, "unsupported": []})
        elif role == "proposer":
            cur = text.split("CURRENT INSTRUCTION:")[-1].split("###")[0].strip()
            k = int((re.search(r"ATTEMPT:\s*(\d+)", text) or [0, 1])[1])
            tips = ["Rank by user impact: put security/privacy and money-loss issues first. (opt)",
                    "Be concise: list at most 3 issues. (bad)",
                    "Merge duplicate reports, ignore praise, cite the channel and give one concrete action each. (opt)"]
            out = cur + " " + tips[(k - 1) % 3]
        else:
            feedback_lines = [l for l in re.findall(r"^(?:- |\d+\. \*\*Issue:\*\* )(.+?)(?: — \*\*Action.*)?$", text, re.M)][:5]   # evidence rows start with '|' so they are skipped
            body = "\n".join(f"{i + 1}. **Issue:** {l[:110]} — **Action:** investigate and fix this first." for i, l in enumerate(feedback_lines)) \
                or "1. **Issue:** (mock) no feedback lines parsed"
            # simulated quality gain per role: cross-agent roles (debate / aggregate) help more than serial refinement
            nlvl = lvl + {"predictor": 1, "refiner": 1, "debator": 2, "aggregator": 2}.get(role, 0)
            if role == "predictor" and "[Tool evidence]" in text:
                nlvl += 1                                  # grounded in tool evidence -> better in the simulation
            out = f"## Mock {role}\n{body}\n⟦L{nlvl}⟧ ⟦O{opt}⟧"
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=out)]))

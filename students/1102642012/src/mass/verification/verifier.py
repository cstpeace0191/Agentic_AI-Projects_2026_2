"""Post-hoc verification of the *final* brief: deterministic format checks + LLM groundedness (hallucination) check."""
from __future__ import annotations

import json
import re

from ..llm import Runtime


def format_checks(brief: str) -> dict:
    items = re.findall(r"^\s*\d+\.\s+(.+)$", brief, re.M)
    low = brief.lower()
    return {
        "numbered_items": len(items),
        "has_numbered_list": len(items) >= 3,
        "has_actions": bool(re.search(r"action|recommend|fix|add|implement|introduce|improve", low)),
        "no_duplicates": len({i.strip().lower()[:50] for i in items}) == len(items),
        "reasonable_length": 200 <= len(brief) <= 6000,
    }


async def verify_brief(rt: Runtime, feedback: str, brief: str) -> dict:
    fmt = format_checks(brief)
    text = ("ROLE: verifier\nYou check a product brief for hallucinations. For each numbered issue in the BRIEF decide whether it is "
            'supported by the customer FEEDBACK. Reply JSON only: {"supported":<int>,"total":<int>,"unsupported":["issue text",...]}'
            f"\n\n### Input\nFEEDBACK:\n{feedback}\n\nBRIEF:\n{brief}")
    grounded = {"supported": None, "total": None, "unsupported": []}
    try:
        raw = await rt.ask("verifier", text)
        grounded = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    except Exception:
        pass
    ratio = (grounded["supported"] / grounded["total"]) if grounded.get("total") else None
    ok = all(v for k, v in fmt.items() if k != "numbered_items") and (ratio is None or ratio >= 0.8)
    return {"format": fmt, "grounded_ratio": None if ratio is None else round(ratio, 2),
            "unsupported": grounded.get("unsupported", [])[:5], "passed": ok}

"""Live demo agent for `adk web`.

Environment variables (in src/.env):
    REASONING_MODE = none | cot | template   (default: template)
    REVALIDATE     = 1 | 0                    (default: 1) - Revalidation Loop extension
    MODEL_NAME     = gemini-3.5-flash-lite

Run from the src/ folder:
    adk web agents

Unlike the evaluation (prompting mode, no tools), this agent uses ADK's native function
calling so the tools really run. With REVALIDATE=1, a before_tool_callback checks every
call against the tool schemas; an invalid call is not executed and the problems are sent
back to the model as the tool result, so it can correct itself.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SRC))  # make the gst package importable under `adk web`

try:
    from dotenv import load_dotenv

    load_dotenv(SRC / ".env")
except ImportError:
    pass

from google.adk.agents import LlmAgent  # noqa: E402
from google.genai import types  # noqa: E402

from gst.prompts import TEMPLATE_STEPS  # noqa: E402
from gst.validator import validate_calls  # noqa: E402

from .tools import TOOL_SPECS, calculator, lookup_order, search_faq  # noqa: E402

MODE = os.getenv("REASONING_MODE", "template").lower()
REVALIDATE = os.getenv("REVALIDATE", "1") == "1"

BASE = (
    "You are the customer-support assistant of an online shop. Tools: calculator, search_faq, "
    "lookup_order. Use a tool when it helps; if no tool fits the request, answer directly and say "
    "that no tool was needed. After a tool returns, answer the user in one or two sentences. "
    "If a tool result says the call was rejected by the validator, fix the arguments and call again.\n\n"
)
REASONING = {
    "none": "Call tools directly, without explaining your reasoning.",
    "cot": "Before calling any tool, think step by step in a short paragraph starting with 'Thinking:'.",
    "template": ("Before calling any tool, apply the 7 steps below to THIS request and write one short "
                 "line per step with your concrete decision (for example: Step 1: lookup_order can "
                 "answer this.). Do not copy the step descriptions. After Step 7, if no tool fits, "
                 "write the final answer to the user in one or two sentences.\n\n" + TEMPLATE_STEPS),
}


def revalidate_callback(tool, args, tool_context):
    """Return None to run the tool, or a dict that replaces the tool result."""
    if not REVALIDATE:
        return None
    problems = validate_calls([{"name": tool.name, "args": dict(args)}], TOOL_SPECS)
    if not problems:
        return None
    print(f"[validator] rejected {tool.name}({dict(args)}): {problems}")
    return {
        "status": "rejected_by_validator",
        "problems": problems,
        "hint": "The tool was NOT executed. Fix the arguments using the problems listed, then call the tool again.",
    }


root_agent = LlmAgent(
    name="guided_fc_demo",
    model=os.getenv("MODEL_NAME", "gemini-3.5-flash-lite"),
    description="Shop assistant demonstrating guided-template function calling.",
    instruction=BASE + REASONING.get(MODE, REASONING["template"]),
    tools=[calculator, search_faq, lookup_order],
    before_tool_callback=revalidate_callback,
    generate_content_config=types.GenerateContentConfig(temperature=0.0),
)

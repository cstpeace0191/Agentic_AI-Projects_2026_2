"""System prompts for the experimental conditions.

All conditions share the same wrapper (task, function list, output format). Only the
REASONING section differs, so any difference in results comes from the reasoning
instruction.

The 7 steps of the guided template follow the "Detail" curriculum in Appendix A.2 of
Dang et al. (EMNLP 2025). The paper does not publish the exact system prompt used for
its prompting experiments (Table 1), so the wording of the wrapper and of each step
below is our own and is an assumption of this reimplementation.
"""

from __future__ import annotations

import json

# condition name -> (reasoning style, use Revalidation Loop extension)
CONDITIONS: dict[str, tuple[str, bool]] = {
    "none": ("none", False),  # baseline 1: No Thought
    "cot": ("cot", False),  # baseline 2: free-form chain of thought
    "template": ("template", False),  # paper method: guided 7-step template
    "template_reval": ("template", True),  # extension on top of the paper method
    "none_reval": ("none", True),  # ablation: is the gain from the template or the validator?
}

CONDITION_LABELS = {
    "none": "No Thought",
    "cot": "CoT",
    "template": "Template (Detail)",
    "template_reval": "Template + Revalidation",
    "none_reval": "No Thought + Revalidation",
}

WRAPPER = """You are an expert in composing function calls. You are given a user request and a set of available functions described in JSON schema. Decide which function(s), if any, should be called and with which arguments.

## Available functions
{functions}

## Output format
- Write the final function calls inside <function></function> tags as a Python-style list, for example:
  <function>[func_name1(param1=value1, param2=value2), func_name2(param=value)]</function>
- Use keyword arguments only. Write strings in double quotes, numbers without quotes, booleans as True or False, lists as [...] and dictionaries as {{...}}.
- If several calls are needed, put all of them in the same list.
- If none of the functions fits the request, or the request lacks information that a required parameter needs, output exactly <function>[]</function>.
- Write the <function> block exactly once, at the very end of your answer.

## Reasoning
{reasoning}"""

# The guided "Detail" curriculum (Dang et al., Appendix A.2), in our own words.
TEMPLATE_STEPS = """Step 1 - Function identification: read the user request and the description of every available function. List the function(s) that could address the request.
Step 2 - Relevance decision: decide which of these functions are really needed for the user's intent. If none of them fits, conclude that no function should be called.
Step 3 - Documentation examination: for each selected function, read its documentation carefully, including its purpose and any constraints.
Step 4 - Parameter analysis: list each parameter with its type, its description, and whether it is required or optional.
Step 5 - Extraction and conversion: extract each parameter value from the request and convert it to the documented type and format (for example words to numbers, units, dates, allowed enum values). Do not invent values the request does not give.
Step 6 - Draft: write the draft function call(s).
Step 7 - Revalidation: check the draft against the documentation and the request: function names, required parameters, parameter types and values, and the number of calls. Fix every problem you find."""

REASONING = {
    "none": "Do not explain and do not reason. Output only the <function> block.",
    "cot": (
        "First think step by step inside <thinking></thinking> tags. "
        "Then output the <function> block."
    ),
    "template": (
        "Before writing any function call, reason inside <thinking></thinking> tags by going "
        "through the following steps in order. Write a short note for every step.\n\n"
        + TEMPLATE_STEPS
        + "\n\nThen output the final calls in the <function> block."
    ),
}

FEEDBACK = """Your previous answer has the following problems:
{errors}

Fix them and answer again. {reasoning_hint}Follow the same output format and end with the corrected <function> block."""

FEEDBACK_HINT = {
    "none": "Do not explain. ",
    "cot": "Think step by step in <thinking></thinking> first. ",
    "template": "Re-check the call with Step 7 (Revalidation) in <thinking></thinking> first. ",
}


def build_system_prompt(functions: list, reasoning: str) -> str:
    docs = json.dumps(functions, indent=2, ensure_ascii=False)
    return WRAPPER.format(functions=docs, reasoning=REASONING[reasoning])


def build_user_message(messages: list) -> str:
    """Render the BFCL conversation as one user message."""
    if len(messages) == 1 and messages[0].get("role") == "user":
        return str(messages[0].get("content", ""))
    lines = []
    for m in messages:
        role = m.get("role", "user")
        lines.append(f"[{role}] {m.get('content', '')}")
    return "\n".join(lines)


def build_feedback(errors: list[str], reasoning: str) -> str:
    bullet_list = "\n".join(f"- {e}" for e in errors)
    return FEEDBACK.format(errors=bullet_list, reasoning_hint=FEEDBACK_HINT[reasoning])

"""The Plan-and-Solve method as an ADK 2.0 workflow.

One question runs through this graph:

  START -> build_prompt -> reason -> check_inline --INLINE--> parse -> done
                                          \--ASK--> answer --> parse

- build_prompt writes the paper's input, "Q:" + question + "\nA: " + trigger.
- reason is the first model call: the model writes its reasoning.
- check_inline follows the authors' code (main.py): if the reasoning already
  says "The answer is", the answer is read from it and no second call is made.
- answer is the second model call: reasoning + "Therefore,the answer is".
- parse reads the number or letter with code, not with the model.

The trigger and dataset come from session state, so the batch runner can set
them per question; adk web uses the defaults.
"""

from google.adk import Agent, Context, Event, Workflow
from google.genai import types

from pas import scoring

# Trigger sentences, copied from the repository's prompt.py.
TRIGGERS = {
    "101": "Let's think step by step.",
    "201": "Let's first understand the problem and devise a plan to solve the problem. "
           "Then, let's carry out the plan to solve the problem step by step.",
    "305": "Let's first understand the problem, extract relevant variables and  their corresponding numerals, "
           "and make a complete plan. Then, let's carry out the plan, calculate intermediate variables (pay "
           "attention to correct numerical calculation and commonsense), "
           "solve the problem step by step, and show the answer.",
    "307": "Let's first understand the problem, extract relevant variables and their corresponding numerals, "
           "and make and devise a complete plan. Then, let's carry out the plan, calculate intermediate variables "
           "(pay attention to correct numerical calculation and commonsense), "
           "solve the problem step by step, and show the answer.",
}
# Answer trigger used by the code (config.py), not the paper's
# "Therefore, the answer (arabic numerals) is".
ANSWER_TRIGGER = "Therefore,the answer is"

DEFAULT_TRIGGER = "201"
DEFAULT_DATASET = "gsm8k"


def _text(node_input) -> str:
    """Agent nodes hand on a Content or a string; normalise to text."""
    if isinstance(node_input, str):
        return node_input
    parts = getattr(node_input, "parts", None) or []
    return "".join(p.text or "" for p in parts if not getattr(p, "thought", False))


def build_prompt(ctx: Context, node_input):
    question = _text(node_input).strip()
    trigger = TRIGGERS[ctx.state.get("trigger_id", DEFAULT_TRIGGER)]
    prompt = "Q:" + question + "\nA: " + trigger
    ctx.state["prompt"] = prompt
    return prompt


def check_inline(ctx: Context, node_input):
    reasoning = _text(node_input)
    ctx.state["reasoning"] = reasoning
    inline = scoring.inline_answer_text(reasoning)
    if inline is not None:
        ctx.state["answer_path"] = "inline"
        return Event(output=inline, route="INLINE")
    ctx.state["answer_path"] = "second_call"
    # The repository joins the prompt and the completion directly.
    return Event(output=ctx.state["prompt"] + reasoning + " " + ANSWER_TRIGGER, route="ASK")


def parse(ctx: Context, node_input):
    text = _text(node_input)
    dataset = ctx.state.get("dataset", DEFAULT_DATASET)
    ctx.state["answer_text"] = text
    pred = scoring.extract(dataset, text)
    ctx.state["pred"] = pred
    return pred


def done(ctx: Context, node_input):
    return Event(message=f"Final answer: {node_input}  (answer read via {ctx.state['answer_path']})")


def build(model, reason_config: types.GenerateContentConfig,
          answer_config: types.GenerateContentConfig,
          before_model=None, after_model=None) -> Workflow:
    """Assemble the workflow. `model` is a model name or a BaseLlm object.

    before_model / after_model are optional callbacks on both model calls; the
    batch runner uses them for pacing and the call ledger.
    """
    hooks = {"before_model_callback": before_model, "after_model_callback": after_model}
    reason = Agent(name="reason", model=model, mode="single_turn", include_contents="none",
                   generate_content_config=reason_config, **hooks)
    answer = Agent(name="answer", model=model, mode="single_turn", include_contents="none",
                   generate_content_config=answer_config, **hooks)
    return Workflow(name="plan_and_solve", edges=[
        ("START", build_prompt, reason, check_inline),
        (check_inline, {"INLINE": parse, "ASK": answer}),
        (answer, parse),
        (parse, done),
    ])

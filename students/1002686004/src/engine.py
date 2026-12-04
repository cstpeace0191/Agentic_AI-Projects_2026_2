"""The WorkMem pipeline, shared by the Streamlit app and the CLI.

  1. write    message -> extractor (active policy + recent rejections) -> saved / filtered
  2. review   user labels saved memories Keep or Drop            (store.record_feedback)
  3. learn    feedback -> policy updater -> next policy version
  4. use      scoped memories feed downstream answers
"""
from __future__ import annotations

from llm import call_llm_json, call_llm_text
from prompts import (
    ASSISTANT_REPLY_SYSTEM_PROMPT,
    EXTRACTOR_SYSTEM_PROMPT,
    POLICY_UPDATER_SYSTEM_PROMPT,
    build_extractor_user_prompt,
    build_policy_updater_user_prompt,
)
from store import load_state, record_write, update_policy


def rejected_examples(state: dict, context: str) -> list[str]:
    return [
        f["memory_text"]
        for f in state["feedback"]
        if f["context"] == context and f["label"] == "reject"
    ]


def _clean_extraction(result: dict) -> tuple[list[str], list[dict]]:
    extracted = result.get("extracted_memories") or []
    ignored = result.get("ignored_candidates") or []
    if not isinstance(extracted, list):
        extracted = [extracted]
    if not isinstance(ignored, list):
        ignored = [ignored]
    extracted = [str(x).strip() for x in extracted if str(x).strip()]
    ignored = [
        ig if isinstance(ig, dict) else {"fact": str(ig), "reason": ""}
        for ig in ignored
    ]
    return extracted, ignored


def run_write(api_key: str, model: str, context: str, message: str) -> dict:
    """Steps 1-2: extract under the active policy, store, and draft a short reply."""
    state = load_state()
    policy = state["policies"][context]

    prompt = build_extractor_user_prompt(
        context=context,
        policy_text=policy["text"],
        message=message,
        rejected_examples=rejected_examples(state, context),
    )
    extracted, ignored = _clean_extraction(
        call_llm_json(api_key, model, EXTRACTOR_SYSTEM_PROMPT, prompt)
    )
    saved, dropped = record_write(context, message, policy["version"], extracted, ignored)

    state = load_state()
    scoped = [m["text"] for m in state["memories"] if m["context"] == context]
    mem_str = "\n".join(f"- {m}" for m in scoped[-10:]) or "None"
    reply = call_llm_text(
        api_key,
        model,
        ASSISTANT_REPLY_SYSTEM_PROMPT,
        f"Context: {context}\nStored Memories:\n{mem_str}\n\nUser Message: {message}",
    )
    return {
        "context": context,
        "message": message,
        "policy_version": policy["version"],
        "model": model,
        "saved": saved,
        "filtered": dropped,
        "reply": reply,
    }


def learn_policy(api_key: str, model: str, context: str) -> dict:
    """Step 4: rewrite the scope's policy from all feedback given in that scope."""
    state = load_state()
    feedback = [f for f in state["feedback"] if f["context"] == context]
    if not feedback:
        raise ValueError(f"No feedback yet for '{context}'. Keep or Drop a memory first.")
    current = state["policies"][context]
    prompt = build_policy_updater_user_prompt(context, current["text"], feedback)
    new_text = call_llm_text(api_key, model, POLICY_UPDATER_SYSTEM_PROMPT, prompt).strip()
    if not new_text:
        raise ValueError("The model returned an empty policy. Try again or pick another model.")
    old, new = update_policy(context, new_text, len(feedback))
    return {"context": context, "old": old, "new": new, "feedback_used": len(feedback)}


def downstream_compare(api_key: str, model: str, context: str, task: str) -> dict:
    """Answer the same request with every stored memory vs only the scope's memories."""
    state = load_state()
    everything = [f"[{m['context'].upper()}] {m['text']}" for m in state["memories"]]
    scoped = [m["text"] for m in state["memories"] if m["context"] == context]

    baseline = call_llm_text(
        api_key,
        model,
        "You are a work assistant. Answer the user's request strictly using the provided memory store.",
        "Memory Store:\n" + "\n".join(f"- {m}" for m in everything) + f"\n\nUser Request: {task}",
    )
    workmem = call_llm_text(
        api_key,
        model,
        "You are a work assistant. Answer the user's request strictly using the provided relationship-scoped memory store.",
        f"Scoped Memory Store ({context.upper()}):\n"
        + "\n".join(f"- {m}" for m in scoped)
        + f"\n\nUser Request: {task}",
    )
    return {
        "context": context,
        "task": task,
        "baseline_memories": everything,
        "scoped_memories": scoped,
        "baseline": baseline,
        "workmem": workmem,
    }

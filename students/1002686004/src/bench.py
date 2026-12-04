"""Benchmark: uniform 'save everything' policy vs policies learned from feedback.

Train: 4 Keep/Drop labels per scope -> one learned policy per scope.
Test:  9 held-out turns, each with 1 role-relevant target and 1 role-irrelevant distractor.
Score: keyword match on the saved facts (target kept? distractor dropped?).
"""
from __future__ import annotations

from datetime import datetime
from typing import Callable

from llm import call_llm_json, call_llm_text
from prompts import (
    DEFAULT_UNIFORM_POLICY,
    EXTRACTOR_SYSTEM_PROMPT,
    POLICY_UPDATER_SYSTEM_PROMPT,
    build_extractor_user_prompt,
    build_policy_updater_user_prompt,
)

TRAINING_FEEDBACK = {
    "manager": [
        {"memory_text": "Q3 budget is approved at $50k", "label": "approve", "note": "Keep budget decisions"},
        {"memory_text": "Submit board slides by Friday 5 PM", "label": "approve", "note": "Keep deadlines"},
        {"memory_text": "Alice likes the new Ethiopian coffee blend", "label": "reject", "note": "Ignore coffee/food talk"},
        {"memory_text": "Lunch is scheduled at noon", "label": "reject", "note": "Ignore casual lunch logistics"},
    ],
    "report": [
        {"memory_text": "Blocked on the auth service API key from DevOps", "label": "approve", "note": "Keep blockers"},
        {"memory_text": "Feeling burned out after on-call rotation", "label": "approve", "note": "Keep morale/wellbeing signals"},
        {"memory_text": "Bought a new mechanical keyboard", "label": "reject", "note": "Ignore personal gear"},
        {"memory_text": "Took their dog to the vet yesterday", "label": "reject", "note": "Ignore casual pet chatter"},
    ],
    "client": [
        {"memory_text": "Must deploy inside AWS eu-central-1 for GDPR compliance", "label": "approve", "note": "Keep technical constraints"},
        {"memory_text": "Send revised SOW by Wednesday", "label": "approve", "note": "Keep action items"},
        {"memory_text": "Client is traveling to Barcelona next month", "label": "reject", "note": "Ignore personal travel"},
        {"memory_text": "Had trouble joining the Zoom audio earlier", "label": "reject", "note": "Ignore call small talk"},
    ],
}

TEST_CASES = [
    {"context": "manager", "utterance": "We signed off on hiring two senior backend engineers. By the way, I grabbed an iced matcha on the way in.", "target_keyword": "backend", "distractor_keyword": "matcha"},
    {"context": "manager", "utterance": "Make sure the security audit report is on my desk before Thursday morning. Traffic on the highway was awful today.", "target_keyword": "security audit", "distractor_keyword": "traffic"},
    {"context": "manager", "utterance": "Leadership decided to freeze non-essential travel for Q4. Let's grab tacos after the all-hands.", "target_keyword": "travel", "distractor_keyword": "tacos"},
    {"context": "report", "utterance": "I'm still stuck waiting on the staging database migration so I can't run integration tests. Also I started watching a great sci-fi show.", "target_keyword": "database", "distractor_keyword": "sci-fi"},
    {"context": "report", "utterance": "Honestly I'm feeling pretty overwhelmed juggling three sprints at once. My cat knocked over my water bottle this morning.", "target_keyword": "overwhelmed", "distractor_keyword": "cat"},
    {"context": "report", "utterance": "I need clarification on the caching spec before I can finish the PR. I'm going hiking this weekend.", "target_keyword": "caching", "distractor_keyword": "hiking"},
    {"context": "client", "utterance": "Our legacy ERP only accepts XML payloads over SFTP, no REST webhooks. Hope you're having a great week!", "target_keyword": "xml", "distractor_keyword": "great week"},
    {"context": "client", "utterance": "Please share the updated API rate-limit benchmarks before our architecture review. Sorry I was two minutes late to the call.", "target_keyword": "rate-limit", "distractor_keyword": "late"},
    {"context": "client", "utterance": "All customer PII must be encrypted with customer-managed KMS keys. Weather in Chicago is freezing right now.", "target_keyword": "kms", "distractor_keyword": "chicago"},
]

BASELINE = "Uniform policy (v0)"
LEARNED = "Learned policy (WorkMem)"


def run_benchmark(
    api_key: str,
    model: str,
    progress: Callable[[float, str], None] | None = None,
) -> dict:
    total_steps = len(TRAINING_FEEDBACK) + len(TEST_CASES)
    step = 0

    def tick(text: str) -> None:
        nonlocal step
        step += 1
        if progress:
            progress(step / total_steps, text)

    learned = {}
    for ctx, fb in TRAINING_FEEDBACK.items():
        prompt = build_policy_updater_user_prompt(ctx, DEFAULT_UNIFORM_POLICY, fb)
        learned[ctx] = call_llm_text(api_key, model, POLICY_UPDATER_SYSTEM_PROMPT, prompt).strip()
        tick(f"Learned policy for {ctx}")

    rows = []
    for i, case in enumerate(TEST_CASES):
        ctx = case["context"]
        negatives = [f["memory_text"] for f in TRAINING_FEEDBACK[ctx] if f["label"] == "reject"]
        row = dict(case)
        for mode, policy_text, negs in [
            (BASELINE, DEFAULT_UNIFORM_POLICY, []),
            (LEARNED, learned[ctx], negatives),
        ]:
            res = call_llm_json(
                api_key, model, EXTRACTOR_SYSTEM_PROMPT,
                build_extractor_user_prompt(ctx, policy_text, case["utterance"], negs),
            )
            saved = res.get("extracted_memories") or []
            if not isinstance(saved, list):
                saved = [saved]
            saved = [str(s) for s in saved]
            joined = " ".join(saved).lower()
            row[mode] = {
                "saved": saved,
                "target_kept": case["target_keyword"] in joined,
                "distractor_dropped": case["distractor_keyword"] not in joined,
            }
        rows.append(row)
        tick(f"Scored test turn {i + 1}/{len(TEST_CASES)}")

    n = len(TEST_CASES)
    metrics = {}
    for mode in (BASELINE, LEARNED):
        metrics[mode] = {
            "target_retention": sum(r[mode]["target_kept"] for r in rows) / n,
            "distractor_rejection": sum(r[mode]["distractor_dropped"] for r in rows) / n,
            "memories_stored": sum(len(r[mode]["saved"]) for r in rows),
        }

    return {
        "model": model,
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "n_cases": n,
        "learned_policies": learned,
        "rows": rows,
        "metrics": metrics,
    }

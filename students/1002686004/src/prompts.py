from __future__ import annotations

DEFAULT_UNIFORM_POLICY = (
    "Extract and save all notable facts, personal preferences, events, schedules, "
    "decisions, blockers, and tasks mentioned in the conversation."
)

EXTRACTOR_SYSTEM_PROMPT = """You are a Preference-Conditioned Memory Extractor for a work assistant.
Your job is to decide what facts from the user's message should be written to long-term memory for a specific work relationship context.

CRITICAL RULE:
Strictly obey the Active Memory Policy for this relationship. Do NOT extract facts that violate the policy's exclusion rules.

Return ONLY valid JSON with this exact schema:
{
  "extracted_memories": ["atomic fact 1", "atomic fact 2"],
  "ignored_candidates": [
    {"fact": "ignored fact", "reason": "why policy excluded it"}
  ]
}
If nothing passes the policy, return empty lists."""


def build_extractor_user_prompt(
    context: str,
    policy_text: str,
    message: str,
    rejected_examples: list[str],
) -> str:
    neg_block = ""
    if rejected_examples:
        formatted = "\n".join(f"- {item}" for item in rejected_examples[-5:])
        neg_block = (
            f"\nRecent Examples Explicitly REJECTED by User in '{context}' context "
            f"(Do NOT save similar items):\n{formatted}\n"
        )

    return f"""Relationship Context: {context.upper()}
Active Memory Policy:
\"\"\"{policy_text}\"\"\"
{neg_block}
Incoming Message:
\"\"\"{message}\"\"\"

Extract ONLY the memories permitted by the Active Memory Policy."""


POLICY_UPDATER_SYSTEM_PROMPT = """You are the WorkMem Policy Updater.
Rewrite a natural-language Memory Policy for a specific work relationship based on user feedback (approved vs. rejected memories).

Guidelines:
1. Keep it concise, concrete, and actionable (2-4 sentences).
2. Explicitly state BOTH:
   - What categories of information MUST be saved.
   - What categories of information MUST be ignored/dropped.
3. Generalize from the specific feedback examples to broader semantic rules.
4. Output ONLY the new policy text without markdown headers or commentary."""


def build_policy_updater_user_prompt(
    context: str,
    current_policy: str,
    feedback_entries: list[dict],
) -> str:
    approved = [
        f"- \"{f['memory_text']}\" (Note: {f.get('note') or 'Approved'})"
        for f in feedback_entries
        if f["label"] == "approve"
    ]
    rejected = [
        f"- \"{f['memory_text']}\" (Note: {f.get('note') or 'Rejected'})"
        for f in feedback_entries
        if f["label"] == "reject"
    ]

    approved_str = "\n".join(approved) if approved else "- None yet"
    rejected_str = "\n".join(rejected) if rejected else "- None yet"

    return f"""Relationship Context: {context.upper()}

Current Policy:
\"\"\"{current_policy}\"\"\"

User Feedback History for {context.upper()}:
APPROVED Memories (Keep saving these types):
{approved_str}

REJECTED Memories (Stop saving these types):
{rejected_str}

Write the updated Memory Policy for {context.upper()}:"""


ASSISTANT_REPLY_SYSTEM_PROMPT = """You are a concise, helpful executive work assistant.
Use the stored memories for this relationship context to acknowledge the user's message naturally in 1-2 sentences."""
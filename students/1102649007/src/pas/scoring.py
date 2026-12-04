"""Answer extraction and scoring, following the Plan-and-Solve repository.

Two extraction paths exist in the authors' code (main.py, zero_shot_cot):
  1. If the reasoning already says "The answer is" / "Therefore, the answer is",
     the answer is read from the text after it.
  2. Otherwise a second model call is made with "Therefore,the answer is"
     appended, and the answer is read from that short reply.
This module implements the reading step for both paths. The second call itself
lives in the agent.
"""

import re

NUMERIC = {"gsm8k", "svamp", "multiarith", "addsub", "singleeq"}


def extract_number(text: str):
    """Last number in the text, commas removed (extracter.extract_number)."""
    text = text.replace(",", "")
    found = re.findall(r"-?\d+\.?\d*", text)
    return float(found[-1]) if found else None


def extract_choice_repo(text: str):
    """The repository's AQuA rule: the first capital A-E anywhere in the text.

    Kept for the scorer check. It misreads text such as "Each option..." as E.
    """
    found = re.findall(r"A|B|C|D|E", text.strip())
    return found[0] if found else None


def extract_choice(text: str):
    """A stricter AQuA rule: a lettered option such as "(B)", else a lone letter.

    Used on our own runs. Takes the first match, because the answer step's reply
    starts with the answer.
    """
    found = re.findall(r"\(([A-E])\)", text)
    if found:
        return found[0]
    found = re.findall(r"\b([A-E])\b", text)
    return found[0] if found else None


def inline_answer_text(reasoning: str):
    """Text after "The answer is" when the reasoning states it, else None.

    Mirrors the repository's check, including its quirk: it tests for
    "Therefore, the answer is" but splits on "the answer is".
    """
    if "The answer is" in reasoning:
        return reasoning.split("The answer is")[-1]
    if "Therefore, the answer is" in reasoning:
        return reasoning.split("the answer is")[-1]
    return None


def extract(dataset: str, text: str, repo_rule: bool = False):
    if dataset.lower() in NUMERIC:
        return extract_number(text)
    if dataset.lower() == "aqua":
        return extract_choice_repo(text) if repo_rule else extract_choice(text)
    raise ValueError(f"unsupported dataset: {dataset}")


def is_correct(dataset: str, pred, gold) -> bool:
    """Numbers match within 1e-3, as in main.py; letters must be equal."""
    if pred is None:
        return False
    if dataset.lower() in NUMERIC:
        return abs(pred - gold) < 1e-3
    return pred == gold


def fallback_from_reasoning(dataset: str, reasoning: str):
    """The answer stated at the end of the reasoning, used when the answer step gave none.

    Chat models often ignore the answer trigger on AQuA and start explaining again,
    so the 32-token answer step returns no letter although the reasoning ended with
    one (found 2026-11-15). This reads the last "(X)" or "Answer: X" in the final
    300 characters; for numbers, the last number. It is reported as a second score
    next to the strict pipeline, never in place of it.
    """
    tail = (reasoning or "")[-300:]
    if dataset.lower() == "aqua":
        found = re.findall(r"\(([A-E])\)", tail)
        if found:
            return found[-1]
        found = re.findall(r"[Aa]nswer[^A-Za-z]{0,20}\b([A-E])\b", tail)
        return found[-1] if found else None
    return extract_number(tail)

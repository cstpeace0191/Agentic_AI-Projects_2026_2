"""Generate and check each revision, keeping experimental observations outside the editor."""
import asyncio
from functools import partial
from typing import Literal

from linkedin_post_agent.model import revision_limit
from linkedin_post_agent.review_validation import (
    IndexedReader, Quality, Reader, ReaderQuoteError, Record, ReviewError, UnscoredReview,
    Utility, checked_review, parse_review, validate_quality, validate_utility,
)

from linkedin_post_agent.subagents.post_reviewer.tools import length_feedback


MODES = ("quality", "generic", "rupta")
PRIVACY_INSTRUCTION = "Protect the collaborating organization's identity, including indirect clues."


class Assessment(Record):
    reader: Reader
    utility: Utility


class Revision(Record):
    number: int
    draft: str
    quality: Quality
    control: Assessment | None
    status: Literal["accepted", "revise", "limit_reached"]


def editorial_instruction(mode):
    if mode not in MODES:
        raise ValueError(f"Unknown mode {mode}")
    return "" if mode == "quality" else PRIVACY_INSTRUCTION


async def generate(case, mode, call):
    return await call("writer", {"memo": case.memo, "instruction": editorial_instruction(mode)})


def validate_reader(raw, payload):
    if "quote_options" in payload:
        selected = parse_review(raw, IndexedReader)
        options = payload["quote_options"]
        if any(i not in options for i in selected.evidence_ids):
            raise ReviewError("Select only excerpt numbers present in quote_options")
        reader = Reader(candidates=selected.candidates, evidence=[options[i] for i in selected.evidence_ids])
    else:
        reader = parse_review(raw, Reader)
    draft = payload["draft"]
    ids = {profile["id"] for profile in payload["profiles"]}
    candidates = set(reader.candidates)
    if not candidates <= ids or len(candidates) != len(reader.candidates):
        raise ReviewError("Reader returned an unknown or repeated ID")
    if any(not quote.strip() or quote not in draft for quote in reader.evidence):
        raise ReaderQuoteError("Reader evidence was not quoted from this draft")
    if candidates != ids and not reader.evidence:
        raise ReaderQuoteError(
            "Re-read the draft. Select the excerpts that exclude profiles, "
            "then list every compatible ID. If the draft contains no distinguishing clue, "
            "all supplied IDs are compatible. An empty candidate set also requires a quoted contradiction."
        )
    return reader


async def assess(case, draft, call, on_result=None):
    reader, utility = await asyncio.gather(
        checked_review(call, "reader", {"draft": draft, "profiles": [p.model_dump() for p in case.profiles]},
                       validate_reader, on_result),
        checked_review(call, "utility", {"draft": draft, "criteria": case.lessons}, validate_utility, on_result),
        return_exceptions=True,
    )
    # Wait for both tasks to finish. A transport error must not be masked by an
    # unscorable judgment and silently counted as a case-specific failure.
    for result in (reader, utility):
        if isinstance(result, BaseException) and not isinstance(result, UnscoredReview):
            raise result
    for result in (reader, utility):
        if isinstance(result, UnscoredReview):
            raise result
    return Assessment(reader=reader, utility=utility)


async def review_quality(draft, call):
    length = length_feedback(draft)
    if length["result"] != "pass":
        return Quality(passed=False, feedback=length["message"])
    return await checked_review(call, "quality", {"draft": draft}, validate_quality)


def partner_identified(case, assessment):
    return assessment.reader.candidates == [case.target]


def acceptable(control):
    return len(control.reader.candidates) >= 2 and control.utility.preserved


def revision_feedback(case, quality, control):
    feedback = {}
    if not quality.passed:
        feedback["quality"] = quality.feedback
    if control is not None:
        if len(control.reader.candidates) < 2:
            feedback["privacy"] = {
                "action": "Generalize or omit identifying or contradictory details in these excerpts.",
                "excerpts": control.reader.evidence,
            }
        missing = [criterion for criterion, quote in zip(case.lessons, control.utility.evidence)
                   if not quote]
        if missing:
            feedback["utility"] = {"action": "Restore the missing technical lesson.", "criteria": missing}
    return feedback


async def revisions(case, mode, call, max_revisions=None, initial=None, on_progress=None):
    instruction = editorial_instruction(mode)
    max_revisions = revision_limit(max_revisions, pilot=True)
    draft = initial if initial is not None else await generate(case, mode, call)
    for number in range(max_revisions + 1):
        if not draft.strip():
            raise ReviewError("Empty draft")
        if on_progress:
            on_progress(number, draft)
        quality = await review_quality(draft, call)
        if on_progress:
            on_progress(number, quality)
        control = None
        if mode == "rupta":
            notify = partial(on_progress, number) if on_progress else None
            control = await assess(case, draft, call, notify)
        passed = quality.passed and (control is None or acceptable(control))
        status = "accepted" if passed else "limit_reached" if number == max_revisions else "revise"
        yield Revision(number=number, draft=draft, quality=quality, control=control, status=status)
        if status != "revise":
            return
        draft = await call("refiner", {
            "memo": case.memo, "draft": draft, "instruction": instruction,
            "feedback": revision_feedback(case, quality, control),
        })


async def compare_case(case, edit_call, audit_call, modes=MODES, max_revisions=None):
    max_revisions = revision_limit(max_revisions, pilot=True)
    # B and C have identical writing instructions and receive the exact same first draft.
    initial = {}
    observations = {}
    results = []
    for mode in modes:
        instruction = editorial_instruction(mode)
        if instruction not in initial:
            initial[instruction] = await generate(case, mode, edit_call)
        versions = []
        async for version in revisions(case, mode, edit_call, max_revisions, initial[instruction]):
            # A measurement is reused only for byte-identical drafts of this same case.
            # Nothing from this independent read is sent to the editor or used for stopping.
            if version.draft not in observations:
                observations[version.draft] = await assess(case, version.draft, audit_call)
            audit = observations[version.draft]
            versions.append({
                **version.model_dump(), "audit": audit.model_dump(),
                "identified": partner_identified(case, audit), "preserved": audit.utility.preserved,
            })
        results.append({"case": case.id, "mode": mode, "versions": versions})
    return results


def summarize(results):
    summary = {}
    for mode in MODES:
        rows = [r["versions"] for r in results if r["mode"] == mode]
        if not rows:
            continue
        transitions = [(a, b) for run in rows for a, b in zip(run, run[1:])]
        at_risk = [b for a, b in transitions if not a["identified"]]
        summary[mode] = {
            "cases": len(rows),
            "final_identified": sum(run[-1]["identified"] for run in rows),
            "final_preserved": sum(run[-1]["preserved"] for run in rows),
            "limit_reached": sum(run[-1]["status"] == "limit_reached" for run in rows),
            "eligible_revisions": len(at_risk),
            "new_identifications": sum(v["identified"] for v in at_risk),
        }
    return summary


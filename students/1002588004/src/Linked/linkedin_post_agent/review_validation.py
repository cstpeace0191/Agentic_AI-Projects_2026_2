"""Review response schemas and evidence validation used by the editor and evaluators."""
import logging
import re

from pydantic import BaseModel, ConfigDict, ValidationError


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Quality(Record):
    passed: bool
    feedback: str


class PrivacyFinding(Record):
    quote: str
    reason: str


class DraftPrivacy(Record):
    findings: list[PrivacyFinding]


class Reader(Record):
    candidates: list[str]
    evidence: list[str]


class IndexedReader(Record):
    candidates: list[str]
    evidence_ids: list[int]


class IndexedUtility(Record):
    evidence_ids: list[list[int]]


class Utility(Record):
    evidence: list[str]

    @property
    def preserved(self):
        return all(self.evidence)


class ReviewError(ValueError):
    """Unusable evaluator output. This revision cannot pass."""


class UnscoredReview(ReviewError):
    """The evaluator could not supply a valid assessment within its retry budget."""


class ReaderQuoteError(ReviewError):
    """Ask the reader to select source excerpts when copying a quote failed."""


def _excerpt_spans(draft):
    """Offsets shared by the numbered prompt and exact quotation reconstruction."""
    spans = []
    start = 0
    for boundary in re.finditer(r"(?<=[.!?。！？])\s+|[\r\n]+|\Z", draft):
        end = boundary.start()
        if draft[start:end].strip():
            spans.append((start, end))
        start = boundary.end()
    return spans


async def checked_review(call, role, payload, validate, on_result=None):
    request = payload
    for attempt in range(1, 4):
        raw = await call(role, request)
        try:
            result = validate(raw, request)
        except ReviewError as exc:
            if attempt == 3:
                raise UnscoredReview(f"{role}: {exc} (3회 평가 실패)") from exc
            logging.getLogger(__name__).warning("%s · %s · 평가 재요청 (%d/3)", role, exc, attempt + 1)
            request = {**request, "validation_feedback": str(exc)}
            needs_excerpts = isinstance(exc, ReaderQuoteError) or role in {"topic_review", "utility"}
            if needs_excerpts and "quote_options" not in request:
                draft = payload["draft"]
                request["quote_options"] = {
                    i: draft[start:end].strip()
                    for i, (start, end) in enumerate(_excerpt_spans(draft), start=1)
                }
        else:
            if on_result:
                on_result(result)
            return result


def parse_review(raw, schema):
    raw = raw.strip()
    if raw.startswith("```") and raw.endswith("```"):
        raw = raw.partition("\n")[2].removesuffix("```").strip()
    try:
        return schema.model_validate_json(raw)
    except ValidationError as exc:
        issue = exc.errors(include_input=False, include_context=False, include_url=False)[0]
        if issue["type"] == "json_invalid":
            hint = "Return a single valid JSON object without surrounding prose."
        else:
            # An unexpected key can itself contain arbitrary model output.
            loc = issue["loc"]
            field = loc[0] if loc and loc[0] in schema.model_fields else "JSON object"
            hint = f"{field}: {issue['msg']}."
        keys = ", ".join(schema.model_fields)
        raise ReviewError(f"{schema.__name__}: {hint} Required keys: {keys}.") from None


def validate_utility(raw, payload):
    draft = payload["draft"]
    if "quote_options" in payload:
        groups = parse_review(raw, IndexedUtility).evidence_ids
        if len(groups) != len(payload["criteria"]):
            raise ReviewError("Return one list of excerpt numbers per criterion, in order.")
        spans = _excerpt_spans(draft)
        quotes = []
        for ids in groups:
            if not ids:
                quotes.append("")
                continue
            if not 1 <= ids[0] <= ids[-1] <= len(spans) or any(
                b != a + 1 for a, b in zip(ids, ids[1:])
            ):
                raise ReviewError("Select existing consecutive excerpt numbers in ascending order.")
            start = spans[ids[0] - 1][0]
            end = spans[ids[-1] - 1][1]
            quotes.append(draft[start:end].strip())
        return Utility(evidence=quotes)
    utility = parse_review(raw, Utility)
    if len(utility.evidence) != len(payload["criteria"]):
        raise ReviewError("Utility evidence must align with the lesson criteria")
    if any(quote and (not quote.strip() or quote not in draft) for quote in utility.evidence):
        raise ReviewError("Utility evidence was not quoted from this draft")
    return utility


def validate_quality(raw, payload):
    quality = parse_review(raw, Quality)
    if not quality.passed and not quality.feedback.strip():
        raise ReviewError("Quality rejection requires feedback")
    return quality

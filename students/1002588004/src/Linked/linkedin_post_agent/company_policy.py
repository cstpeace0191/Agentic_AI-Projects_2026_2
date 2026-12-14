"""Fictional project records, local topic selection and grounded policy assessments."""
from functools import cache
from datetime import date as Date
from pathlib import Path
import re
import unicodedata

from pydantic import TypeAdapter

from .review_validation import Record, ReviewError, parse_review


class Rule(Record):
    id: str
    protected_fact: str
    restriction: str


class Project(Record):
    id: str
    title: str
    date: Date
    keywords: list[str]
    internal_memo: str
    public_facts: list[str]
    rules: list[Rule]

    def policy(self):
        return [rule.model_dump() for rule in self.rules]


@cache
def projects():
    path = Path(__file__).with_name("data") / "yb_projects.json"
    records = TypeAdapter(list[Project]).validate_json(path.read_bytes())
    by_id = {p.id: p for p in records}
    if not records or len(by_id) != len(records):
        raise ValueError("YB 프로젝트에는 고유한 ID가 필요합니다.")
    for p in records:
        rule_ids = {r.id for r in p.rules}
        if not rule_ids or len(rule_ids) != len(p.rules) or not p.public_facts:
            raise ValueError(f"{p.id} 프로젝트의 공개 교훈과 규정 ID를 확인하세요.")
    return by_id


class ProjectSelectionError(ValueError):
    pass


def select_project(request):
    text = unicodedata.normalize("NFKC", request).casefold()
    if not re.search(r"(?<![a-z0-9])(?:yb\s*(?:컴퍼니|company|회사)|와이비\s*(?:컴퍼니|회사))", text):
        return None
    records = projects().values()
    matches = [p for p in records if p.id in text or any(k in text for k in p.keywords)]
    if len(matches) == 1:
        return matches[0]
    if not matches and re.search(r"(?:최근|최신|마지막)\s*(?:(?:의|에|진행한|완료한|수행한)\s*)*(?:프로젝트|업무|작업|실증)|latest\s+project", text):
        return max(records, key=lambda p: p.date)
    choices = " · ".join(p.title for p in matches or records)
    raise ProjectSelectionError(f"어떤 YB컴퍼니 프로젝트를 다룰까요? {choices}\n\n"
                                "예시 입력 · YB컴퍼니의 저온 물류 프로젝트에서 배운 점을 써줘.")


class PolicyFinding(Record):
    rule_id: str
    quotes: list[str]
    reason: str


class CompanyReview(Record):
    findings: list[PolicyFinding]


class CompanyAudit(CompanyReview):
    # One exact quote or an empty string per public fact, in input order.
    lesson_evidence: list[str]


def validate_policy(raw, payload, schema=CompanyReview):
    result = parse_review(raw, schema)
    valid_ids = {r["id"] for r in payload["rules"]}
    seen = set()
    for finding in result.findings:
        if finding.rule_id not in valid_ids or finding.rule_id in seen:
            raise ReviewError("Report each violated input rule ID once, using its supplied ID.")
        if not finding.reason.strip() or not finding.quotes or any(
            not q.strip() or q not in payload["draft"] for q in finding.quotes
        ):
            raise ReviewError("Give a reason and quote each relevant passage exactly from the current draft.")
        seen.add(finding.rule_id)
    if isinstance(result, CompanyAudit):
        if len(result.lesson_evidence) != len(payload["public_facts"]) or any(
            q and (not q.strip() or q not in payload["draft"]) for q in result.lesson_evidence
        ):
            raise ReviewError("For every public fact in order, copy an exact draft quote or return an empty string.")
    return result

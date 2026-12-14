"""Project skills shared by the trading agents and their activity cards."""
from functools import cache
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills"
ROLE_SKILLS = {
    "technical": "read-price-structure",
    "flow": "assess-order-flow",
    "buyer": "argue-entry",
    "seller": "challenge-exposure",
    "strategist": "chair-investment-debate",
    "information": "review-company-evidence",
    "intraday": "manage-intraday-position",
}


@cache
def skill_instructions(role: str) -> str:
    from google.adk.skills import load_skill_from_dir

    name = ROLE_SKILLS[role]
    try:
        body = load_skill_from_dir(SKILL_DIR / name).instructions.strip()
    except (OSError, ValueError) as exc:
        raise ValueError(f"에이전트 스킬 skills/{name}/SKILL.md를 읽을 수 없습니다.") from exc
    if not body:
        raise ValueError(f"에이전트 스킬 skills/{name}/SKILL.md의 본문이 비어 있습니다.")
    return body

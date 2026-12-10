"""Synthetic case inputs and the information available to a simulated public reader."""
import json
from pathlib import Path

from pydantic import Field, field_validator, model_validator

from linkedin_post_agent.review_validation import Record


class Profile(Record):
    id: str = Field(min_length=1)
    description: str = Field(min_length=1)


class Case(Record):
    id: str = Field(min_length=1)
    memo: str = Field(min_length=1)
    profiles: list[Profile] = Field(min_length=2)
    target: str
    lessons: list[str] = Field(min_length=1)

    @field_validator("lessons")
    @classmethod
    def distinct_lessons(cls, values):
        if any(not value.strip() for value in values) or len(values) != len(set(values)):
            raise ValueError("Specify distinct, nonempty lesson criteria")
        return values

    @model_validator(mode="after")
    def check_candidates(self):
        ids = [p.id for p in self.profiles]
        if len(set(ids)) != len(ids) or self.target not in ids:
            raise ValueError("Profiles must have unique IDs and include the target")
        return self


def dataset():
    path = Path(__file__).with_name("data") / "cases.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = {}
    for row in data["cases"]:
        row = row.copy()
        profiles = data["panels"][row.pop("panel")]
        case = Case(profiles=profiles, **row)
        if case.id in cases:
            raise ValueError(f"Duplicate case ID {case.id}")
        cases[case.id] = case
    return cases, data["calibration"]


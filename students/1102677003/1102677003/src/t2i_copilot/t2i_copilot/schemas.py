"""Structured inputs and outputs passed between the three agents (Pydantic)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Ambiguity(BaseModel):
    question: str = Field(description="What is unclear in the prompt, phrased as a question to the user")
    options: list[str] = Field(default_factory=list, description="Plausible readings")
    default_resolution: str = Field(description="The reading to use if no user is available")


class InterpreterReport(BaseModel):
    """Output of the Input Interpreter (paper Sec. 3.1: a standardized analysis report)."""

    main_subjects: list[str] = Field(default_factory=list)
    attributes: list[str] = Field(default_factory=list, description="colour, count, material, size, ...")
    spatial_relations: list[str] = Field(default_factory=list)
    background: str = ""
    style: str = ""
    ambiguities: list[Ambiguity] = Field(default_factory=list)
    refined_prompt: str = Field(description="A detailed, unambiguous prompt for the image model")


class GenerationPlan(BaseModel):
    """Output of the Generation Engine's decision step (paper Sec. 3.2: model selection)."""

    action: Literal["generate", "edit"] = Field(description="'generate' a new image or 'edit' the previous one")
    prompt: str = Field(description="Prompt for generation, or the edit instruction")
    reason: str = ""


class Evaluation(BaseModel):
    """Output of the Quality Evaluator (paper Sec. 3.3)."""

    alignment_score: float = Field(ge=0, le=10, description="Text-image alignment, 0-10")
    aesthetic_score: float = Field(ge=0, le=10, description="Visual quality, 0-10")
    main_subject_present: bool = True
    missing_elements: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)

    @property
    def overall(self) -> float:
        # The paper reports one average score (e.g. "Average Score: 8.7" in Fig. 1).
        return (self.alignment_score + self.aesthetic_score) / 2.0

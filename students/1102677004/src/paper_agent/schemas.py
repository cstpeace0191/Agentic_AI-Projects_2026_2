"""Data passed between stages (Pydantic).

Each work agent is bound to its schema through output_schema; the verifier always answers with Verdict.
"""
from pydantic import BaseModel, Field


class PageText(BaseModel):
    page: int
    text: str
    image_path: str = Field(description="PNG of the whole page")


class Figure(BaseModel):
    id: str = Field(description="e.g. figure1, table2")
    kind: str = Field(description="figure or table")
    number: int
    caption: str
    page: int
    bbox: list[float] = Field(description="PDF coordinates [x0, y0, x1, y1]")
    image_path: str
    source: str = Field(description="caption-crop | gemini-box | full-page")


class Extraction(BaseModel):
    pdf_path: str
    title: str = Field(default="", description="Paper title guessed from the largest text on page 1 (design sample only)")
    page_count: int
    pages: list[PageText]
    figures: list[Figure]


class DesignSpec(BaseModel):
    """Names picked from the design.py catalog for the whole deck; the code draws the actual look."""
    style_name: str = Field(description="Name of the style skill that was loaded and followed.")
    palette: str = Field(description="One palette name from the design options.")
    accent_color: str | None = Field(
        default=None, description='Optional "#RRGGBB" replacing the palette accent; null unless the user asked for a colour.')
    font_pairing: str = Field(description="One font_pairing name from the design options.")
    cover_layout: str = Field(description="One cover_layout name from the design options.")
    content_layout: str = Field(description="One content_layout name from the design options.")
    figure_side: str = Field(description="right or left")
    bullet_style: str = Field(description="One bullet_style name from the design options.")
    density: str = Field(description="concise, standard or detailed")
    tone: str = Field(description="Short phrase for the speaking and writing tone, e.g. 'formal academic'.")
    rationale: str = Field(description="One sentence: why this design fits the request.")


class HumanAnswer(BaseModel):
    """Answer to a RequestInput (human-in-the-loop)."""
    approve: bool
    comment: str | None = Field(default=None, description="What to change when not approved.")


class KeyPoint(BaseModel):
    text: str = Field(description="One presentation-ready statement in English.")
    pages: list[int] = Field(description="Paper page numbers that support this statement.")


class Section(BaseModel):
    title: str
    points: list[KeyPoint]


class PaperSummary(BaseModel):
    title: str
    authors: str
    one_line: str = Field(description="One-sentence takeaway of the paper.")
    sections: list[Section]


class Slide(BaseModel):
    number: int
    title: str
    layout: str = Field(description='One layout name from the SLIDE LAYOUTS list; "cover" for slide 1.')
    bullets: list[str]
    labels: list[str] | None = Field(
        default=None, description="Only for the cards and stats layouts: one short label per bullet, same order.")
    figure_id: str | None = Field(
        default=None, description="Id of an extracted figure/table to show, or null.")
    source_pages: list[int] = Field(description="Paper pages this slide is based on.")


class SlidePlan(BaseModel):
    slides: list[Slide]


class SlideScript(BaseModel):
    slide_number: int
    script: str


class Script(BaseModel):
    scripts: list[SlideScript]


class Issue(BaseModel):
    target: str = Field(description="Where the problem is, e.g. 'figure1', 'slide 3', 'section Method'.")
    problem: str = Field(description="What is wrong, concretely.")
    suggestion: str = Field(default="", description="How to fix it.")
    box_2d: list[int] | None = Field(
        default=None,
        description="Stage 1 only: corrected region on the page image as "
                    "[ymin, xmin, ymax, xmax], each 0-1000.")


class Verdict(BaseModel):
    passed: bool
    issues: list[Issue] = Field(default_factory=list)

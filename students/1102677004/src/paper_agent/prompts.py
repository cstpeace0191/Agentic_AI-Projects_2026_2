"""Builds the requests sent to the agents.

Work request:   previous stage output (+ the last output and its issues on a retry)
Review request: stage criteria + paper text + stage output (+ figures when needed)
"""
import io
import json

from google.genai import types
from PIL import Image

from . import design
from .checks import paper_text, slide_range, word_range
from .config import WORDS_PER_MINUTE


CRITERIA = {
    "extract": """STAGE 1 - PDF extraction (figures and tables)
For each item you get its caption, the cropped image, and the full page it was cut from.
- The crop must contain the whole figure or table: nothing is cut off at any edge.
- The crop must not contain large parts of unrelated body text or another figure.
  (The caption does not have to be inside the crop.)
- The crop must be the item that the caption describes.
If a crop is wrong, add an issue with target = the item id and box_2d = the correct region of
that item on the FULL PAGE image as [ymin, xmin, ymax, xmax], each scaled to 0-1000.""",
    "organize": """STAGE 2 - Presentation content summary
- Every key point keeps the meaning of the paper: no distortion, exaggeration or reversal.
- Numbers, names and technical terms match the paper.
- No core part of the paper is missing (problem, main framework or categories,
  key findings, challenges or future work).
- Evidence pages are roughly right; report them only when clearly wrong.""",
    "slides": """STAGE 3 - Slide plan
- The slides cover the core content of the summary in a logical presentation flow.
- The amount of text on each slide is readable on one slide.
- When a slide uses a figure or table (images attached), the figure matches what the
  slide's title and bullets say.
- Nothing on the slides (titles, bullets, labels) contradicts the paper or is
  absent from it. On a "stats" slide each label is a number the paper reports for what its
  bullet describes.""",
    "script": """STAGE 4 - Presentation script
- Each script matches its slide: it explains that slide's bullets and figure.
- The total length fits the talk time (word budget below).
- The script makes no claim, number or example that the paper does not support.""",
}


def _json(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _feedback(state) -> str:
    """On a retry: the previous output and the issues to fix."""
    if not state.get("issues"):
        return ""
    previous = state.get({"organize": "summary", "slides": "slides", "script": "script"}[state["stage"]])
    return ("\n\n## REVIEW FEEDBACK - fix every issue below\n" + _json(state["issues"])
            + "\n\n## YOUR PREVIOUS OUTPUT\n" + _json(previous))


def _image_part(path: str, max_side: int = 1100) -> types.Part:
    """Downscale an image and attach it to the request."""
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
    return types.Part(inline_data=types.Blob(mime_type="image/png", data=buf.getvalue()))


def _figure_list(extraction: dict) -> list[dict]:
    return [{"id": f["id"], "kind": f["kind"], "caption": f["caption"], "page": f["page"]}
            for f in extraction["figures"]]


def design_request(state) -> str:
    """Designer request: the user's style request + the catalog (+ the human's change request)."""
    extraction = state["extraction"]
    first_page = extraction["pages"][0]["text"][:1200] if extraction["pages"] else ""
    text = (f"## STYLE REQUEST\n"
            f"Preset style: {state.get('style_preset') or 'none (choose the best skill yourself)'}\n"
            f"User's words: {state.get('style_text') or 'none'}\n\n"
            f"## PAPER (beginning of page 1)\n{first_page}\n\n"
            f"## DESIGN OPTIONS\n{design.catalog_text()}")
    if state.get("design_feedback"):
        text += (f"\n\n## PREVIOUS DESIGN\n{_json(state['design'])}"
                 f"\n\n## REVIEWER FEEDBACK - the human reviewer did not approve it and asked:\n"
                 f"{state['design_feedback']}")
    return text


def organize_request(state) -> str:
    return (f"Talk length: {state['minutes']} minutes.\n\n"
            f"## PAPER TEXT\n{paper_text(state['extraction'])}" + _feedback(state))


def slides_request(state) -> str:
    low, high = slide_range(state["minutes"])
    return (f"Talk length: {state['minutes']} minutes. Use {low} to {high} slides.\n"
            f"STYLE: {design.writing_guide(state.get('design'))}\n\n"
            f"## SLIDE LAYOUTS\n{design.layout_guide()}\n\n"
            f"## VERIFIED SUMMARY\n{_json(state['summary'])}\n\n"
            f"## AVAILABLE FIGURES AND TABLES\n{_json(_figure_list(state['extraction']))}"
            + _feedback(state))


def script_request(state) -> str:
    low, high = word_range(state["minutes"])
    return (f"Talk length: {state['minutes']} minutes. Word budget: about "
            f"{state['minutes'] * WORDS_PER_MINUTE} words in total ({low} to {high}).\n"
            f"STYLE: {design.writing_guide(state.get('design'))}\n\n"
            f"## VERIFIED SUMMARY\n{_json(state['summary'])}\n\n"
            f"## SLIDE PLAN\n{_json(state['slides'])}" + _feedback(state))


def review_request(state) -> types.Content:
    """Bundle the stage criteria, the paper text and the stage output for the verifier."""
    stage, extraction = state["stage"], state["extraction"]
    parts = [types.Part(text=f"## CRITERIA\n{CRITERIA[stage]}")]

    if stage == "extract":
        for f in extraction["figures"]:
            if f["source"] == "full-page":
                continue
            page = extraction["pages"][f["page"] - 1]
            parts += [types.Part(text=f"\n## ITEM {f['id']} (page {f['page']})\nCaption: {f['caption']}\nCropped image:"),
                      _image_part(f["image_path"]),
                      types.Part(text=f"Full page {f['page']}:"),
                      _image_part(page["image_path"])]
        return types.Content(role="user", parts=parts)

    parts.append(types.Part(text=f"\n## SOURCE PAPER\n{paper_text(extraction)}"))
    if stage == "organize":
        parts.append(types.Part(text=f"\n## STAGE OUTPUT (summary)\n{_json(state['summary'])}"))
    elif stage == "slides":
        low, high = slide_range(state["minutes"])
        parts.append(types.Part(text=(
            f"\n## VERIFIED SUMMARY\n{_json(state['summary'])}\n\n"
            f"## AVAILABLE FIGURES AND TABLES\n{_json(_figure_list(extraction))}\n\n"
            f"## STAGE OUTPUT (slide plan for a {state['minutes']}-minute talk, {low}-{high} slides)\n"
            f"{_json(state['slides'])}")))
        figures = {f["id"]: f for f in extraction["figures"]}
        for slide in state["slides"]["slides"]:
            fig = figures.get(slide.get("figure_id") or "")
            if fig:
                parts += [types.Part(text=f"\nImage used on slide {slide['number']} ({fig['id']}):"),
                          _image_part(fig["image_path"])]
    elif stage == "script":
        low, high = word_range(state["minutes"])
        words = sum(len(s["script"].split()) for s in state["script"]["scripts"])
        parts.append(types.Part(text=(
            f"\n## SLIDE PLAN\n{_json(state['slides'])}\n\n"
            f"## STAGE OUTPUT (script: {words} words; budget {low}-{high} words for "
            f"{state['minutes']} minutes)\n{_json(state['script'])}")))
    return types.Content(role="user", parts=parts)


def request_text(content) -> str:
    """Text-only view of a request for the log (images become placeholders)."""
    if isinstance(content, str):
        return content
    return "\n".join(p.text if p.text else "[image]" for p in content.parts)

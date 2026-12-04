"""Rule checks in plain code, run before the LLM verifier. Each returns a list of issues (empty = pass)."""
import re
from pathlib import Path

from PIL import Image

from .config import WORDS_PER_MINUTE
from .design import LAYOUTS


NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?%?")


def _issue(target: str, problem: str, suggestion: str = "") -> dict:
    return {"target": target, "problem": problem, "suggestion": suggestion}


def paper_text(extraction: dict) -> str:
    """Full paper text with page markers."""
    return "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in extraction["pages"])


def slide_range(minutes: int) -> tuple[int, int]:
    """Allowed slide count for the talk length (about one slide per minute)."""
    return max(4, round(minutes * 0.8)), max(5, round(minutes * 1.2))


def word_range(minutes: int) -> tuple[int, int]:
    target = minutes * WORDS_PER_MINUTE
    return round(target * 0.75), round(target * 1.15)


def check_extract(extraction: dict) -> list[dict]:
    issues = []
    if len(extraction["pages"]) != extraction["page_count"]:
        issues.append(_issue("pages", f"PDF has {extraction['page_count']} pages but "
                                      f"{len(extraction['pages'])} were extracted."))
    for p in extraction["pages"]:
        if len(p["text"]) < 20:
            issues.append(_issue(f"page {p['page']}", "No text was extracted from this page."))
    for f in extraction["figures"]:
        try:
            with Image.open(f["image_path"]) as im:
                im.verify()
            with Image.open(f["image_path"]) as im:
                if min(im.size) < 40:
                    issues.append(_issue(f["id"], f"Image is too small: {im.size}."))
        except Exception as e:
            issues.append(_issue(f["id"], f"Image file cannot be opened: {e}"))
    return issues


def unknown_numbers(text: str, source: str) -> list[str]:
    """Numbers (two or more digits) in the text that do not appear in the paper."""
    source = source.replace(",", "")
    missing = []
    for token in NUMBER_RE.findall(text):
        number = token.rstrip("%").replace(",", "").rstrip(".")
        if sum(c.isdigit() for c in number) >= 2 and number not in source:
            missing.append(token)
    return missing


def check_summary(summary: dict, extraction: dict) -> list[dict]:
    issues, source = [], paper_text(extraction)
    if not summary.get("sections"):
        return [_issue("sections", "The summary has no sections.")]
    for section in summary["sections"]:
        if not section.get("points"):
            issues.append(_issue(f"section {section['title']}", "Section has no key points."))
        for point in section.get("points", []):
            where = f"section {section['title']}"
            bad_pages = [n for n in point.get("pages", []) if not 1 <= n <= extraction["page_count"]]
            if not point.get("pages") or bad_pages:
                issues.append(_issue(where, f"Key point has missing or invalid evidence pages: "
                                            f"\"{point['text']}\"", "Cite existing page numbers."))
            for number in unknown_numbers(point["text"], source):
                issues.append(_issue(where, f"Number \"{number}\" in \"{point['text']}\" "
                                            f"does not appear in the paper.",
                                     "Use the exact number from the paper or remove it."))
    return issues


def check_slides(plan: dict, extraction: dict, minutes: int) -> list[dict]:
    issues, source = [], paper_text(extraction)
    slides = plan.get("slides", [])
    low, high = slide_range(minutes)
    if not low <= len(slides) <= high:
        issues.append(_issue("deck", f"The deck has {len(slides)} slides; a {minutes}-minute talk "
                                     f"needs {low} to {high}.", "Merge or split slides."))
    figure_ids = {f["id"] for f in extraction["figures"]}
    used = []
    for i, slide in enumerate(slides, start=1):
        where = f"slide {slide['number']}"
        if slide["number"] != i:
            issues.append(_issue(where, f"Slide numbers must run 1, 2, 3, ...; expected {i}."))
        if i > 1:
            if len(slide["title"].split()) > 12:
                issues.append(_issue(where, f"Title is too long: \"{slide['title']}\"", "Use at most 8 words."))
            if not 1 <= len(slide["bullets"]) <= 5:
                issues.append(_issue(where, f"Slide has {len(slide['bullets'])} bullets.", "Use 3 to 5 bullets."))
            for bullet in slide["bullets"]:
                if len(bullet.split()) > 22:
                    issues.append(_issue(where, f"Bullet is too long ({len(bullet.split())} words): "
                                                f"\"{bullet}\"", "Shorten to at most 16 words."))
                for number in unknown_numbers(bullet, source):
                    issues.append(_issue(where, f"Number \"{number}\" in \"{bullet}\" does not appear in the paper."))
            issues += _check_layout(slide, where, source)
        fig = slide.get("figure_id")
        if fig:
            if fig not in figure_ids:
                issues.append(_issue(where, f"figure_id \"{fig}\" does not exist.",
                                     f"Use one of {sorted(figure_ids)} or null."))
            elif fig in used:
                issues.append(_issue(where, f"figure_id \"{fig}\" is used on more than one slide."))
            used.append(fig)
    return issues


def _check_layout(slide: dict, where: str, source: str) -> list[dict]:
    """Check that each slide has what its layout needs (labels, figure, numeric stats)."""
    issues = []
    layout, bullets = slide.get("layout") or "points", slide["bullets"]
    labels = slide.get("labels") or []
    if layout not in LAYOUTS:
        return [_issue(where, f"Unknown layout \"{layout}\".", f"Use one of {sorted(LAYOUTS)}.")]
    if layout == "figure" and not slide.get("figure_id"):
        issues.append(_issue(where, "Layout \"figure\" needs a figure_id.", "Set figure_id or use another layout."))
    if layout in ("cards", "stats"):
        if not 2 <= len(bullets) <= 4:
            issues.append(_issue(where, f"Layout \"{layout}\" has {len(bullets)} bullets.", "Use 2 to 4 bullets."))
        if len(labels) != len(bullets):
            issues.append(_issue(where, f"Layout \"{layout}\" has {len(labels)} labels for {len(bullets)} bullets.",
                                 "Give one label per bullet, in the same order."))
        for label in labels:
            if len(label.split()) > 6:
                issues.append(_issue(where, f"Label is too long: \"{label}\"", "Use at most 4 words."))
            if layout == "stats" and not any(c.isdigit() for c in label):
                issues.append(_issue(where, f"Stats label \"{label}\" is not a number.",
                                     "Use a number from the paper, or use the cards layout."))
    for label in labels:
        for number in unknown_numbers(label, source):
            issues.append(_issue(where, f"Number \"{number}\" in \"{label}\" does not appear in the paper."))
    return issues


def count_words(script: dict) -> int:
    return sum(len(s["script"].split()) for s in script.get("scripts", []))


def check_script(script: dict, plan: dict, minutes: int) -> list[dict]:
    issues = []
    slide_numbers = [s["number"] for s in plan["slides"]]
    script_numbers = [s["slide_number"] for s in script.get("scripts", [])]
    if script_numbers != slide_numbers:
        issues.append(_issue("script", f"Scripts are for slides {script_numbers} but the deck has "
                                       f"slides {slide_numbers}.", "Write exactly one script per slide, in order."))
    for s in script.get("scripts", []):
        if len(s["script"].split()) < 8:
            issues.append(_issue(f"slide {s['slide_number']}", "Script is empty or too short."))
    low, high = word_range(minutes)
    total = count_words(script)
    if not low <= total <= high:
        issues.append(_issue("script", f"Total length is {total} words; a {minutes}-minute talk needs "
                                       f"{low} to {high} words.",
                             "Shorten every script." if total > high else "Add explanation to each script."))
    return issues


def file_exists(path: str) -> bool:
    return Path(path).is_file()

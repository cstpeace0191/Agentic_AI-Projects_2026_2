"""Render the verified slide plan with the approved design and build the PPTX (no LLM).

slide_html HTML -> Chrome prints a PDF -> one PNG per page -> one picture per PPTX slide.
The script goes into the speaker notes and into script.md.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pymupdf
from pptx import Presentation
from pptx.util import Inches

from .config import WORDS_PER_MINUTE
from .slide_html import deck_html

W, H = 13.333, 7.5
PNG_WIDTH = 2560
CHROME_PATHS = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
CHROME_NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"]


def find_chrome() -> str:
    """Locate Chrome, Chromium or Edge; CHROME_PATH overrides."""
    candidates = [os.getenv("CHROME_PATH", "")] + CHROME_PATHS + [shutil.which(name) or "" for name in CHROME_NAMES]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    raise RuntimeError("Google Chrome is needed to draw the slides but was not found. "
                       "Install Chrome or set CHROME_PATH to a Chrome/Chromium/Edge executable.")


def render_html(page_html: str, out_dir: str, name: str = "slides") -> list[str]:
    """Save <name>.html, print <name>.pdf with Chrome, then split it into slide-N.png."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    page, pdf = out / f"{name}.html", out / f"{name}.pdf"
    page.write_text(page_html, encoding="utf-8")
    # as root (containers, CI) Chrome only starts with its sandbox off
    as_root = ["--no-sandbox", "--disable-dev-shm-usage"] if getattr(os, "geteuid", lambda: 1)() == 0 else []
    with tempfile.TemporaryDirectory(prefix="paper-agent-chrome-") as profile:
        subprocess.run([find_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", *as_root,
                        "--virtual-time-budget=5000", f"--user-data-dir={profile}",
                        f"--print-to-pdf={pdf}", page.resolve().as_uri()],
                       check=True, capture_output=True, timeout=180)
    for old in out.glob("slide-*.png"):
        old.unlink()
    images = []
    with pymupdf.open(pdf) as doc:
        zoom = PNG_WIDTH / doc[0].rect.width
        for number, pdf_page in enumerate(doc, start=1):
            image = out / f"slide-{number}.png"
            pdf_page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(image)
            images.append(str(image))
    return images


def build_pptx(plan: dict, script: dict | None, extraction: dict, out_path: str, design: dict | None = None,
               image_dir: str | None = None) -> list[str]:
    """Render the slides into a PPTX at out_path and return the slide PNG paths."""
    out = Path(out_path)
    slides = plan["slides"]
    images = render_html(deck_html(plan, extraction, design), image_dir or str(out.parent / "preview"), out.stem)
    if len(images) != len(slides):
        raise RuntimeError(f"Rendered {len(images)} pages for {len(slides)} slides.")
    for extra in ("html", "pdf"):
        made = Path(images[0]).parent / f"{out.stem}.{extra}"
        if made.parent != out.parent:
            shutil.move(str(made), str(out.with_suffix(f".{extra}")))

    notes = {s["slide_number"]: s["script"] for s in (script or {}).get("scripts", [])}
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    blank = prs.slide_layouts[6]
    for data, image in zip(slides, images):
        slide = prs.slides.add_slide(blank)
        picture = slide.shapes.add_picture(image, 0, 0, prs.slide_width, prs.slide_height)
        picture.name = f"Slide {data['number']}"
        picture._element.nvPicPr.cNvPr.set("descr", " | ".join([data["title"], *data.get("bullets", [])]))
        if notes.get(data["number"]):
            slide.notes_slide.notes_text_frame.text = notes[data["number"]]
    prs.save(out_path)
    return images


def build_sample(design: dict, title: str, extraction: dict, out_path: str, image_dir: str | None = None) -> list[str]:
    """Design sample for human approval: cover, a cards slide and a figure (or text) slide."""
    figures = extraction["figures"]
    plan = {"slides": [
        {"number": 1, "title": title, "layout": "cover",
         "bullets": ["Author names appear here", "The one-line takeaway of the paper appears here."]},
        {"number": 2, "title": "Sample Slide: Boxes", "layout": "cards",
         "labels": ["Label one", "Label two", "Label three"],
         "bullets": ["Each box carries one idea taken from the verified summary.",
                     "Numbers such as 72.1% are set in bold automatically.",
                     "The amount of text follows the density chosen for this design."],
         "source_pages": [1]},
    ]}
    if figures:
        plan["slides"].append({"number": 3, "title": "Sample Slide: With a Figure", "layout": "figure",
                               "bullets": ["Figures and tables extracted from the paper are placed like this.",
                                           "The source page is written under the image.",
                                           "Text and figure share the slide."],
                               "figure_id": figures[0]["id"], "source_pages": [figures[0]["page"]]})
    else:
        plan["slides"].append({"number": 3, "title": "Sample Slide: Text Only", "layout": "points",
                               "bullets": ["This is how a normal point looks on a text slide.",
                                           "Each point carries one idea taken from the verified summary.",
                                           "The amount of text follows the density chosen for this design."],
                               "source_pages": [1]})
    return build_pptx(plan, None, extraction, out_path, design, image_dir or str(Path(out_path).parent))


def write_script(plan: dict, script: dict, out_path: str) -> str:
    """Save the per-slide script as Markdown."""
    titles = {s["number"]: s["title"] for s in plan["slides"]}
    total = sum(len(s["script"].split()) for s in script["scripts"])
    lines = ["# Presentation Script", "",
             f"Total: {total} words (about {total / WORDS_PER_MINUTE:.1f} min at {WORDS_PER_MINUTE} wpm)", ""]
    for s in script["scripts"]:
        words = len(s["script"].split())
        lines += [f"## Slide {s['slide_number']}. {titles.get(s['slide_number'], '')}",
                  f"*{words} words · about {words / WORDS_PER_MINUTE * 60:.0f} sec*", "", s["script"], ""]
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    import json
    import sys
    final = Path(sys.argv[1]) / "final"
    load = lambda name: json.loads((final / f"{name}.json").read_text(encoding="utf-8"))
    pictures = build_pptx(load("slides"), load("script"), load("extraction"), str(final / "slides.pptx"),
                          load("design"), str(final / "preview"))
    print(f"{len(pictures)} slides → {final / 'slides.pptx'}")

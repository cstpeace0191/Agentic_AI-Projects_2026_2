"""Test helpers: output that survives a closed pipe, and slides without Chrome."""
import os
import sys
import tempfile
from pathlib import Path

import pymupdf

from paper_agent import pptx_builder


def say(text: str = "") -> None:
    """print() that keeps the test running when the reader closes the pipe (e.g. `... | head`)."""
    try:
        print(text, flush=True)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def chrome_works() -> bool:
    """True if headless Chrome can print a page on this machine."""
    try:
        with tempfile.TemporaryDirectory(prefix="paper-agent-probe-") as folder:
            return len(pptx_builder.render_html("<html><body>probe</body></html>", folder, "probe")) == 1
    except Exception:
        return False


def placeholder_render(page_html: str, out_dir: str, name: str = "slides") -> list[str]:
    """Stand-in for pptx_builder.render_html: the same files, but one plain page per slide."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.html").write_text(page_html, encoding="utf-8")
    for old in out.glob("slide-*.png"):
        old.unlink()
    images = []
    with pymupdf.open() as doc:
        for number in range(1, page_html.count('<section class="slide') + 1):
            page = doc.new_page(width=1440, height=810)
            page.insert_text((80, 150), f"Slide {number}", fontsize=48)
            page.insert_text((80, 200), "Placeholder: Chrome is not available, so the design was not rendered.",
                             fontsize=18)
        doc.save(out / f"{name}.pdf")
        zoom = pptx_builder.PNG_WIDTH / 1440
        for number, page in enumerate(doc, start=1):
            image = out / f"slide-{number}.png"
            page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(image)
            images.append(str(image))
    return images


def use_placeholder_slides() -> None:
    """Let the graph run without Chrome: skip the Chrome check and draw placeholder slides."""
    from paper_agent import agent as graph
    graph.find_chrome = lambda: ""
    pptx_builder.render_html = placeholder_render

"""Stage 1: extract page text, page images and figure/table crops from the PDF (PyMuPDF, no LLM)."""
import re
from pathlib import Path

import pymupdf

from .schemas import Extraction, Figure, PageText

PAGE_DPI = 110
FIGURE_DPI = 220
CAPTION_RE = re.compile(r"^(Figure|Fig\.?|Table)\s+(\d+)\s*[:.]", re.IGNORECASE)


def extract_pdf(pdf_path: str, out_dir: str) -> Extraction:
    """Extract per-page text, page images and figure/table candidates from one PDF."""
    out = Path(out_dir)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(pdf_path)
    pages, figures, seen = [], [], set()
    for page in doc:
        no = page.number + 1
        page_png = out / "pages" / f"page_{no:02d}.png"
        page.get_pixmap(dpi=PAGE_DPI).save(page_png)
        pages.append(PageText(page=no, text=page.get_text().strip(), image_path=str(page_png)))

        for kind, number, caption, cap_rect in _find_captions(page):
            fig_id = f"{kind}{number}"
            if fig_id in seen:
                continue
            seen.add(fig_id)
            rect = _guess_region(page, kind, cap_rect)
            source = "caption-crop"
            if rect is None:
                rect, source = page.rect, "full-page"
            image_path = out / "figures" / f"{fig_id}.png"
            _save_crop(page, rect, image_path)
            figures.append(Figure(
                id=fig_id, kind=kind, number=number, caption=caption, page=no,
                bbox=[round(v, 1) for v in rect], image_path=str(image_path), source=source))
    page_count = doc.page_count
    title = _guess_title(doc[0]) if page_count else ""
    doc.close()
    return Extraction(pdf_path=pdf_path, title=title, page_count=page_count, pages=pages, figures=figures)


def _guess_title(page) -> str:
    """Guess the title from the largest text on the upper half of page 1 (design sample only)."""
    spans = [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", [])
             if abs(line["dir"][0] - 1) < 0.01
             for s in line["spans"]
             if s["text"].strip() and s["bbox"][1] < page.rect.height * 0.5]
    if not spans:
        return ""
    biggest = max(s["size"] for s in spans)
    title = " ".join(s["text"].strip() for s in spans if s["size"] >= biggest - 0.5)
    return re.sub(r"\s+", " ", title)[:200]


def recrop_figure(pdf_path: str, figure: Figure, box_2d: list[int] | None) -> Figure:
    """Re-crop a flagged figure with box_2d ([ymin, xmin, ymax, xmax], 0-1000); fall back to the whole page."""
    doc = pymupdf.open(pdf_path)
    page = doc[figure.page - 1]
    w, h = page.rect.width, page.rect.height
    use_box = (box_2d is not None and len(box_2d) == 4 and figure.source == "caption-crop")
    if use_box:
        ymin, xmin, ymax, xmax = [max(0, min(1000, v)) for v in box_2d]
        rect = pymupdf.Rect(xmin / 1000 * w, ymin / 1000 * h, xmax / 1000 * w, ymax / 1000 * h)
        use_box = rect.width > 20 and rect.height > 20
    if use_box:
        source = "gemini-box"
    else:
        rect, source = page.rect, "full-page"
    _save_crop(page, rect, Path(figure.image_path))
    doc.close()
    return figure.model_copy(update={"bbox": [round(v, 1) for v in rect], "source": source})


def _find_captions(page):
    """Text blocks that start like 'Figure 1:' or 'Table 2:' are captions."""
    found = []
    for x0, y0, x1, y1, text, _no, block_type in page.get_text("blocks"):
        if block_type != 0:
            continue
        text = " ".join(text.split())
        m = CAPTION_RE.match(text)
        if m:
            kind = "table" if m.group(1).lower().startswith("tab") else "figure"
            found.append((kind, int(m.group(2)), text, pymupdf.Rect(x0, y0, x1, y1)))
    return found


def _guess_region(page, kind, cap):
    """Estimate the region from the graphics above (figure) or below (table) the caption."""
    graphics = _graphic_rects(page)
    if kind == "table":
        region = _collect(graphics, cap, below=True) or _collect(graphics, cap, below=False)
    else:
        region = _collect(graphics, cap, below=False) or _collect(graphics, cap, below=True)
    if region is None:
        return None
    region = _include_labels(page, region, cap)
    region = region + (-6, -6, 6, 6)
    return region & page.rect


def _graphic_rects(page):
    """Graphic areas on the page: embedded images, vector drawing clusters, tables."""
    rects = [pymupdf.Rect(info["bbox"]) for info in page.get_image_info()]
    rects += [pymupdf.Rect(r) for r in page.cluster_drawings()]
    rects += [pymupdf.Rect(d["rect"]) for d in page.get_drawings() if d["rect"].width > 40]
    try:
        rects += [pymupdf.Rect(t.bbox) for t in page.find_tables().tables]
    except Exception:
        pass
    return [r for r in rects if r.width > 5 or r.height > 5]


def _collect(graphics, cap, below, start_gap=30, chain_gap=120):
    """Chain graphics outward from the caption in one direction."""
    if below:
        side = sorted((r for r in graphics if r.y0 >= cap.y1 - 3), key=lambda r: r.y0)
    else:
        side = sorted((r for r in graphics if r.y1 <= cap.y0 + 3), key=lambda r: -r.y1)
    side = [r for r in side if r.x1 > cap.x0 and r.x0 < cap.x1]
    if not side:
        return None
    first = side[0]
    gap = (first.y0 - cap.y1) if below else (cap.y0 - first.y1)
    if gap > start_gap:
        return None
    region = pymupdf.Rect(first)
    for r in side[1:]:
        gap = (r.y0 - region.y1) if below else (region.y0 - r.y1)
        same_width = abs(r.x0 - first.x0) < 80 and abs(r.x1 - first.x1) < 80
        if gap <= 8 or (gap <= chain_gap and same_width):
            region |= r
    return region


def _include_labels(page, region, cap):
    """Grow the region so overlapping text (axis labels, table cells) is not cut off."""
    for x0, y0, x1, y1, _text, _no, block_type in page.get_text("blocks"):
        block = pymupdf.Rect(x0, y0, x1, y1)
        if block_type == 0 and block.intersects(region) and not block.intersects(cap):
            if block.height < 60:
                region |= block
    return region


def _save_crop(page, rect, path: Path):
    page.get_pixmap(dpi=FIGURE_DPI, clip=rect).save(path)

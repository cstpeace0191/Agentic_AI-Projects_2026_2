"""Draws the slides as HTML/CSS (no LLM).

Takes the verified slide plan and the approved design and returns one HTML document with a
1920x1080 page per slide. A short script (FIT_JS) shrinks the text of any slide that overflows.
"""
import html
import re
from pathlib import Path

from PIL import Image

from .design import Theme, layout_of, theme_of

NUMBER_RE = re.compile(r"(?<![\w.^-])(\d[\d,]*(?:\.\d+)?%?)(?![\w^-])")
POWER_RE = re.compile(r"(\d)\^(-?\d+)")
SCALE = {"concise": 1.1, "standard": 1.0, "detailed": 0.92}
BODY = {"header-band": (1700, 762), "card": (1632, 748)}
BODY_DEFAULT = (1700, 780)


def deck_html(plan: dict, extraction: dict, design: dict | None = None) -> str:
    """Build one HTML document for the whole deck."""
    theme = theme_of(design)
    slides = plan["slides"]
    figures = {f["id"]: f for f in extraction["figures"]}
    deck = _short_title(slides[0]["title"])
    pages = [_cover(slides[0], extraction, theme)]
    for slide in slides[1:]:
        pages.append(_content(slide, figures.get(slide.get("figure_id") or ""), deck, len(slides), theme))
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<title>{_esc(slides[0]["title"])}</title>\n<style>{_root(theme)}{CSS}</style>\n</head>\n<body>\n'
            + "\n".join(pages) + f"\n<script>{FIT_JS}</script>\n</body>\n</html>\n")


def _cover(slide: dict, extraction: dict, t: Theme) -> str:
    bullets = slide.get("bullets") or []
    authors = bullets[0] if bullets else ""
    one_line = " ".join(bullets[1:])
    paper = ""
    if t.cover_layout == "split" and extraction.get("pages"):
        paper = f'<div class="right"><img src="{_uri(extraction["pages"][0]["image_path"])}" alt=""></div>'
    return (f'<section class="slide cover c-{t.cover_layout}">{paper}'
            '<p class="label">Paper presentation</p>'
            f'<div class="t"><h1>{_esc(slide["title"])}</h1></div><div class="bar"></div>'
            f'<p class="sub">{_esc(one_line)}</p><p class="who">{_esc(authors)}</p></section>')


def _content(slide: dict, figure: dict | None, deck: str, total: int, t: Theme) -> str:
    number = slide["number"]
    body_w, body_h = BODY.get(t.content_layout, BODY_DEFAULT)
    layout = layout_of(slide, figure is not None)
    if layout == "figure":
        main = _figure(slide, figure, body_w, body_h, t)
    elif layout == "cards":
        main = _cards(slide)
    elif layout == "stats":
        main = _stats(slide)
    else:
        main = _points(slide)
    pages = slide.get("source_pages") or []
    source = f'<div class="src">Paper pp. {", ".join(str(p) for p in pages)}</div>' if pages else ""
    step = 100 / max(1, total - 1)
    return (f'<section class="slide f-{t.content_layout}">'
            f'<div class="head"><span class="no">{number:02d}</span><h1>{_esc(slide["title"])}</h1></div>'
            f'<div class="deck">{_esc(deck)}</div>'
            f'<div class="line"><i style="width:{step:.3f}%; margin-left:{(number - 2) * step:.3f}%"></i></div>'
            f'<div class="body"><div class="main" style="height:{body_h}px">{main}</div></div>'
            f'{source}<div class="page">{number}<span> / {total}</span></div></section>')


def _points(slide: dict) -> str:
    """Text-only slide: numbered lines (01, 02, ...)."""
    rows = "".join(f"<li><em>{i:02d}</em><span>{_rich(bullet)}</span></li>" for i, bullet in enumerate(slide["bullets"], 1))
    return f'<ol class="rows chk">{rows}</ol>'


def _figure(slide: dict, figure: dict, body_w: int, body_h: int, t: Theme) -> str:
    """Text + paper figure; wide figures go below the text, others beside it."""
    with Image.open(figure["image_path"]) as im:
        aspect = im.width / im.height
    caption = f'{figure["kind"].capitalize()} {figure["number"]} · paper p.{figure["page"]}'
    bullets = slide["bullets"]

    def panel(max_h: str, style: str = "") -> str:
        return (f'<div class="panel" style="{style}"><img src="{_uri(figure["image_path"])}" alt="" '
                f'style="max-height:{max_h}"><div class="cap">{_esc(caption)}</div></div>')

    if aspect >= 2.4:
        half = (len(bullets) + 1) // 2
        image_h = min((body_w - 76) / aspect, body_h * 0.5)
        return (f'<div class="wide"><div class="two chk">{_list(bullets[:half], t)}{_list(bullets[half:], t, start=half + 1)}</div>'
                f'{panel(f"calc({image_h:.0f}px * var(--k))")}</div>')
    width = 900 if aspect >= 1.6 else 820 if aspect >= 1.0 else 640 if aspect >= 0.7 else 520
    side = " left" if t.figure_side == "left" else ""
    return (f'<div class="cols{side}"><div class="txt">{_list(bullets, t)}</div>'
            f'{panel(f"{body_h - 60 - 40}px", f"width:{width}px")}</div>')


def _cards(slide: dict) -> str:
    """2-4 cards: a short label + one sentence."""
    cards = "".join(f'<div class="card"><em>{i:02d}</em><h3>{_esc(label)}</h3><p>{_rich(bullet)}</p></div>'
                    for i, (label, bullet) in enumerate(zip(slide["labels"], slide["bullets"]), 1))
    return f'<div class="cards chk n{len(slide["bullets"])}">{cards}</div>'


def _stats(slide: dict) -> str:
    """2-4 big numbers with what each one means."""
    stats = "".join(f'<div class="stat"><b class="chkw">{_esc(label)}</b><i></i><p>{_esc(bullet)}</p></div>'
                    for label, bullet in zip(slide["labels"], slide["bullets"]))
    return f'<div class="stats chk n{len(slide["bullets"])}">{stats}</div>'


def _list(bullets: list[str], t: Theme, start: int = 1) -> str:
    items = "".join(f"<li>{_rich(b)}</li>" for b in bullets)
    return f'<ul class="pts chk m-{t.bullet_style}" style="counter-reset:n {start - 1}">{items}</ul>'


def _esc(text) -> str:
    """HTML-escape; write powers such as 10^6 as superscripts."""
    return POWER_RE.sub(r"\1<sup>\2</sup>", html.escape(str(text or "")))


def _rich(text: str) -> str:
    """Bold the numbers in a sentence (but not model names like GPT-5.2 or powers)."""
    return POWER_RE.sub(r"\1<sup>\2</sup>", NUMBER_RE.sub(r"<b>\1</b>", html.escape(str(text or ""))))


def _uri(path: str) -> str:
    return Path(path).resolve().as_uri()


def _short_title(title: str) -> str:
    """Short deck title for the slide header (subtitle removed)."""
    head = title.split(":")[0].strip()
    return head if 12 <= len(head) <= 64 else (title if len(title) <= 64 else title[:61].rstrip() + "…")


def _root(t: Theme) -> str:
    """Write the approved design as CSS variables; the stylesheet only uses these."""
    def stack(name: str) -> str:
        return f'"{name}", "Pretendard", "Apple SD Gothic Neo", "Helvetica Neue", Arial, sans-serif'
    return (f":root {{ --bg:#{t.bg}; --panel:#{t.surface}; --deep:#{t.title}; --ink:#{t.text}; --mute:#{t.muted}; "
            f"--line:#{t.line}; --acc:#{t.accent}; --acc2:#{t.accent2}; --cover:#{t.cover}; "
            f"--cover-ink:#{t.cover_title}; --cover-sub:#{t.cover_sub}; --hfont:{stack(t.heading_font)}; "
            f"--bfont:{stack(t.body_font)}; --k:{SCALE[t.density]}; }}\n")


CSS = """
@page { size:1920px 1080px; margin:0; }
* { box-sizing:border-box; margin:0; padding:0; }
html, body { width:1920px; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
body { font-family:var(--bfont); color:var(--ink); }
b { font-weight:700; }
em, i { font-style:normal; }
sup { font-size:.6em; vertical-align:baseline; position:relative; top:-.62em; }
.slide { position:relative; width:1920px; height:1080px; overflow:hidden; background:var(--bg); break-after:page;
         --sub:color-mix(in srgb, var(--ink) 70%, var(--bg)); --hair:color-mix(in srgb, var(--line) 65%, var(--bg)); }
.slide:last-child { break-after:auto; }

/* cover */
.cover { background:var(--cover); color:var(--cover-ink); }
.cover .label { position:absolute; left:140px; top:214px; font:500 28px var(--bfont); color:var(--cover-sub); }
.cover .t { position:absolute; left:140px; top:272px; width:1000px; height:336px; display:flex; align-items:flex-start; overflow:hidden; }
.cover h1 { font:700 84px var(--hfont); line-height:1.2; letter-spacing:-2px; }
.cover .bar { position:absolute; left:144px; top:640px; width:88px; height:8px; background:var(--acc2); }
.cover .sub { position:absolute; left:140px; top:682px; width:980px; font-size:29px; line-height:1.45; color:var(--cover-sub);
              display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:4; overflow:hidden; }
.cover .who { position:absolute; left:140px; bottom:88px; width:1000px; font-size:26px; line-height:1.4; color:var(--cover-sub); }
.cover .right { position:absolute; left:1240px; top:0; right:0; bottom:0; background:color-mix(in srgb, var(--cover) 74%, #000);
                border-left:1px solid color-mix(in srgb, var(--cover-ink) 22%, var(--cover)); }
.cover .right img { position:absolute; left:86px; top:190px; height:690px; border-radius:10px; transform:rotate(2.2deg);
                    box-shadow:0 30px 70px rgba(0,0,0,.45); }
.c-full-color .t, .c-minimal .t { width:1560px; }
.c-full-color .sub, .c-minimal .sub { width:1300px; }
.c-full-color .who, .c-minimal .who { width:1560px; }
.c-centered .label { left:0; right:0; top:196px; text-align:center; }
.c-centered .t { left:210px; width:1500px; top:254px; height:340px; align-items:flex-end; justify-content:center; text-align:center; }
.c-centered .bar { left:916px; top:630px; }
.c-centered .sub { left:360px; width:1200px; top:672px; text-align:center; }
.c-centered .who { left:210px; width:1500px; text-align:center; }
.c-minimal, .c-band { background:var(--bg); color:var(--deep); }
.c-minimal .label, .c-band .label { color:var(--acc); }
.c-minimal .bar { background:var(--acc); }
.c-minimal .sub, .c-band .sub { color:var(--sub); }
.c-minimal .who, .c-band .who { color:var(--mute); }
.c-band::before { content:""; position:absolute; left:0; right:0; top:236px; height:404px; background:var(--cover); }
.c-band .label { top:156px; }
.c-band .t { top:260px; width:1640px; height:356px; align-items:center; color:var(--cover-ink); }
.c-band .bar { left:0; top:640px; width:1920px; background:var(--acc2); }
.c-band .sub { top:694px; width:1300px; }
.c-band .who { width:1640px; }

/* content frame: default (top-line) */
.head { position:absolute; left:110px; right:660px; top:66px; display:flex; align-items:baseline; gap:20px; }
.head .no { flex:none; font:800 30px var(--hfont); color:var(--acc); letter-spacing:1px; }
.head h1 { flex:1; min-width:0; font:700 46px var(--hfont); letter-spacing:-1.2px; color:var(--deep); white-space:nowrap;
           overflow:hidden; text-overflow:ellipsis; }
.deck { position:absolute; right:110px; top:92px; max-width:520px; font-size:20px; color:var(--mute); white-space:nowrap;
        overflow:hidden; text-overflow:ellipsis; }
.line { position:absolute; left:110px; right:110px; top:148px; height:2px; background:var(--line); }
.line i { display:block; height:4px; margin-top:-1px; background:var(--deep); }
.page { position:absolute; right:110px; bottom:36px; font-size:20px; color:var(--mute); }
.src { position:absolute; left:110px; bottom:36px; font-size:20px; color:var(--mute); }
.body { position:absolute; left:110px; right:110px; top:196px; height:780px; }

/* frames: underline, side-bar, header-band, card */
.f-underline .line { right:auto; width:120px; top:142px; height:8px; background:var(--acc); }
.f-underline .line i { display:none; }
.f-underline .page { right:104px; bottom:28px; width:52px; height:52px; border-radius:50%; background:var(--acc); color:var(--bg);
                     font-weight:700; text-align:center; line-height:52px; }
.f-underline .page span { display:none; }
.f-side-bar::before { content:""; position:absolute; left:0; top:0; bottom:0; width:30px; background:var(--acc); }
.f-side-bar::after { content:""; position:absolute; left:30px; top:0; bottom:0; width:8px; background:var(--acc2); }
.f-side-bar .line { display:none; }
.f-side-bar .head { top:72px; }
.f-side-bar .head h1 { font-size:50px; }
.f-header-band::before { content:""; position:absolute; left:0; right:0; top:0; height:160px; background:var(--cover); }
.f-header-band .head { top:52px; }
.f-header-band .head h1 { color:var(--cover-ink); }
.f-header-band .head .no { color:var(--acc2); }
.f-header-band .deck { top:78px; color:var(--cover-sub); }
.f-header-band .line { left:0; right:0; top:160px; height:6px; background:var(--acc); }
.f-header-band .line i { display:none; }
.f-header-band .body { top:214px; height:762px; }
.f-card { background:var(--panel); }
.f-card .line { display:none; }
.f-card .body { left:100px; right:100px; top:164px; height:820px; padding:36px 44px; border-radius:26px; background:var(--bg); }
.f-card .page, .f-card .src { bottom:30px; }

/* layout: points (text only) */
ol.rows { list-style:none; height:100%; display:flex; flex-direction:column; }
ol.rows li { flex:1 0 auto; max-height:200px; display:grid; grid-template-columns:118px 1fr; align-items:center;
             padding:calc(14px * var(--k)) 0; border-bottom:1px solid var(--hair); }
ol.rows li:last-child { border-bottom:none; }
ol.rows em { font:800 calc(44px * var(--k)) var(--hfont); color:var(--acc); letter-spacing:1px; }
ol.rows span { font-size:calc(34px * var(--k)); line-height:1.42; }
ol.rows b, ul.pts b, .card b { color:var(--deep); }

/* layout: figure (text + figure) */
ul.pts { list-style:none; height:100%; }
ul.pts li { position:relative; padding-left:34px; margin-bottom:calc(26px * var(--k)); font-size:calc(31px * var(--k)); line-height:1.46; }
ul.pts li::before { content:""; position:absolute; left:2px; top:calc(.73em - 6px); width:12px; height:12px; background:var(--acc); }
ul.pts.m-dot li::before { border-radius:50%; }
ul.pts.m-dash li::before { left:0; top:calc(.73em - 1px); width:20px; height:3px; }
ul.pts.m-number li { counter-increment:n; padding-left:46px; }
ul.pts.m-number li::before { content:counter(n) "."; top:0; width:auto; height:auto; background:none; font-weight:800; color:var(--acc); }
.cols { height:100%; display:flex; align-items:flex-start; gap:60px; }
.cols.left { flex-direction:row-reverse; }
.cols .txt { flex:1; min-width:0; align-self:stretch; padding-top:16px; }
.panel { flex:none; max-height:100%; padding:30px; border-radius:12px; background:var(--panel); display:flex; flex-direction:column;
         align-items:center; justify-content:center; }
.panel img { display:block; max-width:100%; padding:8px; border-radius:6px; background:#fff; }
.panel .cap { margin-top:16px; align-self:flex-end; font-size:20px; color:var(--mute); }
.wide { height:100%; display:flex; flex-direction:column; gap:34px; }
.wide .two { flex:1; min-height:0; display:grid; grid-template-columns:1fr 1fr; column-gap:70px; padding:12px 0 6px; }
.wide .panel { width:100%; }

/* layout: cards */
.cards { height:100%; display:grid; gap:28px; align-content:center; }
.cards.n2, .cards.n4 { grid-template-columns:repeat(2, minmax(0, 1fr)); }
.cards.n3 { grid-template-columns:repeat(3, minmax(0, 1fr)); }
.card { min-height:calc(420px * var(--k)); padding:calc(44px * var(--k)) 46px; border-radius:14px; background:var(--panel); }
.card em { display:block; font:800 26px var(--hfont); color:var(--acc); letter-spacing:1.5px; }
.card h3 { margin-top:14px; font:700 calc(40px * var(--k)) var(--hfont); line-height:1.22; letter-spacing:-.8px; color:var(--deep); }
.card p { margin-top:20px; font-size:calc(31px * var(--k)); line-height:1.46; }
.cards.n4 .card { min-height:calc(300px * var(--k)); padding:calc(34px * var(--k)) 44px; }
.cards.n4 .card h3 { font-size:calc(36px * var(--k)); }
.cards.n4 .card p { font-size:calc(29px * var(--k)); }

/* layout: stats (big numbers) */
.stats { height:100%; display:grid; column-gap:56px; align-content:center; }
.stats.n2 { grid-template-columns:repeat(2, minmax(0, 1fr)); }
.stats.n3 { grid-template-columns:repeat(3, minmax(0, 1fr)); }
.stats.n4 { grid-template-columns:repeat(4, minmax(0, 1fr)); }
.stat b { display:block; font:800 calc(104px * var(--k) * var(--kn, 1)) var(--hfont); line-height:1.05; letter-spacing:-3px; color:var(--deep); white-space:nowrap; }
.stats.n4 .stat b { font-size:calc(82px * var(--k) * var(--kn, 1)); }
.stat i { display:block; width:72px; height:6px; margin:26px 0 22px; background:var(--acc2); }
.stat p { font-size:calc(29px * var(--k)); line-height:1.45; color:var(--sub); }

"""

FIT_JS = """
addEventListener('load', () => {
  const over = e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1;
  const shrink = (text, box, min) => {
    let size = parseFloat(getComputedStyle(text).fontSize);
    while (over(box) && size > min) { size -= 2; text.style.fontSize = size + 'px'; }
  };
  document.querySelectorAll('.slide').forEach(slide => {
    const title = slide.querySelector('.head h1');
    if (title) shrink(title, title, 30);
    const cover = slide.querySelector('.t');
    if (cover) shrink(cover.querySelector('h1'), cover, 40);
    const numbers = [...slide.querySelectorAll('.chkw')];   // big numbers: width only, shrink --kn
    const wide = () => numbers.some(e => e.scrollWidth > e.clientWidth + 1);
    let kn = 1;
    while (wide() && kn > 0.5) { kn -= 0.05; slide.style.setProperty('--kn', kn.toFixed(2)); }
    const boxes = [...slide.querySelectorAll('.chk')];      // text boxes: height and width, shrink --k
    let k = parseFloat(getComputedStyle(slide).getPropertyValue('--k')) || 1;
    while (boxes.some(over) && k > 0.62) { k -= 0.04; slide.style.setProperty('--k', k.toFixed(2)); }
    if (boxes.some(over) || wide()) slide.setAttribute('data-overflow', '1');
  });
});
"""

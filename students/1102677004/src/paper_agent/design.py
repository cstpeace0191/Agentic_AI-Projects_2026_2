"""Design catalog: palettes, fonts, cover and content layouts, bullets, density, per-slide layouts.

The agents only pick names from this catalog; the code turns the names into real colors and shapes.
"""
import re
from dataclasses import dataclass


PALETTES = {
    "evergreen": dict(look="deep green with a gold accent on white; calm, clean and academic",
                      bg="FFFFFF", surface="F0F2F2", title="12372A", text="181A1B", muted="8D9296", line="D6DBDB",
                      accent="1F8A63", accent2="D9A441", cover="12372A", cover_title="FFFFFF", cover_sub="CFE0D7"),
    "navy": dict(look="deep navy with a bright blue accent; formal and trustworthy",
                 bg="FFFFFF", surface="F4F6FB", title="16254A", text="2B2F38", muted="7A808C", line="D9DDE5",
                 accent="2F6FED", accent2="8FB2FF", cover="16254A", cover_title="FFFFFF", cover_sub="C9D3EA"),
    "teal": dict(look="dark teal with a fresh turquoise accent; calm and scientific",
                 bg="FFFFFF", surface="F1F8F8", title="0F3D3E", text="24302F", muted="738584", line="D5E3E2",
                 accent="12A4A6", accent2="8ED8D4", cover="0F3D3E", cover_title="FFFFFF", cover_sub="BFE3E0"),
    "sky": dict(look="light sky blue; open, clean and optimistic",
                bg="F8FBFF", surface="FFFFFF", title="12355B", text="263445", muted="6F8096", line="D6E2F1",
                accent="3A86FF", accent2="8ECAE6", cover="3A86FF", cover_title="FFFFFF", cover_sub="E3EEFF"),
    "mono": dict(look="black, white and grey only; strict minimalism",
                 bg="FFFFFF", surface="F5F5F5", title="111111", text="2A2A2A", muted="8A8A8A", line="DDDDDD",
                 accent="111111", accent2="9A9A9A", cover="111111", cover_title="FFFFFF", cover_sub="C8C8C8"),
    "sand": dict(look="warm beige paper with a terracotta accent; soft and friendly",
                 bg="FAF6F0", surface="FFFFFF", title="4A3728", text="3D342C", muted="8C7B6B", line="E6DCCD",
                 accent="C2703D", accent2="E3B58C", cover="EFE4D4", cover_title="3B2A1E", cover_sub="7A6654"),
    "forest": dict(look="dark green with a leaf-green accent; natural and steady",
                   bg="FBFCFA", surface="F1F6F1", title="1E3A2F", text="27332D", muted="74857B", line="D8E3DB",
                   accent="2E8B57", accent2="9BD0A9", cover="1E3A2F", cover_title="FFFFFF", cover_sub="C5DDCC"),
    "sunset": dict(look="plum with orange and yellow accents; warm and lively",
                   bg="FFFBF7", surface="FFFFFF", title="3B1F2B", text="3A2B30", muted="8E7A80", line="EDDDD5",
                   accent="F2622E", accent2="F7B32B", cover="3B1F2B", cover_title="FFFFFF", cover_sub="F3CDB8"),
    "coral": dict(look="bright coral red on white; bold and friendly",
                  bg="FFFFFF", surface="FFF4F2", title="2B2D42", text="33354A", muted="8588A0", line="E6E0E3",
                  accent="EF5B5B", accent2="FFB4A2", cover="EF5B5B", cover_title="FFFFFF", cover_sub="FFE3DC"),
    "violet": dict(look="deep purple with violet and pink accents; vivid and creative",
                   bg="FFFFFF", surface="F6F2FF", title="2A1B5E", text="2F2A45", muted="807A99", line="E0DAF0",
                   accent="7C4DFF", accent2="FF4D9D", cover="2A1B5E", cover_title="FFFFFF", cover_sub="D5C8FF"),
    "midnight": dict(look="DARK slides: midnight blue with a cyan accent; modern tech",
                     bg="0F172A", surface="1B2540", title="F8FAFC", text="DCE3EE", muted="8A97AD", line="2A3654",
                     accent="38BDF8", accent2="818CF8", cover="0B1120", cover_title="FFFFFF", cover_sub="9FB3D1"),
    "neon": dict(look="DARK slides: near-black with neon green and pink accents; striking",
                 bg="0B0B12", surface="181824", title="FFFFFF", text="DADAE6", muted="8B8BA0", line="2A2A3A",
                 accent="00E5A0", accent2="FF3D81", cover="0B0B12", cover_title="FFFFFF", cover_sub="A9A9C0"),
    "charcoal-gold": dict(look="DARK slides: charcoal with a gold accent; elegant and premium",
                          bg="1C1C1E", surface="2A2A2D", title="F5F5F0", text="E2E2DC", muted="9A9A92", line="3A3A3E",
                          accent="E6B450", accent2="B8894A", cover="141416", cover_title="F5F5F0", cover_sub="BDB8A8"),
}

FONTS = {
    "modern": ("Pretendard", "Pretendard", "clean modern sans-serif for both"),
    "editorial": ("Georgia", "Pretendard", "serif headings with sans-serif body; magazine feel"),
    "geometric": ("Futura", "Avenir Next", "round geometric sans-serif; bold and graphic"),
    "classic": ("Georgia", "Georgia", "serif for both; traditional academic"),
    "humanist": ("Optima", "Avenir Next", "soft humanist sans-serif; elegant and gentle"),
}

COVERS = {
    "split": "cover colour with the title on the left; the first page of the paper on a darker panel on the right",
    "full-color": "the whole cover is filled with the cover colour; title on the left",
    "minimal": "plain background, large title, lots of empty space",
    "band": "plain background with one wide colour band across the middle that holds the title",
    "centered": "cover colour everywhere with the title and authors centred",
}

CONTENTS = {
    "top-line": "slide number and title on top, a thin line under them with a mark that moves along the deck",
    "side-bar": "a vertical accent bar on the left edge of every slide",
    "header-band": "a colour band across the top that holds the slide title",
    "card": "tinted background with the content inside a rounded card",
    "underline": "title with a short thick accent underline; page number in a small circle",
}
BULLETS = {"dot": "•", "dash": "–", "square": "▪", "number": "1."}
LAYOUTS = {
    "points": "text only: the bullets as large numbered rows. Use for explanations and arguments.",
    "figure": "the bullets beside one figure or table from the paper. Needs figure_id.",
    "cards": "2 to 4 boxes side by side, one per bullet; each box has a short label and one sentence. "
             "Use for categories, components, steps or a comparison.",
    "stats": "2 to 4 large numbers, one per bullet; the label is the number exactly as in the paper and the "
             "bullet says what it measures. Use for key results.",
}
DENSITIES = {
    "concise": "2-3 bullets per slide, at most 10 words each; large text",
    "standard": "3-5 bullets per slide, at most 16 words each",
    "detailed": "4-5 bullets per slide, up to 20 words each; smaller text",
}

DEFAULT = dict(style_name="academic-classic", palette="evergreen", accent_color=None, font_pairing="modern",
               cover_layout="split", content_layout="top-line", figure_side="right",
               bullet_style="square", density="standard", tone="formal academic", rationale="")


def catalog_text() -> str:
    """Catalog text shown to the designer agent."""
    def block(title, items, fmt):
        return f"### {title}\n" + "\n".join(fmt(k, v) for k, v in items.items())
    return "\n\n".join([
        block("palette", PALETTES, lambda k, v: f"- {k}: {v['look']}"),
        block("font_pairing", FONTS, lambda k, v: f"- {k}: {v[2]}"),
        block("cover_layout", COVERS, lambda k, v: f"- {k}: {v}"),
        block("content_layout", CONTENTS, lambda k, v: f"- {k}: {v}"),
        block("bullet_style", BULLETS, lambda k, v: f"- {k}: \"{v}\""),
        block("density", DENSITIES, lambda k, v: f"- {k}: {v}"),
        "### figure_side\n- right or left: which side figures and tables are placed on",
        "### accent_color\n- optional \"#RRGGBB\" that replaces the palette's accent colour "
        "(use only when the user asks for a specific colour); otherwise null",
    ])


def layout_guide() -> str:
    """Per-slide layout list shown to the slide planner."""
    return "\n".join(f"- {name}: {text}" for name, text in LAYOUTS.items())


def layout_of(slide: dict, has_figure: bool) -> str:
    """Layout actually drawn: figure if the slide has one; cards/stats with bad labels fall back to points."""
    if has_figure:
        return "figure"
    count = len(slide.get("bullets") or [])
    if slide.get("layout") in ("cards", "stats") and 2 <= count <= 4 and len(slide.get("labels") or []) == count:
        return slide["layout"]
    return "points"


def writing_guide(design: dict) -> str:
    """Writing guidance for the slide and script agents, derived from the approved design."""
    design = normalize(design)
    return (f"Style: {design['style_name']}. Text density: {design['density']} "
            f"({DENSITIES[design['density']]}). Tone: {design['tone']}.")


def _luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def normalize(design: dict | None) -> dict:
    """Coerce the agent's design into usable values (unknown name -> default, unreadable accent -> dropped)."""
    out = {**DEFAULT, **{k: v for k, v in (design or {}).items() if v is not None}}
    for key, options in (("palette", PALETTES), ("font_pairing", FONTS), ("cover_layout", COVERS),
                         ("content_layout", CONTENTS), ("bullet_style", BULLETS), ("density", DENSITIES)):
        if out[key] not in options:
            out[key] = DEFAULT[key]
    if out["figure_side"] not in ("right", "left"):
        out["figure_side"] = "right"
    accent = str(out.get("accent_color") or "").strip().lstrip("#").upper()
    if re.fullmatch(r"[0-9A-F]{6}", accent) and contrast(accent, PALETTES[out["palette"]]["bg"]) >= 2.0:
        out["accent_color"] = "#" + accent
    else:
        out["accent_color"] = None
    return out


def check_design(design: dict) -> list[str]:
    """What normalize() changed, for the log."""
    fixed = normalize(design)
    return [f"{k}: {design.get(k)!r} → {fixed[k]!r}" for k in fixed
            if k in design and design.get(k) != fixed[k] and not (design.get(k) is None and fixed[k] is None)]


@dataclass
class Theme:
    """Resolved values used by slide_html (names turned into real colors and fonts)."""
    bg: str
    surface: str
    title: str
    text: str
    muted: str
    line: str
    accent: str
    accent2: str
    cover: str
    cover_title: str
    cover_sub: str
    heading_font: str
    body_font: str
    cover_layout: str
    content_layout: str
    figure_side: str
    bullet_style: str
    density: str
    dark: bool


def theme_of(design: dict | None) -> Theme:
    d = normalize(design)
    p = PALETTES[d["palette"]]
    accent = d["accent_color"].lstrip("#") if d["accent_color"] else p["accent"]
    heading, body, _ = FONTS[d["font_pairing"]]
    return Theme(bg=p["bg"], surface=p["surface"], title=p["title"], text=p["text"], muted=p["muted"],
                 line=p["line"], accent=accent, accent2=p["accent2"], cover=p["cover"],
                 cover_title=p["cover_title"], cover_sub=p["cover_sub"], heading_font=heading, body_font=body,
                 cover_layout=d["cover_layout"], content_layout=d["content_layout"],
                 figure_side=d["figure_side"], bullet_style=d["bullet_style"], density=d["density"],
                 dark=_luminance(p["bg"]) < 0.2)

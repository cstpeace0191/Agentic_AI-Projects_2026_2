"""Styling and small HTML components for the WorkMem app."""
from __future__ import annotations

import difflib
import html

PLUM = "#8E3FA8"
INK = "#2B1B33"
MUTED = "#7A6A80"

CSS = """
<style>
.block-container {padding-top: 2.4rem; padding-bottom: 3rem; max-width: 1380px;}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top: .5rem;}
[data-testid="stSidebar"] hr {border-color: #D2B3C8; margin: 1.1rem 0;}

/* page header */
.wm-eyebrow {font-size:.74rem; letter-spacing:.14em; text-transform:uppercase; color:#8E3FA8; font-weight:600;}
.wm-title {font-size:1.85rem; font-weight:600; color:#2B1B33; line-height:1.2; margin:.15rem 0 .35rem;}
.wm-sub {color:#6E5E75; font-size:.95rem; max-width: 62rem; line-height:1.5;}
.wm-goal {font-size:.88rem; color:#4A3552; margin:.1rem 0 .9rem;}
.wm-goal b {color:#8E3FA8; font-weight:600;}

/* scope pills, styled like large outlined chips */
[data-testid="stButtonGroup"] button {min-height: 2.6rem; padding: .35rem 1.35rem;}
[data-testid="stButtonGroup"] button p {font-size: 1.02rem;}

/* KPI cards */
[data-testid="stMetric"] {background:#FFFFFF;}
[data-testid="stMetricLabel"] p {font-size:.8rem; color:#7A6A80; font-weight:500;}

/* tabs */
[data-baseweb="tab-list"] {gap: 1.6rem;}
[data-baseweb="tab"] p {font-size: .98rem; font-weight: 500;}

/* buttons never break a word across lines */
.stButton button p {white-space:nowrap;}

/* workflow stepper */
.wm-steps {display:grid; grid-template-columns:repeat(4, 1fr); gap:.8rem; margin:.3rem 0 1.2rem;}
.wm-step {background:#FFFFFF; border:1px solid #E7DAE4; border-radius:14px; padding:.85rem 1rem .8rem;}
.wm-step .n {font-size:.72rem; font-weight:600; letter-spacing:.12em; color:#A6A0AE;}
.wm-step .t {font-weight:600; font-size:1rem; color:#2B1B33; margin:.1rem 0 .15rem;}
.wm-step .d {font-size:.8rem; color:#7A6A80; line-height:1.4; min-height: 2.3rem;}
.wm-step .s {font-size:.7rem; font-weight:600; text-transform:uppercase; letter-spacing:.08em; margin-top:.45rem;}
.wm-step.done {background:#F4EAF1; border-color:#DCC2D4;}
.wm-step.done .n, .wm-step.done .s {color:#8E3FA8;}
.wm-step.active {border:2px solid #8E3FA8; padding:calc(.85rem - 1px) calc(1rem - 1px) calc(.8rem - 1px);}
.wm-step.active .n {color:#8E3FA8;}
.wm-step.active .s {color:#D9733F;}
.wm-step.todo .s {color:#A6A0AE;}

/* section headers inside cards */
.wm-sec {margin-bottom:.6rem;}
.wm-sec .k {font-size:.7rem; letter-spacing:.14em; text-transform:uppercase; color:#8E3FA8; font-weight:600;}
.wm-sec .t {font-size:1.12rem; font-weight:600; color:#2B1B33; margin-top:.05rem;}
.wm-sec .d {font-size:.84rem; color:#7A6A80; line-height:1.45; margin-top:.15rem;}

/* badges */
.wm-badge {display:inline-block; font-size:.66rem; font-weight:600; letter-spacing:.07em; text-transform:uppercase;
           padding:.14rem .6rem; border-radius:999px; white-space:nowrap; vertical-align:middle;}
.b-saved {background:#EBDDF1; color:#6B2C82;}
.b-filtered {background:#FDE7DA; color:#B4552A;}
.b-approve {background:#E3F1EA; color:#2F7A55;}
.b-reject {background:#FBE3E0; color:#B0413E;}
.b-unreviewed {background:#F1ECF3; color:#7A6A80;}
.b-ver {background:#2B1B33; color:#FFFFFF;}

/* list rows */
.wm-item {display:flex; gap:.75rem; align-items:flex-start; padding:.6rem 0; border-bottom:1px solid #F1E7EF;}
.wm-item:last-child {border-bottom:none;}
.wm-item .badge {flex: 0 0 5.6rem;}
.wm-item .txt {font-size:.92rem; color:#2B1B33; line-height:1.4;}
.wm-item .why {font-size:.8rem; color:#8A7A90; margin-top:.1rem;}
.wm-mem {font-size:.9rem; color:#2B1B33; line-height:1.4; padding:.2rem 0;}
.wm-mem .meta {font-size:.74rem; color:#9A8BA0; margin-top:.25rem; display:flex; gap:.5rem; align-items:center;}

/* dark policy card */
.wm-policy {background:#2B1B33; color:#F4EAF1; border-radius:14px; padding:1rem 1.15rem; font-size:.92rem; line-height:1.55;}
.wm-policy .h {display:flex; justify-content:space-between; align-items:center; font-size:.7rem; letter-spacing:.12em;
               text-transform:uppercase; color:#E5CCDD; margin-bottom:.45rem; font-weight:600;}
.wm-policy .h span.v {background:#8E3FA8; color:#fff; border-radius:999px; padding:.1rem .6rem; letter-spacing:.04em;}

/* soft panels */
.wm-panel {background:#F4EAF1; border-radius:14px; padding:.9rem 1.1rem; font-size:.92rem; color:#3E2A47; line-height:1.55;}
.wm-panel .h {font-size:.7rem; letter-spacing:.12em; text-transform:uppercase; color:#8E3FA8; font-weight:600; margin-bottom:.35rem;}
.wm-panel.warm {background:#FDF1E8;}
.wm-panel.warm .h {color:#B4552A;}
.wm-empty {color:#9A8BA0; font-size:.88rem; padding:.6rem 0;}

/* word diff */
.wm-diff {font-size:.92rem; line-height:1.7; color:#3E2A47;}
.wm-diff ins {background:#E3F1EA; color:#2F7A55; text-decoration:none; padding:.05rem .2rem; border-radius:4px;}
.wm-diff del {background:#FBE3E0; color:#B0413E; padding:.05rem .2rem; border-radius:4px;}

/* sidebar */
.side-h {font-size:.74rem; font-weight:600; letter-spacing:.12em; text-transform:uppercase; color:#5B2A6E; margin:.1rem 0 .5rem;}
.side-note {font-size:.8rem; color:#5B3D66; line-height:1.45;}
.side-stat {display:flex; justify-content:space-between; font-size:.86rem; color:#3E2A47; padding:.18rem 0;}
.side-stat b {font-weight:600;}
.wm-logo {display:flex; justify-content:center; margin:.4rem 0 .2rem;}
</style>
"""

LOGO_SVG = """
<div class="wm-logo">
<svg width="200" height="200" viewBox="0 0 220 220" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="WorkMem">
  <defs><path id="wm-arc" d="M 32 112 A 78 78 0 0 0 188 112"/></defs>
  <circle cx="110" cy="110" r="102" fill="none" stroke="#4A1F5C" stroke-width="3"/>
  <text x="110" y="78" text-anchor="middle" font-family="Poppins, sans-serif" font-size="11" font-weight="600"
        letter-spacing="3" fill="#8E3FA8">WORK ASSISTANT</text>
  <text x="110" y="122" text-anchor="middle" font-family="Poppins, sans-serif" font-size="34" font-weight="700"
        fill="#2B1B33">WorkMem</text>
  <text font-family="Poppins, sans-serif" font-size="13" font-weight="600" fill="#4A1F5C" letter-spacing="0.6">
    <textPath href="#wm-arc" startOffset="50%" text-anchor="middle">Relationship-aware memory</textPath>
  </text>
</svg>
</div>
"""

# Streamlit >= 1.50 only: bordered containers become white cards. On older releases this selector
# also matches the page and sidebar wrappers, so it is not applied there.
CARD_CONTAINER_CSS = """
<style>
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {background:#FFFFFF;}
</style>
"""

# Streamlit < 1.50 ignores [theme.sidebar] and Google-font URLs in config.toml; this restores both.
LEGACY_THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&display=swap');
[data-testid="stSidebar"] {background-color:#E5CCDD;}
[data-testid="stSidebar"] input, [data-testid="stSidebar"] [data-baseweb="select"] > div {background-color:#FFFFFF;}
.stApp *:not([data-testid="stIconMaterial"]):not(code):not(pre) {font-family:'Poppins', sans-serif;}
</style>
"""

METRIC_CARD_CSS = """
<style>
[data-testid="stMetric"] {background:#FFFFFF; border:1px solid #E7DAE4; border-radius:0.75rem; padding:1rem 1.1rem;}
</style>
"""

STATUS_LABEL = {"approve": "Kept", "reject": "Dropped", "unreviewed": "To review"}


def esc(text) -> str:
    return html.escape(str(text))


def page_header(eyebrow: str, title: str, sub: str) -> str:
    return (
        f"<div class='wm-eyebrow'>{esc(eyebrow)}</div>"
        f"<div class='wm-title'>{esc(title)}</div>"
        f"<div class='wm-sub'>{esc(sub)}</div>"
    )


def section(kicker: str, title: str, desc: str = "") -> str:
    d = f"<div class='d'>{esc(desc)}</div>" if desc else ""
    return f"<div class='wm-sec'><div class='k'>{esc(kicker)}</div><div class='t'>{esc(title)}</div>{d}</div>"


def badge(kind: str, text: str | None = None) -> str:
    return f"<span class='wm-badge b-{kind}'>{esc(text or STATUS_LABEL.get(kind, kind))}</span>"


def stepper(steps: list[dict]) -> str:
    """steps: [{n, title, desc, state in done|active|todo}]"""
    status = {"done": "Done", "active": "Next step", "todo": "Waiting"}
    cells = "".join(
        f"<div class='wm-step {s['state']}'><div class='n'>{s['n']}</div>"
        f"<div class='t'>{esc(s['title'])}</div><div class='d'>{esc(s['desc'])}</div>"
        f"<div class='s'>{status[s['state']]}</div></div>"
        for s in steps
    )
    return f"<div class='wm-steps'>{cells}</div>"


def policy_card(label: str, version: int, text: str) -> str:
    return (
        f"<div class='wm-policy'><div class='h'><span>{esc(label)}</span><span class='v'>v{version}</span></div>"
        f"{esc(text)}</div>"
    )


def panel(head: str, body: str, warm: bool = False) -> str:
    cls = "wm-panel warm" if warm else "wm-panel"
    return f"<div class='{cls}'><div class='h'>{esc(head)}</div>{esc(body)}</div>"


def trace_rows(saved: list[dict], filtered: list[dict]) -> str:
    rows = [
        f"<div class='wm-item'><div class='badge'>{badge('saved', 'Saved')}</div>"
        f"<div><div class='txt'>{esc(s['text'])}</div><div class='why'>memory #{s['id']}</div></div></div>"
        for s in saved
    ]
    rows += [
        f"<div class='wm-item'><div class='badge'>{badge('filtered', 'Filtered')}</div>"
        f"<div><div class='txt'>{esc(f['fact'])}</div><div class='why'>{esc(f['reason'] or 'excluded by policy')}</div></div></div>"
        for f in filtered
    ]
    if not rows:
        return "<div class='wm-empty'>The extractor returned nothing for this message.</div>"
    return "".join(rows)


def word_diff(old: str, new: str) -> str:
    a, b = old.split(), new.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
        if op == "equal":
            out.append(esc(" ".join(a[i1:i2])))
        if op in ("delete", "replace"):
            out.append(f"<del>{esc(' '.join(a[i1:i2]))}</del>")
        if op in ("insert", "replace"):
            out.append(f"<ins>{esc(' '.join(b[j1:j2]))}</ins>")
    return f"<div class='wm-diff'>{' '.join(out)}</div>"

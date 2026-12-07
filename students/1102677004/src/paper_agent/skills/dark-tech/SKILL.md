---
name: dark-tech
description: Dark-background look with a bright neon or cyan accent. Use for AI, systems or engineering talks, demos in a dim room, or when the user asks for dark mode, techy, futuristic, cool, or developer-style slides.
---

# Dark Tech

Dark slides with one bright accent. Figures from the paper sit on a white backing so they stay readable.

## Design choices

Pick one value per option. The first value is the default; use the others to follow the user's wishes.

| Option | Use |
| --- | --- |
| palette | `midnight` (default), `neon`, `charcoal-gold` |
| font_pairing | `modern` (default), `geometric` |
| cover_layout | `centered` (default), `full-color` |
| content_layout | `side-bar` (default), `underline` |
| bullet_style | `dash` |
| figure_side | `right` |
| density | `standard` |

Only the three dark palettes are allowed in this style.

## Writing guidance

- tone: `confident and technical` — use the paper's terminology exactly; no hype words.
- Slide titles are short labels ("Architecture", "Open Challenges").

## Adapting to the user

- "neon / green / more striking" → `neon`. "premium / gold / elegant" → `charcoal-gold`.
- "less text" → `density: concise`.
- A specific colour request → set `accent_color` (it must be bright enough to read on a dark background).

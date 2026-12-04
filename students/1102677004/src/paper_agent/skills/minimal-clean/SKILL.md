---
name: minimal-clean
description: Minimal black-and-white look with lots of empty space and very little text. Use when the user asks for something clean, simple, minimal, neat, modern, or Apple-like.
---

# Minimal Clean

Almost no decoration. Large type, short lines, wide margins. One accent at most.

## Design choices

Pick one value per option. The first value is the default; use the others to follow the user's wishes.

| Option | Use |
| --- | --- |
| palette | `mono` (default), `sky`, `sand` |
| font_pairing | `humanist` (default), `modern` |
| cover_layout | `minimal` |
| content_layout | `underline` (default), `top-line` |
| bullet_style | `dash` |
| figure_side | `right` |
| density | `concise` |

Do not use `header-band` or `card`: they add visual weight that breaks the minimal look.

## Writing guidance

- tone: `calm and precise` — short declarative sentences, one idea each.
- Fewer words is better. Cut adjectives and filler.

## Adapting to the user

- "a little colour" → `sky`. "warmer" → `sand`.
- A specific colour request → keep `mono` and set `accent_color`.
- "more detail on slides" → `density: standard` (never `detailed` in this style).

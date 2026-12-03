# How to run

Install first: [build.md](build.md). All commands are run inside `src/`.

## Environment variables

Copy `.env.example` to `.env` and fill in the key. Do not commit `.env`.

| Name | Required | Meaning |
|---|---|---|
| `GOOGLE_API_KEY` | for real runs | Gemini API key |
| `GOOGLE_GENAI_USE_VERTEXAI` | yes | `FALSE` |
| `ADK_MODEL` | no | model name, default `gemini-flash-latest` |
| `CHROME_PATH` | no | Chrome / Chromium / Edge executable, if not in a standard location |

## Input

Any research paper PDF with selectable text. Example:

```bash
mkdir -p papers
curl -L -o papers/2412.17481.pdf https://arxiv.org/pdf/2412.17481
```

## Run

### Web UI

```bash
streamlit run app.py
```

Upload a PDF, choose a style, press generate. The page shows each agent's progress, pauses for design approval, and ends with the slide preview and download buttons. **Recorded runs → Replay** replays a saved run without calling the model.

### Command line

```bash
python run_pipeline.py papers/2412.17481.pdf --minutes 10
```

| Option | Meaning |
|---|---|
| `--minutes N` | talk length in minutes (sets the slide count and the word budget) |
| `--style NAME` | style skill: `academic-classic`, `bold-vivid`, `dark-tech`, `minimal-clean`, `warm-friendly` |
| `--style-text "..."` | style request in free text; the designer picks the closest skill |
| `--auto-approve` | approve the design without asking |

Without `--auto-approve` the terminal asks when the design sample is ready: Enter approves, any text is sent to the designer as a change request.

### ADK web UI

```bash
adk web .
```

Select `paper_agent` and type `papers/2412.17481.pdf 10`.

### Tests (no API key)

```bash
python -m tests.test_offline     # graph: normal flow with reworks, stop, continue, layout rules
python -m tests.test_ui          # UI buttons for the human answers (run test_offline first)
```

## Output

Each run writes `runs/<time>_<paper>/`. The results are in `final/`:

| File | Content |
|---|---|
| `slides.pptx` | the deck; the script is in the speaker notes |
| `slides.pdf`, `slides.html` | the same slides as PDF and as the source HTML |
| `script.md` | script per slide with word counts |
| `report.md` | stage, attempt, who checked, passed or not, decision, human decisions |
| `summary.json`, `slides.json`, `design.json` | verified stage outputs |

Progress messages look like this (illustrative, shortened):

```text
✅ Stage 'extract' passed verification (attempt 1)
✅ Design approved by the human reviewer (round 1)
✅ Stage 'organize' passed verification (attempt 1)
❌ Stage 'slides' failed verification (attempt 1) → rework
- [slide 4] ...
✅ Stage 'slides' passed verification (attempt 2)
✅ Stage 'script' passed verification (attempt 1)
🎉 Done
- Slides: runs/.../final/slides.pptx
- Script: runs/.../final/script.md
- Report: runs/.../final/report.md
```

A complete example of `final/` is in [`../others/sample_run/`](../others/sample_run/).

## Known issues

- Chrome must be installed; otherwise the run stops at the start with a clear error.
- A rate limit (HTTP 429) or a temporary server error is retried automatically up to 4 times; a long outage ends the run.
- A scanned PDF without a text layer fails the stage 1 rule check (empty page text).
- Each slide is a picture, so the text cannot be edited in PowerPoint.
- The session is in memory: if the program is closed during a run, that run cannot be resumed. Files already written stay in `runs/`.

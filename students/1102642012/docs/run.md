# How to run

## Environment variables (names only; values go in `src/.env`)

| Name | Needed for | Meaning |
|---|---|---|
| `PROVIDER` | live mode | `opencode` (OpenCode Go, OpenAI-compatible) or `gemini` |
| `OPENCODE_API_KEY` | `PROVIDER=opencode` | OpenCode Go key (the code also accepts `DEEP_SEEK_KEY` as a fallback name) |
| `OPENCODE_MODEL` | `PROVIDER=opencode` | model id, default `deepseek-v4.1-flash` |
| `OPENCODE_BASE_URL` | optional | default `https://opencode.ai/zen/go/v1` |
| `GOOGLE_API_KEY` | `PROVIDER=gemini` | Gemini API key |
| `MODEL` | `PROVIDER=gemini` | Gemini model id, e.g. `gemini-3.1-flash-lite` |
| `LLM_DAILY_LIMIT` | optional | local requests/day cap per model; `0` = not tracked |
| `LLM_MIN_INTERVAL` | optional | seconds between request starts (default 4) |

**Mock mode needs none of them.**

## Run commands

macOS / Linux (creates the venv on first run):

```bash
sh execution_files/run.sh
```

Manual (any OS):

```bash
cd src
source .venv/bin/activate
uvicorn demo.server:app --port 8000
```

Open http://localhost:8000. Pick **Mock** or **Live LLM** in the header.

## Input / output example (Mock, saved in `src/demo/.state/mock.json`)

Input: the 14 customer-feedback lines of the scenario (shown at the top of the page).

| Step | Output |
|---|---|
| Tab 1, round 0 (baseline, 2 requests) | brief with 4 issues, score 0.44 (4/8 gold issues) |
| Tab 1, round 1 (3 requests) | prompt + "Rank by user impact: put security/privacy and money-loss issues first", score 0.54, **accepted**, saved as v1 |
| Tab 1, round 2 | score 0.38, **rejected** (the proposed prompt over-compressed the output) |
| Tab 1, round 3 | score 0.72, **accepted**, saved as v3 |
| Tab 2, *Tools → Predict → Reflect×1* (4 requests) | score 0.90, selected |
| Tab 3, optimize *refiner* (5 requests) | whole-workflow score 0.896 → 0.934, **accepted** |

A live run (OpenCode Go, `deepseek-v4.1-flash`) is saved in `src/demo/.state/live.json`: baseline 0.64, round 1 rejected (0.345).

## Reset / keep results

Results survive restarts (state files are in `src/demo/.state/`). The *Reset* buttons clear the current mode. To keep a snapshot, copy the two JSON files elsewhere.

## Running what is in `execution_files/`

| File | OS / environment | How |
|---|---|---|
| `run.sh` | macOS or Linux with Python 3.10+ and internet access for `pip install` | `sh execution_files/run.sh` from the student folder |

## Known issues

- **Gemini free tier**: 20 requests/day *per model* (HTTP 429 afterwards). The app refuses steps that exceed `LLM_DAILY_LIMIT` and never retries a 429. Switch `MODEL` or provider.
- **OpenCode Go** requires the header `x-opencode-session` (the adapter sends it) and `deepseek-v4.1-flash` is a reasoning model: a live round can take 1-2.5 minutes. Use `reasoning_effort=low` (already set) or pick a faster model via `OPENCODE_MODEL`.
- A real LLM judge is lenient; the live judge uses a stricter rubric (`strict_prompt` in `demo/server.py`) so that there is something to optimize.
- Scores from the Mock back end are simulated and only illustrate the mechanism.
- Only one step runs at a time (a second click is refused while a step is running).

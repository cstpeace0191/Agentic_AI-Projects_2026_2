# How to run

## Live demo (no setup needed)

<https://maspo-demo.onrender.com/> — free hosting tier, so the first
load after a period of inactivity can take 30-50s to wake up.

## Required environment variables

Set in `src/.env` (copy `src/.env.example` to `src/.env` first — see
[build.md](build.md)). Names only, no values are committed:

| Variable | Purpose |
| --- | --- |
| `GOOGLE_API_KEY` | Your Gemini API key, from <https://aistudio.google.com/apikey> |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE` to use the Gemini API directly (not Vertex AI) |
| `MAS_MODEL` | Gemini model id used by every MAS agent and the optimizer (default: `gemini-3.5-flash-lite`) |

## Run commands

All commands below assume `cd src` first (or prefix the script path
with `src\`), so that `mas`/`maspo`/`webapp` resolve as local packages
and `src/.env` is picked up:

```powershell
cd src
```

### Solve one question

```powershell
..\.venv\Scripts\python.exe main.py solve "What is 17 * 24?"
```

**Output:** every agent's output (Problem Analyzer → 3 specialists →
Aggregator), then the final answer. Automatically uses
`optimized_prompts.json` if present, otherwise the built-in default
prompts.

### Evaluate accuracy over the sample pool

```powershell
..\.venv\Scripts\python.exe main.py eval --defaults-only   # baseline, ignores optimized_prompts.json
..\.venv\Scripts\python.exe main.py eval                    # uses optimized_prompts.json if present
```

**Output:** per-question `OK`/`MISS` lines against the gold answers in
`data/questions.json` (20 questions), then `Accuracy: X/20 (Y%)`.

> `eval` does strict string matching after stripping punctuation, so a
> mathematically-correct but differently-formatted answer (e.g.
> `4 2/5 hours` vs. `4.4`) is scored as a MISS — always read the
> per-question lines, not just the percentage.

### Run the prompt optimizer

```powershell
..\.venv\Scripts\python.exe main.py optimize --rounds 1 --epochs 1 --batch-size 3
```

**Output:** writes `optimized_prompts.json` in `src/`. Issues roughly
150-250 real Gemini API calls, so expect 15-30+ minutes on the free
tier (see [Known issues](#known-issues)).

### Run the web demo locally

```powershell
..\.venv\Scripts\python.exe -m uvicorn webapp.server:app --reload --port 8000
```

Open <http://127.0.0.1:8000/>. Pick or type a question and watch each
agent's output stream in live; expand "Compare default vs. optimized
prompts" in the Prompts card once `optimized_prompts.json` exists.

(Equivalently, from the repo root without `cd src`:
`.venv\Scripts\python.exe -m uvicorn webapp.server:app --app-dir src --reload --port 8000`.)

## Input / output examples

```
> main.py solve "What is 17 * 24?"
[Problem Analyzer]
1. Objective: Compute the product of 17 and 24.
...
[Algebra Specialist] ...
[Arithmetic Specialist] ...
[Sanity-Check Specialist] ...
[Aggregator] ...
Final answer: 408
```

```
> main.py eval
Q1  OK    expected=... got=...
Q2  MISS  expected=... got=...
...
Accuracy: 15/20 (75%)
```

## How to run `execution_files/`

Not applicable — this project ships as source + a hosted web service,
not a standalone executable. See [build.md](build.md)'s note on
`execution_files/`.

## Known issues

- **Gemini free-tier rate limits**: `gemini-3.5-flash-lite` on the
  free tier caps at a per-minute rate (handled automatically by
  `retry_utils.py`'s throttle + backoff retry) **and** a separate
  per-day cap of 500 requests, which resets on a rolling ~24h window
  from your most recent `429` error. There is no code-level fix for
  the daily cap — running `optimize` plus a couple of `eval` passes in
  one day can exhaust it. If you hit it, either wait for the reset
  window named in the error, or switch `GOOGLE_API_KEY` in `src/.env`
  to a key from a different Google Cloud project for a fresh quota.
- **First load of the live demo can be slow** (30-50s) after a period
  of inactivity — Render's free tier spins the container down.

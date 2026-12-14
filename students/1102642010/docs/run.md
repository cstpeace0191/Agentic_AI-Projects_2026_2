# How to run

All commands run inside `src/` with the virtual environment active (see [build.md](build.md)).

## Environment variables

Names only. Put the values in `src/.env`, which is never committed. `src/.env.example` lists them all with defaults.

| Variable | Purpose |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key from Google AI Studio (or set the Vertex AI variables `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`) |
| `LP_LLM` | `adk` (real model through Google ADK) or `mock` (offline rule-based model). Default: `adk` when a key is set, else `mock` |
| `LP_MODEL` | Default model, e.g. `gemini-3.5-flash-lite`. A name with `/` goes through LiteLLM, e.g. `openai/gpt-4o-mini`, `ollama_chat/qwen3:4b` |
| `LP_MODELS` | Extra models offered in the web UI (comma separated; the server accepts only these) |
| `LP_MAX_LLM_CALLS` | Hard cap on LLM calls per user turn (default 3) |
| `LP_RPM` | Requests per minute (12 for the Gemini free tier, 0 = unlimited) |
| `LP_RETRIEVAL_K`, `LP_MEMORY_CAPACITY` | Retrieval budget K (default 3) and memory capacity B (default 50) |
| `LP_RESULTS`, `LP_DATA` | Folder of benchmark runs (default `results`) and of live-user databases (default `data`) |
| `LP_TOKEN` | Optional access token for the web app when sharing it |
| `OPENAI_API_KEY`, `LP_GPU`, `LP_NUM_CTX`, `OLLAMA_API_BASE` | Only for OpenAI or Ollama models |

## Run commands

| Command | What it does |
|---|---|
| `python main.py` | Web app at http://localhost:8000 (open this address; Ctrl+C stops it) |
| `python main.py chat --method adaptive` | Chat in the terminal (`--method stateless`, `static` or `adaptive`) |
| `python main.py evaluate --cases 2` | Small benchmark trial |
| `python main.py evaluate --cases 10` | Full benchmark: 10 cases × 3 methods, about 365 LLM calls |
| `python main.py evaluate --resume results\run-XXXX` | Continue a run that stopped (e.g. daily quota) |
| `python main.py evaluate --models gemini-3.5-flash-lite ollama_chat/qwen3:4b --cases 10` | Compare models |
| `python main.py report results\run-XXXX` | Rebuild `report.md` from a run |
| `python main.py check` | Offline self-test of the scenarios and the checker |
| `python main.py serve --host 0.0.0.0 --port 8000` | Web app reachable from other machines on the network |

`python -m litepersonal <command>` is the same as `python main.py <command>`.

Benchmark results go to `src/results/run-<time>-<model>/`: `report.md` (tables), `summary.json` (metrics) and `cases/<method>/<case>.json` (every turn with its trace and the checker's verdict). Open the **Experiments** tab of the web app to browse them.

## Input / output examples

Terminal chat (output of the offline mock model; Gemini words its replies itself):

```
> python main.py chat --method adaptive
LitePersonal [adaptive] model=mock  (/new session, /quit)
you> I prefer studying in the evening, from 7 PM to 9 PM.
  [memory] kept nothing
  [tool] remember_preference({'topic': 'study', 'value': '19:00-21:00'})
bot> Remembered: study = 19:00-21:00.   (1 LLM calls, 566 tokens)
you> Schedule a study session for tomorrow.
  [memory] kept study=19:00-21:00
  [tool] create_schedule({'title': 'Study session', 'date': '2026-03-03', 'start_time': '19:00', 'end_time': '21:00'})
bot> Scheduled 'Study session' on 2026-03-03 from 19:00 to 21:00.   (1 LLM calls, 613 tokens)
```

`/new` starts a new session (short-term memory cleared, long-term memory kept). Dates are relative to the simulated today, Monday 2 March 2026 (`LP_TODAY`), so runs are reproducible.

Benchmark (real run of 7 December 2026, `gemini-3.5-flash-lite`, 10 cases):

```
> python main.py evaluate --cases 10
...
| Method                            | Task success | Preference accuracy | Memory accuracy | LLM calls / turn |
| B1 Standard ADK agent (no memory) | 90.0% ±10.0  | 0.0% ±0.0           | n/a             | 1.06 ±0.09       |
| B2 Static memory agent            | 90.0% ±10.0  | 50.0% ±10.0         | 33.3% ±0.0      | 1.51 ±0.03       |
| LitePersonal (adaptive memory)    | 90.0% ±10.0  | 90.0% ±10.0         | 100.0% ±0.0     | 1.08 ±0.07       |
```

The full report of this run is in [`../others/run-20261207-101722-gemini_3_5_flash_lite/report.md`](../others/run-20261207-101722-gemini_3_5_flash_lite/report.md).

## Running what is in `execution_files/`

| OS | How to run |
|---|---|
| Windows 10/11 x64, Python 3.10+ on PATH | Double-click `execution_files/run.bat`, or run `execution_files\run.bat` in a terminal |
| Linux / macOS, Python 3.10+ | `bash execution_files/run.sh` |

On first use the script creates `src/.venv`, installs the dependencies and copies `.env.example` to `src/.env`. It then starts the web app at http://localhost:8000. Without a key in `src/.env` it runs on the offline mock model. Arguments are passed on, e.g. `run.bat evaluate --cases 2`.

## Known issues

- **Open `http://localhost:8000`, not `http://0.0.0.0:8000`.** `0.0.0.0` is the address the server listens on, not one a browser can open.
- **cmd does not treat `#` as a comment.** Copy commands without trailing comments, or cmd passes them to the program as arguments ("unrecognized arguments").
- **Gemini free tier.** Requests are limited per minute (`LP_RPM=12` keeps under it) and per day (500 requests per day for `gemini-3.5-flash-lite` in December 2026). A full benchmark run fits in one day's quota. If the quota runs out, the run stops cleanly and `--resume` continues it.
- **Weekday ambiguity in the scenarios.** Requests such as "on Monday", made when the simulated today is a Monday, are counted wrong if the model books today; the checker expects next Monday. All 5 misses of every method in the December run are of this kind. The fix (never name today's weekday in a request) is listed as future work.
- **Mock results are not results.** The mock model's behaviour is hand-written. Reports and the web app label mock runs.
- **PyCharm.** After the move to `src/`, mark `src` as *Sources Root* so imports resolve in the editor.

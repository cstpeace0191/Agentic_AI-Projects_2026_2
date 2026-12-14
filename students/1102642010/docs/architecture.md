# Software architecture

LitePersonal is a **single Google ADK agent** backed by Gemini. Everything that does not need language understanding (memory storage, retrieval, conflict resolution, consolidation, calendar conflict checks, evaluation) runs as local Python, so the number of LLM calls stays small.

The memory design follows **LightMem** (Zhang et al., ACL 2026) and is deliberately simplified: the paper's small language models are replaced by rule-based components, so memory management costs **zero** LLM calls.

## Overall diagram

![System architecture](images/architecture.svg)

Only the Gemini box calls the LLM. The editable draw.io source of every diagram is in [`images/`](images/) (`*.drawio`; `litepersonal-figures.drawio` holds all six as pages).

## One user turn

![Pipeline of one user turn](images/turn-pipeline.svg)

1. **Intent routing** (local). Topic keywords map the message to intents, for example "Book a study session on Friday" → `study`.
2. **Stage 1 retrieval** (local). Filter this user's active memory items, score them with IDF-weighted lexical overlap, keep up to 2K.
3. **Stage 2 retrieval** (local). Re-rank by intent match and keep K = 3. They are written into the agent's instruction as `- [m3] study: 08:00-10:00`.
4. **LLM call.** The ADK `Runner` calls Gemini with the instruction, the tools and the message. The model emits one tool call.
5. **Tool** (local). For example `create_schedule` validates the time, checks for conflicts and writes the event to SQLite. On success it sets `skip_summarization`, so its confirmation becomes the reply and ADK makes no second call.
6. **Offline consolidation** (local, after the turn). Merge duplicates, trim superseded history to 2 versions per topic, evict low-use items above the capacity bound B = 50.

## Preference update

![Preference update in B2 and LitePersonal](images/memory-update.svg)

`remember_preference(topic, value)` is the only memory write the model makes. Python then decides:

| Situation | Result |
|---|---|
| New topic | `saved` as a new active item |
| Same topic, same value | `unchanged` (access statistics updated) |
| Same topic, new value | `updated`: the new item is active, the old one becomes `superseded` and is kept as history |

## Methods compared

![The three methods](images/methods.svg)

| Method | Memory | Adaptive update | How preferences reach the model |
|---|---|---|---|
| **B1** Standard ADK agent | none | – | They don't. Each session starts empty. |
| **B2** Static memory agent | write-once profile (`save_preference`) | no: a later statement on the same topic is rejected | `get_preferences` tool call (all memories), one extra LLM round-trip |
| **LitePersonal** | typed SQLite memory (`remember_preference`) | yes: supersede, merge, consolidate | local two-stage retrieval, top-K injected into the prompt |

## How LightMem maps to LitePersonal

![LightMem to LitePersonal](images/lightmem-mapping.svg)

| LightMem (paper) | LitePersonal |
|---|---|
| STM: recent turns in the model's context | The ADK session (`InMemorySessionService`). A new session clears it. |
| MTM: per-user memory items with summary, time, access statistics and user ID | SQLite `memory` table: topic, value, source text, status, turn stamps, `access_count`, `user_id` |
| LTM: offline-built, de-identified knowledge graph | Not implemented (one user, a handful of facts) |
| SLM-1 controller: intent, query rewriting, metadata filters | Rule-based intent router (topic keywords) |
| Two-stage retrieval: vector search for 2K candidates, SLM-2 re-ranks and keeps K | IDF-weighted lexical search with a metadata filter for 2K, intent re-rank keeps K |
| SLM-3 writer: compress, merge repeats, resolve conflicts with temporal cues | One structured tool call by the main LLM; Python merges duplicates and lets a newer statement supersede the old one |
| Offline consolidation, capacity bound B with eviction | `consolidate()` after every turn |

## Modules and files

All code is in [`../src/`](../src/).

| File | Role |
|---|---|
| `main.py` | Entry point: starts the web app, or runs any CLI command |
| `litepersonal/cli.py` | Command line: `evaluate`, `report`, `check`, `chat`, `serve` |
| `litepersonal/config.py` | Settings from `.env` and environment variables |
| `litepersonal/agent.py` | Builds the ADK agent per method; runs one turn; counts LLM calls and tokens (`after_model_callback`); retries on rate limits with a database backup and restore; records the trace |
| `litepersonal/tools.py` | ADK function tools: `create_schedule`, `get_schedule`, `create_task`, `save_preference` / `get_preferences` (B2), `remember_preference` (LitePersonal) |
| `litepersonal/memory.py` | Intent router, static memory (B2), adaptive memory: write, two-stage retrieval, consolidation |
| `litepersonal/store.py` | SQLite store: events, tasks, memory, metadata; backup and restore |
| `litepersonal/models.py` | Model resolution (Gemini, LiteLLM, mock), rate limiter, error classification |
| `litepersonal/mock_llm.py` | Offline rule-based stand-in for the LLM, used by tests and demos without a key |
| `litepersonal/parsing.py` | Date, time-window and priority parsing used by the mock model and the checker |
| `litepersonal/scenarios.py` | Seeded test cases (simulated users) |
| `litepersonal/checker.py` | Rule-based scoring from the SQLite state |
| `litepersonal/evaluate.py` | Benchmark runner, metrics, `summary.json` and `report.md` |
| `litepersonal/serve/app.py` | FastAPI backend; streams each step as NDJSON |
| `litepersonal/serve/static/index.html` | Single-page web UI |
| `tests/test_litepersonal.py` | 12 offline tests |

## Data flow

- **Live chat.** Browser → `POST /api/live/chat` → `Assistant.turn()` → retrieval → ADK `Runner` → Gemini → tools → SQLite (`src/data/live/<method>__<user>__<model>.sqlite`). Each step is streamed back to the browser as it happens.
- **Benchmark.** `evaluate` creates one SQLite database per case and method, runs the 10 turns (each in a new ADK session), scores each request against the database, and writes `src/results/run-*/cases/<method>/<case>.json`, `summary.json` and `report.md`.
- **API calls.** Only Gemini (or the chosen model) is called over the network. No other external service is used.

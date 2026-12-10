# LitePersonal: A Lightweight Personalized AI Agent with Adaptive Memory using Google ADK

> A calendar-and-task agent that remembers your preferences, applies them when it acts, and updates them when you change your mind, while spending almost no extra LLM calls on memory.

- **Student ID**: 1102642010
- **GitHub ID**: @nWoWolfpac
- **Name**: Ha Vu Minh Duc

## 📌 Overview

- **Problem**: A personal assistant should know how you like to work ("I study 7–9 PM", "work tasks are high priority"). Agents without memory start blank every session; a static profile keeps the first answer forever; putting the whole history in the prompt costs more tokens and calls every turn, which the Gemini free tier cannot afford.
- **Agentic behavior**: The agent decides on its own which tool to call for each message: create a calendar event (with a time-conflict check), list a day's events, create a task, or remember a preference. It decides when a message states a preference worth saving, and applies the retrieved preferences when it plans an event or a task.
- **Why it is better**: Unlike a plain chatbot it acts through tools and keeps long-term memory across sessions. Unlike a static profile it lets a newer preference supersede the old one. Unlike full-history prompting, its memory work (retrieval, conflict resolution, consolidation) runs locally, so a typical turn is **one LLM call**. On a 10-user benchmark it reaches **90% preference accuracy** (static memory: 50%, no memory: 0%) at 1.08 LLM calls per turn.

## 🏗️ Architecture

- **LLM / framework**: Google ADK 2.16 with Gemini 3.5 Flash-Lite (OpenAI or local Ollama models also work through ADK's LiteLLM wrapper; an offline mock model is used for tests).
- **Agent design**: a single ADK agent (`Agent` + `Runner`), with `skip_summarization` so a tool's confirmation is the reply, and `RunConfig(max_llm_calls=3)` as a hard cap per turn.
- **Tools / external APIs / MCP servers**: Python function tools `create_schedule`, `get_schedule`, `create_task`, `remember_preference`. The only external API is the Gemini API. No MCP servers.
- **Memory / RAG**: adapted from the LightMem paper (ACL 2026). Short-term memory is the ADK session; long-term memory is a SQLite table of typed preferences. A rule-based intent router and two-stage retrieval (lexical top-2K, intent re-rank to K = 3) inject memories into the prompt; a newer value supersedes the old one; offline consolidation runs after each turn. Memory management costs zero LLM calls.

![architecture](docs/images/architecture.svg)

Details: [docs/architecture.md](docs/architecture.md).

## ⚙️ How to run

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # Windows: copy .env.example .env; then put your API key in .env (never commit .env)
python main.py                    # web app at http://localhost:8000
```

On Windows you can also double-click [`execution_files/run.bat`](execution_files/run.bat), which does all of the above. Without a key everything runs on the offline mock model.

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key from Google AI Studio |
| `LP_LLM` | `adk` (real model) or `mock` (offline); default: `adk` when a key is set |
| `LP_MODEL` | Model name, default `gemini-3.5-flash-lite` |
| `LP_RPM` | Requests per minute (12 keeps under the free tier) |
| `LP_MAX_LLM_CALLS` | Hard cap on LLM calls per turn (default 3) |

All variables, commands and known issues: [docs/run.md](docs/run.md). Installation and versions: [docs/build.md](docs/build.md).

Other commands: `python main.py chat --method adaptive` (terminal chat), `python main.py evaluate --cases 10` (benchmark), `pytest` (12 offline tests).

## 🎬 Demo

- Demo video: https://drive.google.com/file/d/1FpJf52PraNQOVy9pfmFCIXPCDCDw05i9/view?usp=sharing
- Example run (input → output):

```
User:  I prefer studying in the evening, from 7 PM to 9 PM.
Agent: Remembered: study = 19:00-21:00.                                (1 LLM call)
[new session]
User:  From now on, I prefer studying in the morning, 8 AM to 10 AM.
Agent: Updated preference: study = 08:00-10:00 (was 19:00-21:00).       (1 LLM call)
[new session]
User:  Book a study session on Friday.
       memory retrieval (local, 0 LLM calls) → study: 08:00-10:00
Agent: Scheduled 'Study session' on 2026-03-06 from 08:00 to 10:00.     (1 LLM call)
```

![web app](docs/images/screenshot-live.png)

More scenarios and screenshots: [docs/features.md](docs/features.md).

## 📊 Results and evaluation

10 simulated users × 10 turns, every turn in a new ADK session, scored by a rule-based checker (no LLM judge). Model `gemini-3.5-flash-lite`, run of 7 December 2026.

| Method | Task success | Preference accuracy | After a change | Memory accuracy | LLM calls / turn |
|---|---|---|---|---|---|
| B1 Standard ADK agent (no memory) | 90% | 0% | 0% | n/a | 1.06 |
| B2 Static memory | 90% | 50% | 0% | 33% | 1.51 |
| **LitePersonal** | 90% | **90%** | **100%** | **100%** | 1.08 |

- All misses (for every method) are the same 5 requests: "on Monday" asked when the simulated today is a Monday. LitePersonal used the right remembered time window in all of them.
- The results support LightMem's design principle (cheap, bounded online memory plus offline consolidation) in a tool-using agent. They are not comparable with the paper's LoCoMo F1 scores: the task, data and metric differ.
- Limitations: rule-based components instead of the paper's small models, simulated users, a narrow domain, ten cases.

Full design, results, error analysis and limitations: [docs/evaluation.md](docs/evaluation.md). Raw data: [others/](others/).

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) (`1102642010_final.pptx`, `1102642010_final.pdf`) |
| Documentation (features, architecture, build and run, references) | [`docs/`](docs/): [features](docs/features.md), [architecture](docs/architecture.md), [build](docs/build.md), [run](docs/run.md), [evaluation](docs/evaluation.md), [references](docs/references.md); diagrams (draw.io + SVG) in [`docs/images/`](docs/images/) |
| Executables | [`execution_files/`](execution_files/): `run.bat` (Windows), `run.sh` (Linux/macOS) |
| Other files (archives, etc.) | [`others/`](others/): raw results of the final benchmark run |

## 📚 References

- Zhang et al. 2026. *Lightweight LLM Agent Memory with Small Language Models.* ACL 2026, pp. 12914–12929. https://aclanthology.org/2026.acl-long.588/
- Google Agent Development Kit: https://google.github.io/adk-docs/
- Gemini API: https://ai.google.dev/gemini-api/docs

Full list, licenses and AI tools used: [docs/references.md](docs/references.md).

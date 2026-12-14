# MASS on Google ADK: Multi-Agent Design in 3 Stages

> One-line summary: an interactive demo that re-implements the three stages of MASS (prompt optimization, topology design, workflow-level prompt optimization) on Google ADK, turning raw customer feedback into a prioritized product-improvement brief.

- **Student ID**: 1102642012
- **GitHub ID**: Thanhdatms
- **Name**: Dang Thanh Dat

## 📌 Overview

- **Problem**: Building a multi-agent system needs good prompts *and* a good topology, and the choices interact. Searching them by hand is slow.
- **Agentic behavior**: A proposer agent rewrites prompts, a judge agent scores the result, and the loop accepts or rejects each change; agents are composed into sequential / parallel / debate / reflect workflows, and a Python tool agent adds verifiable evidence. The workflow of every design is a real ADK agent tree.
- **Why it is better**: A single prompt to a chatbot gives one fixed answer (score 0.44 on the demo scenario). Optimizing the prompt (0.72) and choosing the right agents (0.90), then tuning prompts inside the workflow (0.93), improves the brief step by step, and every step is measured and shown (Mock run; live run in `docs/run.md`).

## 🏗️ Architecture

- LLM / framework: **Google ADK**; live LLM through **OpenCode Go** (`deepseek-v4.1-flash`) or the **Gemini API**; an offline **Mock** model for free demos.
- Agent design: multi-agent. Roles: Summarizer, Predictor (x1 or x3 parallel), Critic + Refiner (Reflect), Debator, Aggregator, plus Proposer and Judge for optimization.
- Tools / external APIs / MCP servers: a deterministic Python feedback-analysis tool (`ToolAgent`); OpenCode Go / Gemini HTTP APIs. No MCP server.
- Memory / RAG: no RAG. Results, prompt versions and usage are persisted in `src/demo/.state/*.json`.

![architecture](docs/images/stage2.png)

Full diagrams (Mermaid) are in [`docs/architecture.md`](docs/architecture.md).

## ⚙️ How to run

```bash
cd src
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # optional for Mock mode; put ONE provider key in .env (never commit .env)
uvicorn demo.server:app --port 8000
```

Then open http://localhost:8000 (or run `sh execution_files/run.sh`). Details: [`docs/run.md`](docs/run.md).

| Environment variable | Description |
|---|---|
| `PROVIDER` | `opencode` or `gemini` (live mode only) |
| `OPENCODE_API_KEY` | OpenCode Go key |
| `OPENCODE_MODEL` | model id, default `deepseek-v4.1-flash` |
| `GOOGLE_API_KEY` | Gemini key |
| `MODEL` | Gemini model id |
| `LLM_DAILY_LIMIT`, `LLM_MIN_INTERVAL` | optional request control |

## 🎬 Demo

- Demo video: (to be added)
- Example run (input → output): input = 14 customer-feedback lines. Tab 1 improves the Predictor prompt (0.44 → 0.72, one proposal rejected). Tab 2 compares workflows and selects *Tools → Predict → Reflect* (0.90). Tab 3 tunes the refiner prompt inside it (0.90 → 0.93). See [`docs/features.md`](docs/features.md) for screenshots.

## 📊 Results and evaluation

- Evaluation: an LLM judge checks 8 gold issues (60% coverage, 20% prioritization, 20% specificity). The saved Mock run is a simulation that illustrates the mechanism; it is **not** experimental evidence. A saved live run (OpenCode Go) gave baseline 0.64 and a rejected proposal (0.345).
- Limits: 1 scenario, 1 validation item, 1 run per design (noisy); propose-and-select instead of MIPRO; Stage 2 in the UI is human-guided. 8 offline unit tests pass (`python -m pytest -q tests`).

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (features, architecture, build and run, references) | [`docs/`](docs/) |
| Executables | [`execution_files/`](execution_files/) |
| Other files (archives, etc.) | [`others/`](others/) |

## 📚 References

- Zhou et al., *Multi-Agent Design: Optimizing Agents with Better Prompts and Topologies*, arXiv:2502.02533 (ICLR 2026).
- Google ADK, Gemini API, OpenCode Go. Full list with licenses and AI tools used: [`docs/references.md`](docs/references.md).

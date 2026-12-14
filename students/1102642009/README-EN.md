# MASPO-lite

> One-line summary: a Google ADK multi-agent system that solves hard math word problems, paired with a scaled-down re-implementation of MASPO (ICML 2026, arXiv:2605.06623) that automatically rewrites the agents' prompts to make the whole pipeline more accurate.

- **Student ID**: 1102642009
- **GitHub ID**: @JohnnysGithubAccount
- **Name**: LE THANH TAI

## 📌 Overview

- **Problem**: Multi-agent LLM systems are usually built by hand-tuning each agent's prompt in isolation, which can optimize each agent locally while hurting the pipeline as a whole. This project solves hard, multi-step math word problems with a 5-agent pipeline, and automatically improves every agent's prompt *jointly* so the whole system gets more accurate, not just one agent at a time.
- **Agentic behavior**: A Problem Analyzer agent independently breaks the question down (objective, given quantities, hidden traps, key relationships) with no human guidance; 3 specialist agents then independently decide how to solve the problem by different methods (algebra / arithmetic / sanity-check) in parallel, using only the Analyzer's output as context; an Aggregator agent compares the three independent solutions, resolves disagreement on its own, and decides the final answer. Separately, the MASPO-lite optimizer agent (an LLM-as-judge + an LLM candidate-generator) autonomously evaluates every agent's output, mines its own training signal (misalignment cases), and rewrites every agent's prompt across an evolutionary beam search loop, with no human in that loop.
- **Why it is better**: A plain chatbot or single LLM call on these questions has no mechanism to catch its own reasoning errors on hard multi-step problems. This system cross-checks 3 independently-reasoned solutions against each other before answering, and — unlike a hand-tuned multi-agent prompt set — the prompts themselves are optimized automatically against the pipeline's *end-to-end* accuracy (not per-agent heuristics), using a reward that explicitly accounts for how one agent's output affects the next agent downstream.

## 🏗️ Architecture

- LLM / framework: Google Gemini (`gemini-3.5-flash-lite`) via Google's Agent Development Kit (ADK) for the MAS, and directly via `google-genai` for the MASPO-lite optimizer's judge/candidate-generation calls.
- Agent design: multi-agent, 5 real ADK `Agent` nodes composed as `SequentialAgent([Analyzer, ParallelAgent([3 specialists]), Aggregator])` — MASPO's "Hierarchical MAS" baseline (paper Appendix D). Problem Analyzer → 3 parallel specialists (algebra / arithmetic / sanity-check) → Aggregator.
- Tools / external APIs / MCP servers: Google Gemini API (`google-genai`); no external tools/MCP servers — this is a pure reasoning pipeline.
- Memory / RAG: none — each run is stateless; agent-to-agent context is passed via ADK's session-state templating (each agent's output is injected into its successors' prompts), not a persistent memory store.

Full diagram and module-by-module breakdown: [`docs/architecture.md`](docs/architecture.md).

## ⚙️ How to run

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # put your API key in .env (never commit .env)
python main.py solve "What is 17 * 24?"
```

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Your Gemini API key, from https://aistudio.google.com/apikey |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE` to use the Gemini API directly (not Vertex AI) |
| `MAS_MODEL` | Gemini model id used by every MAS agent and the optimizer (default: `gemini-3.5-flash-lite`) |

Other commands: `python main.py eval` (accuracy over the 20-question pool), `python main.py optimize` (run the MASPO-lite prompt optimizer), `python -m uvicorn webapp.server:app --reload --port 8000` (the live web demo). Full details: [`docs/build.md`](docs/build.md), [`docs/run.md`](docs/run.md).

## 🎬 Demo

- Live demo (no setup needed): https://maspo-demo.onrender.com/ (free hosting tier — first load after inactivity can take 30-50s to wake up)
- Example run (input → output):
  ```
  > python main.py solve "What is 17 * 24?"
  [Problem Analyzer] 1. Objective: Compute the product of 17 and 24. ...
  [Algebra Specialist] ...
  [Arithmetic Specialist] ...
  [Sanity-Check Specialist] ...
  [Aggregator] ...
  Final answer: 408
  ```

## 📊 Results and evaluation

- **Evaluation method**: `main.py eval` runs all 20 hand-verified sample questions (`data/questions.json`) through the pipeline and does strict string matching (after stripping punctuation) against each gold answer, reporting per-question OK/MISS plus a final `Accuracy: X/20`.
- **Results**: run `python main.py eval --defaults-only` for the baseline (built-in default prompts) accuracy, then `python main.py optimize` followed by `python main.py eval` for the MASPO-lite-optimized accuracy, and compare the two — this is the core result this project demonstrates (joint prompt optimization improving end-to-end accuracy).
- **Limitations**: the evaluation metric is strict string matching, not an LLM-judge-based reward, so a mathematically correct but differently-formatted answer can be scored as a miss (always read the per-question lines, not just the percentage); the optimizer uses small defaults (beam size, rounds, epochs) to stay within the Gemini free-tier's daily request quota, so it is a scaled-down ("-lite") reproduction of the paper's method rather than a full-scale run.

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (features, architecture, build and run, references) | [`docs/`](docs/) |
| Executables | [`execution_files/`](execution_files/) |
| Other files (archives, etc.) | [`others/`](others/) |

## 📚 References

- MASPO: *Joint Prompt Optimization for LLM-based Multi-Agent Systems*, ICML 2026, arXiv:2605.06623
- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/
- Full reference list, licenses, and AI-tool usage notes: [`docs/references.md`](docs/references.md)

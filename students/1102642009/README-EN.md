# MASPO-lite

A Google ADK multi-agent system that solves hard math word problems,
paired with **MASPO-lite** — a scaled-down re-implementation of *Joint
Prompt Optimization for LLM-based Multi-Agent Systems* (ICML 2026,
arXiv:2605.06623) — that automatically rewrites the agents' prompts to
make the whole pipeline more accurate, not just each agent in
isolation.

한국어 요약은 [README-KR.md](README-KR.md)를 참고하세요.

**Live demo:** <https://maspo-demo.onrender.com/> (free tier — first
load after inactivity can take 30-50s)

## Overview

- **5-agent Hierarchical MAS** (MASPO paper Appendix D): a Problem
  Analyzer breaks the question down in detail, feeding 3 parallel
  specialists (algebra / arithmetic / sanity-check), which an
  Aggregator reconciles into the final answer.
- **MASPO-lite optimizer**: an LLM-as-judge scores every agent's
  output, mines misalignment cases, and runs an evolutionary beam
  search that rewrites every agent's prompt to improve end-to-end
  accuracy.
- **20 hand-verified hard sample questions** used for both evaluation
  and optimization.
- **Live web demo** (FastAPI + Server-Sent Events) that streams every
  agent's output and lets you compare default vs. optimized prompts.

See [docs/features.md](docs/features.md) for the full feature list and
[docs/architecture.md](docs/architecture.md) for how the pieces fit
together.

## Quick start

```powershell
cd src
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# edit .env and paste a key from https://aistudio.google.com/apikey

..\.venv\Scripts\python.exe main.py solve "What is 17 * 24?"
```

Full setup, build, run commands, and troubleshooting:
[docs/build.md](docs/build.md) and [docs/run.md](docs/run.md).

## What's in each folder

| Folder | Contents |
| --- | --- |
| `src/` | All source code: `main.py` (CLI), `mas/` (the ADK agent pipeline + generic DAG topology engine), `maspo/` (the MASPO-lite optimizer), `webapp/` (FastAPI + SSE web demo), `data/questions.json` (sample questions), `requirements.txt`, `.env.example` |
| `presentation/` | Slides, as `.pptx` and `.pdf` |
| `docs/` | `features.md`, `architecture.md`, `build.md`, `run.md`, `references.md` |
| `execution_files/` | Not applicable — this ships as source + a hosted web service, see [docs/build.md](docs/build.md) |
| `others/` | (unused) |

Deployment config (`Dockerfile`, `render.yaml`) lives at the repo root
alongside these folders, since Render builds from the repo root.

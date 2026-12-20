<!-- ---
title: MASPO-lite
emoji: 🤖
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
--- -->

# MASPO-lite: a Google ADK multi-agent system with MASPO-style prompt optimization

A small multi-agent system built on [Google's Agent Development Kit
(ADK)](https://google.github.io/adk-docs/), paired with a scaled-down
re-implementation of **MASPO** (*Joint Prompt Optimization for
LLM-based Multi-Agent Systems*, ICML 2026, arXiv:2605.06623) that
automatically rewrites the agents' prompts to make them work better
*together*, not just individually.

**Live demo:** <https://maspo-demo.onrender.com/> (free hosting tier --
the first load after a period of inactivity can take 30-50s to wake up)

**Full step-by-step reproduction guide:** [README-EN.md](README-EN.md)
(English) / [README-KR.md](README-KR.md) (한국어)

## What's here

- **`mas/`** -- the multi-agent system, built from real ADK `Agent`
  nodes composed into a `SequentialAgent`/`ParallelAgent` graph: a
  Problem Analyzer breaks the question down in detail (flagging traps,
  constraints, and key relationships) and feeds that analysis into 3
  parallel specialists (algebra / arithmetic / sanity-check), which fan
  in to an `Aggregator` -- MASPO's Hierarchical MAS baseline (Appendix
  D). The graph shape is a generic DAG description (`mas/topology.py`,
  `mas/topologies.py`), not hardcoded, so the execution engine and
  optimizer both work over any topology.
- **`maspo/`** -- the MASPO-lite optimizer: `judge.py` (LLM-as-judge
  over Local Validity / Lookahead Potential / Global Alignment),
  `reward.py` (the joint reward + misalignment case mining, Eq. 5-6),
  `optimizer.py` (trace-guided candidate generation, Eq. 4),
  `search.py` (evolutionary beam search with coordinate-ascent
  scheduling and Beam Refresh, Algorithm 1), `sim.py` (a direct-Gemini
  re-simulation used internally by the optimizer).
- **`data/questions.json`** -- 20 hand-verified, deliberately hard
  multi-step word problems (combinatorics, conditional probability,
  algebraic identities, geometry, number theory, recurrences, rate/age
  puzzles, etc.) with gold answers.
- **`main.py`** -- the CLI (`solve` / `eval` / `optimize`).
- **`webapp/`** -- the FastAPI + SSE web demo.

All of the above now live under **`src/`** (see
[README-EN.md](README-EN.md) / [README-KR.md](README-KR.md) and
`docs/` for the full project-submission layout); `Dockerfile` and
`render.yaml` stay at the repo root since that's where Render builds
from.

<!-- See [How the pieces map onto the paper](#how-the-pieces-map-onto-the-paper)
below for the equation-level mapping, and
[What's simplified vs. the paper](#whats-simplified-vs-the-paper) for
what's cut for demo purposes. -->

## Reproduction guide

Full step-by-step setup, run commands, and troubleshooting now live in
[docs/build.md](docs/build.md) and [docs/run.md](docs/run.md) (part of
this repo's `src/` / `docs/` project layout). Short version:

```powershell
cd src
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# edit .env and paste a key from https://aistudio.google.com/apikey

..\.venv\Scripts\python.exe main.py solve "What is 17 * 24?"        # solve one question
..\.venv\Scripts\python.exe main.py eval --defaults-only            # baseline accuracy (20 questions)
..\.venv\Scripts\python.exe main.py optimize --rounds 1 --epochs 1 --batch-size 3  # run the optimizer
..\.venv\Scripts\python.exe main.py eval                            # optimized accuracy
..\.venv\Scripts\python.exe -m uvicorn webapp.server:app --reload --port 8000      # web demo
```

<!-- ## What's simplified vs. the paper

- No position-bias mitigation in the LLM judge (candidate is always
  shown as "A").
- Small defaults for beam size / rounds / epochs / batch size / sample
  pool, to keep a single `optimize` run within the free-tier daily
  quota.
- The optimizer/evaluator model is the same Gemini model as the MAS
  agents, not a larger "teacher" model.
- `eval`'s accuracy metric is strict string matching, not the paper's
  LLM-judge-based reward -- see the note in step 5 above. -->

<!-- ## How the pieces map onto the paper

| Paper concept | This repo |
| --- | --- |
| Agent graph `G`, prompts `P`, `o_i = f_i(p_i, q, C_i)` (Eq. 1) | `mas/topology.py`/`mas/topologies.py` (`Topology.agent_order`, `.predecessors`) + ADK's `output_key`/instruction-template state injection |
| Local Validity / Lookahead Potential / Global Alignment (Eq. 5) | `maspo/judge.py` + `maspo/reward.py` |
| Misalignment Case mining (Eq. 6) | `reward.evaluate_candidate` flags `local==1 and (lookahead==0 or global==0)` |
| Trace-guided generation with misalignment hard negatives (Eq. 4) | `maspo/optimizer.py::propose_candidates` |
| Cumulative beam score `J(p')` (Eq. 7) | `search._topk` over `(prompt, parent_score + reward)` |
| Beam Refresh / centered win-rate (Eq. 8) | `search.optimize`, Phase 1, run when `epoch > 0` |
| Coordinate-ascent topological scheduling | `search.optimize`'s outer loop over `topology.agent_order` | -->

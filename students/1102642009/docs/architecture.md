# Architecture

## Overview diagram

```
                        ┌─────────────────────┐
  Question  ───────────▶│   Problem Analyzer   │
                        │ (breaks down the     │
                        │  problem: objective, │
                        │  given quantities,    │
                        │  hidden traps, key    │
                        │  relationships)       │
                        └──────────┬───────────┘
                                   │ analyzer_output
                   ┌───────────────┼────────────────┐
                   ▼               ▼                ▼
          ┌────────────────┐┌────────────────┐┌──────────────────┐
          │ Algebra         ││ Arithmetic     ││ Sanity-Check      │
          │ Specialist      ││ Specialist     ││ Specialist        │
          └────────┬────────┘└───────┬────────┘└─────────┬─────────┘
                   │ specialist_algebra_output            │
                   │                 │ specialist_arithmetic_output
                   │                 │                 specialist_sanity_output
                   └────────┬────────┴────────┬──────────┘
                            ▼                 ▼
                       ┌─────────────────────────┐
                       │       Aggregator        │
                       │ (compares the 3 solu-   │
                       │  tions, confirms         │
                       │  consensus, emits        │
                       │  <answer>...</answer>)   │
                       └───────────┬─────────────┘
                                   ▼
                             Final answer
```

This is 5 real Google ADK `Agent` nodes, composed as
`SequentialAgent([analyzer, ParallelAgent([3 specialists]), aggregator])`.
It is MASPO's **Hierarchical MAS** baseline (paper Appendix D): one
layer of independent specialist agents, fanned out from and back into
single agents.

The graph shape itself is **not hardcoded** — it is a generic DAG
description (see [Module roles](#module-roles) below), so the same
execution engine and the same optimizer work over any topology you
define, not just this one.

## Data flow

1. **User question** comes in via the CLI (`main.py solve/eval`) or the
   web demo's `/api/solve/stream` endpoint.
2. Each agent's output is written into the ADK session's shared state
   under its own key (`<agent>_output`), and every downstream agent's
   prompt template reads its predecessors' keys as `{analyzer_output}`,
   `{specialist_algebra_output}`, etc. — this is ADK's built-in
   instruction/state templating, not custom plumbing.
3. The **Aggregator** is the only agent whose output is the pipeline's
   final answer, extracted from an `<answer>...</answer>` tag.
4. In the web demo, every agent's completion is pushed to the browser
   as a Server-Sent Event the moment it finishes, so the pipeline
   stages animate live instead of waiting for the whole run.
5. **Prompt source:** every agent's prompt text comes from
   `optimized_prompts.json` if that file exists at the repo root,
   otherwise from the built-in defaults in `mas/topologies.py`.

## Module roles

| Path | Role |
| --- | --- |
| `mas/topology.py` | Generic `Topology` DAG description: `agent_order`, `predecessors`, `parallel_groups`, `final_agent`, plus helpers (`successors()`, `downstream_of()`, `required_placeholders()`). Also owns loading/saving `optimized_prompts.json`. |
| `mas/topologies.py` | `HIERARCHICAL`, the concrete 5-agent topology instance for this demo (agent roles, icons, descriptions, and the built-in default prompt text for each agent). |
| `mas/pipeline.py` | Builds a real ADK agent graph (`SequentialAgent` of `ParallelAgent` layers) from a `Topology`, and runs it (`run_pipeline` for the CLI, `run_pipeline_stream` for the SSE web demo). |
| `maspo/judge.py` | LLM-as-judge pairwise comparisons (Local Validity / Lookahead Potential / Global Alignment, paper Sec. 3.2 / Appendix B). |
| `maspo/reward.py` | The joint reward and misalignment-case mining (paper Eqs. 5–6), generalized over any `Topology`. |
| `maspo/optimizer.py` | Trace-guided candidate-prompt generation (paper Eq. 4, Appendix A meta-optimizer prompt), preferring mined misalignment cases as hard negatives. |
| `maspo/search.py` | The evolutionary beam search driver (Algorithm 1): coordinate-ascent scheduling over agents, cumulative beam scoring (Eq. 7), epoch-boundary Beam Refresh (Eq. 8). |
| `maspo/sim.py` | A lightweight direct-Gemini re-simulation of the pipeline (not through ADK), used internally so the optimizer can re-run many candidate prompts per search round cheaply. |
| `maspo/llm.py` | Thin async Gemini client (`google-genai`) used by the judge and optimizer for their direct, non-ADK calls. |
| `retry_utils.py` | Shared per-minute throttle + exponential backoff/retry for the Gemini free tier, used by both the ADK-driven MAS and the direct `maspo/llm.py` calls. |
| `main.py` | CLI entrypoint: `solve` (one question), `eval` (accuracy over the question pool), `optimize` (run the beam search and write `optimized_prompts.json`). |
| `webapp/server.py` | FastAPI app: serves the demo page and exposes `/api/topology`, `/api/prompts`, `/api/questions`, `/api/solve/stream` (SSE). |
| `webapp/static/index.html` | The single-page demo UI: renders the agent flow graph, streams live agent output into cards, and lets you compare default vs. optimized prompts. |

## Agent ↔ LLM call flow

- **MAS agents** (Analyzer, 3 specialists, Aggregator) run as real
  Google ADK `Agent` instances inside an ADK `InMemoryRunner` —
  ADK itself handles the Gemini call, streaming, and session-state
  injection for these.
- **Optimizer-internal calls** (the judge's pairwise comparisons, the
  optimizer's candidate-prompt proposals, and `sim.py`'s
  re-simulation) go **directly** to Gemini through `google-genai`
  (`maspo/llm.py`), bypassing ADK, since they are plain single-turn
  calls made many times per search round and don't need ADK's
  session/tool machinery.
- Both paths share the same rate-limit throttle/retry layer
  (`retry_utils.py`) so a long `eval`/`optimize` run doesn't trip the
  Gemini free tier's per-minute cap.

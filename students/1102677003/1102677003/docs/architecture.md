# Architecture

![Architecture](images/architecture.png)

## Overview

The system has two layers that share one implementation of the agents:

1. **`copilot.py`** - the three agents and the refinement loop as plain Python, driven by an `LLMBackend`. The experiment runner uses this layer because its control flow is deterministic and easy to ablate.
2. **`agent.py`** - the same agents wired as a Google ADK 2.0 `Workflow` graph (`root_agent`) for `adk web`, with a human-in-the-loop node.

```
START -> start -> interpret -> clarify -> generate -> evaluate --DONE--> finish
                                 (HITL)       ^            |
                                              +--REVISE----+   back-edge, capped at max_rounds
```

## Modules

| File | Role |
| --- | --- |
| `config.py` | Models, threshold, round cap, stop-rule parameters, optional prices (all from environment variables) |
| `schemas.py` | Pydantic models passed between agents: `InterpreterReport`, `GenerationPlan`, `Evaluation` |
| `prompts.py` | System prompts for the three agents, written from the paper's descriptions |
| `llm.py` | `LLMBackend` interface; `GeminiBackend` (google-genai) for structured text, image generation and image editing; `Usage` cost counters |
| `copilot.py` | `T2ICopilot`: `interpret`, `apply_answers`, `plan`, `execute`, `evaluate`, `run(prompt, condition)` |
| `agent.py` | ADK 2.0 graph: function nodes, `RequestInput` clarification, `Event(route=...)` routing, back-edge |
| `data.py` | Loads DrawBench / GenAI-Bench prompt files; stratified sampling |
| `run_experiments.py` | Prompts x conditions -> images + `records.jsonl` (resumable) |
| `score_vqascore.py` | Adds VQAScore to each record (GPU) |
| `analyze.py` | Summary table, relative gain with bootstrap CI, figures |
| `tests/` | Offline tests with a scripted fake backend |

## How agents, tools and model calls connect

| Step | Agent | Model call | Output |
| --- | --- | --- | --- |
| 1 | Input Interpreter | Gemini text model, JSON schema `InterpreterReport` | Subjects, attributes, relations, ambiguities, refined prompt |
| 2 | (optional) User | `RequestInput` in ADK, or `cli_human` in experiments | Answers folded into the refined prompt |
| 3 | Generation Engine | Round 1: none (generate from refined prompt). Later rounds: Gemini text model, schema `GenerationPlan` | `generate` or `edit` plus prompt |
| 4 | Image tools | Gemini image model: text-to-image, or image + instruction for editing | PNG image |
| 5 | Quality Evaluator | Gemini vision model with the image, schema `Evaluation` | Alignment, aesthetics, missing elements, suggestions |
| 6 | Loop control | none (code) | Stop if overall score >= threshold and main subject present, or round cap, or (C6) gain not worth cost |

## Data flow

- In the experiments, images stay in memory during a run and are written to `runs/<set>/<condition>/<id>.png`; the run record (rounds, scores, actions, token use) goes to `records.jsonl`.
- In the ADK graph, images are written to `runs/adk/<session>/roundN_<action>.png` and only their paths travel through events and state.
- The returned image is the **best-scoring round**, not necessarily the last one.

## Differences from the original paper

| Paper | This re-implementation | Why |
| --- | --- | --- |
| GPT-4o-mini controller | Gemini Flash (`gemini-3.5-flash-lite`) | Course uses Gemini / ADK |
| FLUX.1-dev generation, PowerPaint editing | Gemini image model for both | One API; no GPU needed for generation |
| Grounding-SAM2 segmentation, drawing canvas | Not used; editing is instruction-based | Gemini editing takes an instruction directly |
| Custom orchestration | ADK 2.0 `Workflow` graph | Course framework; tests framework independence |
| Threshold value not restated here | 8.0 on a 0-10 scale (configurable) | Our choice; reported in the paper |

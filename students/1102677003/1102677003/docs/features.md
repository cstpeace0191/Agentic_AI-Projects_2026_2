# Features

## Problem

Text-to-image models are sensitive to how a prompt is phrased. Users often rewrite prompts many times without feedback, and short prompts can be ambiguous ("a Mustang" may be a horse or a car). T2I-Copilot (ICCV 2025) addresses this with three cooperating agents and no extra training. This project tests whether its claimed gains hold when the system is rebuilt in a different agent framework (Google ADK 2.0) with different models (Gemini).

## Main features

| Feature | What it does | Where |
| --- | --- | --- |
| Input Interpreter | Lists subjects, attributes, relations, style; finds ambiguities; writes a refined prompt as structured JSON | `copilot.py: interpret` |
| Human-in-the-loop clarification | Pauses the ADK graph with `RequestInput` and asks the user to resolve ambiguities | `agent.py: clarify` |
| Generation Engine | Chooses "generate" (new image) or "edit" (fix the previous image) and writes the model input | `copilot.py: plan, execute` |
| Quality Evaluator | Scores alignment and aesthetics (0-10), lists missing elements and fixes | `copilot.py: evaluate` |
| Refinement loop | Regenerates or edits until the score passes the threshold or 3 rounds are used; returns the best round | `copilot.py: run`; `agent.py` back-edge |
| Cost-aware stop rule (extension) | Accepts another round only if the score gain exceeds the judge's noise and pays for the added tokens | `copilot.py: run` (C6) |
| Experiment runner | Runs prompt sets under conditions C0-C6, saves images and one JSON record per run, resumable | `run_experiments.py` |
| Cost accounting | Tokens, model calls, latency per image; optional dollar estimate from configured prices | `llm.py: Usage` |
| Scoring and analysis | VQAScore (paper metric), relative gain vs. direct generation with 95% bootstrap CI, figures | `score_vqascore.py`, `analyze.py` |

## Conditions

| ID | Name | Description |
| --- | --- | --- |
| C0 | direct | Raw prompt to the image model (baseline) |
| C1 | full | Full re-implementation, automatic mode |
| C2 | no_interp | Without the Input Interpreter |
| C3 | no_loop | Single pass, no evaluator |
| C4 | no_edit | Regenerate only, never edit |
| C5 | hitl | Ambiguities answered by a person |
| C6 | cost_aware | Cost-aware stop rule instead of a fixed threshold |

## Usage scenarios

1. **Interactive demo** (`adk web`): type "a Mustang in the desert at sunset"; the agent asks whether you mean the horse or the car, generates, scores, and fixes missing details over up to three rounds.
2. **Reproduction experiment**: run DrawBench and a GenAI-Bench subset under C0-C6, score with VQAScore, and produce the paper's tables.
3. **Cost study**: compare C1 and C6 on quality per token.

Images from the live `adk web` demo are in `others/samples/` (see `docs/run.md` for how to reproduce them).

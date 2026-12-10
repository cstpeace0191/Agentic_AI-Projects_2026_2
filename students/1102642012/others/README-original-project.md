# MASS on Google ADK

Re-implementation of **MASS – Multi-Agent Design: Optimizing Agents with Better Prompts and Topologies** (arXiv:2502.02533)
on Google ADK, with a localhost demo. Scenario: *customer feedback → prioritized product improvement brief*.

```
src/mass/                 core library (scenario-agnostic)
  config.py               Config (search-space point), DIMS, hyper-parameters
  prompts.py              default role instructions (the a_i)
  llm/                    Runtime (ADK Runner, retry, budget, tokens), MockLlm(BaseLlm) for offline runs
  blocks/                 build_workflow(): Config -> ADK Sequential/Parallel/LlmAgent tree + UI graph
  tools/                  deterministic feedback analysis + ToolAgent (paper's Tool-use / Execute block)
  memory/                 EvalCache (persistent E() cache) + RunMemory (history, warm-start prompts)
  verification/           Judge (E metric, schema-validated) + verify_brief (format + groundedness)
  optimization/           Evaluator, PromptOptimizer (O_D), influence/softmax pruning, budgeted topology sampling
  search.py               MassSearch: 1PO -> 2TO -> 3PO orchestration
  telemetry.py            per-stage time / calls / tokens
demo/                     3-tab walkthrough of the paper's 3 stages (one scenario)
  server.py               FastAPI; every button = one costed batch of requests, state saved in demo/.state/<mode>.json
  data/scenario.py        scenario data (feedback lines + gold issues)
  static/                 index.html + app.js: tab 1 prompt optimization, tab 2 topology design, tab 3 workflow prompt tuning
tests/                    pytest (8 tests, mock LLM, no API needed)
PLAN.md                   paper summary, ADK mapping, deviations
```

## Run
```
./run.sh              # http://localhost:8000   (.env: API_KEY=<gemini key>; optional MODEL=..., LLM_DAILY_LIMIT=...)
.venv/bin/python -m pytest -q tests
```
Mock mode is free (the real ADK tree runs, text generation is simulated by a content-aware mock). Gemini mode shows the
request cost before each click (stage 1: 2 then 3 per round; stage 2: agents+1 per topology; stage 3: agents+2 per prompt),
refuses a step that would exceed `LLM_DAILY_LIMIT`, and never retries 429s.

## Beyond the paper's minimum
Tool block (deterministic evidence table) as a 5th search dimension · persistent eval cache · warm-start from past runs ·
output verifier (format + hallucination check) · call budget cap · telemetry · tests.

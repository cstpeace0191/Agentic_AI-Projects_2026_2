# Software architecture

## Overall diagram

```mermaid
flowchart LR
  UI["Browser UI<br/>demo/static (3 tabs)"] -- "POST /api/stage1|2|3/...<br/>NDJSON stream" --> API["FastAPI<br/>demo/server.py"]
  API --> ST[("State files<br/>demo/.state/mock|live.json")]
  API --> B["blocks/builder.py<br/>Config -> ADK agent tree"]
  B --> RT["llm/runtime.py<br/>Runtime + Gate (throttle, budget)"]
  RT -- mock --> M["MockLlm + mock_rich<br/>(content-aware simulator)"]
  RT -- live --> L["OpenAICompatLlm (OpenCode Go)<br/>or ThrottledGemini"]
  API --> J["Judge (LLM) / Proposer (LLM)"]
  J --> RT
  B --> T["tools/ ToolAgent<br/>(Python, no LLM)"]
```

## Modules and files

All paths are under `src/`.

| Path | Role |
|---|---|
| `mass/config.py` | The search space: `Config(summarize, tools, reflect, debate, aggregate)`, agent counts, canonical ids, request-cost helpers; provider selection (`PROVIDER`, `DEFAULT_MODEL`, `live_key()`). |
| `mass/prompts.py` | Default instruction of every role (summarizer, predictor, critic, refiner, debator, aggregator). |
| `mass/blocks/builder.py` | `build_workflow(cfg, prompts, model, ...)` turns a `Config` into a **real ADK tree** (`LlmAgent`, `SequentialAgent`, `ParallelAgent`) and returns the UI graph. Block order is fixed: Summarize, Tools, Predict, Reflect, Debate, Aggregate. |
| `mass/blocks/graph.py` | Layered node/edge description of the workflow (flow, chain, cross edges) used to draw the SVG. |
| `mass/tools/` | `feedback_tools.py`: deterministic keyword analysis (category, polarity, severity table). `tool_agent.py`: ADK custom agent that writes it to session state; costs no LLM request. |
| `mass/llm/runtime.py` | The single choke point for LLM calls: ADK `Runner`, fresh session per run, `Gate` (min interval between requests, hard request budget), `OpenAICompatLlm` (OpenCode Go), `ThrottledGemini`, token counters. |
| `mass/llm/mock.py`, `mock_rich.py` | Offline model. `mock_rich` simulates agent behaviour on the demo scenario (limited attention, duplicate merging, tool evidence, reflection, consensus). |
| `mass/verification/` | `judge.py` (gold-issue judge, schema-validated), `verifier.py` (format and groundedness checks). |
| `mass/optimization/`, `mass/search.py` | The automatic 3-stage MASS procedure (influence, pruned topology sampling, prompt optimizer) used by the library and its tests; `search.py` also contains a *lite* mode of about 11 requests. |
| `mass/memory/` | Evaluation cache and run history for the automatic search. |
| `demo/server.py` | FastAPI app of the interactive demo: step endpoints, job streaming, persistent state, request accounting. |
| `demo/data/scenario.py` | Scenario: 14 feedback lines and 8 gold issues (tagged `[kw: ...]` for the mock judge). |
| `demo/static/` | `index.html`, `app.js`, `styles.css`: three tabs, SVG workflow drawing, round cards, saved-prompt store. |
| `tests/test_core.py` | 8 offline tests (tree/graph consistency, ids, pruning, cache, tools, format checks). |

## Flow between agents

The agent tree of one design is built from the selected blocks. Example `Summarize → Tools → Predict×3 → Reflect → Debate → Aggregate`:

```mermaid
flowchart LR
  I([feedback]) --> S[Summarizer] --> T[Tools<br/>no LLM] --> P1[Predictor 1] & P2[Predictor 2] & P3[Predictor 3]
  P1 --> C1[Critic] --> R1[Refiner] --> D1[Debator 1]
  P2 --> C2[Critic] --> R2[Refiner] --> D2[Debator 2]
  P3 --> C3[Critic] --> R3[Refiner] --> D3[Debator 3]
  D1 & D2 & D3 --> A[Aggregator] --> O([brief])
```

Agents communicate through **ADK session state** (`context`, `evidence`, `a0_i`, `crit_r_i`, `ref_r_i`, `deb_r_i`, `brief`). Each agent's instruction is a callable `InstructionProvider`, so braces in evolved prompts are never treated as state templates. Debate and aggregation agents read **all** other agents' answers.

## One demo step = tool and LLM calls

```mermaid
sequenceDiagram
  participant UI
  participant API as server.py
  participant RT as Runtime/Gate
  participant LLM
  UI->>API: POST /api/stage1/step
  API->>RT: propose(prompt)        (request 1)
  RT->>LLM: proposer instruction
  LLM-->>API: new prompt
  API->>RT: run workflow           (request 2..n)
  RT->>LLM: agent instructions
  LLM-->>API: brief
  API->>RT: judge(brief)           (last request)
  LLM-->>API: JSON {covered, prioritized, specific}
  API-->>UI: stream each call, then result (accept/reject)
  API->>API: save state file
```

| Stage | Requests per click |
|---|---|
| 1 | baseline 2 (run + judge); each round 3 (propose + run + judge) |
| 2 | LLM agents of the design + 1 judge (Tools agent costs 0) |
| 3 | 1 propose + LLM agents of the workflow + 1 judge |

## Data flow

1. `scenario.py` provides the feedback text and gold issues.
2. Stage 1 writes the best Predictor prompt into `state["prompts"]` (`prompts.predictor`) and keeps every version.
3. Stage 2 runs designs with a snapshot of `state["prompts"]`; every candidate (graph, brief, judge detail, prompts) is stored; *Select* copies one into `state["s3"]`.
4. Stage 3 mutates only `state["s3"]["prompts"]` and the current score/brief.
5. After each job the state is written atomically to `demo/.state/<mode>.json`; usage per model and day is stored in the same file.

## Mapping to the paper

| Paper (MASS) | This project |
|---|---|
| Building blocks: Aggregate, Reflect, Debate, Summarize, Tool-use | the five toggles of tab 2 |
| Stage 1: block-level prompt optimization | tab 1 (propose, run, judge, accept) |
| Incremental influence, softmax pruning | `mass/optimization/influence.py`, influence column of tab 2 |
| Stage 2: topology optimization under an agent budget | tab 2 and `mass/optimization/topology.py` (budget 10 agents) |
| Stage 3: workflow-level prompt optimization | tab 3 |

Deviations: propose-and-select instead of MIPRO; 1 validation item; 1 run per design; the Tool block is a Python analyzer; Stage 2 in the UI is human-guided (the automatic sampler is in the library).

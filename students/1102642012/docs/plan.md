# Re-implementing MASS (arXiv:2502.02533) with Google ADK

Paper: *Multi-Agent Design: Optimizing Agents with Better Prompts and Topologies* (Zhou et al., Google; ICLR 2026).
Key claim: good multi-agent systems need (a) well-prompted individual agents and (b) a *pruned* topology search space.

## 1. The paper in one page
| Stage | What | Paper details |
|---|---|---|
| Blocks | Aggregate, Reflect, Debate, Summarize, Tool-use | built from predictor/aggregator/reflector/debator agents |
| 1PO | Optimize a0, then each block a_i given a0* | MIPRO: ≤3 demos, 10 instr. candidates, 10 rounds |
| Influence | I_a = E(a_i*) / E(a0*); p_a = softmax(I_a, t=0.05) | dimension kept if u < p_a, u~U(0,1) |
| 2TO | rejection-sample N=10 topologies with ≤B agents, eval on val set, argmax | order fixed: summarize→reflect→debate→aggregate |
| 3PO | prompt-optimize the whole winning workflow | ~+2% |

## 2. Scenario chosen
**Customer feedback → prioritized product improvement brief.** Every output has measurable gold issues
(`data.py`: 3 validation batches + 1 held-out test batch), so E(·) is computable with an LLM judge
(60% gold-issue coverage, 20% prioritization, 20% specificity).

## 3. Mapping to Google ADK
| Paper concept | ADK construct (`src/mass/blocks/builder.py`) |
|---|---|
| Agent / role prompt | `LlmAgent` with callable `instruction` (InstructionProvider → braces in evolved prompts are safe), `output_key` |
| Parallel predictors / debators | `ParallelAgent` |
| Reflect chain, whole workflow | `SequentialAgent` (critic → refiner), root `SequentialAgent` |
| Message passing between agents | session `state` keys (`a0_i`, `crit_r_i`, `ref_r_i`, `deb_r_i`, `brief`) |
| Search space point | `Config(summarize, reflect, debate, aggregate)` → `build_workflow()` returns agent tree **and** the graph shown in the UI |
| Evaluate E(W) | `Runner.run_async` on fresh `InMemorySessionService` session + judge `LlmAgent` |
| Prompt optimizer O_D | proposer `LlmAgent` writes candidate instruction; keep best on validation set |
| Offline mode | `MockLlm(BaseLlm)` — the same ADK tree runs without API |

## 4. Code layout
See README.md. Core library in `src/mass/`, demo in `demo/`, tests in `tests/`.
Added beyond the paper: Tool block (`src/mass/tools`), eval cache + run memory (`memory/`), verifier (`verification/`), call budget + telemetry.

## 4b. Implementation steps (all done)
1. `data.py` – scenario data. 2. `src/mass/blocks/builder.py` – blocks, builder, judge, 1PO / influence / 2TO / 3PO.
3. `mock_llm.py` – offline model. 4. `server.py` – FastAPI, streams NDJSON events per stage.
5. `static/` – UI: stepper, live ADK graph per candidate, influence bars, prompt diffs, baseline-vs-MASS answer.

## 5. Deviations from the paper (be explicit in the report)
- Prompt optimizer is instruction-only propose-and-select (2 candidates/role), not MIPRO (no demos, no Bayesian search).
- Val set 2–3 items, 1 run per topology (paper: 50–100 items, 3 runs) → noisy scores.
- N = 3–5 topologies (paper 10) + the optimized single agent as a reference candidate.
- Inclusion prob = softmax / max(softmax), floored at 0.35, because with few samples exact pruning leaves 1 dimension.
- Tool block is a deterministic Python analyzer (no code execution / test cases); reflect applied per parallel chain; width fixed to 3 when debate/aggregate is on.
- 3PO tunes at most 2 roles, greedily, accepted only if val score improves.

## 6. Run
`./run.sh` → http://localhost:8000. Key in `.env` as `API_KEY` (mapped to `GOOGLE_API_KEY`); optional `MODEL` (default `gemini-3.5-flash`).
Pick "Mock LLM" to demo without quota; "Gemini" makes ~150–350 calls.

# WorkMem: relationship-aware memory for a work assistant

WorkMem learns **what is worth remembering for each work relationship** (manager, direct report, client).
A natural-language policy decides what gets written to memory, your Keep / Drop feedback rewrites that
policy, and answers use only the memories of the relationship you are working in.

Inspired by *AdaMem: Adaptive User-Centric Memory for Long-Horizon Dialogue Agents*
([arXiv 2603.16496](https://arxiv.org/abs/2603.16496)). AdaMem adapts how memory is **read** to each question;
WorkMem adapts what memory **writes** to each relationship.

## The flow

| Step | What happens | Code |
|---|---|---|
| 1. Message | A message arrives in a scope (manager / report / client). | `app.py`, `cli.py` |
| 2. Write control | The extractor reads the scope's active policy and the last 5 dropped memories, then returns facts to **save** and facts to **filter** (with a reason). | `engine.run_write` |
| 3. Review | You mark stored memories **Keep** or **Drop**. | `store.record_feedback` |
| 4. Learn | The policy updater turns all feedback for that scope into a new policy version; old versions are kept. | `engine.learn_policy` |
| Use | The same request is answered with all memories vs only the scope's memories. | `engine.downstream_compare` |
| Measure | Uniform v0 policy vs learned policies on 9 held-out turns (target kept, distractor dropped, memories stored). | `bench.run_benchmark` |

## Run

```bash
pip install -r requirements.txt
cp .env.example .env              # put your NVIDIA API key in .env
python main.py                    # web app; or: python main.py cli | python main.py bench
```

`streamlit run app.py` also works; then paste the key in the sidebar.

Terminal tools (read `NVIDIA_API_KEY`, optional `NVIDIA_MODEL`):

```bash
export NVIDIA_API_KEY=nvapi-...
python cli.py          # chat / keep / drop / learn / inspect / reset
python eval_bench.py   # runs the benchmark; the app's Benchmark tab shows the same saved run
```

## App layout

- **Sidebar**: model settings, store totals, reset, references.
- **Scope pills** at the top switch the relationship; KPI cards and the 4-step tracker follow the scope.
- **Workflow**: send a message, see the write trace (saved vs filtered + reason), review memories, rewrite the policy and see a word-level diff.
- **Memory store**: outcome of every candidate fact by scope, write selectivity, memory growth, filterable records table.
- **Policies**: current policy per scope and version history with a diff between any two versions.
- **Downstream test**: unscoped vs scoped answers for a real work task.
- **Benchmark**: saved results with KPI deltas, chart and per-turn table.

## Files

```
app.py          Streamlit UI
ui.py           CSS, logo and small HTML components
charts.py       Plotly figures
engine.py       pipeline shared by app and CLI
bench.py        benchmark data and runner
store.py        JSON state (data/state.json)
prompts.py      all LLM prompts
llm.py          NVIDIA NIM client (OpenAI-compatible)
cli.py          terminal client
eval_bench.py   terminal benchmark
.streamlit/config.toml   theme (mauve sidebar, Poppins, plum accent)
```

Older `state.json` files are upgraded automatically when loaded.

# Features

## The problem this solves

Multi-agent LLM systems are usually built by hand-tuning each agent's
prompt in isolation. That optimizes each agent locally but can hurt the
*pipeline as a whole* — e.g. an agent's output might look fine on its
own, but phrase things in a way downstream agents misread. **MASPO**
(*Joint Prompt Optimization for LLM-based Multi-Agent Systems*, ICML
2026) proposes optimizing every agent's prompt *jointly*, using a
reward that looks at local correctness, how well an output sets up the
*next* agent, and whether the whole pipeline still reaches the right
final answer.

This project is a small, self-contained demo of that idea:

1. A real multi-agent system (Google ADK) that solves hard, multi-step
   math word problems.
2. A scaled-down re-implementation of MASPO's optimizer
   ("MASPO-lite") that automatically rewrites all 5 agents' prompts to
   improve the pipeline's end-to-end accuracy.
3. A web demo that lets you watch the pipeline run live, agent by
   agent, and compare the default vs. optimized prompt for every
   agent.

## Main features

- **5-agent Hierarchical MAS pipeline** (MASPO paper Appendix D): a
  Problem Analyzer produces a detailed structured breakdown of the
  question (objective, given quantities, hidden traps/edge cases, key
  relationships), which feeds 3 parallel specialist agents (algebra /
  arithmetic / sanity-check), whose outputs an Aggregator reconciles
  into one final, verified answer.
- **MASPO-lite prompt optimizer**: an LLM-as-judge scores every
  agent's output on Local Validity, Lookahead Potential, and Global
  Alignment; misalignment cases (locally-fine-but-globally-wrong
  outputs) are mined as hard negatives; an evolutionary beam search
  with coordinate-ascent scheduling rewrites each agent's prompt in
  turn to improve the joint reward.
- **CLI** (`main.py`):
  - `solve "<question>"` — run the pipeline on one question and print
    every agent's output plus the final answer.
  - `eval` — run the full 20-question pool and report accuracy, with
    or without the optimized prompts (`--defaults-only`).
  - `optimize` — run the MASPO-lite search and write
    `optimized_prompts.json`.
- **20 hand-verified, deliberately hard sample questions**
  (`data/questions.json`) spanning combinatorics, probability
  (Bayes'/conditional), algebraic identities, geometry (Heron's
  formula), number theory (trailing zeros, modular arithmetic),
  recurrences, and classic age/work/rate puzzles — chosen to be hard
  enough that prompt quality visibly matters.
- **Live web demo** (FastAPI + Server-Sent Events): pick or type a
  question, watch the agent flow graph animate stage-by-stage as each
  agent finishes, see every agent's full output in its own card, and
  (once `optimized_prompts.json` exists) expand "Compare default vs.
  optimized prompts" to see every agent's two prompt versions side by
  side.
- **Generic topology engine**: the agent graph is described as data (a
  DAG of agent names, predecessors, and parallel groups), not
  hardcoded — the same execution engine and optimizer work over any
  topology you plug in.

## Usage scenarios

- **Reproduce the paper's core claim at small scale**: run `eval
  --defaults-only`, then `optimize`, then `eval` again, and see the
  accuracy change on the same 20-question pool.
- **Inspect what the optimizer actually learned**: open the web demo
  and compare default vs. optimized prompt text per agent, rather than
  just trusting an accuracy number.
- **Try your own hard questions**: type any question into the web demo
  or pass it to `main.py solve` and watch all 5 agents' reasoning.

See [run.md](run.md) for exact commands and [architecture.md](architecture.md)
for how the pieces fit together.

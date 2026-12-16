# Run

All commands from `src/` with the virtual environment active. `execution_files/run_all.sh`
(or `run_all.ps1`) runs steps 1-5 in order.

## 1. Pipeline check without the API (must be 100%)

```bash
python -m gst.run_eval --backend mock-gold --n 40 --rpm 0 --out results_mock
python -m gst.report --results results_mock
```

The mock backend answers from the answer key. Anything below 100% means a data or checker
problem, not a model problem. This also writes `data/subset_n40_seed42.json`, the fixed list of
280 cases used by the full run.

## 2. Pilot with Gemini (5 cases per category)

```bash
python -m gst.run_eval --backend adk --n 5 --subset-file data/subset_pilot.json --out results_pilot
python -m gst.report --results results_pilot
```

Open `results_pilot/*.jsonl` and read a few `final_reply` fields: the model should end with a
`<function>[...]</function>` block, and the template condition should show the 7 steps.

## 3. Main run (n = 20, reported in the README)

```bash
bash ../execution_files/run_n20.sh      # or, in tmux: tmux new -s n20 'bash execution_files/run_n20.sh'
```

The script runs

```bash
python -m gst.run_eval --backend adk --subset-file data/subset_n20.json --n 20 \
    --conditions none cot template template_reval --rpm 12 --out results_n20
python -m gst.report --results results_n20
```

* `data/subset_n20.json` = the first 20 ids of each category in `data/subset_n40_seed42.json`
  (140 cases per condition).
* 4 conditions: `none`, `cot`, `template`, `template_reval`. The ablation `none_reval` is
  implemented but was **not run**: the free tier allows 500 requests per day per model, which is not
  enough for the planned 280 cases × 5 conditions.
* The script waits until 08:05 UTC (free quota resets at midnight Pacific), retries every 10 minutes
  until every condition has 140 cases or it is 12:00 UTC, then writes the report.
* Resumable: finished cases are skipped, so already-finished `none` / `cot` records can be reused.

Outputs in `results_n20/`: `summary.md` (all tables), `accuracy_strict.csv`,
`accuracy_lenient.csv`, `errors.csv`, `cost.csv`, `mcnemar.csv`, `examples.md`. A copy is in
`others/results_n20/`; the analysis is in `docs/results.md`.

## 3b. Full run (n = 40, 5 conditions; needs a paid quota)

```bash
python -m gst.run_eval --backend adk --n 40 --out results
python -m gst.report --results results
```

280 cases × 5 conditions = 1,400 model calls plus one per validator retry. This run was started
but not finished (quota), so it is not reported.

## 4. Live demo

```bash
adk web agents          # open the URL, pick demo_agent in the agent list
```

The `lookup_order` docstring only says "the customer's order id"; the `ORD-XXXX` format exists only
in the validator's contract (`TOOL_SPECS` in `agents/demo_agent/tools.py`). So the model usually
calls with the number the customer typed, and the validator has something real to catch.

Suggested questions:

| Question | What it shows |
|---|---|
| `Where is my order 1042? Also list the items.` | Main scenario. In the Events tab, click the **first `lookup_order` result**: it is `rejected_by_validator` (pattern `ORD-\d{4}`, got `"1042"`) with the problems and a hint. The model then calls again with `ORD-1042` and `include_items=True`. |
| `What is 17% of 2,350?` | Simple call, value conversion to an expression |
| `What is your return policy?` | Tool selection among three tools |
| `Who won the World Cup in 2022?` | No tool fits: answer without calling |

With `REASONING_MODE=template` the reply before each call shows one line per step (Step 1 … Step 7)
with the concrete decision for this request. Switch behaviour in `src/.env` and restart `adk web`:
`REASONING_MODE=none|cot|template`, `REVALIDATE=0|1`. Record a short video as a backup in case the
network or quota fails.

## Known issues

* **Hugging Face blocked / no internet for data**: nothing to do. The BFCL cases are bundled in
  `src/data/bfcl_subset/` and used automatically when `data/bfcl/` is missing. Offline steps that
  need neither the network nor an API key: `python -m pytest -q`, the mock-gold check
  (`python -m gst.run_eval --backend mock-gold --subset-file data/subset_n20.json --n 20 --rpm 0 --out results_mock`,
  must be 100%), `python -m gst.validator_audit`, and re-creating the reported tables from the
  submitted records: `python -m gst.report --results ../others/results_n20`. Only runs with
  `--backend adk` need network access to the Gemini API and a `GOOGLE_API_KEY`.

* **Free-tier quota**: 500 requests per day per model on the Gemini free tier; the quota resets at
  00:00 Pacific time. A 429 `RESOURCE_EXHAUSTED` error means the daily quota is used up; finished
  cases are kept, so run the same command again after the reset. This is why the reported run uses
  20 cases per category (`run_n20.sh`).
* **`thinking_level` not supported** by some `google-genai` versions: set `THINKING_LEVEL=` (empty)
  and `THINKING_BUDGET=0` in `src/.env`.
* **Strict parser and `<function>` in the reasoning**: if the model mentions the `<function>` tag
  inside its reasoning, the strict reader can misread the answer and report `parse_error` even
  though the final block is correct; the lenient reading scores it correctly. See
  [results.md](results.md) (case `parallel_7`).

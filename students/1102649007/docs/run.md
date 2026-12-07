# How to run

**Course:** Agentic AI (Prof. 정선태), Soongsil University, Fall 2026
**Student:** Nguyen The Quy (1102649007)
**Date:** 2026-12-02

## Contents

1. [Environment variables](#1-environment-variables)
2. [The live demo](#2-the-live-demo)
3. [Runs that use no model calls](#3-runs-that-use-no-model-calls)
4. [A real experiment run](#4-a-real-experiment-run)
5. [The files in execution_files/](#5-the-files-in-execution_files)
6. [Known issues](#6-known-issues)

All commands run from `src/`, after the setup in [build.md](build.md).

## 1. Environment variables

Set these in the shell or in `src/.env`. Only the names are listed here; see `src/.env.example`.

| Name | Needed for | Meaning |
|---|---|---|
| `GOOGLE_API_KEY` | demo and real runs | Free Google AI Studio API key |
| `GOOGLE_API_KEY_2` | optional | Second key, used after the first reaches its daily cap |
| `PAS_MODEL` | optional | Model for the demo agent; default `gemini-3.5-flash-lite` |

## 2. The live demo

The demo runs the agent on one question in the ADK web interface. It costs one or two model calls and takes about 10 seconds.

```bash
cd src
./start_demo.sh             # options: --key2, --port N, --no-check, --no-browser
```

The script is `src/start_demo.sh`. From any other folder, `execution_files/run_demo.sh` does the same and passes the options on.

The launcher checks the key and the network without spending quota. It then starts the web interface on the demo agent and opens the browser. It also prints a question to paste:

**Input:** "Mike bought 5 face masks while Johnny bought 2 more than thrice as many as Mike. How many face masks did Johnny buy?"

**Output:** the chat shows the model's plan and solution, then "Final answer: 17.0 (answer read via second_call)". The Events tab shows each workflow step with its input and output. The Graph tab draws the workflow.

Without the launcher, `.venv/bin/adk web ps_agent` does the same, with the key from `src/.env`.

## 3. Runs that use no model calls

| Command | What it shows |
|---|---|
| `.venv/bin/python run_experiment.py --fake --dataset gsm8k --trigger 201 --n 3` | The whole batch pipeline on a fake model |
| `.venv/bin/python dryrun_fake.py` | The exact text each model call would receive |
| `.venv/bin/python step1_check_scorer.py` | The scorer re-marks the authors' released answers; report in `results/step1_scorer_check.json` |
| `.venv/bin/python summarize.py` | Accuracy, cost and McNemar tests for every saved run |

Example output of the summary, first block:

```
== gemini-3.5-flash-lite | aqua | thinking minimal | main
trigger                     n  acc % fb acc % 2nd call %  calls/q  tokens/q    s/q >256 tok %  no ans
101 step by step          254   76.8     87.8        100     2.00      1283   22.0         81      49
201 plan (PS)             254   74.8     88.6        100     2.00      1502   22.0         91      56
305 detailed plan (PS+)   254   72.4     88.2        100     2.00      1657   17.7         98      63
  McNemar 101 vs 201: 254 shared, only 101 right 17, only 201 right 12, p = 0.458
    with fallback: only 101 right 3, only 201 right 5, p = 0.727
```

"acc %" is the strict score, "fb acc %" the score with the fallback answer reading. See [results.md](results.md).

## 4. A real experiment run

A real run needs the model, the pace and the daily cap, so it cannot overrun the free quota by accident.

```bash
.venv/bin/python run_experiment.py --model gemini-3.5-flash-lite --dataset aqua --trigger 201 \
    --rpm 7 --daily-cap 480 --thinking-level minimal
```

- `--dataset`: `gsm8k`, `aqua` or `svamp`. `--n 100` takes a fixed random sample (`--seed`, default 2026). Without `--n`, the whole test set is used.
- `--trigger`: 101 "Let's think step by step", 201 the plan prompt (PS), 305 the detailed plan prompt (PS+) for GSM8K and AQuA, 307 the same for SVAMP.
- `--rpm` and `--tpm`: requests and tokens per minute. Keep them below the key's limits.
- `--daily-cap`: model calls per key per day, counted in `results/call_ledger.jsonl` and reset at midnight Pacific time, when Google resets the quota.
- `--server-errors tolerate`: retry server errors longer, then skip the question for a later rerun. `--max-hours`: end a long unattended run.

Answers go to `results/runs/<model>/<dataset>-<trigger>-think_<level>.jsonl`, one line per question. Running the same command again continues where it stopped.

Settings used for the results, chosen for the free tier on 2026-11-15:

| Model | Free limit (per minute / tokens per minute / per day) | Settings |
|---|---|---|
| Gemini 3.5 Flash Lite | 15 / 250,000 / 500 | `--rpm 7 --daily-cap 480` per key |
| Gemma 4 26B (`gemma-4-26b-a4b-it`) | 30 / 16,000 / 14,400 | `--rpm 12 --tpm 12000 --daily-cap 3000 --server-errors tolerate` |

`run_flashlite_daily.sh` and `run_gemma_besteffort.sh` are the scripts that ran the full experiment, started once a day by cron. `list_models.py` prints the exact model names a key can use. `batch_probe.py` tests whether the key can use the Batch API; on a free key it cannot.

## 5. The files in execution_files/

Both are Bash scripts for Linux or macOS. Windows users can run the commands in sections 2 and 3 by hand, using `.venv\Scripts\python`. They work from any folder.

| File | Environment | Does |
|---|---|---|
| `execution_files/run_demo.sh` | Linux (tested on Ubuntu 24.04), after setup and with `GOOGLE_API_KEY` set | Starts the live demo (section 2). Options are passed on, for example `--key2` |
| `execution_files/check_install.sh` | Linux or macOS, after setup steps 1 and 2; no key needed | Runs the fake-model pipeline, the scorer check and the summary (section 3) |

## 6. Known issues

- **Gemma 4 on the free key fails often.** Google's servers answered many calls with "500 internal error" or "503 high demand". These are not quota errors. The runner retries and skips. A Gemma run can take days.
- **The answer step often returns no answer on current models.** The 2023 answer sentence ("Therefore,the answer is") was written for a completion model. Chat models often start explaining again instead. The summary therefore reports a fallback score as well. See [results.md](results.md), section 3.
- **The demo needs the internet and some free quota.** If the first key's daily quota is used up, start the demo with `--key2`. The recorded demo video in `others/` is the backup.
- **The launcher's clipboard copy** needs `wl-copy` or `xclip`. Without them, copy the question from the terminal.

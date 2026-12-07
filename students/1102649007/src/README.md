# Source code: Plan-and-Solve reproduction with Google ADK

Setup: [../docs/build.md](../docs/build.md). Commands: [../docs/run.md](../docs/run.md). Design: [../docs/architecture.md](../docs/architecture.md).

| File or folder | What |
|---|---|
| `pas/agent.py` | The method as an ADK 2.0 workflow, with the trigger sentences |
| `pas/scoring.py` | Answer reading, correctness check, fallback score |
| `pas/data.py` | Loads GSM8K, AQuA and SVAMP as the authors' code does; fixed-seed sample |
| `pas/keys.py` | Reads the API keys from the environment or `.env` |
| `ps_agent/agent.py` | The demo agent for `adk web` |
| `start_demo.sh` | Starts the live demo |
| `run_experiment.py` | Batch runner: pacing, daily cap, call ledger, key switch, resume |
| `run_flashlite_daily.sh`, `run_gemma_besteffort.sh` | The scripts that ran the full experiment, once a day |
| `summarize.py` | Accuracy, cost per question, McNemar tests |
| `step1_check_scorer.py` | Re-marks the authors' released answers |
| `dryrun_fake.py` | Fake model, for runs with no API call |
| `list_models.py`, `batch_probe.py` | Print the exact model names; test Batch API access |
| `results/` | Every answer, the call ledger, run logs, summaries, error analysis |
| `requirements.txt`, `.env.example` | Dependencies and the names of the environment variables |
| `external/` | Not uploaded: the authors' repository, cloned during setup |

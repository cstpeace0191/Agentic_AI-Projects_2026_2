# Gorilla on ADK: API search and an API-call checker for Google ADK agents

Student: Hoang Thanh Loi (1102549016) · Agentic AI term project, 2026 semester 2

**Paper:** S. G. Patil, T. Zhang, X. Wang, J. E. Gonzalez. *Gorilla: Large Language Model Connected with Massive APIs.* NeurIPS 2024.

## Overview

LLMs often write API calls that look right but are wrong. They invent functions, pick the wrong function, or pass wrong arguments. Gorilla's answer was to give the model the API documentation when it answers.

This project turns two of Gorilla's lessons into a plug-in for any Google ADK agent. It needs no training:

1. **Read the API docs when you answer:** a `search_k8s_apis` tool (TF-IDF search over the docs of 30 Kubernetes APIs).
2. **Do not answer with an API you cannot show exists:** a `check_api_call` tool that runs 5 checks, plus an answer rule. If the answer fails a check, the agent gets the reason and one retry. If it fails again, the answer is `NO_MATCHING_API`.

Adding the framework to an agent takes one line:

```python
root_agent = gorilla_framework(agent, Catalog(apis))
```

![architecture](docs/images/architecture.png)

## Results (20 Kubernetes requests + 10 trick requests, mean of 3 runs)

In a trick request, the correct API was removed from the docs, so the right answer is "no match".

- **Averages:** each number is the average of 3 runs. For example, 9.7 means 9, 10 and 10 correct.
- **Trick test needs docs:** the trick test removes an API from the docs, so it applies only to the versions that read docs. The version without tools has no docs.
- **Broken:** the answer is not a readable call.

**gpt-oss-20b**

| Version | Correct /20 | Broken /20 | Trick "no match" /10 |
|---|---|---|---|
| without tools | 7 | 6.3 | — (no docs) |
| search only | 9.7 | 3.3 | 6 |
| full framework | 9.7 | 0.3 | 9.7 |

**Qwen3-8B**

| Version | Correct /20 | Broken /20 | Trick "no match" /10 |
|---|---|---|---|
| without tools | 0 | 19 | — (no docs) |
| search only | 7 | 8 | 1 |
| full framework | 6 | 0 | 8 |

- **Search helps both models.**
- **The checker removes almost all broken answers.** On trick requests, it turns guesses into the honest "no match".
- **On normal requests, it does not add correct calls.**

Result files (kept with the code, because the scripts read them from there):

| Path | What it is |
|---|---|
| [src/runs/hosted_vllm_gpt-oss-20b/](src/runs/hosted_vllm_gpt-oss-20b/) | 240 records for gpt-oss-20b: one JSON per request, version and run, with the conversation, searches, answer, checker verdicts, tokens and time |
| [src/runs/hosted_vllm_qwen3-8b/](src/runs/hosted_vllm_qwen3-8b/) | 240 records for Qwen3-8B |
| [src/results/results.md](src/results/results.md) | All result tables and statistics, rebuilt by `python scripts/score.py` |
| [src/results/results.json](src/results/results.json) | The same, with one scored row per record |

## Quick start (no GPU, no API key)

This needs Python 3.12 and internet access for `pip install` (about 800 MB once installed). It checks the code and rebuilds all result tables from the saved runs. Running the agents live (docs/run.md, Levels 2 and 3) needs an NVIDIA GPU with about 16 GB free.

```bash
cd src
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                  # 70 offline tests
python scripts/score.py    # rebuilds the result tables from the 480 saved runs
```

To run the agents with a model (gpt-oss-20b on a local GPU) and try the ADK web demo, see [docs/run.md](docs/run.md).

## Folders

| Folder | Contents |
|---|---|
| [src/](src/) | All source code: the framework (`src/src/gorilla_adk/`), demo agents for `adk web`, scripts, tests, data, the saved runs and result tables, `requirements.txt`, `.env.example` |
| [presentation/](presentation/) | Slides: `1102549016_final.pptx` (with speaker notes) and `1102549016_final.pdf` |
| [docs/](docs/) | [features](docs/features.md) · [architecture](docs/architecture.md) · [build](docs/build.md) · [run](docs/run.md) · [references](docs/references.md) · [live demo script](docs/demo-script.md) |

`execution_files/` and `others/` are not used. This is a Python project and runs from source; see [docs/run.md](docs/run.md).

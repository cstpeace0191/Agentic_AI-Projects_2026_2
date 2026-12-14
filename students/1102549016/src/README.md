# Gorilla on ADK: source code

This folder is the project root. Install and run everything from here.

Gorilla's two lessons, as a plug-in for any Google ADK agent:
1. **Read the API docs when you answer:** the `search_k8s_apis` tool.
2. **Do not answer with an API you cannot show exists:** the `check_api_call` tool, plus an answer rule. The rule allows one retry with the checker's feedback, and then answers `NO_MATCHING_API`.

```python
agent = plain_agent(model)                            # without
root_agent = gorilla_framework(agent, Catalog(apis))  # with our framework: one line
```

It is tested on 20 Kubernetes requests, plus 10 "trick" requests whose correct API was removed from the docs. Two local models were tested: gpt-oss-20b and Qwen3-8B, each 3 times. The results are in [results/results.md](results/results.md).

## Quick start (no GPU, no API key, about 3 minutes)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                  # 70 offline tests; no model is called
python scripts/score.py    # rebuilds results/results.md and results.json from the saved runs in runs/
```

After `score.py`, `results/results.md` should be unchanged.

For the full run with a model on a GPU and the ADK web demo, see [../docs/run.md](../docs/run.md). For the setup, see [../docs/build.md](../docs/build.md). For the design, see [../docs/architecture.md](../docs/architecture.md).

## Layout

| Path | What it is |
|---|---|
| `src/gorilla_adk/` | The framework (`catalog.py`, `tools.py`, `checker.py`, `framework.py`), the models (`models.py`) and the experiment code (`agents.py`, `runner.py`, `batch.py`, `score.py`). `ast_eval.py` holds the call parser, the AST scorer, the SDK registry lookup and the TF-IDF search. |
| `demo_agents/` | The three agents for `adk web`: `without`, `search_only`, `with_framework` |
| `scripts/` | `run.py` (one batch), `run_all.sh` (every counted run), `score.py` (tables), `pick_demo.py`, `slide_numbers.py` |
| `tests/` | Offline tests with a fake model |
| `data/` | The docs of 30 APIs, 20 requests, reference answers (read only by the scorer), the SDK registry, the 10 trick trials |
| `settings.json` | The frozen experiment settings, including a hash of the prompt texts |
| `runs/` | One JSON file per request and run (480 files): conversation, searches, answer, checker verdicts, tokens, time |
| `results/` | The tables made by `scripts/score.py` |
| `requirements.txt`, `pyproject.toml` | Dependencies |
| `.env.example` | Names of the environment variables (no values) |

## Paper and licence

- **Paper:** S. G. Patil, T. Zhang, X. Wang, J. E. Gonzalez. *Gorilla: Large Language Model Connected with Massive APIs.* NeurIPS 2024.
- **Licence:** code under MIT ([LICENSE](LICENSE)). Kubernetes OpenAPI material: Apache-2.0.

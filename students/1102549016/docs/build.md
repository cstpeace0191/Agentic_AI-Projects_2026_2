# Build and setup

This is a Python project. There is nothing to compile. "Building" means making a virtual environment and installing the package and its dependencies. `execution_files/` is not used.

## Development environment (what we used)

| Item | Version |
|---|---|
| OS | Ubuntu 24.04.4 LTS (Linux 7.0, x86-64) |
| Python | 3.12.3 |
| Google ADK | 2.14.1 (`google-adk`) |
| google-genai | 2.34.0 |
| LiteLLM | 1.112.1 (only for local vLLM models) |
| scikit-learn | 1.9.1 (TF-IDF search) |
| numpy | 2.5.5 |
| pydantic | 2.14.4 |
| pytest | 9.2.0 |
| git | 2.43.0 |
| Docker | 29.3.1 with the NVIDIA container toolkit (only for the model server) |
| vLLM | 0.32.0 (`vllm/vllm-openai` image, digest `sha256:6ee133356d49…`) |
| GPU | NVIDIA A30, 24 GB (only for the model server) |

Level 1 in [run.md](run.md) (tests and tables) needs only Python 3.12. It runs on Linux, macOS or Windows (WSL).

## Install

```bash
cd src
python3.12 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt    # same as: pip install -e ".[dev,vllm]"
```

- `requirements.txt` installs the pinned dependencies and the `gorilla_adk` package itself in editable mode, from `pyproject.toml`.
- The `adk` command-line tool (`adk web`) comes with `google-adk`.

Check the install:

```bash
pytest -q          # 70 passed
adk --version      # adk, version 2.14.1
```

## Model server (only for Level 2 and 3)

The agents need a model. We serve open models with vLLM in Docker, on the same machine, on `127.0.0.1:8001`. The `docker run` command is in [run.md](run.md#21-start-the-model-server-vllm-in-docker). The model weights are downloaded from Hugging Face on the first start (gpt-oss-20b: about 13 GB) into `~/.cache/huggingface`. They are not part of this upload.

## Frozen files

`settings.json`, `src/src/gorilla_adk/` and `data/` decide what an agent does and how it is scored.
- **Records and settings:** every record stores the settings and a hash of the prompt texts. `score.py` leaves out records whose settings do not match.
- **Committed changes:** in a git checkout, `scripts/run.py` refuses counted runs while these files have uncommitted changes. Smoke runs (`--smoke`) are always allowed.

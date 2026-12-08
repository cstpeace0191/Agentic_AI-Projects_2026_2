# Build and installation

LitePersonal is pure Python, so there is no compile step: "building" means creating a virtual environment and installing the dependencies.

## Development environment

| Item | Version used |
|---|---|
| OS | Windows 11 Pro (also runs on Linux and macOS) |
| Python | 3.12.0 (3.10 or newer is supported) |
| google-adk | 2.16.0 |
| google-genai | 2.34.0 |
| fastapi / uvicorn | 0.165.1 / 0.55.0 |
| pytest / ruff | 9.2.0 / 0.17.6 |
| litellm (optional, only for OpenAI or Ollama models) | 1.106.2 |
| Model | `gemini-3.5-flash-lite` through Google ADK (Gemini API free tier) |

## Install

Windows (PowerShell or cmd):

```
cd src
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Linux / macOS:

```
cd src
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then put your `GOOGLE_API_KEY` in `src/.env`. Without a key everything runs on the offline mock model.

Optional, only for OpenAI or Ollama models through ADK's LiteLLM wrapper:

```
pip install "google-adk[extensions]"
```

The project can also be installed as a package (`pip install -e .` inside `src/`), which adds the `litepersonal` command. This is not needed to run it.

## Check the build

All checks run offline on the mock model and use no API quota:

```
pytest
python main.py check
ruff check .
```

- `pytest`: 12 tests covering the parsers, both memories, the three agents, the LLM call limit, time conflicts, the scenario oracle, a full mock evaluation with resume, and the web API.
- `python main.py check`: every scripted statement in 50 generated cases is parseable, and an oracle that creates the expected artifact scores 100%.
- `ruff check .`: lint (settings in `pyproject.toml`).

## The files in `execution_files/`

There is no binary build. `execution_files/` holds two launch scripts written by hand, which do the install steps above on first use and then start the app:

| File | For |
|---|---|
| `run.bat` | Windows 10/11 |
| `run.sh` | Linux and macOS |

They contain no API key. They read the key from `src/.env` at run time. See [run.md](run.md) for how to use them.

## Optional: local model

`src/scripts/ollama_local.sh` installs Ollama inside the project folder (Linux) and serves it on port 11500, so a local model such as `ollama_chat/qwen3:4b` can be used for development without API quota. Set `OLLAMA_API_BASE=http://127.0.0.1:11500` in `src/.env`.

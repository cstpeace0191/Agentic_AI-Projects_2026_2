# Compile / build

## Development environment

- **OS**: developed and tested on Windows 11 (PowerShell), should run
  unmodified on Linux/macOS.
- **Language/runtime**: Python 3.11+ (tested on 3.12).
- **Key dependencies** (pinned minimums in `src/requirements.txt`):
  `google-adk>=2.16.0`, `python-dotenv>=1.0.0`, `fastapi>=0.165.0`,
  `uvicorn[standard]>=0.55.0`.
- No separate "build" step is needed to run the project from source —
  it's pure Python. The only thing actually *built* is the Docker
  image used for deployment (see [Docker build](#docker-build) below).

## Installing dependencies

From the repo root:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r src\requirements.txt
copy src\.env.example src\.env
# then edit src\.env and paste a key from https://aistudio.google.com/apikey
```

A `.venv` with every dependency already installed is included in this
checkout, so the `pip install` step above is usually a no-op unless
you're starting from a fresh clone.

## Docker build

The live demo is deployed as a Docker image (see `Dockerfile` and
`render.yaml` at the repo root). To build and run it locally:

```powershell
docker build -t maspo-demo .
docker run -p 7860:7860 --env-file src\.env maspo-demo
```

Then open <http://127.0.0.1:7860/>.

The `Dockerfile` copies everything under `src/` (which holds
`requirements.txt`, `main.py`, `mas/`, `maspo/`, `webapp/`, `data/`,
`retry_utils.py`, and — once generated — `optimized_prompts.json`)
into the image's `/app`, installs dependencies, and runs:

```
uvicorn webapp.server:app --host 0.0.0.0 --port ${PORT}
```

`PORT` defaults to `7860` (matching Hugging Face Spaces' default);
Render and Cloud Run both set `$PORT` themselves.

## How `execution_files/` is produced

This project is a Python web service + CLI, not a compiled
executable — there's nothing to build into `execution_files/`. Instead:

- Run it from source (see [run.md](run.md)), or
- Use the already-deployed live demo at
  <https://maspo-demo.onrender.com/>, built from this same source via
  the `Dockerfile` above.

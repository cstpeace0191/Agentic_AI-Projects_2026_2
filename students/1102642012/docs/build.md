# Build / compile

There is no compile step: the project is pure Python plus static HTML/JS (no bundler). "Building" means creating the environment.

## Development environment

| Item | Value used |
|---|---|
| OS | macOS (Darwin 24.6) |
| Python | 3.10.4 (3.10+ required) |
| google-adk | 2.11.0 |
| google-genai | 2.33.0 |
| fastapi | 0.141.1 |
| uvicorn | 0.54.0 |
| httpx | 0.29.0 |
| pydantic | 2.14.4 |
| python-dotenv | 1.2.4 |
| pytest | 9.2.0 |
| Browser | any modern browser (screenshots were taken with Chrome) |

## Install dependencies

```bash
cd src
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Configure

```bash
cp .env.example .env               # then fill in the key of ONE provider (names only are listed in .env.example)
```

Mock mode needs no key, so this step is optional for a first run.

## Test the build

```bash
cd src
python -m pytest -q tests          # 8 offline tests, no API key, about 7 s
python test_opencode.py            # optional: one real request to the live provider in .env
```

## Files in `execution_files/`

| File | How it is produced | Purpose |
|---|---|---|
| `run.sh` | written by hand (shell script) | creates `src/.venv` on first use, installs `requirements.txt`, starts the demo server on port 8000 |

There is no compiled artifact (`.exe`, `.jar`, ...). API keys are never built into any file; they are read from `src/.env` at run time.

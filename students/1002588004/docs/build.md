# Development environment and build

The Python agents and the local review screen run from source. Install the dependencies in one virtual environment to use ADK chat, the live review chart and both experiment command-line tools. [Run guide](run.md)

## Tested environment

| Component | Version or location |
|---|---|
| Operating system and hardware | macOS 26.6.2 on Apple Silicon (arm64) |
| Python runtime | CPython 3.12.16 |
| Agent and model libraries | google-adk 2.14.1, google-genai 2.34.0, litellm 1.109.2 |
| Data validation, configuration and HTTP testing | pydantic 2.14.3, python-dotenv 1.2.4, httpx 0.28.1 |
| Dependency list | The project pins the versions of its direct dependencies in [src/requirements.txt](../src/requirements.txt). |

## Install dependencies

On macOS or Linux, the [executable launcher](../execution_files/run_review.sh) sets up the environment automatically. For manual installation or development, start in the submission directory containing `README.md` and run the commands below. The source is in `src/`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r src/requirements.txt
```

In Windows PowerShell, create the environment with `py -3.12 -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`. The pip command is the same. The project was tested on the macOS configuration listed above.

## Build output and web assets

`execution_files/run_review.sh` is a POSIX shell script distributed with execute permission. It runs directly from source without a compilation step. It installs the pinned requirements into the submission’s `.venv/` and launches the same Python entry point as the manual command below. The first installation needs access to the packages. [Launcher](../execution_files/run_review.sh)

At startup, ADK loads the Python packages under `src/Linked/`. The server serves the bundled HTML, CSS and JavaScript at `/review/` and reads fictional project memos and replay assets from the package’s `data/` directory. [Server entry point](../src/Linked/linkedin_post_agent/review_web.py) · [Web assets](../src/Linked/linkedin_post_agent/review_ui/)

## Verify the installation

```bash
python -m unittest discover -s src/tests -q
cd src/Linked
python -m linkedin_post_agent.review_web --port 8012
```

Once the server starts, open the live review screen and enter `replay company-review` in the chat. The YB draft and revision appear and the chart updates without an API key. To replay the separate partner-identification pilot, run `python -m partner_privacy_agent.experiment replay` from the same directory. [Live review screen](http://127.0.0.1:8012/review/)

**All 45 tests passed** against the submission source in the environment above. The tests use mock model responses to check character counting and quality approval, isolation of each role’s inputs, exact quotations, recovery from invalid quotations using numbered excerpts, evidence for each public fact, the ADK graph and chat events, shared-draft comparisons and final assessments. They also check that the chat identifies the environment issue when the Claude adapter cannot load. [Test suite](../src/tests/)

Generating a new draft requires a key for the chosen provider. Use `src/.env.example` as the template for `src/Linked/linkedin_post_agent/.env`. If you already configured `partner_privacy_agent/.env`, the app can read that file too. [Model configuration and key-free replay](run.md)

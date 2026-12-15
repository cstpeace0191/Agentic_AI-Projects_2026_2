# Build

The project is plain Python and runs from source. There is no compile step and nothing in `execution_files/`.

## Environment

| Item | Version used |
|---|---|
| OS | macOS; the tests were also run on Linux (the code has no macOS-only parts; Chrome is found on Windows/Linux through `PATH` or `CHROME_PATH`) |
| Python | 3.13.5 (dependencies require Python 3.11 or later) |
| Google ADK | 2.14.1 |
| PyMuPDF | 2.1 |
| python-pptx | 1.0.2 |
| Streamlit | 1.67.0 |
| Browser | Google Chrome, Chromium or Edge (used headless to draw the slides; not needed for the tests) |

The tests were also run in clean Linux containers after `pip install -r requirements.txt`, which resolved to google-adk 2.16.1, PyMuPDF 2.2, python-pptx 1.0.2 and Streamlit 1.68.0: `python:3.11-slim` without Chrome, and `python:3.13-slim` as root with Chromium installed (slides rendered with Chromium; as root the code starts it with `--no-sandbox`). No API key in either.

## Install

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt`:

```text
google-adk>=2.14
pymupdf>=2.1
python-pptx>=1.0
streamlit>=1.67
python-dotenv
pillow
pytest
```

## Check the install

```bash
python -m tests.test_offline
python -m tests.test_ui
```

`pytest` runs both.

These run the real workflow graph and the UI with a fake model. They need no API key, no network and no Chrome: the input paper is in `papers/2412.17481.pdf`, and where Chrome is missing or cannot start the slides are drawn as plain placeholder pages (`PAPER_AGENT_NO_CHROME=1` forces that path). Each command ends with a line starting with `PASSED` and leaves three run folders under `.cache/test_runs/`.

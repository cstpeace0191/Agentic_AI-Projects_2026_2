# Build

The project is plain Python and runs from source. There is no compile step and nothing in `execution_files/`.

## Environment

| Item | Version used |
|---|---|
| OS | macOS (the code has no macOS-only parts; Chrome is found on Windows/Linux through `PATH` or `CHROME_PATH`) |
| Python | 3.13.5 (dependencies require Python 3.11 or later) |
| Google ADK | 2.14.1 |
| PyMuPDF | 2.1 |
| python-pptx | 1.0.2 |
| Streamlit | 1.67.0 |
| Browser | Google Chrome, Chromium or Edge (used headless to draw the slides) |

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
```

## Check the install

```bash
mkdir -p papers
curl -L -o papers/2412.17481.pdf https://arxiv.org/pdf/2412.17481
python -m tests.test_offline
```

This runs the real workflow graph with a fake model (no API key, no network call to Gemini) and should end with a line starting with `통과` ("passed") and three run folders under `.cache/test_runs/`.

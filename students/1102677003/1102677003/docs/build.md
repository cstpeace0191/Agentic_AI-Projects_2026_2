# Build

## Environment

| Item | Version |
| --- | --- |
| OS | macOS 14+, Ubuntu 22.04+, or Windows 11 (WSL recommended) |
| Python | 3.10 or newer (developed and tested with 3.11+) |
| Google ADK | 2.6 or newer (the course labs used 2.6.3) |
| google-genai | 1.30 or newer |
| GPU | Not needed for generation; needed only for VQAScore scoring (a free Kaggle or Colab GPU is enough) |

## Install

```bash
cd src/t2i_copilot
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# or, as a package with command-line entry points:
pip install -e .
```

## Configure

```bash
cp .env.example .env               # .env is never uploaded
# edit .env: set GOOGLE_API_KEY (from Google AI Studio)
set -a; source .env; set +a
```

Model names, the score threshold, the round cap and the stop-rule parameters can all be changed in `.env` (see `config.py`). Prices default to 0; fill `PRICE_*` from the current Gemini pricing page to get a dollar estimate as well as token counts.

## Check the build (offline)

```bash
pytest -q          # 14 tests; uses a fake backend, so no key or network is needed
```

## Prompt sets (not included: large data)

Download the benchmark prompts once and save them as CSV with a `prompt` column (and `id`, `category` if available):

- **DrawBench** (200 prompts) -> `data/drawbench.csv`
- **GenAI-Bench** (1,600 prompts with basic/advanced tags) -> `data/genaibench.csv`

## Scoring environment (GPU)

```bash
pip install t2v-metrics           # VQAScore; installs torch and the CLIP-FlanT5 scorer
```

Upload the `runs/<set>/` folder to Kaggle or Colab, run `score_vqascore.py` there, and download `records_scored.jsonl`.

## execution_files/

`execution_files/run.sh` is a plain shell script, not a build output; it wraps the commands in `docs/run.md`.

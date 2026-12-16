# Build

Requirements: Python 3.12 (3.10+ works), a Gemini API key (free tier is enough), Git.

There is **no compile or build step**: the project is plain Python run from source.
`execution_files/` contains only shell scripts that run the evaluation (`run_all.sh`,
`run_all.ps1`, `run_n20.sh`, `overnight.sh`); they are not build output and need the setup below.

```bash
cd src
uv python install 3.12
uv venv --python 3.12
source .venv/bin/activate          # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt # or: pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Edit `src/.env`:

```
GOOGLE_API_KEY=<your key>
MODEL_NAME=gemini-3.5-flash-lite
THINKING_LEVEL=minimal
```

If the installed `google-genai` does not support `thinking_level`, the runner prints a warning;
then set `THINKING_LEVEL=` (empty) and `THINKING_BUDGET=0`.

Check the installation (no API key needed):

```bash
python -m pytest -q        # 24 tests
```

**Benchmark data: no download needed.** All 281 BFCL cases used by the project (the n = 40, n = 20
and pilot subsets) are bundled in `src/data/bfcl_subset/` (0.5 MB, original files filtered by case
id, Apache-2.0). When `data/bfcl/` does not exist, the code uses the bundled subset automatically
and prints `note: ... using the bundled subset`. This also covers networks where Hugging Face is
blocked.

Optional, only to sample a new subset with another seed: download the full files (about 7 MB):

```bash
python -m gst.fetch_bfcl --out data/bfcl
```

If Hugging Face cannot be reached, the command reports which files failed and exits normally; the
bundled subset is then used. The files can also be copied by hand from
<https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard>:
`BFCL_v3_<category>.json` into `data/bfcl/` and `possible_answer/BFCL_v3_<category>.json` into
`data/bfcl/possible_answer/` for the 7 categories (irrelevance categories have no answer file).

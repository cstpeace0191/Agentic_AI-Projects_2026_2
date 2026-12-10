# How to run

## Environment variables

None. This project does not call any online model or service, so no API key is needed.

| Name | Required | Meaning | Default |
|---|---|---|---|
| `PYTHON` | No | Python used to create the virtual environment (`run_all.sh` only) | `python3` |

## One click

| OS | How |
|---|---|
| Windows 10/11 x64 | Double-click `execution_files/run_all.bat`. Needs Git for Windows and Python 3.12+ on PATH |
| Linux / macOS | `bash execution_files/run_all.sh` |

It takes about 3–5 minutes and needs internet access (GitHub and PyPI). Output:

```text
[1/5] Get RAND ROMANCER at commit 8c939e2 (original copy)
[2/5] Make the fixed copy and apply romancer_fixes.patch
 8 files changed, 28 insertions(+), 19 deletions(-)
[3/5] Python environment
[4/5] Defect checks (original vs fixed)
  original [6] at Peace, precedent 3 -> 1, moderate distance: next rung = -1 -> ladder[-1] = 'Nuclear War'
  fixed    [6] at Peace, precedent 3 -> 1, moderate distance: next rung = 0 -> ladder[0] = 'Peace'
  ...
[5/5] Experiments (one simulated day each)
  original / standard
  fixed / standard
  ...
# Results summary
...
Done. Results: ~/romancer_work/results (summary.md, *.json, *_log.txt, *_plots/)
```

## Running one piece at a time

Use the Python of the virtual environment (`venv/bin/python`, or `venv\Scripts\python.exe` on Windows).

**Defect checks** (defects 4, 6, 10):

```bash
python src/defect_checks.py original
python src/defect_checks.py fixed
```

**One simulated day**:

```bash
python src/exp_runner.py <copy> <setting> <result.json> [blue_response_threshhold=<θ>]
```

| Argument | Values |
|---|---|
| `<copy>` | `original` or `fixed` (path to a ROMANCER copy) |
| `<setting>` | `standard` (no misreading), `misperceive_blue` (Blue always reads Red's threat *k* as *k*+1), `stress_bias` (both sides read one level higher only while their amygdala is dominant) |
| extra | any `run_hotline` argument as `key=value`, e.g. `blue_response_threshhold=0.25` (RAND's spelling) |

Example:

```bash
python src/exp_runner.py fixed misperceive_blue results/fixed_misperceive_blue.json
```

It prints a short summary and writes:

| File | Content |
|---|---|
| `result.json` | every rung change, every R̂ update, every item carried out, and a summary per side |
| `result_log.txt` | the demo's own console log ("(Day 0.068) BLUE: I'm escalating from Peace to Agitation...") |
| `result_plots/` | ROMANCER's own plots (escalation ladder, resolve, amygdala) |

**Summary tables**:

```bash
python src/summarize.py results        # writes results/summary.md
```

## Expected results

Every number in report chapter 7 is reproduced exactly (checked on 6 Dec 2026). The result files of my run are in [`others/results/`](../others/results/). The main ones:

| Setting | Blue | Red |
|---|---|---|
| Original, normal | Agitation 6,859.6 s → Bellicosity 46,859.6 s | Agitation 8,859.6 s → Bellicosity 26,859.6 s |
| Fixed, normal | Agitation 5,859.6 s → Bellicosity 39,459.6 s | Agitation 7,859.6 s → Bellicosity 25,859.6 s |
| Fixed, Blue misreads | … Hot War 59,104.6 s → Nuclear War 79,104.6 s | … Hot War 61,104.6 s → Nuclear War 63,104.6 s |
| Original, Blue misreads | … Hot War 46,859.6 s → Nuclear War 66,859.6 s | … stops at Hot War 48,859.6 s |

The supervisor's random seed is fixed (12345), so the same setting always gives the same result.

## Known issues

- **The original demo does not start** as installed (`ModuleNotFoundError: No module named 'romancer.romancer'`, defect 1). The scripts add an import alias so the original can still be run for comparison; the fixed copy does not need it.
- **RAND's `requirements.txt`** uses `-e romancer`, a relative path, so `pip install -r requirements.txt` works only from the repository root. This project uses its own `src/requirements.txt` instead.
- **`cartopy`** (in RAND's requirements) can be hard to install on Windows. It is not needed here.
- **Many existing RAND tests fail** (report 6.3). They are not part of this project's checks.
- Run the demo from its own folder (`demo/hotline`), because it reads `data/ladder.csv` with a relative path (defect 3). The scripts do this for you.

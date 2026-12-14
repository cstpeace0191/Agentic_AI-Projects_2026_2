# Build and setup

There is nothing to compile. The project is Python scripts plus a patch to RAND ROMANCER. `execution_files/run_all.*` does every step below for you; this page explains the steps so you can do them by hand.

## Environment

| Item | Tested | Should also work |
|---|---|---|
| OS | Ubuntu 24.04 (x64) | Windows 10/11, macOS |
| Python | 3.13 | 3.12 or newer |
| Git | 2.43 | 2.27 or newer |
| Packages | numpy 2.5.5, matplotlib 3.11.2, scipy 1.18.1, networkx 3.7, dill 0.4.1 | see [`src/requirements.txt`](../src/requirements.txt) |
| RAND ROMANCER | commit `8c939e2` (14 Oct 2024) | other commits are not supported: `apply_fixes.py` stops if the code differs |

RAND's own `requirements.txt` also lists `cartopy` and `shapely`. They are used only by the radar and plane modules, not by the hotline demo, so this project does not need them.

## Step by step

```bash
# 1. Get RAND ROMANCER at the analyzed commit
git clone https://github.com/RANDCorporation/ROMANCER.git original
git -C original checkout 8c939e2

# 2. Make a second copy and apply the eight fixes
git clone original fixed
git -C fixed checkout 8c939e2
git -C fixed apply <this folder>/src/romancer_fixes.patch
#    or, without git apply (for example on Windows):
python <this folder>/src/apply_fixes.py fixed

# 3. Python environment
python -m venv venv
venv/bin/python -m pip install -r <this folder>/src/requirements.txt      # Windows: venv\Scripts\python.exe
```

Check the fix:

```bash
git -C fixed diff --stat
# 8 files changed, 28 insertions(+), 19 deletions(-)
```

You do **not** need to `pip install` the ROMANCER packages. `exp_runner.py` and `defect_checks.py` put the chosen copy's `romancer/`, `casebasedreasoner/`, and `demo/hotline/` folders at the front of `sys.path`, so the original and the fixed copy can be used side by side.

## What is in `execution_files/`

| File | For | What it does |
|---|---|---|
| `run_all.bat` | Windows 10/11 | Steps 1–3 above, then the defect checks, 12 simulations, and the summary. Uses `apply_fixes.py` so Windows line endings do not matter |
| `run_all.sh` | Linux, macOS | Same, using `git apply` |

They are plain scripts, so there is no separate build step. To change the work folder, pass it as the first argument (default: `%USERPROFILE%\romancer_work` or `~/romancer_work`).

# Source code

| File | What it does |
|---|---|
| `romancer_fixes.patch` | The eight fixes as a git diff against RAND ROMANCER commit `8c939e2` (8 files, +28 / −19 lines) |
| `apply_fixes.py` | Makes the same edits by exact text replacement: `python apply_fixes.py <ROMANCER copy>`. Stops if the code is a different version |
| `exp_runner.py` | Runs one simulated day of the hotline demo with a perception setting (`standard`, `misperceive_blue`, `stress_bias`) and writes `result.json`, the console log, and plots |
| `defect_checks.py` | Shows defects 4, 6, and 10 on a ROMANCER copy by calling the real code |
| `summarize.py` | Collects all `result.json` files into `summary.md` (the tables of report ch. 7) |
| `requirements.txt` | Python packages needed |
| `.env.example` | Empty on purpose: this project needs no API keys or environment variables |
| `report_checks/` | The original check scripts of report ch. 6 and appendix C (unchanged, from my 18–19 Nov 2026 runs). Their README (`README_original_KR.md`) uses the draft's section numbers: 11.3 → ch. 6, appendix A → appendix C |
| `fixed_files/` | The 8 RAND files after the fixes, for reading on the web (MIT License, see `LICENSE-RAND-ROMANCER.txt`) |

How the pieces fit: [../docs/architecture.md](../docs/architecture.md). How to run: [../docs/run.md](../docs/run.md).

## How these files relate to the report

**Original files (report ch. 6, appendix C).** `report_checks/` holds the check scripts exactly as I used them on 18–19 Nov 2026, and `../others/ROMANCER_check_scripts_and_logs_original.zip` holds the same scripts with all their logs. Re-run on 10 Dec 2026 against RAND ROMANCER commit `8c939e2`, `unit_checks.py`, `cbr_peace_test.py`, `queue_clear_check.py`, and `rewind_test.py` print exactly the saved logs, and `run_hotline_traced.py plain` again shows Blue's first escalation at 6,859.6 s.

**Rebuilt files (report ch. 7, appendix D).** The fix and experiment files were rebuilt on 6 Dec 2026 from appendix D (the fix list in D.1 and the experiment code in 7.3 and D.2). Run from a fresh download of RAND ROMANCER, they reproduce every number in chapter 7: the fix size (8 files, +28 / −19 lines), the original-vs-fixed table, the misperception table, and the θ = 0.25 / 0.3 table. My run is in [`../others/results/`](../others/results/).

| Name in the report (appendix C, D) | In this folder |
|---|---|
| `run_hotline_traced.py`, `cbr_peace_test.py`, `queue_clear_check.py`, `rewind_test.py`, `unit_checks.py`, `run_commandpe.py`, `run_commandpe_actions.py`, import alias | `src/report_checks/` (original) |
| `patch/romancer_fixes.patch`, `patch/apply_fixes.py` | `src/romancer_fixes.patch`, `src/apply_fixes.py` (rebuilt) |
| `scripts/exp_runner.py` | `src/exp_runner.py` (rebuilt; extra arguments as `key=value` or JSON) |
| `experiments/run_all.sh` | `execution_files/run_all.sh` and `run_all.bat` (rebuilt; one argument, the work folder) |
| — | `src/defect_checks.py`: short version of `unit_checks.py` + `cbr_peace_test.py` that also runs on the fixed copy (used by `run_all`) |

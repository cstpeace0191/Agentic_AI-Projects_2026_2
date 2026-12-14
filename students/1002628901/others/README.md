# Other files

| File | What it is |
|---|---|
| `1002628901_report_KR.pdf` | The full project report (Korean, 94 pages): theory, code analysis, the 18 defects, the fixes and experiments (ch. 7), the Agentic AI evaluation (ch. 8), and line-by-line code notes (appendix B) |
| `ROMANCER_check_scripts_and_logs_original.zip` | The original check scripts of report ch. 6 / appendix C with all their logs (18–19 Nov 2026) |
| `scripts/presenter_script_EN_10min.docx` | English presenter script (about 9 minutes) with expected questions and answers |
| `scripts/presenter_script_KR.docx` | Korean presenter script |
| `results/summary.md` | The result tables of my run (made by `src/summarize.py`) |
| `results/checks_original.txt`, `checks_fixed.txt` | Output of `src/defect_checks.py` on the original and the fixed code |
| `results/<copy>_<setting>[_theta<θ>].json` | Full record of each one-day run: rung changes, R̂ updates, items carried out, misreadings, summary |
| `results/*_log.txt` | The demo's own console log of each run |
| `results_plots.zip` | ROMANCER's own plots of each run (escalation ladder, resolve, amygdala), zipped to keep the file count low |

The result files were made by `execution_files/run_all.sh` on 6 Dec 2026 (Ubuntu 24.04, Python 3.13). Running it again gives the same numbers, because the simulation seed is fixed.

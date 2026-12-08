# Other files

| File | Description |
|---|---|
| `run-20261207-101722-gemini_3_5_flash_lite/` | Raw results of the final benchmark run: `gemini-3.5-flash-lite` through Google ADK, 10 cases × 3 methods, 7 December 2026. Summarised in [`../docs/evaluation.md`](../docs/evaluation.md). |
| `run-20261207-101722-gemini_3_5_flash_lite/report.md` | Result tables (main results, preference accuracy by phase, cost per request) |
| `run-20261207-101722-gemini_3_5_flash_lite/summary.json` | All metrics per method (mean, standard deviation, per case) |
| `run-20261207-101722-gemini_3_5_flash_lite/meta.json` | Run settings: model, number of cases, seed, call cap, retrieval budget K, simulated date |
| `run-20261207-101722-gemini_3_5_flash_lite/cases/<method>/<case>.json` | Every turn of every test case: message, full trace (retrieval, LLM calls, tool calls, tokens), reply and the checker's verdict |
| `run-20261207-101722-gemini_3_5_flash_lite/cases/<method>/<case>.sqlite` | The simulated calendar, tasks and memory at the end of that case |

To browse this run in the web app, set `LP_RESULTS=../others` in `src/.env` (or copy the folder to `src/results/`), start the app and open the **Experiments** tab.

Demo video: [add a YouTube or Google Drive link here]

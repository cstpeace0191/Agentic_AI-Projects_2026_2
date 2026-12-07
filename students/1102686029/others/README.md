# others/

Demo videos are also on Google Drive: https://drive.google.com/drive/folders/1gS-QhFFcZ1tXcvhvYAWkyrJMVIVMbi3n?usp=sharing

| Path | Contents |
|---|---|
| `demo/demo_adk_agent.mp4` | 23 s recording of the Google ADK agent (`src/agent/`) in `adk web`: tool calls from load_screen to submit_click on a Vivado sample, SLO 3 s |
| `demo/demo_live_thor.mp4` | 47 s screen recording of the Gradio demo app (`src/demo/app.py`) running live on Jetson AGX Thor: PowerPoint "switch to design tab" and VS Code "Check the github copilot settings", downscale vs 3-step zoom search, per-call latency table |
| `demo/demo_zoom_search.mp4` | 13 s animation rebuilt from a logged Thor run (experiment E3, `powerpoint_windows_21`): every point, crop and time comes from the log |
| `results/sweep/` | E1/E2 resolution sweep: per-sample JSONL for each token cap, summary table |
| `results/verify/` | Validation run with the official evaluation code (same 198 samples) |
| `results/e3/` | E3 downscale vs zoom-in search logs |
| `results/e4/` | E4 energy (power-sensor CSV) and SM-limit runs |
| `results/e5/` | E5 GPU sharing with a best-effort LLM (grounding and BE logs per configuration) |
| `results/agent/` | E6 ADK agent on 33 samples (SLO 3 s): per-sample JSONL, summary, step-by-step tool-call trace |
| `results/p1/` | P1 policy simulation output |

All tables and figures can be regenerated from these logs with `execution_files/reproduce_analysis.sh` (no GPU needed).

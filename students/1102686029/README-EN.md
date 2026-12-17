# ScreenSpot-Pro on the Edge: Latency, Energy and GPU Sharing of High-Resolution GUI Grounding

**Student ID 1102686029 · Agentic AI (Fall 2026) · Benchmark paper review + open-source project**

[한국어](README-KR.md) | **English**

- Paper: Li et al., *ScreenSpot-Pro: GUI Grounding for Professional High-Resolution Computer Use* (2025, arXiv:2504.07981)
- Open source: [likaixin2000/ScreenSpot-Pro-GUI-Grounding](https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding)

## Summary

I ran the "eyes" of a GUI agent, the grounding model Qwen2.5-VL-3B, **on a Jetson AGX Thor board** and measured how accuracy, latency and energy change on high-resolution professional screens. I then measured the interference when the GPU is shared with another AI task, and proposed **P1: choosing the resolution and search depth from the latency target (SLO) and the current GPU share**. Finally, I built P1 as a **Google ADK agent**: Gemini plans and verifies, Thor grounds on-device, and accuracy rises from 18% to 55% within the on-device SLO.

## Key results (Thor MAXN, the same samples in every condition)

| Experiment | Result |
|---|---|
| E1/E2 resolution sweep (198 samples) | Token cap 1,280 → 4,096: accuracy 5.6% → **16.2%**. Native resolution is worse (14.1%) and slower (4.2 s, p95 10 s). The vision encoder is 63% of latency at native resolution |
| Validation | The official evaluation code gives the same point and the same verdict on all 198 samples |
| E3 downscale vs zoom-in search | Center zoom, 3 steps (1,280 tokens per call): **20.2%**, 2.57 s. The official quadrant split gets worse with depth (11.1%) |
| E4 energy and SM limits | Energy per correct answer: downscale 4,096 837 J vs zoom 658 J. At 25% of the SMs, downscale is 3.3× slower, zoom 2.4× |
| E5 GPU sharing (BE = batch LLM) | No partitioning: grounding ×2.73. MPS with BE capped at 25%: ×1.22, 3-second target kept. Found a cuBLAS failure on Thor MPS at 8 or 10 SMs |
| **E6 ADK agent** (33 samples, SLO 3 s) | Gemini planner + on-device grounding on Thor + verify/correct + SLO guardrail: accuracy 18.2% → **54.5%**, on-device GPU time within 3 s in all 33 runs |
| P1 policy simulation | At 50% SMs and a 3-second target, a resource-oblivious choice drops to 7%; the resource-aware choice keeps 16%, with 15–18% less energy at the same accuracy |

Details: [docs/features.md](docs/features.md) (documents in `docs/` are written in Korean).

## Quick start

```bash
cd src && pip install -r requirements.txt
python fetch_data.py examples          # six demo screenshots
python demo/app.py                     # demo on a local GPU or Apple Silicon (http://127.0.0.1:7860)
JETSON_HOST=<ssh-alias> ../execution_files/run_demo.sh start   # run on a Jetson, view in the laptop browser
```

The working folder on the Jetson can be changed with the `JETSON_DIR` environment variable (default `screenspot-pro`). Reproducing the experiments and the environment: [docs/build.md](docs/build.md), [docs/run.md](docs/run.md).

## Reproducing the results

The analysis tables and figures can be rebuilt without a GPU, from the student folder:

```bash
pip install -r src/requirements.txt
./execution_files/reproduce_analysis.sh
```

- The script downloads the ground-truth box JSON (about 1 MB) needed for the target-size table. If the download fails, it stops with an error instead of writing an empty table.
- **The E1–E5 and P1 tables (`summary.md`) come out as the same files on every run.** Checked on macOS, Linux (x86 and ARM), a Korean Windows encoding (cp949) environment, and several `PYTHONHASHSEED` values.
- The figures (`.png`) are drawn with whichever Korean font is installed (AppleGothic, Malgun Gothic, NanumGothic, ...), so they can look slightly different across OSes, but the values are the same. On Linux without a Korean font, run `sudo apt install fonts-nanum` first.
- When the two folds of P1 choose different configurations, the "chosen configuration" line of the P1 table shows both (e.g. `zoom1280×3/zoom2048×2`).
- **The E6 ADK agent may not give exactly the same result on every run.** It uses a cloud LLM (Gemini) to plan and verify, and even with `temperature=0` Gemini does not always return the same answer. Re-running it can therefore change which samples are correct and the 33-sample accuracy (presented: 54.5%) slightly. The run used in the presentation (per-sample results and tool-call traces) is kept unchanged in [others/results/agent/](others/results/agent/).

(2026-12-17: following the instructor's feedback, the P1 table now comes out the same on every run. The numeric results did not change.)

## Folders

| Folder | Contents |
|---|---|
| `src/experiments/` | Measurement scripts (resolution sweep, zoom search, power sampler, BE load, run scripts, Dockerfile) |
| `src/analysis/` | Analysis, figures, P1 policy simulator |
| `src/agent/` | **Google ADK agent** (Gemini planner + Jetson grounding server, SLO guardrail) |
| `src/demo/` | Live demo (Gradio): downscale vs zoom search with per-phase latency |
| `presentation/` | Slides `1102686029_final.pptx`, `1102686029_final.pdf` |
| `docs/` | Features, architecture, build, run, references |
| `execution_files/` | Launch scripts (`run_demo.sh`, `reproduce_analysis.sh`) |
| `others/results/` | Raw experiment logs (per-sample JSONL, power CSV, summary tables) |
| `others/demo/` | Demo videos (see [others/README.md](others/README.md)) |

Model weights and the dataset are not uploaded; `src/fetch_data.py` downloads them.

## Demo videos

Google Drive (both videos): https://drive.google.com/drive/folders/1gS-QhFFcZ1tXcvhvYAWkyrJMVIVMbi3n?usp=sharing

- [others/demo/demo_adk_agent.mp4](others/demo/demo_adk_agent.mp4): 23 s recording of the ADK agent in `adk web`, calling its tools in order. Slide 27.
- [others/demo/demo_live_thor.mp4](others/demo/demo_live_thor.mp4): 47 s screen recording of the demo app (`src/demo/app.py`) actually running on Thor (PowerPoint and VS Code examples). Backup slide 26.
- [others/demo/demo_zoom_search.mp4](others/demo/demo_zoom_search.mp4): 13 s animation rebuilt from a logged Thor run (E3) that shows each zoom step. Slide 13.

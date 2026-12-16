# Guided-Structured Templates for Function Calling — Reimplementation on Google ADK

**Agentic AI (5054485801), Fall 2026, Soongsil University — Prof. Jeong Sun-Tae**
Student: HUYNH NHAT QUANG (`1102649008`)

## Paper

Dang et al., *Improving Large Language Models Function Calling and Interpretability via
Guided-Structured Templates*, EMNLP 2025 ([arXiv:2509.18076](https://arxiv.org/abs/2509.18076)).
The paper argues that free-form chain of thought is not enough for function calling, and
guides the model through a fixed 7-step curriculum (identify functions → decide relevance →
read documentation → analyse parameters → extract and convert values → draft → revalidate)
before it writes the call.

## What this project does

| Part | Content |
|---|---|
| Reimplementation | The paper's prompting method (*Template-Based Curricula Prompting*, "Detail" template) and its two baselines, *No Thought* and *CoT*, run as Google ADK agents with Gemini. |
| Benchmark | 7 BFCL categories used by the paper (simple, multiple, parallel, live_simple, live_multiple, irrelevance, live_irrelevance), 20 seeded cases each (the first 20 of a 40-case seeded sample), scored with an AST checker, strict and lenient answer reading, exact McNemar tests. |
| Extension (ours) | **Revalidation Loop**: Step 7 of the template is done by code. A validator checks each call against the function schema (never the answer key) and sends the problems back to the model for one correction. Ablation: the same loop on *No Thought* (implemented, not run because of API quota). |
| Demo | `adk web` shop assistant with 3 local tools; the validator runs as a `before_tool_callback`. |
| Not reproduced | ToolGT dataset construction and fine-tuning (needs about 8×A100), Nexus benchmark, Java/JavaScript categories. |

## Results

Main run: **n = 20 cases per category, 140 cases per condition**, 4 conditions, Gemini
`gemini-3.5-flash-lite`, temperature 0 (`execution_files/run_n20.sh`; free-tier quota did not allow
the planned 40 per category). Numbers are strict-reading accuracy (%) from
`others/results_n20/summary.md`; output tokens are means per case. Full tables, error analysis and
limitations: [docs/results.md](docs/results.md).

| Condition | Non-Live | Live | Relevancy | Average | Output tokens |
|---|---|---|---|---|---|
| No Thought | 93.3 | 87.5 | 85.0 | 89.3 | 30 |
| CoT | 93.3 | 82.5 | 87.5 | 88.6 | 145 |
| Template (Detail) | **95.0** | **90.0** | **90.0** | **92.1** | 326 |
| Template + Revalidation | 95.0 | 80.0 | 90.0 | 89.3 | 348 |

Template (Detail) scores highest (92.1% strict, 92.9% lenient), but the gain over No Thought and
CoT is not statistically significant at this sample size (exact McNemar p = 0.23–0.34). The
Revalidation Loop fired on only 1 of 140 cases, and that one was a false alarm caused by a BFCL
schema that disagrees with its own answer key.

Demo video: <https://drive.google.com/file/d/1GtoiKgdv-pKMS6l8rs2ynsxTTX8jRPU3/view?usp=sharing>

## Quick start

```bash
cd src
uv venv --python 3.12 && source .venv/bin/activate   # or python -m venv .venv
uv pip install -r requirements.txt
cp .env.example .env                                   # add GOOGLE_API_KEY
python -m pytest -q                                    # offline tests
# BFCL cases are bundled in src/data/bfcl_subset/: no download needed (works when Hugging Face is blocked)
bash ../execution_files/run_all.sh                     # data, checks, pilot, full run, report
bash ../execution_files/run_n20.sh                     # the n=20 run reported above
adk web agents                                         # live demo
```

## Folder layout

```
README-EN.md         this page
src/                 code (gst/ evaluation package, agents/demo_agent/, tests/)
presentation/        1102649008_final.pptx and .pdf
docs/                features, architecture, build, run, results, references
execution_files/     run_all.sh / run_all.ps1 / run_n20.sh / overnight.sh
others/              results_n20/ (result files), validator audit, run log, demo video link
```

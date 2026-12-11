# Reproducing T2I-Copilot with Google ADK 2.0

**Course:** Agentic AI (Fall 2026), Soongsil University
**Student:** S'thembile Chikukula Mhango (1102677003)
**Paper reproduced:** Chen, Shi, Zhang, Shi. *T2I-Copilot: A Training-Free Multi-Agent Text-to-Image System for Enhanced Prompt Interpretation and Interactive Generation.* ICCV 2025.

## Overview

T2I-Copilot wraps an image model in three cooperating agents: an **Input Interpreter** that analyses the prompt and resolves ambiguities (automatically or by asking the user), a **Generation Engine** that chooses between generating and editing, and a **Quality Evaluator** that scores the result and triggers another round when it falls below a threshold.

This project re-implements that system as a **Google ADK 2.0 graph workflow** using Gemini models, then re-runs the paper's main comparison (agent system vs. direct generation, scored with VQAScore) and adds:

- **ablations** that remove one component at a time (C2-C4),
- the paper's **human-in-the-loop** mode (C5),
- one small extension: a **cost-aware stop rule** for the refinement loop (C6), based on the week 4 lecture on harness engineering.

The written paper is in [`others/paper/`](others/paper/).

![Architecture](docs/images/architecture.png)

## Quick start

```bash
cd src/t2i_copilot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # put your GOOGLE_API_KEY in .env (never upload it)
set -a; source .env; set +a

pytest -q                       # 14 offline tests, no key needed
adk web .                       # interactive demo with human-in-the-loop
python -m t2i_copilot.run_experiments --prompts data/drawbench.csv --conditions direct full --limit 20
```

Full instructions: [`docs/build.md`](docs/build.md) and [`docs/run.md`](docs/run.md).

## Folder contents

| Folder | Contents |
| --- | --- |
| `src/t2i_copilot/` | Source code, tests, `requirements.txt`, `.env.example` |
| `docs/` | `features.md`, `architecture.md`, `build.md`, `run.md`, `references.md`, `images/` |
| `presentation/` | Proposal and final slides (`.pptx` and `.pdf`) |
| `execution_files/` | `run.sh` to launch the demo or the experiments |
| `others/` | The paper (`others/paper/`), results tables and sample outputs once experiments are run |

## Status

The implementation is complete and the 14 offline tests pass. The ADK demo ran end to end on Gemini: on the prompt "a Mustang in the desert at sunset" the agent found the horse-or-car ambiguity, asked the user, and produced an image accepted in round 1 (alignment 10.0, aesthetics 9.5, about 3,400 tokens). Sample images are in `others/samples/`. The full C0-C6 benchmark on DrawBench and GenAI-Bench with VQAScore was not run, so this work makes no claim about the paper's +9.11% result; the harness to run it is included.

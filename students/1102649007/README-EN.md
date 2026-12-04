# Does planning still help? Reproducing Plan-and-Solve prompting with Google ADK

> A Google ADK 2.0 agent that rebuilds Plan-and-Solve prompting (Wang et al., ACL 2023) and tests whether its "plan first, then solve" gain still holds on 2026 models.

- **Course**: Agentic AI (에이전틱AI), Prof. 정선태, Soongsil University, Fall 2026
- **Student ID**: 1102649007
- **GitHub ID**: @TQuy
- **Name**: Nguyen The Quy
- **Date**: 2026-12-02

## 📌 Overview

- **Problem**: In 2023, asking GPT-3 to make a plan before solving a math word problem raised its accuracy by up to 7 points. That model is retired. Does the gain survive on current models?
- **Agentic behavior**: The agent follows a plan-then-execute pattern. A model call writes a plan and carries it out. A routing step then decides whether a second model call is needed to get the final answer, and code reads and checks the answer. A harness around the agent paces the calls, respects the free API quota, switches keys and resumes across days without human help.
- **Result**: **The gain does not reproduce.** On Gemini 3.5 Flash Lite and Gemma 4 26B, the three prompts score within about one point of each other, and no difference is significant. On the valid questions, both models are at 97 to 99 percent with any prompt. Most remaining errors are flawed benchmark questions. The paper's answer-reading step, written for 2023 models, can even fake the gain.

## 🏗️ Architecture

- **LLM / framework**: Google ADK 2.0 (graph workflow), with Gemini 3.5 Flash Lite and Gemma 4 26B through the free Google AI Studio API
- **Agent design**: a single workflow of six nodes. Two are model calls: reasoning, then answer. Four are code: building the prompt, routing, reading the answer, reporting it.
- **Tools / external APIs / MCP servers**: none besides the model. Routing and answer reading are deterministic code, to keep the measurement clean.
- **Memory / RAG**: none. Each question runs in a fresh session.

```mermaid
flowchart LR
    S((START)) --> B[Build prompt<br/><i>code</i>] --> R[Reason<br/><b>model call 1</b>] --> C{Answer already<br/>in the text?}
    C -->|yes| P[Read answer<br/><i>code</i>]
    C -->|no| A[Answer<br/><b>model call 2</b>] --> P
    P --> D[Done]
```

Details: [docs/architecture.md](docs/architecture.md).

## ⚙️ How to run

Linux, Python 3.11. A free Google AI Studio key is needed only for the demo and new runs.

```bash
cd src
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
git clone https://github.com/AGI-Edgerunners/Plan-and-Solve-Prompting.git external/Plan-and-Solve-Prompting

cp .env.example .env              # put your key in .env (never commit .env)
../execution_files/check_install.sh   # no API calls: fake-model run, scorer check, summary
../execution_files/run_demo.sh        # live demo in the ADK web interface
```

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Free Google AI Studio API key |
| `GOOGLE_API_KEY_2` | Optional second key, used after the first reaches its daily cap |
| `PAS_MODEL` | Optional demo model (default `gemini-3.5-flash-lite`) |

Details: [docs/build.md](docs/build.md) and [docs/run.md](docs/run.md).

## 🎬 Demo

- Demo video: [others/demo_2026-12-01.webm](others/demo_2026-12-01.webm)
- Example run:
  - **Input:** "Mike bought 5 face masks while Johnny bought 2 more than thrice as many as Mike. How many face masks did Johnny buy?"
  - **Output:** the model's plan and step-by-step solution, then "Final answer: 17.0 (answer read via second_call)". This takes two model calls and about 10 seconds.

## 📊 Results and evaluation

Accuracy in percent with Gemini 3.5 Flash Lite. "Fallback" reads the answer from the reasoning when the paper's answer step returns none.

| Dataset | Prompt | 2023 paper (GPT-3) | 2026 strict | 2026 with fallback |
|---|---|---|---|---|
| AQuA (254) | Step by step | 38.9 | 76.8 | 87.8 |
| AQuA (254) | Plan (PS) | 42.5 | 74.8 | 88.6 |
| AQuA (254) | Detailed plan (PS+) | 46.0 | 72.4 | 88.2 |
| GSM8K (100) | Step by step | 56.4 | 95.0 | 95.0 |
| GSM8K (100) | Plan (PS) | 58.2 | 94.0 | 94.0 |
| GSM8K (100) | Detailed plan (PS+) | 59.3 | 95.0 | 95.0 |

- No paired McNemar test between prompts is significant, on either model.
- 89 of 106 remaining wrong answers come from flawed questions. About 11 percent of AQuA has a wrong key or no correct option.
- Limits: the original model is retired, only one column of the paper's table can be re-marked, the samples are small, and the error labels come from AI review.

Full results, the second model and the error analysis: [docs/results.md](docs/results.md).

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code and all results | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation: [features](docs/features.md), [architecture](docs/architecture.md), [build](docs/build.md), [run](docs/run.md), [results](docs/results.md), [references](docs/references.md) | [`docs/`](docs/) |
| Launch scripts | [`execution_files/`](execution_files/) |
| Demo video | [`others/`](others/) |

## 📚 References

- Lei Wang et al. "Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning by Large Language Models." ACL 2023. arXiv 2305.04091. Code: https://github.com/AGI-Edgerunners/Plan-and-Solve-Prompting
- Takeshi Kojima et al. "Large Language Models are Zero-Shot Reasoners." NeurIPS 2022.
- Google Agent Development Kit: https://google.github.io/adk-docs/

Full list, licences and the AI tools used: [docs/references.md](docs/references.md).

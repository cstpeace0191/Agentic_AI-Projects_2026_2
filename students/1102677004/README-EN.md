# Paper Presentation Agent (Google ADK)

> One-line summary: give it a research paper PDF and it produces a slide deck (PPTX) and a per-slide speaking script, with every stage checked by code rules and one shared verifier agent before the next stage starts.

- **Student ID**: 1102677004
- **GitHub ID**: @junn0s
- **Name**: (optional)

[한국어 README](README-KR.md)

## 📌 Overview

- **Problem**: Preparing a paper talk means reading the PDF, picking the key points, laying out slides and writing what to say. An LLM can do each step, but in a single pass a wrong number or a badly cropped figure made early is carried silently into the final slides.
- **Agentic behavior**:
  - **Five LLM agents with separate roles** on one Google ADK `Workflow` graph: `designer`, `organizer`, `slide_planner`, `script_writer` and a shared `verifier`.
  - **Verify, then move on**: each of the four stages (extract → summarize → plan slides → write script) passes code rule checks and the verifier agent. On failure the issue list goes back to the same stage, which reworks its output (at most 2 retries).
  - **Tool use**: the `designer` lists five style skills through ADK `SkillToolset`, loads the one that fits the request and picks the design options. The verifier returns a corrected crop box for a bad figure, and code re-crops it.
  - **Human in the loop** (ADK `RequestInput`): the run pauses for design approval, and again when a stage still fails after the retries.
- **Why it is better**:
  - *vs. a single chatbot prompt*: the output of every stage is checked against the source paper, each summary sentence keeps its evidence pages, and a failed stage is redone instead of passed on.
  - *vs. a fixed rule-based script*: rules catch what is countable (page count, slide count, word budget, numbers that are not in the paper); the verifier catches what needs reading (distorted meaning, a figure that does not match its caption).
  - The idea comes from the multi-stage task solving and review patterns described in the presented survey (arXiv 2412.17481). The survey itself does not propose this system.

## 🏗️ Architecture

- **LLM / framework**: Gemini (`gemini-flash-latest` by default, set with `ADK_MODEL`) through **Google ADK 2.14** (`Workflow`, `Agent`, `Event`, `RequestInput`, `SkillToolset`). UI in Streamlit.
- **Agent design**: multi-agent, one workflow graph with 20 nodes (15 function nodes + 5 LLM agents). Code decides the order, branching and retry count; the agents only write content and judge quality.

  | Agent | Role | Output schema |
  |---|---|---|
  | `designer` | Loads one style skill and picks the design options | `DesignSpec` |
  | `organizer` | Summarizes the paper into key points with evidence pages | `PaperSummary` |
  | `slide_planner` | Plans each slide: title, bullets, layout, figure | `SlidePlan` |
  | `script_writer` | Writes the script for each slide | `Script` |
  | `verifier` | Checks any stage against that stage's criteria and the paper | `Verdict` (`passed`, `issues`) |

- **Tools / external APIs / MCP servers**: Gemini API; ADK `SkillToolset` with 5 style skills (`src/paper_agent/skills/`); PyMuPDF for PDF extraction; headless Chrome + python-pptx to draw the slides. No MCP servers.
- **Memory / RAG**: none. Stage results are shared through the ADK session state (`ctx.state`), and every request, output and verdict is saved under `runs/<run name>/`. There is no vector database.

![architecture](docs/images/architecture.png)

Details: [docs/architecture.md](docs/architecture.md).

## ⚙️ How to run

Tested with Python 3.13 on macOS and Python 3.11 on Linux (Google ADK needs Python 3.11 or later). Real runs need Google Chrome (or Chromium / Edge), because the slides are drawn as HTML and printed with headless Chrome. The tests do not need it.

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m tests.test_offline     # the whole graph with a fake model
python -m tests.test_ui          # the UI buttons for the human answers
# or both at once:  pytest
```

The tests need no API key, no network and no Chrome. The input paper is included (`src/papers/2412.17481.pdf`). Where Chrome is missing or cannot start, the tests draw plain placeholder slides so the graph logic is still checked. Each command ends with a line starting with `PASSED`.

To replay the offline result, run `PA_EXTRA_RUNS="$PWD/.cache/test_runs" streamlit run app.py` and choose **지난 실행 (Recorded runs) → `a_rework` → 다시 보기 (Replay)**.

To make a new deck with Gemini, set your API key in `.env` and choose the web UI or command line.

```bash
cp .env.example .env             # put your Gemini API key in .env (never commit .env)
streamlit run app.py             # web UI
python run_pipeline.py papers/2412.17481.pdf --minutes 10    # or the command line
```

For unattended CLI runs, add `--auto-approve` to approve the design automatically.

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey). Required for real runs, not for the offline tests. |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE` (use the Gemini API, not Vertex AI). |
| `ADK_MODEL` | Optional. Model name; default `gemini-flash-latest`. |
| `CHROME_PATH` | Optional. Path to Chrome / Chromium / Edge if it is not in a standard location. |

More options and expected output: [docs/run.md](docs/run.md).

## 🎬 Demo

- Demo video: [others/demo_1.8x.mp4](others/demo_1.8x.mp4) (32 s, a recorded run replayed at 1.8x)
- [YouTube demo video (1x speed)](https://youtu.be/1OGKIlbyK9U)
- Example run (input → output), survey paper arXiv 2412.17481, 10-minute talk:

  ```text
  input    papers/2412.17481.pdf  --minutes 10          (13 pages)
  stage 1  13 pages, 4 figures/tables                   verifier: pass
  design   academic-classic skill, evergreen palette    human: approved
  stage 2  6 sections, 19 key points                    verifier: pass
  stage 3  10 slides, 1 with a figure                   verifier: pass
  stage 4  10 scripts, 1108 words                       verifier: pass
  output   slides.pptx + script.md + report.md          (2 min 17 s)
  ```

  The files of this run are in [others/sample_run/](others/sample_run/).

![final deck](docs/images/final_deck.png)

## 📊 Results and evaluation

There is no benchmark. The system was checked with offline tests and with recorded real runs on three papers.

- **Offline tests** (`python -m tests.test_offline`, `python -m tests.test_ui`): a fake model drives the real graph through the normal flow with reworks, the stop branch and the continue branch, and the UI buttons for the human answers. All pass.
- **Real runs** (Gemini, 2026-11-29):

  | Paper | Time | Model calls | Result | What the verification did |
  |---|---|---|---|---|
  | arXiv 2412.17481 (13 pages) | 2 min 17 s | 10 | 10 slides, 1108-word script | All stages passed on the first attempt |
  | arXiv 2602.14690 (10 pages) | 3 min 43 s | 14 | 9 slides, 1175-word script | Stage 1: the verifier saw that the crop of Figure 5 also contained Figure 4 and returned the correct box; code re-cropped it and the second check passed. The human asked for one design change. |

- **A wrong number that was caught** (run of 2026-11-19, arXiv 2412.17481): the paper says 10⁶ agents, but PDF text extraction dropped the superscript and the text became "106 agents". The stage 2 verifier missed it; the stage 3 verifier caught it and the reworked slide says 10^6. This is why every stage is verified, and it also shows that the verifier is not perfect.

  ![106 agents case](docs/images/case_106_agents.png)

- **Limitations**:
  - The verifier is an LLM and can be wrong (see the case above).
  - The number check is a text comparison: it knows whether a number appears in the paper, not whether it is used with the right meaning.
  - Figure regions are estimated from captions and nearby graphics, so adjacent figures can be merged. The verifier usually catches this and the figure is re-cropped.
  - Each slide is one picture, so the text cannot be edited in PowerPoint. To change content, run again.
  - Chrome is required. The session is kept in memory, so an interrupted run cannot be resumed (results and logs stay on disk).

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (features, architecture, build, run, references) | [`docs/`](docs/) |
| Executables | [`execution_files/`](execution_files/) (none: the project runs from source) |
| Other files (demo video, sample run output) | [`others/`](others/) |

## 📚 References

- S. Chen, Y. Liu, W. Han, W. Zhang, T. Liu. *A Survey on LLM-based Multi-Agent System: Recent Advances and New Frontiers in Application.* arXiv:2412.17481. https://arxiv.org/abs/2412.17481
- Google Agent Development Kit (ADK) documentation: https://google.github.io/adk-docs/
- Full list with libraries and AI tools used: [docs/references.md](docs/references.md)

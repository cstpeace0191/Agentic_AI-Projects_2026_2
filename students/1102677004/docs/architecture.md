# Software architecture

The whole pipeline is **one Google ADK `Workflow` graph** defined in `src/paper_agent/agent.py`.

> The LLM decides *what to write*. Code decides *what runs next and whether it passes*.

The agents only produce content and judge quality. The order of execution, what data each agent sees, branching and the retry count are all plain Python.

## 1. Overall structure

![pipeline](images/architecture.png)

| Step | Who | Output | Checked by |
|---|---|---|---|
| Stage 1: PDF extraction | code (PyMuPDF) | page text, page images, figure/table crops | rules + verifier (looks at the crops) |
| Design | `designer` agent + one style skill | design spec, 3 sample slides | the human (approve or ask for changes) |
| Stage 2: content summary | `organizer` agent | key points with evidence pages | rules + verifier |
| Stage 3: slide plan | `slide_planner` agent | per-slide title, bullets, layout, figure | rules + verifier |
| Stage 4: script | `script_writer` agent | one script per slide | rules + verifier |
| Output | code (HTML → Chrome → PPTX) | `slides.pptx`, `script.md`, `report.md` | |

## 2. Workflow graph (20 nodes)

![workflow graph](images/workflow_graph.png)

- 15 function nodes (code) and 5 LLM agent nodes. The LLM is called only in those 5 nodes.
- The edges are in `agent.py`, `root_agent = Workflow(edges=[...])`.
- A node picks a branch by returning `Event(output=..., route="NAME")`. All four branch points (`rule_check`, `decide`, `design_decision`, `continue_decision`) are Python `if` statements. No LLM chooses the next node.

### Shared verification: `rule_check` → `verifier` → `decide`

All four stages go through the same three nodes.

1. **`rule_check`** (code, `checks.py`) saves the stage output and runs the rules for that stage.

   | Stage | Rules |
   |---|---|
   | 1 | every page extracted, no empty page text, figure files open as images |
   | 2 | every key point has evidence pages, no number that is missing from the paper |
   | 3 | slide count for the talk length, numbering, text amount per slide, valid figure ids, data that fits the chosen layout |
   | 4 | one script per slide, total words within the budget (130 words per minute) |

   A broken rule goes straight to `decide` (`RULE_ONLY`); the verifier is not called. Cheap checks run first.

2. **`verifier`** (LLM) is a single agent reused for every stage. Only the request changes: the criteria of the stage (`prompts.CRITERIA`), the paper text and the stage output. It always answers with `Verdict {passed, issues[{target, problem, suggestion, box_2d}]}`. It judges whether the meaning and evidence of the paper are preserved, not whether the wording differs. In stage 1 it compares each cropped figure with the full page image.

3. **`decide`** (code) picks the route:

   | Condition | Decision |
   |---|---|
   | passed and no issues | next stage |
   | failed, attempt < `MAX_RETRIES` (2) | same stage again, with the issue list |
   | stage 1 figure still wrong after the retries | use the whole page for that figure and go on |
   | otherwise | ask the human (`ask_continue`) |

   `passed = verdict.passed and not issues`: if the verifier says "passed" but lists issues, it counts as a failure.

### Human in the loop (ADK `RequestInput`)

- **`ask_design`**: shows the design sample and waits. Approve → stage 2. A change request goes back to `designer` with the comment.
- **`ask_continue`**: after two failed retries, shows the open issues and waits. Continue → next stage (recorded in the report). Stop → `halt_for_review`.

The run stays paused until the answer arrives, so "a human must approve before stage 2" is enforced by the graph.

### Skills (ADK `SkillToolset`)

`paper_agent/skills/` holds five style skills (`academic-classic`, `bold-vivid`, `dark-tech`, `minimal-clean`, `warm-friendly`), each a `SKILL.md`. The `designer` first sees only names and descriptions, loads the one skill that fits with `load_skill`, then picks named options (palette, fonts, cover, content frame, bullets, density). The agent picks names only; the real colors and shapes are in `design.py` and `slide_html.py`.

## 3. Code structure

![code architecture](images/code_architecture.png)

| File | Role |
|---|---|
| `paper_agent/agent.py` | The graph: function nodes, edges, verdict routing and retries |
| `paper_agent/agents.py` | The 5 LLM agents (instruction + output schema) |
| `paper_agent/prompts.py` | Builds every request; holds the verifier criteria for each stage |
| `paper_agent/schemas.py` | Pydantic data formats passed between stages |
| `paper_agent/checks.py` | Rule checks in code |
| `paper_agent/extract.py` | Stage 1: PDF text, page images, figure crops and re-crops |
| `paper_agent/design.py` | Design catalog (palettes, fonts, layouts) and normalization |
| `paper_agent/slide_html.py` | Draws the slides as HTML/CSS |
| `paper_agent/pptx_builder.py` | HTML → PDF (Chrome) → PNG → PPTX; design sample; script file |
| `paper_agent/runlog.py` | Saves requests, outputs and verdicts; writes the report |
| `paper_agent/config.py` | Model name, `MAX_RETRIES`, words per minute |
| `paper_agent/skills/` | 5 style skills (`SKILL.md`) |
| `run_pipeline.py` | Runs the graph with the ADK `Runner`; resumes after a human answer; CLI |
| `app.py` | Streamlit UI: start, progress, human answers, result, replay of past runs |
| `tests/` | Fake-model tests of the graph and of the UI buttons |

## 4. LLM call flow

Each agent is an ADK `Agent` with a fixed `instruction`, an `output_schema` (the answer is JSON in a known format) and `include_contents="none"` (it sees only the request built by code, not earlier turns).

| Agent | Paper text | Summary | Slide plan | Figures |
|---|---|---|---|---|
| `designer` | first 1200 characters of page 1 | | | |
| `organizer` | full | | | |
| `slide_planner` | | ✓ | | list only (id, caption, page) |
| `script_writer` | | ✓ | ✓ | |
| `verifier` | full (stages 2–4) | ✓ | ✓ | the images (stages 1 and 3) |

Work agents see only verified results of earlier stages. Only the verifier always goes back to the source paper.

Model calls for one paper without rework: 10 (designer 3, work agents 3, verifier 4). Each design change request adds 3, each rework of stages 2–4 adds 2, each rework of stage 1 adds 1.

## 5. Data flow

Results are shared through `ctx.state` (ADK session state):

| Key | Content | Written by |
|---|---|---|
| `pdf_path`, `minutes`, `run_dir`, `style_preset`, `style_text` | input | `start_run` |
| `stage`, `attempt`, `issues` | current stage, retry count, issues to fix | `decide` |
| `extraction`, `summary`, `slides`, `script` | outputs of stages 1–4 | `rule_check` |
| `design`, `design_round`, `design_feedback` | design and change requests | `design_sample`, `design_decision` |
| `checked_by`, `halt_issues`, `accepted_by_human` | who judged, open issues, stages the human let through | `rule_check`, `decide`, `continue_decision` |

Evidence from the paper is kept all the way:

| Stage | Evidence kept |
|---|---|
| 1 | text with page markers (`[Page N]`); each figure with its file path and source page |
| 2 | evidence pages on every key point (`KeyPoint.pages`) |
| 3 | source pages and figure id on every slide (printed on the slide as `Paper pp. N`) |
| 4 | scripts matched to slides by `slide_number` |

## 6. Run log

Every run writes a folder; the UI and the replay read only these files.

```text
runs/<time>_<paper>/
  timeline.jsonl                       order of events and verdicts
  stage1_extract/   pages/ figures/ attemptN_output.json attemptN_verdict.json
  design/           attemptN_request.md attemptN_output.json attemptN_answer.json roundN/slide-*.png
  stage2_organize/  attemptN_request.md attemptN_output.json attemptN_review_request.md attemptN_verdict.json
  stage3_slides/    (same)
  stage4_script/    (same)
  final/            slides.pptx slides.pdf slides.html script.md slides.json design.json report.md
```

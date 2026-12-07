"""Workflow graph: nodes, edges, verdict routing and retries.

Code controls the order, branching and retry count; the LLM agents only write content and judge quality.
"""
import json
from datetime import datetime
from pathlib import Path

from google.adk import Context, Event, Workflow
from google.adk.events import RequestInput

from . import checks, design, prompts, runlog
from .agents import designer, organizer, script_writer, slide_planner, verifier
from .config import MAX_RETRIES, RUNS_DIR
from . import extract as pdf_tools
from .pptx_builder import build_pptx, build_sample, find_chrome, write_script
from .schemas import Figure, HumanAnswer, Verdict


STAGES = ["extract", "organize", "slides", "script"]
OUTPUT_KEY = {"extract": "extraction", "organize": "summary", "slides": "slides", "script": "script"}


def start_run(ctx: Context, node_input: str):
    """Input: {"pdf_path": "papers/x.pdf", "minutes": 10} or the text "papers/x.pdf 10"; creates the run folder."""
    pdf_path, minutes, run_dir, style_preset, style_text = _parse_input(node_input)
    run_dir = Path(run_dir) if run_dir else RUNS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}_{Path(pdf_path or 'upload').stem}"
    run_dir.mkdir(parents=True, exist_ok=True)
    if not pdf_path:
        pdf_path = _save_attached_pdf(ctx, run_dir)
    if not pdf_path or not Path(pdf_path).is_file():
        raise ValueError(f"PDF file not found: {node_input!r}")
    find_chrome()
    ctx.state["pdf_path"] = str(pdf_path)
    ctx.state["minutes"] = minutes
    ctx.state["run_dir"] = str(run_dir)
    ctx.state["stage"] = "extract"
    ctx.state["attempt"] = 0
    ctx.state["issues"] = []
    ctx.state["style_preset"] = style_preset
    ctx.state["style_text"] = style_text
    ctx.state["design"] = {}
    ctx.state["design_round"] = 0
    ctx.state["design_feedback"] = ""
    ctx.state["halt_issues"] = []
    runlog.log(str(run_dir), "start", pdf_path=str(pdf_path), minutes=minutes,
               style_preset=style_preset, style_text=style_text)
    return {"pdf_path": str(pdf_path), "minutes": minutes, "run_dir": str(run_dir)}


def extract_pdf(ctx: Context):
    """First attempt extracts the whole PDF; a retry only re-crops the flagged figures."""
    state = ctx.state
    out_dir = runlog.stage_dir(state["run_dir"], "extract")
    runlog.log(state["run_dir"], "work", "extract", state["attempt"], retry_issues=len(state["issues"]))
    if state["attempt"] == 0:
        extraction = pdf_tools.extract_pdf(state["pdf_path"], str(out_dir)).model_dump()
    else:
        extraction = state["extraction"]
        for issue in state["issues"]:
            _recrop(state, extraction, issue["target"], issue.get("box_2d"))
    return extraction


def design_request(ctx: Context):
    """Build the designer request, including the human's change request if any."""
    state = ctx.state
    request = prompts.design_request(state)
    runlog.save(state["run_dir"], "design", state["design_round"], "request", request)
    runlog.log(state["run_dir"], "work", "design", state["design_round"],
               feedback=state["design_feedback"])
    return request


def design_sample(ctx: Context, node_input: dict):
    """Render a sample (cover + 2 body slides) with the chosen design."""
    state = ctx.state
    run_dir, round_no = state["run_dir"], state["design_round"]
    fixes = design.check_design(node_input)
    spec = design.normalize(node_input)
    state["design"] = spec
    runlog.save(run_dir, "design", round_no, "output", spec)

    folder = runlog.stage_dir(run_dir, "design") / f"round{round_no + 1}"
    folder.mkdir(parents=True, exist_ok=True)
    extraction = state["extraction"]
    title = extraction.get("title") or Path(state["pdf_path"]).stem
    images = []
    try:
        images = build_sample(spec, title, extraction, str(folder / "sample.pptx"), str(folder))
    except Exception as e:
        runlog.log(run_dir, "warning", message=f"Design sample failed: {e}")
    runlog.log(run_dir, "output", "design", round_no, design=spec, images=images, fixes=fixes,
               summary=f"{spec['style_name']} · {spec['palette']} · {spec['cover_layout']} cover · "
                       f"{spec['content_layout']} slides · {spec['density']}")
    return {"design": spec, "images": images}


async def ask_design(ctx: Context, node_input: dict):
    """Pause and ask the human; the answer goes to design_decision."""
    state = ctx.state
    runlog.log(state["run_dir"], "ask", "design", state["design_round"], images=node_input["images"],
               message="Approve this design?")
    yield RequestInput(message="Approve this slide design? Reply approve=true, or approve=false with a "
                               "comment saying what to change.",
                       payload={"kind": "design", **node_input}, response_schema=HumanAnswer)


def design_decision(ctx: Context, node_input):
    """Approve -> stage 2; change request -> back to the designer."""
    state = ctx.state
    answer = _read_answer(node_input)
    round_no = state["design_round"]
    runlog.save(state["run_dir"], "design", round_no, "answer", answer)
    runlog.log(state["run_dir"], "answer", "design", round_no, **answer)
    if answer["approve"]:
        state["stage"] = "organize"
        state["attempt"] = 0
        yield Event(message=f"✅ Design approved by the human reviewer (round {round_no + 1})")
        yield Event(output=state["design"], route="APPROVED")
    else:
        state["design_round"] = round_no + 1
        state["design_feedback"] = answer["comment"]
        yield Event(message=f"✏️ Human reviewer asked for a design change: {answer['comment']}")
        yield Event(output=answer, route="REVISE")


def organize_request(ctx: Context):
    return _log_request(ctx, prompts.organize_request(ctx.state))


def slides_request(ctx: Context):
    return _log_request(ctx, prompts.slides_request(ctx.state))


def script_request(ctx: Context):
    return _log_request(ctx, prompts.script_request(ctx.state))


def rule_check(ctx: Context, node_input: dict):
    """Save the stage output and run the rule checks; on pass, hand over to the verifier."""
    state = ctx.state
    stage, attempt, run_dir = state["stage"], state["attempt"], state["run_dir"]
    state[OUTPUT_KEY[stage]] = node_input
    runlog.save(run_dir, stage, attempt, "output", node_input)
    runlog.log(run_dir, "output", stage, attempt, summary=_describe(stage, node_input))

    extraction, minutes = state["extraction"], state["minutes"]
    if stage == "extract":
        issues = checks.check_extract(node_input)
    elif stage == "organize":
        issues = checks.check_summary(node_input, extraction)
    elif stage == "slides":
        issues = checks.check_slides(node_input, extraction, minutes)
    else:
        issues = checks.check_script(node_input, state["slides"], minutes)

    if issues:
        # a rule failure skips the verifier
        state["checked_by"] = "rule"
        return Event(output={"passed": False, "issues": issues}, route="RULE_ONLY")
    # nothing was cropped, so there is nothing for the verifier to look at
    if stage == "extract" and all(f["source"] == "full-page" for f in node_input["figures"]):
        state["checked_by"] = "rule"
        return Event(output={"passed": True, "issues": []}, route="RULE_ONLY")

    request = prompts.review_request(state)
    runlog.save(run_dir, stage, attempt, "review_request", prompts.request_text(request))
    state["checked_by"] = "verifier"
    runlog.log(run_dir, "review", stage, attempt)
    return Event(output=request, route="LLM_REVIEW")


def decide(ctx: Context, node_input: Verdict):
    """Route on the verdict: pass -> next stage, fail -> retry (up to MAX_RETRIES), then ask the human."""
    state = ctx.state
    stage, attempt, run_dir = state["stage"], state["attempt"], state["run_dir"]
    issues = [i.model_dump(exclude_none=True) for i in node_input.issues]
    passed = node_input.passed and not issues

    if passed:
        decision = "next"
    elif attempt < MAX_RETRIES:
        decision = "retry"
    elif stage == "extract" and state["checked_by"] == "verifier":
        # a bad crop never stops the run: use the whole page instead
        decision = "next"
        _use_full_pages(state, issues)
    else:
        decision = "halt"

    verdict = {"passed": passed, "issues": issues, "checked_by": state["checked_by"], "decision": decision}
    runlog.save(run_dir, stage, attempt, "verdict", verdict)
    runlog.log(run_dir, "verdict", stage, attempt, **verdict)

    if decision == "retry":
        state["attempt"] = attempt + 1
        state["issues"] = issues
        yield Event(message=f"❌ Stage '{stage}' failed verification (attempt {attempt + 1}) → rework\n{_bullets(issues)}")
        yield Event(output=verdict, route=stage)
    elif decision == "halt":
        state["halt_issues"] = issues
        yield Event(output=verdict, route="halt")
    else:
        state["attempt"] = 0
        state["issues"] = []
        next_stage = STAGES[STAGES.index(stage) + 1] if stage != STAGES[-1] else "build"
        if stage == "extract":
            next_stage = "design"
        state["stage"] = next_stage
        yield Event(message=f"✅ Stage '{stage}' passed verification (attempt {attempt + 1})")
        yield Event(output=verdict, route=next_stage)


def build_outputs(ctx: Context):
    """Build the PPTX and the script file from the verified slide plan and script."""
    state = ctx.state
    final = Path(state["run_dir"]) / "final"
    final.mkdir(parents=True, exist_ok=True)
    for key in OUTPUT_KEY.values():
        (final / f"{key}.json").write_text(json.dumps(state[key], ensure_ascii=False, indent=2), encoding="utf-8")
    (final / "design.json").write_text(json.dumps(state["design"], ensure_ascii=False, indent=2), encoding="utf-8")
    pptx_path = str(final / "slides.pptx")
    build_pptx(state["slides"], state["script"], state["extraction"], pptx_path, state["design"],
               str(final / "preview"))
    script_path = write_script(state["slides"], state["script"], str(final / "script.md"))
    accepted = state.get("accepted_by_human", [])
    report = runlog.write_report(state["run_dir"], "completed" + (
        f" (stage {', '.join(accepted)} accepted by the human reviewer with open issues)" if accepted else ""))
    runlog.log(state["run_dir"], "done", pptx=pptx_path, script=script_path, report=report)
    return Event(message=f"🎉 Done\n- Slides: {pptx_path}\n- Script: {script_path}\n- Report: {report}")


async def ask_continue(ctx: Context, node_input: dict):
    """Retries are used up: show the remaining issues and ask the human whether to continue."""
    state = ctx.state
    runlog.log(state["run_dir"], "ask", state["stage"], state["attempt"], issues=node_input["issues"],
               message=f"Stage '{state['stage']}' still fails after {MAX_RETRIES} retries. Continue anyway?")
    yield RequestInput(message=(f"Stage '{state['stage']}' still fails verification after {MAX_RETRIES} retries. "
                                "Reply approve=true to continue with the current result, or approve=false to stop."),
                       payload={"kind": "failed_stage", "stage": state["stage"], "issues": node_input["issues"]},
                       response_schema=HumanAnswer)


def continue_decision(ctx: Context, node_input):
    """Continue -> next stage with the current output; stop -> halt_for_review."""
    state = ctx.state
    stage, issues = state["stage"], state["halt_issues"]
    answer = _read_answer(node_input)
    runlog.save(state["run_dir"], stage, state["attempt"], "human_decision", {**answer, "issues": issues})
    runlog.log(state["run_dir"], "answer", stage, state["attempt"], **answer)
    if not answer["approve"]:
        yield Event(output={"issues": issues}, route="STOP")
        return
    state["accepted_by_human"] = state.get("accepted_by_human", []) + [stage]
    state["attempt"] = 0
    state["issues"] = []
    next_stage = "design" if stage == "extract" else STAGES[STAGES.index(stage) + 1] if stage != STAGES[-1] else "build"
    state["stage"] = next_stage
    yield Event(message=f"⚠️ Human reviewer chose to continue although stage '{stage}' has {len(issues)} open issue(s)")
    yield Event(output={"issues": issues}, route=next_stage)


def halt_for_review(ctx: Context, node_input: dict):
    """The human chose to stop: write the report and end the run."""
    state = ctx.state
    report = runlog.write_report(state["run_dir"], f"halted at stage '{state['stage']}': human review needed")
    runlog.log(state["run_dir"], "halt", state["stage"], state["attempt"], issues=node_input["issues"], report=report)
    return Event(message=(f"🛑 Stopped at stage '{state['stage']}': it still fails verification after {MAX_RETRIES} "
                          f"retries.\n{_bullets(node_input['issues'])}\n- Report: {report}"))


root_agent = Workflow(
    name="paper_presentation_agent",
    description="Turns a paper PDF into presentation slides (PPTX) and a per-slide script.",
    edges=[
        # stage 1 (code), then design with human approval
        ("START", start_run, extract_pdf, rule_check),
        (design_request, designer, design_sample, ask_design, design_decision),
        (design_decision, {"APPROVED": organize_request, "REVISE": design_request}),
        # stages 2-4 (LLM agents)
        (organize_request, organizer, rule_check),
        (slides_request, slide_planner, rule_check),
        (script_request, script_writer, rule_check),
        # shared verification: rule check -> verifier -> decide
        (rule_check, {"LLM_REVIEW": verifier, "RULE_ONLY": decide}),
        (verifier, decide),
        # decide routes to the next stage, back to the same stage (retry), or to the human
        (decide, {
            "extract": extract_pdf,
            "design": design_request,
            "organize": organize_request,
            "slides": slides_request,
            "script": script_request,
            "build": build_outputs,
            "halt": ask_continue,
        }),
        (ask_continue, continue_decision),
        (continue_decision, {
            "design": design_request, "organize": organize_request, "slides": slides_request,
            "script": script_request, "build": build_outputs,
            "STOP": halt_for_review,
        }),
    ],
)


def _parse_input(text: str) -> tuple[str, int, str, str, str]:
    """Return (pdf_path, minutes, run_dir, style, style_text)."""
    text = (text or "").strip()
    try:
        data = json.loads(text)
        return (str(data.get("pdf_path", "")), int(data.get("minutes", 10)), str(data.get("run_dir", "")),
                str(data.get("style_preset", "")), str(data.get("style_text", "")))
    except (ValueError, AttributeError):
        pass
    words = text.split()
    minutes = int(words[-1]) if words and words[-1].isdigit() else 10
    path = " ".join(words[:-1] if words and words[-1].isdigit() else words)
    return path, minutes, "", "", ""


def _read_answer(node_input) -> dict:
    """Normalize the human's answer to approve (bool) + comment (str); plain text is accepted too."""
    if isinstance(node_input, dict) and "approve" in node_input:
        approve = node_input["approve"]
        approve = approve if isinstance(approve, bool) else str(approve).strip().lower() in ("true", "yes", "y", "1")
        return {"approve": approve, "comment": str(node_input.get("comment") or "")}
    text = str(node_input.get("result", node_input) if isinstance(node_input, dict) else node_input).strip()
    if text.lower() in ("", "y", "yes", "ok", "okay", "approve", "approved", "true"):
        return {"approve": True, "comment": ""}
    return {"approve": False, "comment": text}


def _save_attached_pdf(ctx: Context, run_dir: Path) -> str:
    content = ctx.user_content
    for part in (content.parts if content and content.parts else []):
        if part.inline_data and part.inline_data.mime_type == "application/pdf":
            path = run_dir / "input.pdf"
            path.write_bytes(part.inline_data.data)
            return str(path)
    return ""


def _log_request(ctx: Context, request: str) -> str:
    state = ctx.state
    runlog.save(state["run_dir"], state["stage"], state["attempt"], "request", request)
    runlog.log(state["run_dir"], "work", state["stage"], state["attempt"],
               retry_issues=len(state["issues"]))
    return request


def _recrop(state, extraction: dict, target: str, box_2d):
    """Re-crop a flagged figure (whole page if no box is given or on the second try)."""
    key = target.lower().replace(" ", "")
    for i, f in enumerate(extraction["figures"]):
        if f["id"] in key:
            extraction["figures"][i] = pdf_tools.recrop_figure(
                state["pdf_path"], Figure(**f), box_2d).model_dump()


def _use_full_pages(state, issues):
    """Fall back to the whole page for figures that never passed."""
    extraction = state["extraction"]
    for issue in issues:
        _recrop(state, extraction, issue["target"], None)
    state["extraction"] = extraction


def _describe(stage: str, output: dict) -> str:
    if stage == "extract":
        return f"{output['page_count']} pages, {len(output['figures'])} figures/tables"
    if stage == "organize":
        return f"{len(output['sections'])} sections, {sum(len(s['points']) for s in output['sections'])} key points"
    if stage == "slides":
        used = sum(1 for s in output["slides"] if s.get("figure_id"))
        return f"{len(output['slides'])} slides, {used} with a figure"
    return f"{len(output['scripts'])} scripts, {checks.count_words(output)} words"


def _bullets(issues: list[dict]) -> str:
    return "\n".join(f"- [{i.get('target', '')}] {i.get('problem', '')}" for i in issues)

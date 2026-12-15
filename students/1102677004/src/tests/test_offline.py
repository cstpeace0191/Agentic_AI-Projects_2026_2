"""Offline test of the whole graph with a fake model: python -m tests.test_offline  (or: pytest)

  A. normal flow: figure re-crop, one design change request then approval,
     stage 2 verifier fail + rework, stage 3 rule fail + rework
  B. stop: stage 2 fails three times -> ask the human -> stop -> halt_for_review
  C. continue: stage 2 fails three times -> ask the human -> continue to the end
  + layout rule checks (functions only)
No API key, no network and no model call. The input paper is papers/2412.17481.pdf.
Slides are rendered with Chrome when it works here; otherwise plain placeholder pages are
drawn so the graph logic is still tested (PAPER_AGENT_NO_CHROME=1 forces that path).
"""
import asyncio
import logging
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
logging.getLogger("google_adk").setLevel(logging.ERROR)

from paper_agent import agents, runlog  # noqa: E402
from tests.fake_llm import CALLS, REPLIES, FakeLlm, call  # noqa: E402
from tests.support import chrome_works, say, use_placeholder_slides  # noqa: E402

NAMES = ("designer", "organizer", "slide_planner", "script_writer", "verifier")
for _name in NAMES:
    getattr(agents, _name).model = FakeLlm(model=_name)

from run_pipeline import run  # noqa: E402

PDF = str(ROOT / "papers" / "2412.17481.pdf")
TEST_RUNS = ROOT / ".cache" / "test_runs"
if not Path(PDF).is_file():
    sys.exit(f"Missing test input: {PDF}\nIt ships with the repository; restore it, or download "
             "https://arxiv.org/pdf/2412.17481 to that path.")
REAL_SLIDES = not os.getenv("PAPER_AGENT_NO_CHROME") and chrome_works()
if not REAL_SLIDES:
    use_placeholder_slides()


def fresh_dir(name: str) -> str:
    path = TEST_RUNS / name
    shutil.rmtree(path, ignore_errors=True)
    return str(path)

PASS = {"passed": True, "issues": []}

SUMMARY = {
    "title": "A Survey on LLM-based Multi-Agent System: Recent Advances and New Frontiers in Application",
    "authors": "Shuaihang Chen, Yuanxing Liu, Wei Han, Weinan Zhang, Ting Liu",
    "one_line": "LLM-based multi-agent systems are used for solving tasks, simulation, and evaluation.",
    "sections": [
        {"title": "Background", "points": [
            {"text": "LLM-based multi-agent systems extend single agents with collaboration.", "pages": [1]}]},
        {"title": "Applications", "points": [
            {"text": "The survey groups applications into solving complex tasks, simulating scenarios, "
                     "and evaluating generative agents.", "pages": [2]}]},
    ],
}
BAD_SUMMARY = {**SUMMARY, "one_line": "LLM-MAS improve accuracy by 99.9% on every benchmark."}


def slide(n, title, bullets, fig=None, layout="points", labels=None):
    return {"number": n, "title": title, "layout": layout, "bullets": bullets, "labels": labels,
            "figure_id": fig, "source_pages": [1]}


SLIDES = {"slides": [
    slide(1, SUMMARY["title"], [SUMMARY["authors"], SUMMARY["one_line"]], layout="cover"),
    slide(2, "Why Multi-Agent Systems", ["Single agents have limits", "Collaboration adds capability",
                                         "Survey focuses on applications"],
          layout="cards", labels=["Limits", "Collaboration", "Scope"]),
    slide(3, "Application Framework", ["Solving complex tasks", "Simulating specific scenarios",
                                       "Evaluating generative agents"], "figure1", layout="figure"),
    slide(4, "Benchmarks for Solving Tasks", ["Multi-stage frameworks", "Collective decision-making",
                                              "Self-refine"], "table1", layout="figure"),
    slide(5, "Takeaways", ["application areas grouped by the survey", "kinds of agents: LLM-based"],
          layout="stats", labels=["3", "1"]),
]}
LONG_BULLET = " ".join(["word"] * 30)
BAD_SLIDES = {"slides": [*SLIDES["slides"][:4], slide(5, "Takeaways", [LONG_BULLET, "b", "c"])]}
SCRIPT = {"scripts": [{"slide_number": n, "script": " ".join(["spoken"] * 50)} for n in range(1, 6)]}


DESIGN_1 = {"style_name": "dark-tech", "palette": "midnight", "accent_color": None, "font_pairing": "modern",
            "cover_layout": "centered", "content_layout": "side-bar", "figure_side": "right",
            "bullet_style": "dash", "density": "standard", "tone": "confident and technical",
            "rationale": "Dark-tech skill: dark slides for an AI survey."}
DESIGN_2 = {**DESIGN_1, "palette": "no-such-palette", "accent_color": "#1E8E3E", "density": "concise",
            "rationale": "Reviewer asked for less text and a green accent."}


def design_turn(skill: str, design: dict) -> list:
    """One designer turn: load a skill (tool call), then answer in the schema."""
    return [call("load_skill", skill_name=skill), call("set_model_response", **design)]


def set_models(designer, organizer, planner, writer, verifier):
    """Load fresh canned replies for a scenario."""
    for name, replies in zip(NAMES, (designer, organizer, planner, writer, verifier)):
        REPLIES[name] = list(replies)
        CALLS[name] = []


def show(run_dir):
    for r in runlog.read_timeline(run_dir):
        if r["kind"] == "verdict":
            say(f"  {r['stage']:9s} attempt {r['attempt']} [{r['checked_by']:8s}] "
                f"{'pass' if r['passed'] else 'fail'} -> {r['decision']:5s} issues: {len(r['issues'])}")
        elif r["kind"] in ("done", "halt"):
            say(f"  == {r['kind']}")


async def scenario_a():
    say("A. normal flow with reworks")
    set_models(
        designer=design_turn("dark-tech", DESIGN_1) + design_turn("dark-tech", DESIGN_2),
        organizer=[BAD_SUMMARY, SUMMARY],
        planner=[BAD_SLIDES, SLIDES],
        writer=[SCRIPT],
        verifier=[
            {"passed": False, "issues": [{"target": "figure1", "problem": "The right edge is cut off.",
                                          "suggestion": "Use the full figure.", "box_2d": [80, 110, 395, 890]}]},
            PASS,
            {"passed": False, "issues": [{"target": "one_line", "problem": "\"99.9%\" is not in the paper.",
                                          "suggestion": "Remove the number."}]},
            PASS,
            PASS,
            PASS,
        ])
    answers = [{"approve": False, "comment": "Less text, and make the accent green."}, {"approve": True}]
    questions = []

    async def human(question):
        questions.append(question)
        return answers.pop(0)

    state = await run(PDF, 2, run_dir=fresh_dir("a_rework"), style_preset="dark-tech", answer=human)
    show(state["run_dir"])
    timeline = runlog.read_timeline(state["run_dir"])
    assert [r["approve"] for r in timeline if r["kind"] == "answer"] == [False, True]
    assert len(questions) == 2 and questions[0]["payload"]["design"]["palette"] == "midnight"
    assert "REVIEWER FEEDBACK" in CALLS["designer"][2]["text"] and "green" in CALLS["designer"][2]["text"]
    assert "load_skill" in CALLS["designer"][0]["tools"]
    assert [r["args"].get("skill_name") for r in timeline if r["kind"] == "tool"] == ["dark-tech", "dark-tech"]
    assert state["design"]["palette"] == "evergreen" and state["design"]["accent_color"] == "#1E8E3E", state["design"]
    assert "Text density: concise" in CALLS["slide_planner"][0]["text"]
    assert "SLIDE LAYOUTS" in CALLS["slide_planner"][0]["text"] and "- stats:" in CALLS["slide_planner"][0]["text"]
    assert [Path(p).name for p in questions[0]["payload"]["images"]] == ["slide-1.png", "slide-2.png", "slide-3.png"]
    assert all(Path(p).is_file() for p in questions[1]["payload"]["images"])
    order = [r["stage"] for r in timeline if r["kind"] in ("verdict", "answer")]
    assert order[:5] == ["extract", "extract", "design", "design", "organize"], order
    assert (Path(state["run_dir"]) / "final" / "design.json").is_file()
    kinds = [(r["stage"], r["attempt"], r["decision"]) for r in runlog.read_timeline(state["run_dir"])
             if r["kind"] == "verdict"]
    assert kinds == [("extract", 1, "retry"), ("extract", 2, "next"),
                     ("organize", 1, "retry"), ("organize", 2, "next"),
                     ("slides", 1, "retry"), ("slides", 2, "next"), ("script", 1, "next")], kinds
    fig1 = next(f for f in state["extraction"]["figures"] if f["id"] == "figure1")
    assert fig1["source"] == "gemini-box", fig1
    assert "REVIEW FEEDBACK" in CALLS["organizer"][1]["text"]
    assert "REVIEW FEEDBACK" not in CALLS["organizer"][0]["text"]
    assert CALLS["verifier"][0]["images"] == 8
    assert CALLS["verifier"][4]["images"] == 2
    final = Path(state["run_dir"]) / "final"
    assert (final / "slides.pptx").is_file() and (final / "script.md").is_file()
    assert (final / "slides.html").is_file() and (final / "slides.pdf").is_file()
    assert sorted(p.name for p in (final / "preview").glob("slide-*.png")) == [f"slide-{n}.png" for n in range(1, 6)]
    from pptx import Presentation
    deck = Presentation(str(final / "slides.pptx"))
    assert len(deck.slides) == 5
    assert all(len(s.shapes) == 1 and s.shapes[0].shape_type == 13 for s in deck.slides)
    assert all("spoken" in s.notes_slide.notes_text_frame.text for s in deck.slides)
    return state["run_dir"]


async def scenario_b():
    say("B. stage 2 keeps failing -> the human stops the run")
    fail = {"passed": False, "issues": [{"target": "section Background", "problem": "Claim is distorted.",
                                         "suggestion": "Follow the paper."}]}
    set_models(designer=design_turn("academic-classic", {**DESIGN_1, "style_name": "academic-classic", "palette": "navy"}),
               organizer=[SUMMARY, SUMMARY, SUMMARY], planner=[], writer=[], verifier=[PASS, fail, fail, fail])
    state = await run(PDF, 2, run_dir=fresh_dir("b_halt"))
    show(state["run_dir"])
    timeline = runlog.read_timeline(state["run_dir"])
    assert timeline[-1]["kind"] == "halt" and timeline[-1]["stage"] == "organize", timeline[-1]
    asked = [r for r in timeline if r["kind"] == "ask" and r["stage"] == "organize"]
    assert len(asked) == 1 and len(asked[0]["issues"]) == 1, asked
    assert [r["approve"] for r in timeline if r["kind"] == "answer"] == [True, False]
    assert not (Path(state["run_dir"]) / "final" / "slides.pptx").exists()
    return state["run_dir"]


async def scenario_c():
    say("C. stage 2 keeps failing -> the human continues")
    fail = {"passed": False, "issues": [{"target": "section Background", "problem": "Claim is distorted.",
                                         "suggestion": "Follow the paper."}]}
    set_models(designer=design_turn("academic-classic", {**DESIGN_1, "style_name": "academic-classic", "palette": "navy"}),
               organizer=[SUMMARY, SUMMARY, SUMMARY], planner=[SLIDES], writer=[SCRIPT],
               verifier=[PASS, fail, fail, fail, PASS, PASS])

    async def human(question):
        return {"approve": True}

    state = await run(PDF, 2, run_dir=fresh_dir("c_continue"), answer=human)
    show(state["run_dir"])
    timeline = runlog.read_timeline(state["run_dir"])
    assert timeline[-1]["kind"] == "done", timeline[-1]
    assert [(r["stage"], r["approve"]) for r in timeline if r["kind"] == "answer"] == [("design", True), ("organize", True)]
    assert state["accepted_by_human"] == ["organize"]
    assert "accepted by the human reviewer" in (Path(state["run_dir"]) / "final" / "report.md").read_text()
    return state["run_dir"]


def layout_rules():
    """Layout rule checks (functions only, no model)."""
    from paper_agent import checks
    from paper_agent.extract import extract_pdf
    extraction = extract_pdf(PDF, fresh_dir("rules_extract")).model_dump()

    def problems(**change):
        plan = {"slides": [SLIDES["slides"][0], {**SLIDES["slides"][1], **change}, *SLIDES["slides"][2:]]}
        return [i["problem"] for i in checks.check_slides(plan, extraction, 2)]

    assert problems() == [], problems()
    assert any("Unknown layout" in p for p in problems(layout="hero"))
    assert any("0 labels for 3 bullets" in p for p in problems(labels=None))
    assert any("is not a number" in p for p in problems(layout="stats"))
    assert any("needs a figure_id" in p for p in problems(layout="figure", labels=None))
    assert any("does not appear in the paper" in p for p in problems(labels=["99.9% gain", "Collaboration", "Scope"]))
    say("layout rule checks: ok")


def run_all() -> list[str]:
    """Run every check and return the three run folders."""
    say("slides: rendered with Chrome" if REAL_SLIDES else
        "slides: Chrome is not available here, drawing placeholder pages instead")
    layout_rules()
    return [asyncio.run(scenario()) for scenario in (scenario_a, scenario_b, scenario_c)]


def test_layout_rules():
    layout_rules()


def test_a_normal_flow_with_reworks():
    asyncio.run(scenario_a())


def test_b_human_stops_after_repeated_failure():
    asyncio.run(scenario_b())


def test_c_human_continues_after_repeated_failure():
    asyncio.run(scenario_c())


if __name__ == "__main__":
    folders = run_all()
    say("\nPASSED: offline graph test (layout rules + 3 scenarios). Run folders:")
    for folder in folders:
        say(f"  {folder}")

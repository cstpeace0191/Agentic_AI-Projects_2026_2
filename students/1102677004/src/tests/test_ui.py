"""UI test for the human-in-the-loop buttons: python -m tests.test_ui  (or: pytest)

Opens a recorded fake run cut at the question and clicks the buttons; each click must write human_answer.json.
It uses the run folders made by tests.test_offline and makes them first if they are missing.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

from tests.support import say  # noqa: E402

TEST_RUNS = ROOT / ".cache" / "test_runs"


def paused_copy(source: str, name: str, stage: str) -> Path:
    """Copy of a run log truncated at the first 'ask' entry of the stage."""
    target = TEST_RUNS / name
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(TEST_RUNS / source, target)
    kept = []
    for line in (target / "timeline.jsonl").read_text(encoding="utf-8").splitlines():
        kept.append(line)
        record = json.loads(line)
        if record["kind"] == "ask" and record["stage"] == stage:
            break
    (target / "timeline.jsonl").write_text("\n".join(kept) + "\n", encoding="utf-8")
    (target / "human_answer.json").unlink(missing_ok=True)
    return target


def open_live(run_dir: Path) -> AppTest:
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90)
    app.session_state["run_dir"] = str(run_dir)
    app.session_state["live_run"] = str(run_dir)
    app.session_state["replay"] = None
    app.run()
    assert not app.exception, app.exception
    return app


def answer_of(run_dir: Path) -> dict:
    return json.loads((run_dir / "human_answer.json").read_text(encoding="utf-8"))


def ensure_runs():
    """Make the recorded runs with the offline test if they are not there yet."""
    if all((TEST_RUNS / name / "timeline.jsonl").is_file() for name in ("a_rework", "b_halt", "c_continue")):
        return
    say("recorded test runs not found: running tests.test_offline first")
    from tests import test_offline
    test_offline.run_all()


def main():
    ensure_runs()
    run_dir = paused_copy("a_rework", "ui_design_ok", "design")
    app = open_live(run_dir)
    app.button(key="ok_1").click().run()
    assert answer_of(run_dir) == {"approve": True, "comment": ""}, answer_of(run_dir)
    say("design approve button: ok")

    run_dir = paused_copy("a_rework", "ui_design_change", "design")
    app = open_live(run_dir)
    assert app.button(key="no_1").disabled
    app.text_input(key="comment_1").set_value("더 밝게").run()
    app.button(key="no_1").click().run()
    assert answer_of(run_dir) == {"approve": False, "comment": "더 밝게"}, answer_of(run_dir)
    say("design change-request button: ok")

    for key, expected in (("go_organize", True), ("stop_organize", False)):
        run_dir = paused_copy("b_halt", f"ui_{key}", "organize")
        app = open_live(run_dir)
        app.button(key=key).click().run()
        assert answer_of(run_dir)["approve"] is expected, answer_of(run_dir)
    say("continue / stop buttons: ok")

    for name in ("a_rework", "b_halt", "c_continue"):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90)
        app.session_state["run_dir"] = str(TEST_RUNS / name)
        app.run()
        assert not app.exception, (name, app.exception)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    assert not app.exception, app.exception
    say("done, halted and start screens: ok")


def test_ui_buttons():
    main()


if __name__ == "__main__":
    main()
    say("\nPASSED: UI test")

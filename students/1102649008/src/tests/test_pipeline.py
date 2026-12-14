"""End-to-end run with the offline mock backend (no API key)."""

import asyncio
import json
from pathlib import Path

from gst import report, run_eval
from gst.data import CATEGORIES, load_category
from gst.runner import EvalSettings, MockBackend, evaluate_case

FIXTURES = Path(__file__).parent / "fixtures" / "bfcl"


def test_mock_gold_run_and_report(tmp_path):
    out = tmp_path / "results"
    run_eval.main(["--backend", "mock-gold", "--data-dir", str(FIXTURES), "--n", "10",
                   "--subset-file", str(tmp_path / "subset.json"), "--rpm", "0", "--out", str(out)])
    for condition in ("none", "cot", "template", "template_reval", "none_reval"):
        rows = [json.loads(l) for l in (out / f"{condition}.jsonl").read_text().splitlines()]
        assert len(rows) == 14
        assert all(r["strict_correct"] for r in rows), condition
    report.main(["--results", str(out)])
    summary = (out / "summary.md").read_text()
    assert "100.0" in summary and "Paired McNemar" in summary

    # resumable: a second run does nothing new
    run_eval.main(["--backend", "mock-gold", "--data-dir", str(FIXTURES), "--n", "10",
                   "--subset-file", str(tmp_path / "subset.json"), "--rpm", "0", "--out", str(out),
                   "--conditions", "none"])
    assert len((out / "none.jsonl").read_text().splitlines()) == 14


def test_revalidation_loop_fixes_schema_errors():
    backend = MockBackend("noisy", error_rate=1.0)  # always break the first answer
    settings = EvalSettings(max_retry=1)
    cases = [c for cat in CATEGORIES for c in load_category(FIXTURES, cat) if not c.is_irrelevance]

    async def run(condition):
        return [await evaluate_case(backend, c, condition, settings) for c in cases]

    plain = asyncio.run(run("template"))
    reval = asyncio.run(run("template_reval"))
    assert sum(r["strict_correct"] for r in reval) > sum(r["strict_correct"] for r in plain)
    triggered = [r for r in reval if r["validator_rounds"]]
    assert triggered and all(r["model_calls"] == 2 for r in triggered)
    assert all(r["first_reply"] for r in triggered)

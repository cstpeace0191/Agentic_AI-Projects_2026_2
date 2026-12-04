"""Run log: every stage's request, output and verdict is saved under runs/<run name>/.

timeline.jsonl drives the UI and the replay.
"""
import json
from datetime import datetime
from pathlib import Path

STAGE_DIRS = {"extract": "stage1_extract", "design": "design", "organize": "stage2_organize",
              "slides": "stage3_slides", "script": "stage4_script"}
STAGE_LABELS = {"extract": "1 PDF extraction", "design": "Design (human approval)",
                "organize": "2 Content summary", "slides": "3 Slide plan", "script": "4 Script"}


def stage_dir(run_dir: str, stage: str) -> Path:
    path = Path(run_dir) / STAGE_DIRS[stage]
    path.mkdir(parents=True, exist_ok=True)
    return path


def save(run_dir: str, stage: str, attempt: int, name: str, data) -> str:
    """Attempts count from 0; file names use attempt + 1."""
    suffix = "md" if isinstance(data, str) else "json"
    path = stage_dir(run_dir, stage) / f"attempt{attempt + 1}_{name}.{suffix}"
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def log(run_dir: str, kind: str, stage: str = "", attempt: int = 0, **info) -> dict:
    """Append one entry to timeline.jsonl."""
    record = {"time": datetime.now().strftime("%H:%M:%S"), "kind": kind, "stage": stage,
              "attempt": attempt + 1, **info}
    with open(Path(run_dir) / "timeline.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def read_timeline(run_dir: str) -> list[dict]:
    path = Path(run_dir) / "timeline.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_report(run_dir: str, status: str) -> str:
    """Summary report of one run (stage, attempt, verdict, issues)."""
    lines = ["# Run report", "", f"- Run folder: `{Path(run_dir).name}`", f"- Final status: **{status}**", "",
             "| Time | Stage | Attempt | Checked by | Passed | Issues | Decision |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    details = []
    for r in read_timeline(run_dir):
        if r["kind"] != "verdict":
            continue
        label = STAGE_LABELS.get(r["stage"], r["stage"])
        lines.append(f"| {r['time']} | {label} | {r['attempt']} | {r['checked_by']} | "
                     f"{'✅' if r['passed'] else '❌'} | {len(r['issues'])} | {r['decision']} |")
        if r["issues"]:
            details.append(f"\n## {label} · attempt {r['attempt']} (checked by {r['checked_by']}) → {r['decision']}")
            for issue in r["issues"]:
                details.append(f"- **{issue.get('target', '')}**: {issue.get('problem', '')}"
                               + (f" → {issue['suggestion']}" if issue.get("suggestion") else ""))
    answers = [r for r in read_timeline(run_dir) if r["kind"] == "answer"]
    if answers:
        details.append("\n## Human decisions")
        for r in answers:
            if r["stage"] == "design":
                text = "approved the design" if r["approve"] else f"asked for a design change → {r.get('comment', '')}"
            else:
                text = (f"{STAGE_LABELS.get(r['stage'], r['stage'])} still failed after retries → "
                        + ("continued anyway" if r["approve"] else "stopped"))
            details.append(f"- {r['time']} · {text}")
    path = Path(run_dir) / "final" / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines + details) + "\n", encoding="utf-8")
    return str(path)

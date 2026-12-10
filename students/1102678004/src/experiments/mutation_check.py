"""Mutation check: break one rule at a time, run the whole test suite, record which tests notice.

Usage (from the project folder):  .venv/bin/python experiments/mutation_check.py
Writes experiments/results/mutation_check.md. Keyless: every test uses a scripted model.

Each mutation is a patch applied at run time in a child process (no file is edited); the child
then runs the same discovery as `python -m unittest discover -s tests`. A rule counts as covered
when at least one test fails while it is broken. The baseline row runs the suite unpatched.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = "MUTATION_RESULT "

# name -> (the rule it breaks, what is patched)
MUTATIONS: dict[str, tuple[str, str]] = {
    "main_no_compensation": ("main.py: the failed booking is not cancelled", "`main.cancel_booking` does nothing"),
    "forward_order": ("saga/: undo in reverse order (newest request first, notice before its booking)",
                      "`Coordinator.plan` returns the forward order"),
    "target_only": ("saga/: undo every live request from the target on, not only the target",
                    "`Coordinator.compensate` gets the target only"),
    "keep_going_after_failure": ("saga/: stop at a compensation that keeps failing",
                                 "`Coordinator.compensate` carries on past the failure (the previous code)"),
    "rewind_after_failed_undo": ("saga/: never rewind while a compensation failed or an effect is left",
                                 "`compensate` swallows `CompensationFailed`, `leftovers` returns nothing"),
    "confirm_failed_turn": ("saga/: never confirm a turn that raised or left a step unfinished",
                            "`confirm` ignores the turn's error, `validate` ignores unfinished steps"),
    "no_crash_recovery": ("saga/: after a restart, compensate intents that never finished",
                          "`Coordinator.recover_pending` does nothing"),
    "no_unique_index": ("saga/: at most one active booking per room and time", "`Store(enforce_unique=False)` always"),
}


def apply(name: str) -> None:
    """Patch the rule `name` breaks. Runs in the child, before the tests are imported."""
    sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]
    if name == "baseline":
        return
    if name == "main_no_compensation":
        import main
        main.cancel_booking = lambda bookings, booking_id: None
        return
    from saga import coordinator as co
    from saga import store as st
    C = co.Coordinator
    if name == "forward_order":
        plan = C.plan
        C.plan = lambda self, ids: list(reversed(plan(self, ids)))
    elif name == "target_only":
        compensate = C.compensate
        C.compensate = lambda self, ids: compensate(self, list(ids)[:1])
    elif name == "keep_going_after_failure":
        def keep_going(self, ids):
            performed, failures = [], []
            for inv, step in self.plan(ids):
                action = co.COMPENSATION[step]
                for attempt in range(1, self.attempts + 1):
                    try:
                        changed = self._undo[step](inv)
                    except Exception as exc:
                        self.store.log(inv, action, "failed", {"attempt": attempt, "error": str(exc)})
                        if attempt == self.attempts:
                            failures.append((inv, action, exc))
                        continue
                    self.store.log(inv, step, "compensated", {"action": action, "changed": changed})
                    performed.append({"invocation_id": inv, "step": step, "action": action, "changed": changed})
                    break
            if failures:
                raise co.CompensationFailed("could not compensate") from failures[0][2]
            return performed
        C.compensate = keep_going
    elif name == "rewind_after_failed_undo":
        compensate = C.compensate

        def ignore_failure(self, ids):
            try:
                return compensate(self, ids)
            except co.CompensationFailed:
                return []
        C.compensate = ignore_failure
        C.leftovers = lambda self, ids: []
    elif name == "confirm_failed_turn":
        validate, confirm = C.validate, C.confirm
        C.validate = lambda self, inv: [p for p in validate(self, inv) if "never finished" not in p]
        C.confirm = lambda self, inv, *, external_ok=True, turn_error=None: confirm(self, inv, external_ok=external_ok)
    elif name == "no_crash_recovery":
        C.recover_pending = lambda self: []
    elif name == "no_unique_index":
        init = st.Store.__init__
        st.Store.__init__ = lambda self, path=":memory:", *, enforce_unique=True: init(self, path, enforce_unique=False)
    else:
        raise SystemExit(f"unknown mutation {name}")


def run_child(name: str) -> None:
    apply(name)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TestResult()
    suite.run(result)
    failed = sorted({test.id() for test, _ in result.failures + result.errors})
    print(MARK + json.dumps({"name": name, "run": result.testsRun, "failed": failed}))


def run(name: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("GOOGLE_API_KEY", "GEMINI_API_KEY")}
    out = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--child", name], cwd=ROOT, env=env,
                         capture_output=True, text=True, timeout=600)
    lines = [line for line in out.stdout.splitlines() if line.startswith(MARK)]
    if not lines:
        raise SystemExit(f"{name}: no result (exit {out.returncode})\n{out.stderr[-2000:]}")
    return json.loads(lines[-1][len(MARK):])


def short(test_id: str) -> str:
    """'test_saga.CoordinatorTests.test_x' -> 'test_saga.test_x'"""
    parts = test_id.split(".")
    return f"{parts[-3]}.{parts[-1]}" if len(parts) >= 3 else test_id


def report(baseline: dict, results: list[dict]) -> str:
    sys.path[:0] = [str(ROOT / "experiments")]
    import harness  # noqa: E402  (shared markdown helpers)
    rows = []
    for r in results:
        rule, patch = MUTATIONS[r["name"]]
        shown = ", ".join(f"`{short(t)}`" for t in r["failed"][:4]) + (" …" if len(r["failed"]) > 4 else "")
        rows.append([rule, patch, f"**{len(r['failed'])}** of {r['run']}", shown or "none"])
    caught = sum(1 for r in results if r["failed"])
    return "\n".join([
        "# Mutation check: does breaking a rule fail a test?", "",
        f"Generated by `experiments/mutation_check.py`. {harness.versions_line()}.", "",
        f"Baseline (nothing patched): {baseline['run']} tests, {len(baseline['failed'])} failed. "
        f"Each row breaks one rule with a run-time patch, then runs the same {baseline['run']} tests. "
        f"**{caught} of {len(results)} broken rules were caught.**", "",
        harness.markdown_table(["Rule", "Broken by", "Tests failed", "Failing tests (first 4)"], rows), "",
    ])


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        run_child(sys.argv[2])
        return
    baseline = run("baseline")
    if baseline["failed"]:
        raise SystemExit(f"the unpatched suite fails: {baseline['failed']}")
    results = [run(name) for name in MUTATIONS]
    text = report(baseline, results)
    out = ROOT / "experiments" / "results" / "mutation_check.md"
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"written: {out.relative_to(ROOT)}")
    if not all(r["failed"] for r in results):
        raise SystemExit("some broken rule was not caught by any test")


if __name__ == "__main__":
    main()

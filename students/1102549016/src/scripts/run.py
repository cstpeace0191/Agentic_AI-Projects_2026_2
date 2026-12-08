"""Run one version on one test set for one repeat (resumable). README, level 2."""
import argparse
import asyncio
import subprocess
import sys

from gorilla_adk.agents import VERSIONS
from gorilla_adk.batch import SETS, RunStopped, run_batch
from gorilla_adk.config import ROOT, RUNS_DIR, SMOKE_DIR, load_settings, model_name
from gorilla_adk.models import make_model
from gorilla_adk.rules import rules_sha256

FROZEN = ["settings.json", "src/gorilla_adk", "data"]   # everything that changes what an agent does or how it is scored


def frozen_files_committed() -> bool:
    """True when the frozen files have no uncommitted change. A copy that is not a git checkout
    (for example downloaded from the GitHub web page) has nothing to compare with, so it passes."""
    inside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=ROOT, capture_output=True, text=True)
    if inside.returncode != 0:
        return True
    out = subprocess.run(["git", "status", "--porcelain", "--", *FROZEN], cwd=ROOT, capture_output=True, text=True)
    return out.returncode == 0 and out.stdout.strip() == ""


def head_commit() -> str | None:
    out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def code_tree() -> str | None:
    """Git tree ids of everything that changes what an agent does or how it is scored."""
    parts = []
    for path in ("src/gorilla_adk", "data", "settings.json"):
        out = subprocess.run(["git", "rev-parse", f"HEAD:./{path}"], cwd=ROOT, capture_output=True, text=True)
        if out.returncode != 0:
            return None
        parts.append(f"{path}={out.stdout.strip()[:12]}")
    return " ".join(parts)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", required=True, choices=VERSIONS)
    p.add_argument("--set", dest="set_", required=True, choices=SETS)
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--only", nargs="*", help="request ids, for example req_013")
    p.add_argument("--retry-errors", action="store_true", help="re-run requests that ended with an API error or a bug")
    p.add_argument("--backup", action="store_true",
                   help="use the backup model (settings.json: backup_model) instead of the main model")
    p.add_argument("--model", help="another local vLLM model instead, for example hosted_vllm/gpt-oss-20b "
                                   "(its own experiment; settings.json is not changed)")
    p.add_argument("--smoke", action="store_true", help="write to runs_smoke/ (never counted, never committed)")
    a = p.parse_args()
    settings = load_settings()
    if settings["rules_sha256"] != rules_sha256():
        sys.exit("rules.py no longer matches rules_sha256 in settings.json")
    if not 1 <= a.repeat <= settings["repeats"]:
        sys.exit(f"--repeat must be 1..{settings['repeats']}")
    if not a.smoke and not frozen_files_committed():
        sys.exit("commit your changes to settings.json, src/gorilla_adk/ and data/ before counted runs")
    if a.model and (a.backup or not a.model.startswith("hosted_vllm/")):
        sys.exit("--model takes a local vLLM model (hosted_vllm/<name>) and cannot be used with --backup")
    name = a.model or model_name(a.backup)
    model = make_model(name)
    try:
        n = asyncio.run(run_batch(model, name, a.version, a.set_, a.repeat,
                                  SMOKE_DIR if a.smoke else RUNS_DIR, settings, a.only, a.retry_errors,
                                  commit=head_commit(), code_tree=code_tree()))
    except RunStopped as e:
        sys.exit(f"stopped: {e}. 429 usually means the daily limit is used up; 400, 401 or 403 usually "
                 "mean a bad API key. Fix it and run again: finished requests are kept.")
    print(f"{n} request(s) run")


if __name__ == "__main__":
    main()

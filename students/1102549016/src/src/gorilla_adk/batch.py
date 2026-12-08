"""Run one version on one test set for one repeat: one JSON file per request, resumable."""
import json
import os
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from gorilla_adk.agents import VERSIONS, build_agent
from gorilla_adk.catalog import Catalog, load_apis, load_queries, load_registry, load_trick_trials
from gorilla_adk.rules import rules_sha256
from gorilla_adk.runner import run_request

SETS = ("main", "trick")


FATAL_CODES = (401, 403, 429)    # bad key, no permission, quota used up: every later request fails too
MAX_API_ERRORS_IN_A_ROW = 3      # also catches an invalid key (Gemini answers 400) and long outages


def library_versions() -> dict:
    out = {}
    for name in ("google-adk", "google-genai", "scikit-learn", "litellm"):
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


class RunStopped(RuntimeError):
    """The model API keeps failing (quota used up, bad key, or an outage): stop instead of writing junk."""


def is_fatal_api_error(error: dict | None) -> bool:
    return bool(error) and error["kind"] == "api" and error.get("code") in FATAL_CODES


def run_dir(base: Path, model_name: str, version: str, set_: str, repeat: int) -> Path:
    return Path(base) / model_name.replace("/", "_") / version / set_ / f"r{repeat}"


def plan_items(set_: str) -> list[tuple[str, str, str | None]]:
    """(request id, request text, withheld API or None) for each request of a set."""
    text = {q["request_id"]: q["input"] for q in load_queries()}
    if set_ == "main":
        return [(rid, t, None) for rid, t in text.items()]
    if set_ == "trick":
        return [(t["request_id"], text[t["request_id"]], t["removed_api"]) for t in load_trick_trials()]
    raise ValueError(f"unknown set {set_!r}")


def needs_run(path: Path, retry_errors: bool) -> bool:
    if not path.exists():
        return True
    try:
        error = json.loads(path.read_text(encoding="utf-8")).get("error")
    except json.JSONDecodeError:
        return True   # a file cut short by a crash: run that request again
    return retry_errors and error is not None and error["kind"] in ("api", "bug")


def expected_runs(model_name: str, repeats: int) -> set[tuple[str, str, str, int, str]]:
    """(model, version, set, repeat, request id) of every counted run: 240 with 3 repeats."""
    out = set()
    for set_ in SETS:
        ids = [rid for rid, _, _ in plan_items(set_)]
        for version in VERSIONS:
            if set_ == "trick" and version == "without":
                continue
            out |= {(model_name, version, set_, r, rid) for r in range(1, repeats + 1) for rid in ids}
    return out


async def run_batch(model, model_name: str, version: str, set_: str, repeat: int, out_base: Path,
                    settings: dict, only: list[str] | None = None, retry_errors: bool = False,
                    commit: str | None = None, code_tree: str | None = None, log=print) -> int:
    if set_ == "trick" and version == "without":
        raise ValueError("the trick set is not run for 'without': it never sees the docs (design section 3)")
    apis, registry = load_apis(), load_registry()
    out_dir = run_dir(out_base, model_name, version, set_, repeat)
    done = 0
    streak = 0
    for rid, text, withhold in plan_items(set_):
        if only and rid not in only:
            continue
        path = out_dir / f"{rid}.json"
        if not needs_run(path, retry_errors):
            continue
        agent = build_agent(version, model, Catalog(apis, withhold), registry, settings)
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rec = await run_request(agent, text, settings["max_llm_calls"])
        if is_fatal_api_error(rec["error"]):
            raise RunStopped(f"{rid}: the model API answered {rec['error']['code']} after all retries")
        rec.update(request_id=rid, version=version, set=set_, repeat=repeat, model=model_name,
                   withheld_api=withhold, rules_sha256=rules_sha256(), settings=settings, started_at=started,
                   code_commit=commit, code_tree=code_tree, versions=library_versions())
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")   # write, then rename: a crash never leaves half a file
        tmp.write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        os.replace(tmp, path)
        log(f"{rid}  answer={str(rec['answer_text'])[:70]}  error={rec['error']['kind'] if rec['error'] else '-'}")
        done += 1
        streak = streak + 1 if rec["error"] and rec["error"]["kind"] == "api" else 0
        if streak >= MAX_API_ERRORS_IN_A_ROW:
            raise RunStopped(f"{streak} requests in a row ended with an API error (last: {rid})")
    return done

import asyncio
import json

import pytest
from calls import GOOD, SCALE_OP
from fakes import Scripted
from google.adk.models.google_llm import _ResourceExhaustedError
from google.genai import errors as genai_errors

from gorilla_adk.batch import RunStopped, expected_runs, needs_run, plan_items, run_batch, run_dir
from gorilla_adk.runner import error_kind

SETTINGS = {"temperature": 0.0, "max_searches": 5, "max_retries": 1, "top_k": 3, "max_llm_calls": 20}
SCRIPT = [("search_k8s_apis", {"query": "scale a Deployment"}),
          ("set_model_response", {"status": "call", "call": GOOD, "operation_id": SCALE_OP, "rationale": "r"})]


def batch(tmp_path, script, **kw):
    return asyncio.run(run_batch(Scripted(script=list(script)), "fake/model", "full", "main", 1, tmp_path,
                                 SETTINGS, only=["req_013"], log=lambda _: None, **kw))


def test_plan_items():
    assert len(plan_items("main")) == 20 and all(w is None for _, _, w in plan_items("main"))
    trick = dict((rid, w) for rid, _, w in plan_items("trick"))
    assert len(trick) == 10 and trick["req_013"] == SCALE_OP


def test_writes_one_file_and_resumes(tmp_path):
    assert batch(tmp_path, SCRIPT) == 1
    path = run_dir(tmp_path, "fake/model", "full", "main", 1) / "req_013.json"
    rec = json.loads(path.read_text())
    assert rec["answer_text"] == GOOD and rec["model"] == "fake/model" and rec["withheld_api"] is None
    assert batch(tmp_path, SCRIPT) == 0            # already done: skipped


def test_api_errors_rerun_only_when_asked(tmp_path):
    path = run_dir(tmp_path, "fake/model", "full", "main", 1) / "req_013.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"error": {"kind": "api"}}))
    assert not needs_run(path, retry_errors=False) and needs_run(path, retry_errors=True)
    assert batch(tmp_path, SCRIPT, retry_errors=True) == 1


def test_trick_set_refuses_without(tmp_path):
    with pytest.raises(ValueError):
        asyncio.run(run_batch(Scripted(), "m", "without", "trick", 1, tmp_path, SETTINGS))


QUOTA_BODY = {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}}


class Quota(Scripted):
    """A fake model whose every call fails with 429, like an exhausted daily quota."""

    async def generate_content_async(self, llm_request, stream=False):
        raise genai_errors.ClientError(429, QUOTA_BODY)
        yield  # makes this an async generator, like the real method


def test_error_kinds_for_api_errors():
    assert error_kind(genai_errors.ClientError(429, QUOTA_BODY)) == "api"
    assert error_kind(_ResourceExhaustedError(genai_errors.ClientError(429, QUOTA_BODY))) == "api"
    assert error_kind(KeyError("x")) == "bug"


def test_quota_error_stops_the_batch_and_writes_nothing(tmp_path):
    with pytest.raises(RunStopped):
        asyncio.run(run_batch(Quota(), "fake/model", "full", "main", 1, tmp_path, SETTINGS,
                              only=["req_013"], log=lambda _: None))
    assert not list(tmp_path.rglob("*.json"))


def test_a_file_cut_short_is_run_again(tmp_path):
    path = tmp_path / "req_013.json"
    path.write_text('{"answer": ')
    assert needs_run(path, retry_errors=False)


def test_record_keeps_the_code_commit(tmp_path):
    batch(tmp_path, SCRIPT, commit="abc123")
    rec = json.loads((run_dir(tmp_path, "fake/model", "full", "main", 1) / "req_013.json").read_text())
    assert rec["code_commit"] == "abc123" and not list(tmp_path.rglob("*.tmp"))


def test_record_keeps_code_tree_and_library_versions(tmp_path):
    batch(tmp_path, SCRIPT, code_tree="src=abc")
    rec = json.loads((run_dir(tmp_path, "fake/model", "full", "main", 1) / "req_013.json").read_text())
    assert rec["code_tree"] == "src=abc" and rec["versions"]["google-adk"] == "2.14.1"


def test_expected_runs():
    runs = expected_runs("m", 3)
    assert len(runs) == 240
    assert ("m", "full", "trick", 3, "req_013") in runs and ("m", "without", "trick", 1, "req_013") not in runs


class BadKey(Scripted):
    """A fake model whose every call fails with 400, like Gemini with an invalid API key."""

    async def generate_content_async(self, llm_request, stream=False):
        raise genai_errors.ClientError(400, {"error": {"code": 400, "message": "API key not valid",
                                                      "status": "INVALID_ARGUMENT"}})
        yield  # makes this an async generator, like the real method


def test_three_api_errors_in_a_row_stop_the_batch(tmp_path):
    with pytest.raises(RunStopped):
        asyncio.run(run_batch(BadKey(), "fake/model", "full", "main", 1, tmp_path, SETTINGS,
                              log=lambda _: None))
    assert len(list(tmp_path.rglob("*.json"))) == 3   # the run stops after the third, not after all 20

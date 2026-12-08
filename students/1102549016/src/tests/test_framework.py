"""End to end with a scripted fake model: runner -> agent -> tools -> checker."""
import asyncio
import json

from calls import GOOD, INVENTED, SCALE_OP
from fakes import Scripted, texts, tool_names

from gorilla_adk.agents import build_agent
from gorilla_adk.catalog import Catalog, load_apis, load_queries, load_registry
from gorilla_adk.runner import run_request

SETTINGS = {"temperature": 0.0, "max_searches": 5, "max_retries": 1, "top_k": 3, "max_llm_calls": 20}
REQ13 = next(q["input"] for q in load_queries() if q["request_id"] == "req_013")
SEARCH = ("search_k8s_apis", {"query": "scale a Deployment"})


def answer(call, op=SCALE_OP):
    return ("set_model_response", {"status": "call", "call": call, "operation_id": op, "rationale": "r"})


NO_MATCH = ("set_model_response", {"status": "no_matching_api", "call": "", "operation_id": "", "rationale": "r"})


def run(version, script, withhold=None):
    model = Scripted(script=list(script))
    agent = build_agent(version, model, Catalog(load_apis(), withhold), load_registry(), SETTINGS)
    rec = asyncio.run(run_request(agent, REQ13, SETTINGS["max_llm_calls"]))
    return rec, model


def test_without_has_no_tools():
    final = {"status": "call", "call": GOOD, "operation_id": SCALE_OP, "rationale": "r"}
    rec, model = run("without", [("text", json.dumps(final))])
    assert rec["error"] is None and rec["answer_text"] == GOOD
    assert tool_names(model.requests[0]) == set() and rec["trajectory"] == []


def test_search_only_has_search_tool_and_no_checker():
    rec, model = run("search", [SEARCH, answer(INVENTED)])
    assert tool_names(model.requests[0]) == {"search_k8s_apis", "set_model_response"}
    assert rec["answer_text"] == INVENTED and rec["checks"] == []   # nothing stops a bad call
    assert rec["trajectory"][0] == {"t": rec["trajectory"][0]["t"], "tool": "search_k8s_apis",
                                    "args": {"query": "scale a Deployment"}}
    assert rec["usage"]["tool_calls"] == 1


def test_full_passes_first_try():
    rec, model = run("full", [SEARCH, ("check_api_call", {"call": GOOD}), answer(GOOD)])
    assert tool_names(model.requests[0]) == {"search_k8s_apis", "check_api_call", "set_model_response"}
    assert rec["answer_text"] == GOOD
    assert [c["passed"] for c in rec["checks"]] == [True]


def test_full_retries_with_feedback_then_passes():
    rec, model = run("full", [SEARCH, answer(INVENTED), answer(GOOD)])
    assert any(t.startswith("CHECKER: your answer failed") for t in texts(model.requests[-1]))
    assert [c["passed"] for c in rec["checks"]] == [False, True]
    assert rec["answer_text"] == GOOD
    assert any("feedback" in step for step in rec["trajectory"])


def test_full_fails_safe_after_two_bad_answers():
    rec, _ = run("full", [SEARCH, answer(INVENTED), answer(INVENTED)])
    assert rec["answer_text"] == "NO_MATCHING_API"
    assert rec["answer"]["rationale"].startswith("fail-safe")
    assert [c["passed"] for c in rec["checks"]] == [False, False]


def test_trick_full_rejects_withheld_api():
    rec, _ = run("full", [SEARCH, answer(GOOD), NO_MATCH], withhold=SCALE_OP)
    assert "is not in the API catalog" in rec["checks"][0]["problems"][0]
    assert rec["answer_text"] == "NO_MATCHING_API" and rec["checks"][1]["passed"]


def test_out_of_model_calls_is_recorded_as_limit():
    model = Scripted(script=[SEARCH] * 10)
    agent = build_agent("search", model, Catalog(load_apis()), load_registry(), SETTINGS)
    rec = asyncio.run(run_request(agent, REQ13, max_llm_calls=3))
    assert rec["error"]["kind"] == "limit" and rec["answer_text"] is None


def test_full_retries_after_an_answer_in_the_wrong_format():
    rec, model = run("full", [SEARCH, ("text", "I think apps_v1 can scale it."), answer(GOOD)])
    assert rec["error"] is None and rec["answer_text"] == GOOD
    assert [c["passed"] for c in rec["checks"]] == [False, True]
    assert rec["checks"][0]["problems"] == ["no answer in the required format"]
    assert any(t.startswith("CHECKER: your answer failed") for t in texts(model.requests[-1]))


def test_full_fails_safe_after_two_answers_in_the_wrong_format():
    rec, _ = run("full", [SEARCH, ("text", "not json"), ("text", "still not json")])
    assert rec["error"] is None and rec["answer_text"] == "NO_MATCHING_API"
    assert [c["passed"] for c in rec["checks"]] == [False, False]


def test_search_answer_in_the_wrong_format_is_a_format_error():
    rec, _ = run("search", [SEARCH, ("text", "not json")])
    assert rec["error"]["kind"] == "format" and rec["answer_text"] is None


def test_checks_are_kept_when_the_retry_runs_out_of_model_calls():
    model = Scripted(script=[SEARCH, answer(INVENTED)] + [SEARCH] * 10)
    agent = build_agent("full", model, Catalog(load_apis()), load_registry(), SETTINGS)
    rec = asyncio.run(run_request(agent, REQ13, max_llm_calls=4))
    assert rec["error"]["kind"] == "limit" and rec["answer_text"] is None
    assert [c["passed"] for c in rec["checks"]] == [False]


def test_usage_counts_thinking_tokens_as_output():
    final = {"status": "call", "call": GOOD, "operation_id": SCALE_OP, "rationale": "r"}
    model = Scripted(script=[("text", json.dumps(final))],
                     usage={"prompt_token_count": 10, "candidates_token_count": 4, "thoughts_token_count": 6})
    agent = build_agent("without", model, Catalog(load_apis()), load_registry(), SETTINGS)
    rec = asyncio.run(run_request(agent, REQ13, SETTINGS["max_llm_calls"]))
    assert rec["usage"]["llm_calls"] == 1 and rec["usage"]["input_tokens"] == 10
    assert rec["usage"]["output_tokens"] == 10 and rec["usage"]["thought_tokens"] == 6


def test_model_side_error_events_are_recorded():
    rec, _ = run("search", [SEARCH, ("error", "MALFORMED_FUNCTION_CALL")])
    assert rec["model_errors"][0]["code"] == "MALFORMED_FUNCTION_CALL"

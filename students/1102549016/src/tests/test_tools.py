from types import SimpleNamespace

from calls import GOOD, SCALE_OP

from gorilla_adk.catalog import Catalog, load_apis, load_registry
from gorilla_adk.tools import SEEN, make_tools, seen_operations


def tools(with_check=True, max_searches=5):
    return {f.__name__: f for f in make_tools(Catalog(load_apis()), load_registry(),
                                              with_check=with_check, max_searches=max_searches)}


def ctx(state, invocation_id="inv-1"):
    return SimpleNamespace(state=state, invocation_id=invocation_id)


def test_tool_sets():
    assert set(tools()) == {"search_k8s_apis", "check_api_call"}
    assert set(tools(with_check=False)) == {"search_k8s_apis"}


def test_search_returns_cards_and_records_them():
    state = {}
    out = tools()["search_k8s_apis"]("scale a Deployment", ctx(state))
    ids = [c["operation_id"] for c in out["cards"]]
    assert SCALE_OP in ids and len(ids) == 3
    assert state[SEEN] == {"invocation": "inv-1", "searches": 1, "ops": ids}


def test_search_limit():
    state, t = {}, tools(max_searches=1)
    t["search_k8s_apis"]("scale a Deployment", ctx(state))
    assert "error" in t["search_k8s_apis"]("list pods", ctx(state))


def test_empty_query_is_an_error():
    assert tools()["search_k8s_apis"]("   ", ctx({})) == {"error": "empty query"}


def test_seen_is_per_request():
    state = {}
    tools()["search_k8s_apis"]("scale a Deployment", ctx(state, "inv-1"))
    assert SCALE_OP in seen_operations(state, "inv-1")
    assert seen_operations(state, "inv-2") == []


def test_check_tool_uses_this_requests_searches():
    state, t = {}, tools()
    assert t["check_api_call"](GOOD, ctx(state))["passed"] is False
    t["search_k8s_apis"]("scale a Deployment", ctx(state))
    assert t["check_api_call"](GOOD, ctx(state)) == {"passed": True, "problems": []}

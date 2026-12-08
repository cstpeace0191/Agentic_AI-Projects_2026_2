"""The framework's two ADK tools.

What a search returned is stored in session state, keyed by the ADK
invocation (one user request), so two requests in one adk web session never
share searches, while a retry inside one request does.
"""
from typing import Callable

from google.adk.tools.tool_context import ToolContext

from gorilla_adk.catalog import Catalog
from gorilla_adk.checker import check_call

SEEN = "gorilla_seen"


def _current(state, invocation_id: str) -> dict:
    rec = state.get(SEEN) or {}
    if rec.get("invocation") != invocation_id:
        return {"invocation": invocation_id, "searches": 0, "ops": []}
    return {"invocation": invocation_id, "searches": rec["searches"], "ops": list(rec["ops"])}


def seen_operations(state, invocation_id: str) -> list[str]:
    """Operation ids whose cards a search returned during this request."""
    return _current(state, invocation_id)["ops"]


def make_tools(catalog: Catalog, registry: dict, with_check: bool = True,
               max_searches: int = 5, top_k: int = 3) -> list[Callable]:

    def search_k8s_apis(query: str, tool_context: ToolContext) -> dict:
        """Search the Kubernetes API catalog for the operation a request needs.

        Args:
          query: what the call should do, in a few words, for example "delete a ConfigMap".

        Returns:
          The three best-matching API cards, or an error.
        """
        rec = _current(tool_context.state, tool_context.invocation_id)
        if rec["searches"] >= max_searches:
            return {"error": f"search limit of {max_searches} reached; give your answer now"}
        if not query or not query.strip():
            return {"error": "empty query"}
        cards = catalog.search(query, k=top_k)
        rec["searches"] += 1
        rec["ops"] += [c["operation_id"] for c in cards if c["operation_id"] not in rec["ops"]]
        tool_context.state[SEEN] = rec
        return {"cards": cards}

    def check_api_call(call: str, tool_context: ToolContext) -> dict:
        """Check one Kubernetes Python call before you answer with it.

        Args:
          call: the call, for example core_v1.delete_namespaced_config_map(name="app-config", namespace="default").

        Returns:
          passed (true or false) and the problems to fix.
        """
        seen = seen_operations(tool_context.state, tool_context.invocation_id)
        verdict = check_call(call, seen, catalog, registry)
        return {"passed": verdict.passed, "problems": verdict.problems}

    return [search_k8s_apis, check_api_call] if with_check else [search_k8s_apis]

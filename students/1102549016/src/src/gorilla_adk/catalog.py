"""The API catalog: data loading, API cards and TF-IDF search.

Cards and search use the prompt builder in ast_eval, so an agent sees exactly
the cards stored in the trick trials' prompts.
"""
import json
import os

from gorilla_adk.config import DATA_DIR
from gorilla_adk import ast_eval as ae


def _read(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def load_apis() -> list[dict]:
    return _read("apis.json")["apis"]


def load_queries() -> list[dict]:
    return _read("queries.json")["requests"]


def load_answers() -> dict[str, dict]:
    """Reference answers. Only score.py may call this; agents never see them."""
    return {a["request_id"]: a for a in _read("answers.json")["answers"]}


def load_registry() -> dict:
    return _read("registry.json")


def load_trick_trials() -> list[dict]:
    """The 10 withholding trials: which request, which API is removed."""
    return [{"request_id": t["request_id"], "removed_api": t["removed_api"]}
            for t in _read("trick_trials.json")["trials"]]


def split_patch_alias(client: str) -> tuple[str, str | None]:
    """'apps_v1_merge' -> ('apps_v1', 'application/merge-patch+json'); 'apps_v1' -> ('apps_v1', None)."""
    for suffix, media in ae.MEDIA.items():
        if client.endswith(suffix):
            return client[:-len(suffix)], media
    return client, None


def api_card(api: dict) -> dict:
    """The card make_prompt shows for one API (same keys, same order)."""
    client, method = ae.sdk_function(api)
    card = {"operation_id": api["api_name"], "description": api["description"],
            "python_method": client + "." + method, "api_version": api["api_version"],
            "resource_kind": api["resource"],
            "required_arguments": [ae.snake(p["name"]) for p in api["api_arguments"] if p.get("required")],
            "optional_arguments": [ae.snake(p["name"]) for p in api["api_arguments"] if not p.get("required")]}
    if api["http_method"] == "PATCH":
        card["patch_methods"] = {media: client + suffix + "." + method
                                 for suffix, media in ae.MEDIA.items() if media in api["consumes"]}
    return card


class Catalog:
    """The APIs an agent can search, optionally with one API withheld (the trick set)."""

    def __init__(self, apis: list[dict], withhold: str | None = None):
        if withhold is not None and withhold not in {a["api_name"] for a in apis}:
            raise ValueError(f"unknown operation id to withhold: {withhold}")
        self.withheld = withhold
        self.apis = [a for a in apis if a["api_name"] != withhold]
        self._by_id = {a["api_name"]: a for a in self.apis}
        self._by_sdk = {ae.sdk_function(a): a["api_name"] for a in self.apis}

    @classmethod
    def from_env(cls) -> "Catalog":
        """For the demo: GORILLA_WITHHOLD=<operation id> removes one API."""
        return cls(load_apis(), os.environ.get("GORILLA_WITHHOLD") or None)

    @property
    def ids(self) -> list[str]:
        return [a["api_name"] for a in self.apis]

    def api(self, operation_id: str) -> dict:
        return self._by_id[operation_id]

    def search(self, query: str, k: int = 3) -> list[dict]:
        rankings = ae.retrieve(self.apis, [query])
        return [api_card(self._by_id[r["api_name"]]) for r in rankings[0][:k]]

    def operation_for(self, client: str, method: str) -> str | None:
        """Operation id for an SDK client alias (patch suffix allowed) and method, if in this catalog."""
        base, _ = split_patch_alias(client)
        return self._by_sdk.get((base, method))

import json

import pytest

from gorilla_adk.catalog import (Catalog, api_card, load_answers, load_apis, load_queries, load_registry,
                                 load_trick_trials, split_patch_alias)
from gorilla_adk.config import DATA_DIR


def test_data_sizes():
    assert len(load_apis()) == 30
    assert len(load_queries()) == 20
    assert set(load_answers()) == {q["request_id"] for q in load_queries()}
    assert len(load_registry()["sdk_methods"]) == 891
    assert [t["request_id"] for t in load_trick_trials()] == [
        "req_002", "req_004", "req_007", "req_009", "req_010", "req_012", "req_013", "req_014", "req_015", "req_019"]


def _trials():
    return json.loads((DATA_DIR / "trick_trials.json").read_text(encoding="utf-8"))["trials"]


def test_search_reproduces_withheld_top3():
    text = {q["request_id"]: q["input"] for q in load_queries()}
    for t in _trials():
        cards = Catalog(load_apis(), withhold=t["removed_api"]).search(text[t["request_id"]])
        assert [c["operation_id"] for c in cards] == t["retrieved_apis"]


def test_cards_equal_prompt_cards():
    by_id = {a["api_name"]: a for a in load_apis()}
    for t in _trials():
        stored = json.loads(t["prompt"].split("RETRIEVED_APIS:\n", 1)[1])
        assert [api_card(by_id[i]) for i in t["retrieved_apis"]] == stored


def test_full_catalog_top3_has_gold_for_17_of_20():
    catalog, answers = Catalog(load_apis()), load_answers()
    hits = sum(answers[q["request_id"]]["correct_api"] in [c["operation_id"] for c in catalog.search(q["input"])]
               for q in load_queries())
    assert hits == 17   # top-3 search finds the right API for 17 of 20 requests


def test_withhold_removes_one_api_and_rejects_unknown_ids():
    catalog = Catalog(load_apis(), withhold="patchAppsV1NamespacedDeploymentScale")
    assert len(catalog.ids) == 29 and "patchAppsV1NamespacedDeploymentScale" not in catalog.ids
    with pytest.raises(ValueError):
        Catalog(load_apis(), withhold="noSuchOperation")


def test_operation_for_and_patch_alias():
    catalog = Catalog(load_apis())
    assert catalog.operation_for("apps_v1_merge", "patch_namespaced_deployment_scale") == \
        "patchAppsV1NamespacedDeploymentScale"
    assert catalog.operation_for("core_v1", "list_node") is None
    assert split_patch_alias("apps_v1_json") == ("apps_v1", "application/json-patch+json")
    assert split_patch_alias("core_v1") == ("core_v1", None)


def test_from_env(monkeypatch):
    monkeypatch.setenv("GORILLA_WITHHOLD", "readCoreV1NamespacedPod")
    assert Catalog.from_env().withheld == "readCoreV1NamespacedPod"
    monkeypatch.delenv("GORILLA_WITHHOLD")
    assert Catalog.from_env().withheld is None

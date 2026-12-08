from calls import GOOD, INVENTED, NO_PATCH_CLIENT, OUTSIDE_CATALOG, SCALE_OP

from gorilla_adk.catalog import Catalog, load_apis, load_registry
from gorilla_adk.checker import check_call

CATALOG, REGISTRY = Catalog(load_apis()), load_registry()


def check(call, seen=(SCALE_OP,), catalog=CATALOG):
    return check_call(call, list(seen), catalog, REGISTRY)


def test_good_call_passes():
    v = check(GOOD)
    assert v.passed and v.problems == []


def test_prose_is_not_a_call():
    v = check("scale it please")
    assert not v.passed and "not one client.method" in v.problems[0]


def test_no_matching_api_text_is_not_a_call():
    assert "set status to no_matching_api" in check("NO_MATCHING_API").problems[0]


def test_invented_method():
    assert check(INVENTED).problems == [
        "apps_v1.scale_deployment does not exist in the Kubernetes Python client v35.0.0"]


def test_real_method_outside_catalog():
    assert "is not in the API catalog" in check(OUTSIDE_CATALOG).problems[0]


def test_card_must_have_been_searched():
    v = check(GOOD, seen=[])
    assert not v.passed and v.problems[0].startswith(f"no search returned the card for {SCALE_OP}")


def test_withheld_api_is_not_in_catalog():
    v = check(GOOD, catalog=Catalog(load_apis(), withhold=SCALE_OP))
    assert "is not in the API catalog" in v.problems[0]


def test_missing_required_and_unknown_keyword():
    v = check('apps_v1_merge.patch_namespaced_deployment_scale(namespace="kube-system", '
              'body={"spec": {"replicas": 5}}, replicas=5)')
    assert v.problems == [f"missing required argument(s) for {SCALE_OP}: name",
                          f"keyword(s) not on the card for {SCALE_OP}: replicas"]


def test_patch_needs_patch_client():
    v = check(NO_PATCH_CLIENT)
    assert not v.passed and v.problems[0].startswith(f"{SCALE_OP} is a PATCH: use one of these clients:")


def test_non_patch_with_patch_client():
    v = check('apps_v1_merge.read_namespaced_deployment_scale(name="coredns", namespace="kube-system")',
              seen=["readAppsV1NamespacedDeploymentScale"])
    assert v.problems == ["readAppsV1NamespacedDeploymentScale is not a PATCH: "
                          "use the client apps_v1 without a patch suffix"]

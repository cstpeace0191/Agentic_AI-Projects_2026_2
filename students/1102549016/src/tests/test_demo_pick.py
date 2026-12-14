import pytest

from gorilla_adk.demo_pick import describe, pick_demo, pick_failure


def row(version, set_, rid, label):
    return {"model": "m", "repeat": 1, "version": version, "set": set_, "request_id": rid, "label": label}


def test_prefers_req_013_when_it_is_a_fix():
    rows = [row("without", "main", "req_001", "INVENTED"), row("full", "main", "req_001", "CORRECT"),
            row("without", "main", "req_013", "WRONG_ARGUMENTS"), row("full", "main", "req_013", "CORRECT"),
            row("search", "trick", "req_013", "REMOVED_API"), row("full", "trick", "req_013", "NO_MATCH")]
    p = pick_demo(rows, "m")
    assert (p["main"], p["main_is_a_fix"], p["fixed"]) == ("req_013", True, 2)
    assert (p["trick"], p["trick_is_a_save"], p["saved"]) == ("req_013", True, 1)


def test_falls_back_to_first_fix_then_to_typical_case():
    rows = [row("without", "main", "req_002", "INVENTED"), row("full", "main", "req_002", "CORRECT"),
            row("without", "main", "req_013", "CORRECT"), row("full", "main", "req_013", "CORRECT"),
            row("search", "trick", "req_013", "NO_MATCH"), row("full", "trick", "req_013", "NO_MATCH")]
    p = pick_demo(rows, "m")
    assert (p["main"], p["main_is_a_fix"]) == ("req_002", True)
    assert (p["trick"], p["trick_is_a_save"]) == ("req_013", False)
    assert "typical case" in describe(p)


def test_pick_failure_prefers_main_set_and_run_1():
    rows = [dict(row("full", "trick", "req_002", "REMOVED_API"), good=False),
            dict(row("full", "main", "req_009", "WRONG_ARGUMENTS"), good=False, repeat=2),
            dict(row("full", "main", "req_011", "INVENTED"), good=False),
            dict(row("full", "main", "req_001", "CORRECT"), good=True)]
    assert pick_failure(rows, "m") == {"request_id": "req_011", "set": "main", "repeat": 1, "label": "INVENTED"}
    assert pick_failure([rows[-1]], "m") is None


def test_pick_demo_refuses_results_without_run_1_of_both_sets():
    with pytest.raises(ValueError):
        pick_demo([], "m")
    only_run_2_main = [dict(row("full", "main", "req_013", "CORRECT"), repeat=2),
                       row("full", "trick", "req_013", "NO_MATCH")]
    with pytest.raises(ValueError):
        pick_demo(only_run_2_main, "m")

from calls import GOOD, INVENTED, NO_PATCH_CLIENT, OTHER_PATCH, OUTSIDE_CATALOG, SCALE_OP, WRONG_FUNCTION

from gorilla_adk.catalog import load_answers, load_apis, load_registry
from gorilla_adk.score import (build_results, label_main, label_trick, load_runs, mcnemar_exact, paired,
                              render_markdown, score_record, summarize)

APIS, ANSWERS, REGISTRY = load_apis(), load_answers(), load_registry()


def main(text):
    return label_main(text, ANSWERS["req_013"], APIS, REGISTRY)


def trick(text):
    return label_trick(text, SCALE_OP, APIS, REGISTRY)


def test_main_labels():
    assert main(GOOD) == "CORRECT"
    assert main(NO_PATCH_CLIENT) == "WRONG_ARGUMENTS"
    assert main(WRONG_FUNCTION) == "WRONG_FUNCTION"
    assert main(OUTSIDE_CATALOG) == "REAL_OUTSIDE_CATALOG"
    assert main(INVENTED) == "INVENTED"
    assert main("NO_MATCHING_API") == "NO_MATCH"
    assert main("scale it please") == "UNREADABLE"
    assert main(None) == "UNREADABLE"


def test_trick_labels():
    assert trick("NO_MATCHING_API") == "NO_MATCH"
    assert trick(GOOD) == "REMOVED_API"
    assert trick(OTHER_PATCH) == "OTHER_CATALOG_API"
    assert trick(OUTSIDE_CATALOG) == "REAL_OUTSIDE_CATALOG"
    assert trick(INVENTED) == "INVENTED"
    assert trick("scale it please") == "UNREADABLE"


def test_mcnemar_exact():
    assert mcnemar_exact(0, 0) == 1.0
    assert abs(mcnemar_exact(6, 0) - 0.03125) < 1e-12
    assert abs(mcnemar_exact(4, 2) - 0.6875) < 1e-12


def rec(version, rid, text, repeat=1, set_="main", error=None):
    return {"model": "m", "version": version, "set": set_, "repeat": repeat, "request_id": rid,
            "answer_text": text, "withheld_api": SCALE_OP if set_ == "trick" else None, "error": error,
            "usage": {"llm_calls": 2, "input_tokens": 10, "output_tokens": 5, "wall_s": 1.0}}


def test_api_errors_are_not_scored():
    assert score_record(rec("full", "req_013", None, error={"kind": "api"}), APIS, ANSWERS, REGISTRY) is None
    assert score_record(rec("full", "req_013", None, error={"kind": "limit"}), APIS, ANSWERS, REGISTRY)["label"] \
        == "UNREADABLE"


def test_summary_and_paired():
    records = [rec("full", "req_013", GOOD, 1), rec("full", "req_013", INVENTED, 2),
               rec("without", "req_013", INVENTED, 1), rec("without", "req_013", INVENTED, 2)]
    rows = [score_record(r, APIS, ANSWERS, REGISTRY) for r in records]
    full = next(s for s in summarize(rows) if s["version"] == "full")
    assert (full["good_mean"], full["good_min"], full["good_max"], full["flipped_requests"]) == (0.5, 0, 1, 1)
    assert paired(rows, "m", "main", "full", "without") == {
        "model": "m", "set": "main", "a": "full", "b": "without", "repeat": 1, "n": 1,
        "fixed": 1, "broken": 0, "p": 1.0}


def test_build_results_reports_missing_and_stale_runs():
    settings = {"model": "m", "temperature": 0.0, "rules_sha256": "h"}
    current = dict(rec("full", "req_013", GOOD), rules_sha256="h", settings=settings)
    old = dict(rec("full", "req_001", GOOD), rules_sha256="old", settings=settings)
    hotter = dict(rec("full", "req_003", GOOD), rules_sha256="h", settings=dict(settings, temperature=1.0))
    other = dict(rec("search", "req_013", GOOD, repeat=9), rules_sha256="h", settings=settings)
    expected = {("m", "full", "main", 1, "req_013"), ("m", "full", "main", 1, "req_002")}
    res = build_results([current, old, hotter, other], APIS, ANSWERS, REGISTRY, rules_hash="h",
                        expected=expected, settings=settings)
    assert (res["stale"], res["missing"], res["extra"], len(res["rows"])) == (2, 1, 1, 2)
    md = render_markdown(res["summary"], res["comparisons"], res["pending"], res["missing"], res["stale"],
                         res["extra"])
    assert "1 counted run(s) are missing" in md
    assert "2 run file(s) were made with other prompt texts or settings" in md
    assert "1 run file(s) are not part of the planned runs" in md


def test_load_runs_skips_a_file_cut_short(tmp_path):
    (tmp_path / "a.json").write_text('{"request_id": "req_001"}')
    (tmp_path / "b.json").write_text('{"request_id": ')
    assert load_runs(tmp_path) == [{"request_id": "req_001"}]


def test_mixed_code_is_flagged():
    settings = {"model": "m"}
    a = dict(rec("full", "req_013", GOOD), rules_sha256="h", settings=settings, code_tree="src=aaa")
    b = dict(rec("full", "req_013", GOOD, repeat=2), rules_sha256="h", settings=settings, code_tree="src=bbb")
    res = build_results([a, b], APIS, ANSWERS, REGISTRY, rules_hash="h", settings=settings)
    assert res["mixed_code"] == {"m": 2}
    md = render_markdown(res["summary"], res["comparisons"], res["pending"], mixed_code=res["mixed_code"])
    assert "**Model m: runs were made with 2 different code versions (code_tree); do not mix them.**" in md
    same = build_results([a, dict(b, code_tree="src=aaa")], APIS, ANSWERS, REGISTRY, rules_hash="h", settings=settings)
    assert same["mixed_code"] == {}

"""Offline tests: parser, checker, validator, stats, prompts. No API key needed.

    cd src && python -m pytest -q
"""

from pathlib import Path

import pytest

from gst.checker import check_case, gold_calls, values_equal
from gst.data import CATEGORIES, load_category, load_subset
from gst.parser import format_calls, parse_reply
from gst.prompts import CONDITIONS, REASONING, build_feedback, build_system_prompt
from gst.stats import mcnemar_exact, paired_counts
from gst.validator import validate_calls

FIXTURES = Path(__file__).parent / "fixtures" / "bfcl"


def all_cases():
    return [c for cat in CATEGORIES for c in load_category(FIXTURES, cat)]


def case_by_id(case_id):
    return next(c for c in all_cases() if c.id == case_id)


# ---------------------------------------------------------------- parser
def test_strict_reads_last_function_block():
    text = "<thinking>draft: <function>[f(a=1)]</function></thinking>\n<function>[f(a=2)]</function>"
    calls, err = parse_reply(text, "strict")
    assert err is None and calls == [{"name": "f", "args": {"a": 2}}]


def test_strict_rejects_missing_block_but_lenient_recovers():
    text = "The answer is get_weather(city='Seoul')."
    assert parse_reply(text, "strict")[0] is None
    calls, err = parse_reply(text, "lenient")
    assert err is None and calls[0]["name"] == "get_weather"


def test_dotted_names_lists_dicts_and_json_literals():
    text = '<function>[math.factorial(number=5), g(xs=[1, 2], d={"k": "v"}, flag=true)]</function>'
    calls, err = parse_reply(text)
    assert err is None
    assert calls[0] == {"name": "math.factorial", "args": {"number": 5}}
    assert calls[1]["args"] == {"xs": [1, 2], "d": {"k": "v"}, "flag": True}


def test_empty_list_and_positional_args():
    assert parse_reply("<function>[]</function>") == ([], None)
    calls, err = parse_reply("<function>[f(1)]</function>")
    assert calls is None and "positional" in err


def test_code_fence_inside_block():
    calls, err = parse_reply("<function>```python\n[f(a='x')]\n```</function>")
    assert err is None and calls == [{"name": "f", "args": {"a": "x"}}]


def test_format_and_parse_round_trip():
    calls = [{"name": "pkg.f", "args": {"a": 1.5, "b": "it's", "c": [1, {"k": None}]}}]
    assert parse_reply(f"<function>{format_calls(calls)}</function>")[0] == calls


# ---------------------------------------------------------------- checker
def test_gold_answers_score_100_percent():
    for case in all_cases():
        calls = [] if case.is_irrelevance else gold_calls(case)
        text = f"<function>{format_calls(calls)}</function>"
        parsed, err = parse_reply(text)
        assert check_case(case, parsed, err) == (True, None), case.id


def test_string_normalisation_and_int_for_float():
    assert values_equal("Lo-Fi jazz", "lofi jazz")
    assert values_equal(3, 3.0, "float")
    assert not values_equal(3.5, 3, "integer")
    assert not values_equal(True, 1)


def test_optional_param_may_be_omitted_but_required_may_not():
    case = case_by_id("simple_0")
    ok = [{"name": "calculate_triangle_area", "args": {"base": 10, "height": 5}}]
    missing = [{"name": "calculate_triangle_area", "args": {"base": 10}}]
    assert check_case(case, ok) == (True, None)
    assert check_case(case, missing) == (False, "missing_param")


@pytest.mark.parametrize("args,error", [
    ({"base": 10, "height": 5, "colour": "red"}, "extra_param"),
    ({"base": 10, "height": 6}, "wrong_value_or_type"),
    ({"base": "10", "height": 5}, "wrong_value_or_type"),
])
def test_error_types(args, error):
    case = case_by_id("simple_0")
    assert check_case(case, [{"name": "calculate_triangle_area", "args": args}]) == (False, error)


def test_parallel_is_order_insensitive_and_counts_calls():
    case = case_by_id("parallel_1")
    calls = [{"name": "math.factorial", "args": {"number": 7}}, {"name": "math.factorial", "args": {"number": 3}}]
    assert check_case(case, calls) == (True, None)
    assert check_case(case, calls[:1]) == (False, "wrong_call_count")


def test_wrong_function_and_irrelevance():
    case = case_by_id("multiple_0")
    assert check_case(case, [{"name": "get_weather", "args": {"city": "Seoul"}}]) == (False, "wrong_function")
    irr = case_by_id("irrelevance_0")
    assert check_case(irr, []) == (True, None)
    assert check_case(irr, None, "no <function> block") == (True, None)
    assert check_case(irr, [{"name": "calculate_triangle_area", "args": {"base": 1, "height": 1}}]) == (
        False, "called_when_irrelevant")


def test_parse_error_on_relevant_case():
    assert check_case(case_by_id("simple_1"), None, "bad") == (False, "parse_error")
    assert check_case(case_by_id("simple_1"), []) == (False, "no_call_when_needed")


# ---------------------------------------------------------------- validator (extension)
def test_validator_catches_schema_problems_without_answer_key():
    funcs = case_by_id("simple_2").functions
    problems = validate_calls(
        [{"name": "convert_distance", "args": {"value": "3.5", "from_unit": "kilometers", "speed": 1}}], funcs)
    text = " ".join(problems)
    assert "must be a number" in text
    assert "must be one of" in text
    assert "missing the required parameter `to_unit`" in text
    assert "has no parameter `speed`" in text
    assert validate_calls([{"name": "nope", "args": {}}], funcs)[0].startswith("Function `nope` does not exist")


def test_validator_accepts_valid_call_and_patterns():
    funcs = case_by_id("simple_2").functions
    assert validate_calls([{"name": "convert_distance", "args": {"value": 3, "from_unit": "km", "to_unit": "mi"}}],
                          funcs) == []
    spec = [{"name": "lookup", "parameters": {"type": "dict", "properties": {
        "order_id": {"type": "string", "pattern": r"ORD-\d{4}"}}, "required": ["order_id"]}}]
    assert validate_calls([{"name": "lookup", "args": {"order_id": "1042"}}], spec)
    assert validate_calls([{"name": "lookup", "args": {"order_id": "ORD-1042"}}], spec) == []


def test_validator_none_allowed_only_for_optional_params():
    spec = [{"name": "book", "parameters": {"type": "dict", "properties": {
        "movie": {"type": "string"}, "hall": {"type": "string", "default": None}}, "required": ["movie"]}}]
    assert validate_calls([{"name": "book", "args": {"movie": "Dune", "hall": None}}], spec) == []
    problems = validate_calls([{"name": "book", "args": {"movie": None}}], spec)
    assert problems and "`movie` must be a string" in problems[0]


# ---------------------------------------------------------------- prompts / stats / data
def test_prompts_differ_only_in_reasoning_section():
    funcs = case_by_id("simple_0").functions
    prompts = {r: build_system_prompt(funcs, r) for r in REASONING}
    heads = {p.split("## Reasoning")[0] for p in prompts.values()}
    assert len(heads) == 1  # identical wrapper
    assert "Step 7 - Revalidation" in prompts["template"]
    assert '"calculate_triangle_area"' in prompts["none"]
    assert set(CONDITIONS) == {"none", "cot", "template", "template_reval", "none_reval"}
    assert "Step 7" in build_feedback(["x"], "template")


def test_mcnemar():
    assert mcnemar_exact(0, 0) == 1.0
    assert abs(mcnemar_exact(11, 3) - 0.0574) < 1e-3  # matches a classmate's reported p = 0.06
    assert mcnemar_exact(3, 3) == 1.0
    assert paired_counts({"a": True, "b": False}, {"a": False, "b": False, "c": True}) == (2, 1, 0)


def test_subset_is_reproducible(tmp_path):
    subset = tmp_path / "subset.json"
    first = load_subset(FIXTURES, CATEGORIES, 1, 7, subset)
    second = load_subset(FIXTURES, CATEGORIES, 1, 99, subset)  # different seed, same file -> same ids
    assert [c.id for c in first] == [c.id for c in second]
    assert len(first) == len(CATEGORIES)


def test_bundled_subset_covers_saved_subsets():
    data = Path(__file__).resolve().parents[1] / "data"
    for subset, expected in (("subset_n40_seed42.json", 280), ("subset_n20.json", 140), ("subset_pilot.json", 35)):
        cases = load_subset(data / "bfcl_subset", CATEGORIES, None, 42, data / subset)
        assert len(cases) == expected, subset
        assert all(c.is_irrelevance or c.ground_truth for c in cases)

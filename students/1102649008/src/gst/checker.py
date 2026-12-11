"""AST-style checker against BFCL possible answers.

This is a compact re-implementation of the rules of the official BFCL AST checker for
Python categories:

* the function name must match;
* every parameter the model passes must exist in the answer key (no extra params);
* every parameter in the answer key must be present, unless ``""`` is among its
  acceptable values (that marks an optional parameter that may be omitted);
* each value must equal one of the acceptable values. Strings are compared after
  removing spaces and ``, . / - _ * ^`` and lower-casing. An int is accepted for a
  float parameter. Lists are compared element by element; dicts key by key;
* ``parallel`` / ``multiple``-call cases are matched without regard to order;
* irrelevance cases are correct when no function is called.

It is not byte-for-byte identical to the official checker, so scores are comparable
across our conditions but not directly with the paper's numbers.
"""

from __future__ import annotations

import re
from itertools import permutations

ERROR_TYPES = [
    "parse_error",
    "no_call_when_needed",
    "called_when_irrelevant",
    "wrong_call_count",
    "wrong_function",
    "missing_param",
    "extra_param",
    "wrong_value_or_type",
]

_STRIP = re.compile(r"[ ,./\-_*^]")


def standardize_string(value: str) -> str:
    return _STRIP.sub("", value).lower().replace("'", '"')


def normalize_name(name: str) -> str:
    return name.replace(".", "_").lower()


def _param_type(func_doc: dict | None, param: str) -> str | None:
    if not func_doc:
        return None
    props = func_doc.get("parameters", {}).get("properties", {})
    return props.get(param, {}).get("type")


def values_equal(value, expected, ptype: str | None = None) -> bool:
    if isinstance(expected, bool) or isinstance(value, bool):
        return type(value) is type(expected) and value == expected
    if isinstance(expected, str):
        return isinstance(value, str) and standardize_string(value) == standardize_string(expected)
    if isinstance(expected, (int, float)):
        if not isinstance(value, (int, float)):
            return False
        if ptype == "integer" and isinstance(value, float) and not value.is_integer():
            return False
        if isinstance(expected, int) and isinstance(value, float) and ptype == "integer":
            return False
        return float(value) == float(expected)
    if isinstance(expected, (list, tuple)):
        if not isinstance(value, (list, tuple)) or len(value) != len(expected):
            return False
        return all(values_equal(v, e) for v, e in zip(value, expected))
    if isinstance(expected, dict):
        if not isinstance(value, dict):
            return False
        return _dict_matches(value, expected)
    return value == expected


def _dict_matches(value: dict, expected: dict) -> bool:
    """Expected dict values may themselves be lists of acceptable values (BFCL style)."""
    for key in value:
        if key not in expected:
            return False
    for key, acceptable in expected.items():
        options = acceptable if isinstance(acceptable, list) else [acceptable]
        if key not in value:
            if "" in options:
                continue
            return False
        if not any(values_equal(value[key], option) for option in options if option != ""):
            # a list-valued field whose acceptable value is the list itself
            if not values_equal(value[key], acceptable):
                return False
    return True


def check_call(call: dict, expected: dict, func_doc: dict | None) -> str | None:
    """Return None if ``call`` matches ``expected`` ({fname: {param: [values]}}), else an error type."""
    (expected_name, expected_params), = expected.items()
    if normalize_name(call["name"]) != normalize_name(expected_name):
        return "wrong_function"
    args = call["args"]
    for param in args:
        if param not in expected_params:
            return "extra_param"
    for param, acceptable in expected_params.items():
        if not isinstance(acceptable, list):
            acceptable = [acceptable]
        if param not in args:
            if "" in acceptable:
                continue
            return "missing_param"
        ptype = _param_type(func_doc, param)
        if not any(values_equal(args[param], option, ptype) for option in acceptable if option != ""):
            return "wrong_value_or_type"
    return None


def _func_doc(functions: list, name: str) -> dict | None:
    for f in functions:
        if normalize_name(f.get("name", "")) == normalize_name(name):
            return f
    return None


def check_case(case, calls: list[dict] | None, parse_error: str | None = None) -> tuple[bool, str | None]:
    """Score one case. Returns ``(correct, error_type)``."""
    if case.is_irrelevance:
        # As in BFCL: an answer that contains no decodable call counts as "no call".
        if parse_error is not None or not calls:
            return True, None
        return False, "called_when_irrelevant"

    if parse_error is not None:
        return False, "parse_error"
    if not calls:
        return False, "no_call_when_needed"
    expected = case.ground_truth
    if len(calls) != len(expected):
        return False, "wrong_call_count"

    if len(expected) == 1:
        err = check_call(calls[0], expected[0], _func_doc(case.functions, calls[0]["name"]))
        return err is None, err

    # several calls: order does not matter; find any perfect assignment
    first_error = None
    for order in permutations(range(len(expected))):
        errors = [
            check_call(calls[i], expected[j], _func_doc(case.functions, calls[i]["name"]))
            for i, j in enumerate(order)
        ]
        if all(e is None for e in errors):
            return True, None
        if first_error is None:
            first_error = next(e for e in errors if e is not None)
        if len(expected) > 6:  # avoid factorial blow-up; BFCL parallel cases are small
            break
    return False, first_error or "wrong_value_or_type"


def gold_calls(case) -> list[dict]:
    """One concrete correct answer built from the answer key (for the mock backend and tests)."""

    def pick(options):
        for option in options:
            if option != "":
                return _resolve(option)
        return None

    def _resolve(value):
        if isinstance(value, dict):
            out = {}
            for k, v in value.items():
                options = v if isinstance(v, list) else [v]
                chosen = pick(options)
                if chosen is not None or "" not in options:
                    out[k] = chosen
            return out
        return value

    calls = []
    for expected in case.ground_truth:
        (name, params), = expected.items()
        args = {}
        for param, acceptable in params.items():
            if all(option == "" for option in acceptable):
                continue
            args[param] = pick(acceptable)
        calls.append({"name": name, "args": args})
    return calls

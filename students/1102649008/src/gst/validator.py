"""Schema validator for the Revalidation Loop extension.

The validator turns Step 7 of the guided template ("revalidate the call") from
something the model does in its head into a check done by code. It uses ONLY the
function documentation given to the model - never the answer key - so the comparison
with the other conditions stays fair.

What it can catch: unknown function, missing required parameter, unknown parameter,
wrong JSON type, value outside an enum, string that breaks a regex ``pattern``.
What it cannot catch: a value of the right type that is simply wrong, and calling a
function when no call was needed.
"""

from __future__ import annotations

import re

from .checker import normalize_name

_TYPE_NAMES = {
    "integer": "an integer",
    "float": "a number",
    "number": "a number",
    "string": "a string",
    "boolean": "a boolean (True/False)",
    "array": "a list",
    "tuple": "a list",
    "dict": "a dictionary",
    "object": "a dictionary",
}


def type_ok(value, ptype: str | None) -> bool:
    if ptype in (None, "any"):
        return True
    if ptype == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if ptype in ("float", "number"):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if ptype == "string":
        return isinstance(value, str)
    if ptype == "boolean":
        return isinstance(value, bool)
    if ptype in ("array", "tuple"):
        return isinstance(value, (list, tuple))
    if ptype in ("dict", "object"):
        return isinstance(value, dict)
    return True  # unknown type names are not checked


def _check_value(name: str, value, spec: dict, errors: list[str]) -> None:
    ptype = spec.get("type")
    if not type_ok(value, ptype):
        errors.append(
            f"Parameter `{name}` must be {_TYPE_NAMES.get(ptype, ptype)}, got {type(value).__name__} {value!r}."
        )
        return
    if "enum" in spec and value not in spec["enum"]:
        errors.append(f"Parameter `{name}` must be one of {spec['enum']}, got {value!r}.")
    if "pattern" in spec and isinstance(value, str) and not re.fullmatch(spec["pattern"], value):
        errors.append(f"Parameter `{name}` must match the pattern {spec['pattern']}, got {value!r}.")
    if ptype in ("array", "tuple") and isinstance(spec.get("items"), dict):
        item_type = spec["items"].get("type")
        for i, item in enumerate(value):
            if not type_ok(item, item_type):
                errors.append(
                    f"Item {i} of `{name}` must be {_TYPE_NAMES.get(item_type, item_type)}, got {item!r}."
                )
                break


def validate_calls(calls: list[dict], functions: list) -> list[str]:
    """Return a list of human-readable problems (empty list = the calls look valid)."""
    errors: list[str] = []
    by_name = {normalize_name(f["name"]): f for f in functions}
    available = ", ".join(f["name"] for f in functions)
    for call in calls:
        doc = by_name.get(normalize_name(call["name"]))
        if doc is None:
            errors.append(f"Function `{call['name']}` does not exist. Available functions: {available}.")
            continue
        params = doc.get("parameters", {}) or {}
        props = params.get("properties", {}) or {}
        required = params.get("required", []) or []
        for req in required:
            if req not in call["args"]:
                errors.append(f"`{call['name']}` is missing the required parameter `{req}`.")
        for arg, value in call["args"].items():
            if arg not in props:
                errors.append(
                    f"`{call['name']}` has no parameter `{arg}`. Valid parameters: {', '.join(props) or 'none'}."
                )
                continue
            if value is None and arg not in required:
                # BFCL often documents optional params as "string" with default null; None means "not set".
                continue
            _check_value(arg, value, props[arg], errors)
    return errors

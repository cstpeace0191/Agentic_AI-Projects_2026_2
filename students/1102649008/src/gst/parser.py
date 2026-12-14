"""Turn model text into a list of function calls.

Two reading modes are reported (see docs/architecture.md):

* strict  - only the last ``<function>...</function>`` block is read. No block, or a
            block that does not parse, is a format error.
* lenient - if there is no valid block, fall back to the last bracketed list of calls
            (or the last single call) that parses anywhere in the text.

A call is returned as ``{"name": "pkg.func", "args": {"param": value}}``.
"""

from __future__ import annotations

import ast
import re

FUNCTION_BLOCK = re.compile(r"<function>(.*?)</function>", re.S | re.I)
CODE_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")
JSON_NAMES = {"true": True, "false": False, "null": None, "none": None}


class ParseError(ValueError):
    pass


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted_name(node.value)}.{node.attr}"
    raise ParseError("function name is not a plain or dotted name")


def _to_value(node: ast.AST):
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        pass
    if isinstance(node, ast.Name) and node.id.lower() in JSON_NAMES:
        return JSON_NAMES[node.id.lower()]
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_to_value(e) for e in node.elts]
    if isinstance(node, ast.Dict):
        return {_to_value(k): _to_value(v) for k, v in zip(node.keys, node.values)}
    raise ParseError(f"argument value is not a literal: {ast.unparse(node)[:60]}")


def parse_calls(source: str) -> list[dict]:
    """Parse ``[f(a=1), g(b="x")]`` (or a single ``f(a=1)``) into call dicts."""
    src = CODE_FENCE.sub("", source.strip()).strip()
    if src == "":
        return []
    if not src.startswith(("[", "(")):
        src = f"[{src}]"
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as exc:
        raise ParseError(f"not valid call syntax: {exc.msg}") from exc

    body = tree.body
    items = body.elts if isinstance(body, (ast.List, ast.Tuple)) else [body]
    calls = []
    for item in items:
        if not isinstance(item, ast.Call):
            raise ParseError("list item is not a function call")
        if item.args:
            raise ParseError("positional arguments are not allowed; use keyword arguments")
        args = {}
        for kw in item.keywords:
            if kw.arg is None:
                raise ParseError("**kwargs is not allowed")
            args[kw.arg] = _to_value(kw.value)
        calls.append({"name": _dotted_name(item.func), "args": args})
    return calls


def _strict(text: str) -> list[dict]:
    blocks = FUNCTION_BLOCK.findall(text)
    if not blocks:
        raise ParseError("no <function>...</function> block")
    return parse_calls(blocks[-1])


def _bracket_spans(text: str):
    """Yield balanced [...] spans, last-starting first."""
    starts = [i for i, ch in enumerate(text) if ch == "["]
    for start in reversed(starts):
        depth = 0
        quote = None
        for j in range(start, len(text)):
            ch = text[j]
            if quote:
                if ch == quote and text[j - 1] != "\\":
                    quote = None
                continue
            if ch in "\"'":
                quote = ch
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    yield text[start : j + 1]
                    break


SINGLE_CALL = re.compile(r"[A-Za-z_][\w.]*\([^()]*\)")


def _lenient(text: str) -> list[dict]:
    try:
        return _strict(text)
    except ParseError:
        pass
    # an unclosed <function> tag at the end of the text
    match = re.search(r"<function>(.*)$", text, re.S | re.I)
    if match:
        try:
            return parse_calls(match.group(1))
        except ParseError:
            pass
    for span in _bracket_spans(text):
        try:
            calls = parse_calls(span)
        except ParseError:
            continue
        if calls:
            return calls
    for candidate in reversed(SINGLE_CALL.findall(text)):
        try:
            return parse_calls(candidate)
        except ParseError:
            continue
    if re.search(r"\[\s*\]", text):  # an explicit empty list means "no call"
        return []
    raise ParseError("no parsable function call found")


def parse_reply(text: str, mode: str = "strict") -> tuple[list[dict] | None, str | None]:
    """Return ``(calls, None)`` on success or ``(None, error_message)``."""
    try:
        calls = _strict(text) if mode == "strict" else _lenient(text)
        return calls, None
    except ParseError as exc:
        return None, str(exc)


def format_calls(calls: list[dict]) -> str:
    """Inverse of parse_calls (used by the mock backend and in reports)."""
    parts = []
    for call in calls:
        args = ", ".join(f"{k}={v!r}" for k, v in call["args"].items())
        parts.append(f"{call['name']}({args})")
    return "[" + ", ".join(parts) + "]"

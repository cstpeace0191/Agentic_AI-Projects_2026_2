"""Three small local tools for the live demo (mock data, no external API)."""

from __future__ import annotations

import ast
import operator

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers and + - * / ** % ( ) are allowed")


def calculator(expression: str) -> dict:
    """Evaluate an arithmetic expression.

    Args:
        expression: arithmetic using numbers and + - * / ** % ( ), for example "12 * (3 + 4)".
    """
    try:
        return {"status": "ok", "result": _eval(ast.parse(expression, mode="eval").body)}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "message": str(exc)}


FAQ = [
    {"topic": "shipping", "answer": "Orders ship within 2 business days. Delivery in Seoul takes 1-2 days."},
    {"topic": "returns", "answer": "Unused items can be returned within 14 days of delivery for a full refund."},
    {"topic": "payment", "answer": "We accept credit cards, KakaoPay and bank transfer."},
    {"topic": "warranty", "answer": "Electronics have a 1-year warranty starting from the delivery date."},
]


def search_faq(query: str, top_k: int = 1) -> dict:
    """Search the shop's FAQ.

    Args:
        query: the customer's question in a few words, for example "return policy".
        top_k: how many FAQ entries to return (1 to 4).
    """
    def stems(text):  # crude stemming: "return", "returns", "returned" -> "retur"
        return {w.strip(".,?!")[:5] for w in text.lower().split() if len(w.strip(".,?!")) > 3}

    words = stems(query)
    scored = sorted(FAQ, key=lambda e: -len(words & stems(e["topic"] + " " + e["answer"])))
    return {"status": "ok", "results": scored[: max(1, min(int(top_k), 4))]}


ORDERS = {
    "ORD-1042": {"order_status": "shipped", "carrier": "CJ Logistics", "eta": "2026-12-09",
                 "items": ["USB-C hub", "Laptop stand"]},
    "ORD-1077": {"order_status": "processing", "carrier": None, "eta": "2026-12-11", "items": ["Mechanical keyboard"]},
    "ORD-1103": {"order_status": "delivered", "carrier": "Hanjin", "eta": "2026-12-02", "items": ["Monitor arm"]},
}


def lookup_order(order_id: str, include_items: bool = False) -> dict:
    """Look up the status of an order.

    Args:
        order_id: the customer's order id.
        include_items: whether to include the list of items in the order.
    """
    order = ORDERS.get(order_id)
    if order is None:
        return {"status": "not_found", "order_id": order_id}
    result = {k: v for k, v in order.items() if k != "items" or include_items}
    return {"status": "ok", "order_id": order_id, **result}


# Same tools described in BFCL-style JSON schema, used by the validator callback.
TOOL_SPECS = [
    {
        "name": "calculator",
        "description": "Evaluate an arithmetic expression.",
        "parameters": {"type": "dict", "properties": {"expression": {"type": "string"}},
                       "required": ["expression"]},
    },
    {
        "name": "search_faq",
        "description": "Search the shop's FAQ.",
        "parameters": {"type": "dict",
                       "properties": {"query": {"type": "string"},
                                      "top_k": {"type": "integer", "enum": [1, 2, 3, 4]}},
                       "required": ["query"]},
    },
    {
        "name": "lookup_order",
        "description": "Look up the status of an order.",
        "parameters": {"type": "dict",
                       "properties": {"order_id": {"type": "string", "pattern": r"ORD-\d{4}"},
                                      "include_items": {"type": "boolean"}},
                       "required": ["order_id"]},
    },
]

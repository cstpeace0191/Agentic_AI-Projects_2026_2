"""check_call: is an answer a real, searched, well-formed Kubernetes call?

It never reads the reference answers. It only uses the SDK registry and the
cards of the catalog the agent can search.
"""
from dataclasses import dataclass, field

from gorilla_adk.catalog import Catalog, api_card, split_patch_alias
from gorilla_adk import ast_eval as ae


@dataclass
class Verdict:
    passed: bool
    problems: list[str] = field(default_factory=list)


def check_call(call: str, seen_ops: list[str], catalog: Catalog, registry: dict) -> Verdict:
    # 1. one client.method(...) call with literal keyword arguments
    try:
        parsed = ae.parse_call(call)
    except (ValueError, SyntaxError, TypeError, RecursionError, OverflowError) as e:
        return Verdict(False, [f"not one client.method(...) call with literal keyword arguments ({e})"])
    if parsed is None:
        return Verdict(False, ["NO_MATCHING_API is not a call: set status to no_matching_api instead"])
    client, method, kwargs = parsed
    # 2. the method exists in the Kubernetes Python client
    if ae.api_identity(call, registry).get("identity") != "KNOWN":
        return Verdict(False, [f"{client}.{method} does not exist in the Kubernetes Python client v35.0.0"])
    base, media = split_patch_alias(client)
    op = catalog.operation_for(client, method)
    if op is None:
        return Verdict(False, [f"{base}.{method} exists in the Kubernetes Python client but is not in the API "
                               "catalog you can search; choose an operation from a returned card, "
                               "or answer no_matching_api"])
    # 3. a search in this request returned its card
    if op not in seen_ops:
        return Verdict(False, [f"no search returned the card for {op}; search for it first, "
                               "or choose an operation from a returned card"])
    # 4. required arguments, 5. keywords and patch client match the card
    card = api_card(catalog.api(op))
    problems = []
    missing = [a for a in card["required_arguments"] if a not in kwargs]
    if missing:
        problems.append(f"missing required argument(s) for {op}: {', '.join(missing)}")
    allowed = set(card["required_arguments"]) | set(card["optional_arguments"])
    unknown = sorted(set(kwargs) - allowed)
    if unknown:
        problems.append(f"keyword(s) not on the card for {op}: {', '.join(unknown)}")
    patch = card.get("patch_methods")
    if patch is not None and media not in patch:
        problems.append(f"{op} is a PATCH: use one of these clients: {', '.join(sorted(patch.values()))}")
    if patch is None and media is not None:
        problems.append(f"{op} is not a PATCH: use the client {base} without a patch suffix")
    return Verdict(not problems, problems)

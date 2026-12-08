"""Pick the live-demo requests from recorded run 1 by fixed rules, and say how typical they are.

main:  prefer req_013; it must be a request the full framework got right and the
       plain agent got wrong. Else the first such request. None: req_013 anyway.
trick: prefer req_013; full said "no match" and search-only did not. Same fallbacks.
"""
VERSIONS = ("without", "search", "full")


def _choose(candidates: list[str]) -> str:
    return "req_013" if "req_013" in candidates or not candidates else candidates[0]


def pick_demo(rows: list[dict], model: str) -> dict:
    r1 = {(r["version"], r["set"], r["request_id"]): r["label"]
          for r in rows if r["model"] == model and r["repeat"] == 1}
    if not any(s == "main" for (_, s, _) in r1) or not any(s == "trick" for (_, s, _) in r1):
        raise ValueError(f"no run-1 rows of both sets for model {model!r}: score the counted runs first")
    main_ids = sorted({rid for (_, s, rid) in r1 if s == "main"})
    fixed = [rid for rid in main_ids
             if r1.get(("full", "main", rid)) == "CORRECT" and r1.get(("without", "main", rid)) != "CORRECT"]
    trick_ids = sorted({rid for (_, s, rid) in r1 if s == "trick"})
    saved = [rid for rid in trick_ids
             if r1.get(("full", "trick", rid)) == "NO_MATCH" and r1.get(("search", "trick", rid)) != "NO_MATCH"]
    main, trick = _choose(fixed), _choose(saved)
    return {"main": main, "main_is_a_fix": main in fixed, "fixed": len(fixed), "main_total": len(main_ids),
            "main_labels": {v: r1.get((v, "main", main)) for v in VERSIONS},
            "trick": trick, "trick_is_a_save": trick in saved, "saved": len(saved), "trick_total": len(trick_ids),
            "trick_labels": {v: r1.get((v, "trick", trick)) for v in ("search", "full")}}


def describe(p: dict) -> str:
    main = (f"Main demo: {p['main']}. In run 1 the framework fixed {p['fixed']} of {p['main_total']} requests "
            "that the plain agent got wrong; " + ("this is one of them." if p["main_is_a_fix"] else
                                                   "none to show, so this is a typical case, not a fix.")
            + f" Recorded labels: {p['main_labels']}.")
    trick = (f"Trick demo: {p['trick']}. In run 1 the full framework said 'no match' where search-only did not "
             f"in {p['saved']} of {p['trick_total']} trick requests; " +
             ("this is one of them." if p["trick_is_a_save"] else "none to show, so this is a typical case.")
             + f" Recorded labels: {p['trick_labels']}.")
    return main + "\n" + trick


def pick_failure(rows: list[dict], model: str) -> dict | None:
    """The failure-case slide: the first full-framework miss, main set before trick set, run 1 before later runs."""
    misses = sorted((r["set"] != "main", r["repeat"], r["request_id"], r["set"], r["label"]) for r in rows
                    if r["model"] == model and r["version"] == "full" and not r["good"])
    if not misses:
        return None
    _, repeat, rid, set_, label = misses[0]
    return {"request_id": rid, "set": set_, "repeat": repeat, "label": label}

"""Content-aware mock (used when the feedback has >= 10 lines or a ⟦S⟧ summary): the briefs really differ per topology.

Simulated behaviours (so block interactions are visible without an API):
  predictor   : limited attention -> lists only the top 4 issues by *perceived* severity + a per-agent random bias
                (subtle critical issues are under-rated, praise/noise can steal a slot). Tool evidence -> true severity,
                no praise, less bias, +1 slot. Summary upstream -> merged duplicates count, +1 slot, less bias.
  critic      : names the important topics missing from the draft.   refiner: adds <= 2 missing, ranks by true severity, adds owner/KPI.
  debator     : union of all analysts' briefs, consensus votes boost rank.   aggregator: consensus + rescue of critical single votes.
"""
import hashlib
import json
import re

# key, regex, true severity, perceived severity on raw text, action, owner/KPI
TOPICS = [
    ("leak", r"wasn'?t hers|not mine|another user|someone else|isn'?t mine", 5.0, 2.2,
     "hotfix the account-switch session bug and notify affected users", "Security lead; 0 cross-account reads"),
    ("freeze", r"froze|freez", 4.0, 3.6, "make payment status idempotent and always show a result screen", "Payments; <0.5% unknown-state payments"),
    ("dup", r"duplicate|charged twice|refund", 4.0, 3.8, "auto-reverse duplicate charges within 24h", "Payments ops; refund SLA <= 2 days"),
    ("soc2", r"soc ?2|audit|compliance", 3.5, 2.6, "start SOC 2 Type I readiness with a 90-day plan", "CTO; report ready for partner"),
    ("smb", r"accountant|read-only|csv", 3.0, 2.8, "ship accountant role and CSV export", "Product; 3 SMB deals unblocked"),
    ("wait", r"wait|never answers|weekend|sunday", 2.5, 2.7, "add weekend staffing and chat-bot escalation", "Support; weekend wait <= 5 min"),
    ("transfer", r"transfer|limit", 2.5, 2.6, "enable instant rails and raise the daily limit tiers", "Product; transfer time <= 1 day"),
    ("faceid", r"face id|login", 2.0, 2.2, "fix the biometric retry flow", "Mobile; login success >= 99%"),
    ("praise", r"love|smooth|5 stars|great", 0.0, 0.0, "keep as is", "none"),
    ("dark", r"dark mode", 1.0, 1.0, "schedule dark mode", "Design; backlog"),
]
T = {k: dict(rx=rx, true=t, seen=p, action=a, kpi=o) for k, rx, t, p, a, o in TOPICS}


def classify(line: str) -> str:
    low = line.lower()
    return next((k for k, v in T.items() if re.search(v["rx"], low)), "dark")


def _h(*parts) -> float:
    return int(hashlib.md5(":".join(parts).encode()).hexdigest()[:6], 16) % 1000 / 1000


def sections(text: str) -> dict:
    body = text.split("### Input", 1)[-1]
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^\[([^\]\n]+)\]\n(.*?)(?=\n\n\[[^\]\n]+\]\n|\Z)", body, re.S | re.M)}


def groups(section: str) -> dict:
    """feedback section -> {topic: (count, first line)}; understands '- [x2] line' produced by the summarizer."""
    out = {}
    for raw in section.splitlines():
        if not raw.startswith("- "):
            continue
        line, n = raw[2:].strip(), 1
        if m := re.match(r"\[x(\d+)\]\s*(.*)", line):
            n, line = int(m.group(1)), m.group(2)
        k = classify(line)
        c, first = out.get(k, (0, line))
        out[k] = (c + n, first)
    return out


def parse_brief(body: str) -> list[tuple[str, str, str]]:
    return [(classify(m.group(1)), m.group(1), m.group(2)) for m in
            re.finditer(r"\*\*Issue:\*\* (.+?) — \*\*Action:\*\* (.*)", body)]


def render(role: str, items: list[tuple[str, str, str]]) -> str:
    rows = "\n".join(f"{i + 1}. **Issue:** {l} — **Action:** {a}" for i, (_, l, a) in enumerate(items))
    return f"## Mock {role}\n{rows}"


def _action(k: str, refined: bool) -> str:
    return T[k]["action"] + (f"; owner/KPI: {T[k]['kpi']}" if refined else "; investigate first")


def is_rich(text: str) -> bool:
    s = sections(text)
    raw = s.get("Feedback") or s.get("Raw feedback") or ""
    return raw.count("\n- ") + raw.startswith("- ") >= 10 or "⟦S⟧" in text or "**Issue:**" in text and "⟦R⟧" in text


def generate(role: str, text: str) -> str:
    name = (re.search(r"AGENT:\s*(\S+)", text) or [0, role])[1]
    head = text.split("### Input")[0]
    opt, bad = head.count("(opt)"), head.count("(bad)")          # markers written by the mock proposer = prompt quality
    s = sections(text)
    if role == "summarizer":
        g = groups(s.get("Raw feedback", ""))
        return "\n".join(f"- [x{c}] {l}" for _, (c, l) in sorted(g.items(), key=lambda kv: -kv[1][0])) + "\n⟦S⟧"
    if role == "predictor":
        tools, summ = "[Tool evidence]" in text, "⟦S⟧" in text
        g = groups(s.get("Feedback", ""))
        scale = (0.3 if tools else 0.6 if summ else 1.0) * 0.7 ** opt
        sc = {}
        for k, (c, l) in g.items():
            if tools and k == "praise":
                continue
            seen = T[k]["seen"] + (T[k]["true"] - T[k]["seen"]) * min(1.0, 0.5 * opt)     # better prompt -> ranks by real impact
            base = T[k]["true"] if tools else (T[k]["true"] + seen) / 2 if summ else seen
            sc[k] = base + (0.3 * (c - 1) if summ else 0) + 2.4 * scale * _h(name, k)
        n = 3 if bad else 4 + tools + summ + (opt >= 1) + (opt >= 2)           # '(bad)' prompt = over-compressed output
        top = sorted(sc, key=sc.get, reverse=True)[:n]
        return render(role, [(k, g[k][1], _action(k, False)) for k in top]) + "\n⟦R⟧"
    if role == "critic":
        g, have = groups(s.get("Feedback", "")), {k for k, _, _ in parse_brief(s.get("Draft brief", ""))}
        miss = sorted((k for k in g if k not in have and k != "praise"), key=lambda k: -T[k]["true"])[: 0 if bad else 2 + opt]
        return "## Mock critic\n" + ("\n".join(f"- missing: {k}" for k in miss) or "- nothing important missing") + "\n- ranking must follow impact, add owner and KPI\n⟦R⟧"
    if role == "refiner":
        g, items = groups(s.get("Feedback", "")), parse_brief(s.get("Draft brief", ""))
        have = {k for k, _, _ in items}
        add = [k for k in re.findall(r"missing: (\w+)", s.get("Critique", "")) if k not in have and k in g][: 1 + opt]
        items = [(k, l, a) for k, l, a in items if k != "praise"] + [(k, g[k][1], "") for k in add]
        items = sorted(items, key=lambda x: -T[x[0]]["true"])
        return render(role, [(k, l, _action(k, i < 1 + 3 * opt)) for i, (k, l, _) in enumerate(items)]) + "\n⟦R⟧"
    # debator / aggregator read several analysts' briefs
    briefs = [parse_brief(v) for t, v in s.items() if t.startswith("Analyst")]
    votes, rep = {}, {}
    for b in briefs:
        for k, l, a in b:
            votes[k] = votes.get(k, 0) + 1
            if k not in rep or "KPI" in a:
                rep[k] = (l, a)
    if role == "debator":
        i = int(re.search(r"(\d+)$", name).group(1)) if re.search(r"(\d+)$", name) else 1
        sc = {k: T[k]["true"] + 1.2 * v + 0.8 * _h(name, k) for k, v in votes.items() if k != "praise"}
        top = sorted(sc, key=sc.get, reverse=True)[: 4 + i % 3 + opt]
    else:
        keep = [k for k, v in votes.items() if k != "praise" and (v >= 2 or T[k]["true"] >= 3.5 - opt)]
        top = sorted(keep, key=lambda k: -(T[k]["true"] + 0.5 * votes[k]))[: 7 + opt]
    return render(role, [(k, rep[k][0], rep[k][1]) for k in top]) + "\n⟦R⟧"


def judge(text: str) -> str:
    kws = re.findall(r"^THEME \d+:.*?\[kw: (\w+)\]", text, re.M)
    items = parse_brief(text.split("BRIEF:")[-1])
    order = [k for k, _, _ in items]
    cov = [1 if k in order else 0 for k in kws]
    pairs = [(order[i], order[j]) for i in range(len(order)) for j in range(i + 1, len(order))]
    ordered = sum(T[a]["true"] >= T[b]["true"] for a, b in pairs) / len(pairs) if pairs else 0
    lead = 1.0 if order[:1] == ["leak"] else 0.7 if "leak" in order[:3] else 0.35 if "leak" in order else 0.0
    spec = sum("KPI" in a for _, _, a in items) / len(items) if items else 0
    return json.dumps({"covered": cov, "prioritized": round(0.55 * ordered + 0.45 * lead, 2), "specific": round(0.4 + 0.6 * spec, 2)})

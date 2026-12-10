"""Deterministic analysis tools (no LLM): the paper's Tool-use/Execute block feeds *verifiable* facts to the agents.

Scenario-agnostic keyword lexicon -> per-line category / polarity / severity + category frequency table.
"""
import re
from collections import Counter

LEXICON = {
    "payment/billing": r"charg|refund|payment|invoice|billing|subscription|renew|price|\$\d",
    "performance": r"slow|lag|freez|froze|crash|battery|load|buffer|latency|seconds|minutes",
    "tracking/sync": r"track|sync|notification|update.*status|real.?time",
    "search/discovery": r"search|filter|find|recommend",
    "support": r"support|chat ?bot|agent|human|ticket|response",
    "security/permissions": r"sso|saml|permission|access|login|sign in|password|privacy",
    "data/export": r"export|csv|download|backup|api|integration",
    "ux/flow": r"confus|checkout|onboarding|unclear|can't tell|wizard|error message|dark mode",
    "delivery/logistics": r"deliver|arriv|late|package|shipping",
    "content/features": r"add|wish|need|missing|no support|nothing for|please",
}
SEVERE = r"charged|lost|blocked|never|crash|can't|cannot|vanish|reset|twice|days|rejected|throttled"
PRAISE = r"\blove|great|fantastic|amazing|faster|helps?|enjoy|productive"
REQUEST = r"please|can't|cannot|wish|would like|add |need"


def split_feedback(text: str) -> list[str]:
    lines = [re.sub(r"^\s*[-*\d.)]+\s*", "", l).strip() for l in text.splitlines()]
    return [l for l in lines if len(l) > 3]


def categorize_line(line: str) -> dict:
    low = line.lower()
    cats = [c for c, rx in LEXICON.items() if re.search(rx, low)] or ["other"]
    praise = bool(re.search(PRAISE, low)) and not re.search(r"\bbut\b|can't|cannot|nothing", low)
    sev = 0 if praise else 1 + len(re.findall(SEVERE, low))
    return {"line": line, "categories": cats, "polarity": "praise" if praise else ("request" if re.search(REQUEST, low) else "complaint"),
            "severity": min(sev, 3)}


def build_evidence(text: str) -> str:
    """Markdown table of per-line analysis + category frequency; this string is written to state['evidence']."""
    rows = [categorize_line(l) for l in split_feedback(text)]
    freq = Counter(c for r in rows for c in r["categories"] if r["polarity"] != "praise")
    out = ["| # | category | polarity | severity(0-3) | snippet |", "|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        out.append(f"| {i} | {', '.join(r['categories'])} | {r['polarity']} | {r['severity']} | {r['line'][:70]} |")
    out.append("")
    out.append("Category frequency (complaints/requests only): " + ", ".join(f"{k}={v}" for k, v in freq.most_common()))
    out.append("Praise lines (do NOT treat as problems): " + (", ".join(str(i) for i, r in enumerate(rows, 1) if r["polarity"] == "praise") or "none"))
    return "\n".join(out)

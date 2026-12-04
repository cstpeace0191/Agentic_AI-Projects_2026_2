"""질문 하나를 에이전트로 풀고 채점한다."""
import asyncio
import json
import os
import re
import time
import uuid
from math import comb
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types

from academic_agent.agent import STATS, build_agent

ROOT = Path(__file__).parent


def load(name: str) -> list[dict]:
    return json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))


def extract_answer(text: str) -> str:
    m = re.findall(r"정답\s*[:：]\s*(.+)", text or "")
    return m[-1].strip() if m else ""


def normalize(ans: str, qtype: str) -> str:
    a = ans.replace("*", "").strip().rstrip(".").strip()
    if qtype in ("graduate", "scholarship"):
        if a.startswith("아니"):
            return "아니오"
        if a.startswith("예") or a.startswith("네"):
            return "예"
        return a
    m = re.search(r"-?\d+(?:\.\d+)?", a)
    if not m:
        return a
    if qtype == "gpa":
        return f"{float(m.group()):.2f}"
    return str(int(float(m.group())))


def is_retryable(e: Exception) -> bool:
    s = str(e)
    return any(k in s for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "500", "overloaded"))


async def _run(agent, question: str) -> dict:
    runner = InMemoryRunner(agent=agent, app_name="eval")
    sid = uuid.uuid4().hex
    await runner.session_service.create_session(app_name="eval", user_id="u", session_id=sid)
    msg = types.Content(role="user", parts=[types.Part(text=question)])
    calls, outputs, final, tokens = [], [], "", 0
    async for ev in runner.run_async(user_id="u", session_id=sid, new_message=msg):
        if ev.usage_metadata and ev.usage_metadata.total_token_count:
            tokens += ev.usage_metadata.total_token_count
        for fc in ev.get_function_calls() or []:
            calls.append({"tool": fc.name, "args": dict(fc.args or {})})
        for fr in ev.get_function_responses() or []:  # 도구가 돌려준 결과 (Reflector가 사용)
            outputs.append({"tool": fr.name, "response": fr.response})
        if ev.content and ev.content.parts:
            txt = "".join(p.text or "" for p in ev.content.parts if not getattr(p, "thought", False))
            if txt.strip():
                final = txt
    return {"calls": calls, "outputs": outputs, "final": final, "tokens": tokens}


class BudgetExceeded(Exception):
    """누적 토큰이 TOKEN_CAP을 넘으면 새 문제를 풀지 않고 멈춘다."""


def check_budget():
    cap = int(os.getenv("TOKEN_CAP") or "0")
    if cap and STATS.get("tokens", 0) >= cap:
        raise BudgetExceeded(f"누적 토큰 {STATS['tokens']:,} >= 상한 {cap:,}")


def solve(q: dict, playbook: list[str]) -> dict:
    check_budget()
    agent = build_agent(playbook, code_tool=CODE_TOOL)
    for attempt in range(6):
        try:
            out = asyncio.run(_run(agent, q["question"]))
            break
        except Exception as e:  # noqa: BLE001
            if not is_retryable(e) or attempt == 5:
                out = {"calls": [], "outputs": [], "final": f"[오류] {e}", "tokens": 0}
                break
            wait = 20 * (attempt + 1)
            print(f"    재시도 대기 {wait}s ({str(e)[:80]})")
            time.sleep(wait)
    STATS["tokens"] = STATS.get("tokens", 0) + out["tokens"]
    pred = normalize(extract_answer(out["final"]), q["type"])
    res = {"id": q["id"], "type": q["type"], "gold": q["answer"], "pred": pred,
           "correct": pred == q["answer"], **out}
    if ON_SOLVE:
        ON_SOLVE(res)
    return res


ON_SOLVE = None  # 진행률 표시용 콜백 (실험 파일이 설정)
CODE_TOOL = False  # True면 analyze_courses 도구를 추가 (experiment_tool.py가 설정)


def sign_test(a_only: int, x_only: int) -> float:
    """한쪽만 맞은 문제 수로 하는 양쪽 부호 검정의 p값."""
    n, k = a_only + x_only, min(a_only, x_only)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0


def evaluate(qs: list[dict], playbook: list[str], label: str = "") -> dict:
    results = []
    for i, q in enumerate(qs, 1):
        r = solve(q, playbook)
        results.append(r)
        print(f"  [{label} {i}/{len(qs)}] {q['id']} {q['type']:<11} gold={r['gold']:<5} pred={r['pred']:<6} "
              f"{'O' if r['correct'] else 'X'}  tok={r['tokens']}")
    acc = sum(r["correct"] for r in results) / len(results)
    return {"accuracy": acc, "tokens": sum(r["tokens"] for r in results), "results": results,
            "llm_calls_so_far": STATS["llm_calls"]}

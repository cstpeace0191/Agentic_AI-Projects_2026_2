"""추가 실험: 교훈 대신 계산 도구를 준다.

플레이북 없이, 수강 기록을 파이썬 코드로 직접 처리하는 도구(analyze_courses)만 A에 더한다.
도구는 기록을 dict 목록으로 넘겨줄 뿐이고, 학칙은 에이전트가 코드에 직접 반영해야 한다.
새 테스트 50문제 × RUNS회로 A(도구 없음)와 D(도구 있음)를 비교한다.

실행: python experiment_tool.py
      python experiment_tool.py report   (결과 정리만)
"""
import json
import os
import sys
import time
from pathlib import Path

import core
from academic_agent.agent import MODEL, STATS
from core import BudgetExceeded, evaluate, load, sign_test

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "tool"
OUT.mkdir(parents=True, exist_ok=True)
RUNS = int(os.getenv("RUNS") or "2")
os.environ["TOKEN_CAP"] = os.getenv("TOKEN_CAP") or "2000000"
TEST = load("test_fresh")
TYPES = ["gpa", "max_credits", "scholarship", "graduate", "leave"]

state = {"title": f"추가 실험: 코드 도구 (새 테스트 {len(TEST)}문제 × {RUNS}회)",
         "started": time.time(), "phase": "A, D 테스트", "phase_idx": 0, "phase_done": 0, "done": 0,
         "total": 2 * len(TEST) * RUNS, "correct_in_phase": 0, "last": "", "phases": [("A, D 테스트", 2 * len(TEST) * RUNS)],
         "finished": False, "tokens": 0, "token_cap": int(os.environ["TOKEN_CAP"]), "est_note": "총 개수는 고정"}


def write_state():
    state["tokens"] = STATS.get("tokens", 0)
    tmp = OUT / "progress.tmp"
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, OUT / "progress.json")


def on_solve(r):
    state["done"] += 1
    state["phase_done"] += 1
    state["correct_in_phase"] += int(r["correct"])
    state["last"] = f"{r['id']} {r['type']} gold={r['gold']} pred={r['pred']} {'O' if r['correct'] else 'X'}"
    state["llm_calls"] = STATS["llm_calls"]
    write_state()


def main():
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("GOOGLE_API_KEY가 없습니다. 저장된 결과로 표만 다시 만들려면: python experiment_tool.py report")
    if (OUT / "A.json").exists() or (OUT / "D.json").exists():  # 처음부터 다시 돌며 덮어쓰므로 저장된 결과를 지키려고 멈춘다
        sys.exit(f"{OUT}에 결과가 이미 있습니다. 새로 하려면 이 폴더를 다른 곳으로 옮기세요. 표만 보려면: python experiment_tool.py report")
    core.ON_SOLVE = on_solve
    write_state()
    try:
        for mode, code_tool in (("A", False), ("D", True)):
            core.CODE_TOOL = code_tool
            t0, runs = time.time(), []
            for k in range(RUNS):
                print(f"[{mode}] 테스트 {k + 1}회차", flush=True)
                runs.append(evaluate(TEST, [], label=f"{mode}-{k + 1}"))
                (OUT / f"{mode}.json").write_text(json.dumps({
                    "mode": mode, "model": MODEL, "playbook": [], "code_tool": code_tool,
                    "accuracies": [r["accuracy"] for r in runs], "tokens": [r["tokens"] for r in runs], "runs": runs,
                    "minutes": round((time.time() - t0) / 60, 1)}, ensure_ascii=False, indent=1), encoding="utf-8")
    except BudgetExceeded as e:
        state["stopped"] = str(e)
    state["finished"] = True
    state["phase"] = "완료"
    write_state()
    report()


def report():
    if not ((OUT / "A.json").exists() and (OUT / "D.json").exists()):
        print("A와 D의 결과가 모두 있어야 비교표를 만들 수 있다", flush=True)
        return
    A = json.loads((OUT / "A.json").read_text(encoding="utf-8"))
    D = json.loads((OUT / "D.json").read_text(encoding="utf-8"))
    acc = lambda rs: sum(r["correct"] for r in rs) / len(rs) if rs else 0
    L = [f"새 테스트 {len(TEST)}문제 × {len(D['runs'])}회, 모델 {MODEL}", "",
         "| 버전 | 정답률 | 회차별 | " + " | ".join(TYPES) + " | 테스트 1회 토큰 |", "|---" * (len(TYPES) + 4) + "|"]
    for name, d in (("A. 기본", A), ("D. 기본 + 코드 도구", D)):
        n = len(d["runs"])
        allr = [r for run in d["runs"][:n] for r in run["results"]]
        L.append(f"| {name} | {acc(allr):.3f} | {', '.join(f'{a:.2f}' for a in d['accuracies'])} | "
                 + " | ".join(f"{acc([r for r in allr if r['type'] == t]):.2f}" for t in TYPES)
                 + f" | {sum(d['tokens']) / len(d['tokens']):,.0f} |")
    a_only = x_only = 0
    for ra, rx in zip(A["runs"], D["runs"]):
        for p, q in zip(ra["results"], rx["results"]):
            a_only += p["correct"] and not q["correct"]
            x_only += q["correct"] and not p["correct"]
    used = sum(any(c["tool"] == "analyze_courses" for c in r["calls"]) for run in D["runs"] for r in run["results"])
    total = sum(len(run["results"]) for run in D["runs"])
    L += ["", f"A 대비: A만 정답 {a_only}, D만 정답 {x_only}, 부호검정 p={sign_test(a_only, x_only):.3f}",
          f"코드 도구를 실제로 쓴 풀이: {used}/{total}"]
    if state.get("stopped"):
        L.append(f"중단: {state['stopped']}")
    (OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L), flush=True)


if __name__ == "__main__":
    report() if sys.argv[1:] == ["report"] else main()

"""논문 방식 ACE(B)와 거기에 RRSI식 제한을 더한 것(C)을 기본(A)과 비교한다.

- 테스트: 50문제(test 20 + test_new 30) × RUNS회.
- 순서: B 학습 → B 테스트 → C 학습 → C 테스트 → A 테스트. 누적 토큰이 TOKEN_CAP을 넘으면 멈춘다.
- 중간에 끊겨도 다시 실행하면 이어서 한다.

실행: python experiment.py          (전체)
      python experiment.py smoke    (아주 짧게 시험)
      python experiment.py report   (결과 정리만)
"""
import json
import os
import sys
import time
from pathlib import Path

import ace_paper
import core
from academic_agent.agent import MODEL, STATS
from ace_paper import Playbook, build_b, build_c
from core import BudgetExceeded, evaluate, load, sign_test

ROOT = Path(__file__).parent
SMOKE = sys.argv[1:] == ["smoke"]
OUT = ROOT / "results" / ("smoke" if SMOKE else "main")
OUT.mkdir(parents=True, exist_ok=True)
RUNS = 1 if SMOKE else int(os.getenv("RUNS") or "2")
os.environ["TOKEN_CAP"] = os.getenv("TOKEN_CAP") or "14500000"
CAP = int(os.environ["TOKEN_CAP"])
EPOCHS = 1 if SMOKE else 5
ROUNDS = 2 if SMOKE else 5
STOP = {"B": int(os.getenv("STOP_B") or "7000000"), "C": int(os.getenv("STOP_C") or "11500000")}  # 이 토큰을 넘으면 학습만 일찍 끝낸다
_tr = load("train")
TRAIN = [q for q in _tr if q["type"] == "gpa"][:1] + [q for q in _tr if q["type"] != "gpa"][:3] if SMOKE else _tr
TEST = (load("test") + load("test_new"))[:2] if SMOKE else load("test") + load("test_new")
BATCH = 2 if SMOKE else 10
PHASES = [("B 학습", int(len(TRAIN) * EPOCHS * 2)), ("B 테스트", len(TEST) * RUNS),
          ("C 학습", 3 * len(TRAIN) * EPOCHS), ("C 테스트", len(TEST) * RUNS),
          ("A 테스트", len(TEST) * RUNS)]
state = {"title": f"논문 방식 ACE 실험 (테스트 {len(TEST)}문제 × {RUNS}회)", "started": time.time(), "phase": "",
         "phase_idx": 0, "phase_done": 0, "done": 0, "total": sum(n for _, n in PHASES), "correct_in_phase": 0,
         "last": "", "phases": PHASES, "finished": False, "tokens": 0, "token_cap": CAP, "errors": 0,
         "est_note": "학습 문제 수는 예상치"}


def read(name):
    p = OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def write(name, obj):
    tmp = OUT / (name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, OUT / name)


def write_state():
    state["tokens"] = STATS.get("tokens", 0)
    write("progress.json", state)


def on_solve(r):
    state["done"] += 1
    state["phase_done"] += 1
    state["correct_in_phase"] += int(r["correct"])
    state["errors"] += int(r["final"].startswith("[오류]"))
    state["last"] = f"{r['id']} {r['type']} gold={r['gold']} pred={r['pred']} {'O' if r['correct'] else 'X'}"
    state["llm_calls"] = STATS["llm_calls"]
    write_state()


def close_phase():
    j = state.get("cur")
    if j is not None:
        PHASES[j] = (PHASES[j][0], state["phase_done"])
        state["total"] = sum(n for _, n in PHASES)
        state["phases"] = PHASES


def start_phase(i):
    close_phase()
    state.update(cur=i, phase=PHASES[i][0], phase_idx=i, phase_done=0, correct_in_phase=0)
    write_state()


def build(mode, fn, **kw):
    if read(f"{mode}_build.json"):
        return
    ck = read(f"{mode}_ckpt.json")
    log = read(f"{mode}_log.json") if ck else []
    log = log or []
    t_before = STATS.get("tokens", 0)

    def checkpoint(c):
        write(f"{mode}_log.json", log)
        write(f"{mode}_ckpt.json", c)
        if c.get("epoch_end"):  # 학습을 한 바퀴 돌 때마다 플레이북을 따로 남긴다
            write(f"{mode}_epoch{c['epoch_end']}.json", c["pb"])

    pb = fn(TRAIN, log, epochs=EPOCHS, max_rounds=ROUNDS, resume=ck, checkpoint=checkpoint, stop_tokens=STOP[mode], **kw)
    write(f"{mode}_build.json", {"pb": pb.dump(), "build_log": log,
                                 "build_tokens_this_process": STATS.get("tokens", 0) - t_before,
                                 "embed_fail": ace_paper.EMBED_FAIL, "parse_fail": ace_paper.PARSE_FAIL})
    print(f"{mode} 플레이북:\n{pb.text()}", flush=True)


def test(mode):
    runs = (read(f"{mode}.json") or {}).get("runs", [])
    lines = Playbook.load(read(f"{mode}_build.json")["pb"]).lines() if mode != "A" else []  # A는 플레이북이 없다
    for k in range(len(runs), RUNS):
        print(f"[{mode}] 테스트 {k + 1}회차 ({len(TEST)}문제)", flush=True)
        runs.append(evaluate(TEST, lines, label=f"{mode}-{k + 1}"))
        write(f"{mode}.json", {"mode": mode, "model": MODEL, "playbook": lines,
                               "accuracies": [r["accuracy"] for r in runs], "tokens": [r["tokens"] for r in runs],
                               "runs": runs})


def main():
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("GOOGLE_API_KEY가 없습니다. 저장된 결과로 표만 다시 만들려면: python experiment.py report")
    core.ON_SOLVE = on_solve
    prev = read("progress.json")
    STATS["tokens"] = prev["tokens"] if prev else 0  # 이어서 할 때도 토큰 상한을 합쳐서 센다
    write_state()
    try:
        start_phase(0)
        build("B", build_b)
        start_phase(1)
        test("B")
        start_phase(2)
        build("C", build_c, batch=BATCH)
        start_phase(3)
        test("C")
        start_phase(4)
        test("A")
        state["phase"] = "완료"
    except BudgetExceeded as e:
        print("토큰 상한 도달, 중단:", e, flush=True)
        state["phase"] = "상한 도달로 중단"
        state["stopped"] = str(e)
    close_phase()
    state["finished"] = True
    write_state()
    report()


def report():
    a = read("A.json")
    if not a:
        print("A의 결과가 아직 없어 비교표를 만들 수 없다", flush=True)
        return
    data = {"A": a}
    for m in ("B", "C"):
        if read(f"{m}.json"):
            data[m] = read(f"{m}.json")
    names = {"A": "A. 기본", "B": "B. 논문 방식 ACE", "C": "C. 논문 방식 ACE + RRSI"}
    acc = lambda rs: sum(r["correct"] for r in rs) / len(rs) if rs else 0
    a_tok = sum(a["tokens"]) / len(a["tokens"])
    types_ = ["gpa", "max_credits", "scholarship", "graduate", "leave"]
    L = [f"테스트 {len(TEST)}문제 × 최대 {RUNS}회, 모델 {MODEL}", "",
         "| 버전 | 정답률 | 회차별 | 테스트 1회 토큰 | 항목 수 | A만 정답 / 이 버전만 정답, p | 오류 |", "|---|---|---|---|---|---|---|"]
    per = []
    for m, d in data.items():
        allr = [r for run in d["runs"] for r in run["results"]]
        cmp_ = "-"
        if m != "A":
            ao = xo = 0
            for ra, rx in zip(a["runs"], d["runs"]):
                for p, q in zip(ra["results"], rx["results"]):
                    assert p["id"] == q["id"], (p["id"], q["id"])
                    ao += p["correct"] and not q["correct"]
                    xo += q["correct"] and not p["correct"]
            cmp_ = f"{ao} / {xo}, p={sign_test(ao, xo):.3f}"
        tok = sum(d["tokens"]) / len(d["tokens"])
        n = len(Playbook.load(read(f"{m}_build.json")["pb"]).items) if m != "A" else 0
        errs = sum(r["final"].startswith("[오류]") for r in allr)
        L.append(f"| {names[m]} | {acc(allr):.3f} | {', '.join(f'{x:.2f}' for x in d['accuracies'])} | "
                 f"{tok:,.0f} ({tok / a_tok:.2f}배) | {n} | {cmp_} | {errs} |")
        per.append((names[m], [acc([r for r in allr if r["type"] == t]) for t in types_]))
    L += ["", "| 버전 | " + " | ".join(types_) + " |", "|---" * (len(types_) + 1) + "|"]
    L += [f"| {n} | " + " | ".join(f"{x:.2f}" for x in xs) + " |" for n, xs in per]
    for m in ("B", "C"):
        b = read(f"{m}_build.json")
        if b:
            L += ["", f"## {m} 플레이북", Playbook.load(b["pb"]).text()]
            if b.get("embed_fail"):
                L.append(f"(임베딩 실패로 글자 겹침 비교 사용: {b['embed_fail'][0]})")
            if m == "C":
                L += ["", "## C 학습 기록"] + [
                    f"- 단계 {e['step']}: {e['decision']}" if "base" not in e else
                    f"- 단계 {e['step']}: 검증 {e['val_size']}문제, {e['base']:.2f} → {e.get('new', e['base']):.2f}, 예산 {e['budget']}, "
                    f"{'채택' if e.get('accepted') else e.get('decision', '기각')}" for e in b["build_log"]]
    b_log = (read("B_build.json") or {}).get("build_log", [])
    if b_log:
        L += ["", "## B 학습 기록 (한 바퀴마다 처음 풀이 정답 수, 더한 항목, 합친 항목, 플레이북 크기)"]
        for ep in sorted({e["epoch"] for e in b_log if "epoch" in e}):
            es = [e for e in b_log if e.get("epoch") == ep]
            L.append(f"- {ep}바퀴: 정답 {sum(e['correct'] for e in es)}/{len(es)}, 추가 {sum(len(e['applied']) for e in es)}, "
                     f"합침 {sum(len(e['merged']) for e in es)}, 플레이북 {es[-1]['size']}개")
        L += [f"- {e['decision']}" for e in b_log if "decision" in e]
    prog = read("progress.json")
    if prog:  # 실험을 직접 돌렸을 때만 있다
        L += ["", f"누적 토큰(학습 + 테스트): {prog.get('tokens', 0):,}"]
    (OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L), flush=True)


if __name__ == "__main__":
    report() if sys.argv[1:] == ["report"] else main()

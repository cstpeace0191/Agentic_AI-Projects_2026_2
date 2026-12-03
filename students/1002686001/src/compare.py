"""질문 하나를 A, B, C로 각각 풀어 나란히 비교한다. (웹 화면은 app.py)

실행: python compare.py            -> 질문을 직접 입력
      python compare.py "질문"     -> 질문 하나만 실행
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import playbook_db
from core import ROOT, extract_answer, load, solve

VERSIONS = ("A", "B", "C")
NAMES = {"A": "Base model", "B": "ACE", "C": "ACE + RRSI"}
# 유형마다 시험 문제의 첫 번째 질문
EXAMPLES = ["te00", "te04", "te08", "te12", "te16"]


def _json(name):
    return json.loads((ROOT / "demo" / name).read_text(encoding="utf-8"))


playbook_db.ensure_seed()
RECORDED = _json("recorded.json")
KNOWN = {q["question"]: q for n in ("test", "test_new", "test_fresh") for q in load(n)}
BY_ID = {q["id"]: q for q in KNOWN.values()}


def ask(version: str, question: str, set_id: int) -> dict:
    """한 버전으로 실제로 실행한다. 정답을 아는 문제면 맞았는지도 알려 준다."""
    question = question.strip()
    known = KNOWN.get(question)
    pb = playbook_db.books(set_id)[version]
    start = time.time()
    r = solve(known or {"id": "free", "type": "free", "answer": "", "question": question}, pb.lines())
    if r["final"].startswith("[오류]"):
        msg = r["final"]
        key = os.getenv("GOOGLE_API_KEY")
        return {"error": (msg.replace(key, "***") if key else msg)[:400]}
    return {"final": r["final"], "answer": r["pred"] if known else extract_answer(r["final"]),
            "correct": r["correct"] if known else None, "gold": known["answer"] if known else None,
            "tokens": r["tokens"], "seconds": round(time.time() - start, 1),
            "tools": [c["tool"] for c in r["calls"]], "used": [it["id"] for it in pb.cited(r["final"])]}


def main():
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("GOOGLE_API_KEY가 없습니다. .env.example을 .env로 복사하고 키를 넣으세요.")
    once = " ".join(sys.argv[1:]).strip()
    if not once:
        print("예시 번호(1~5) 또는 질문을 입력하세요. 끝내려면 q")
        for i, e in enumerate(EXAMPLES, 1):
            print(f"  {i}. {BY_ID[e]['question']}")
    cur = playbook_db.sets()[0]  # 가장 최근에 학습이 끝난 플레이북
    books = playbook_db.books(cur["id"])
    print(f"플레이북: {cur['id']}번 {cur['name']} ({cur['created']})")
    while True:
        q = once or input("\n질문> ").strip()
        if q.lower() == "q":
            break
        if q in ("1", "2", "3", "4", "5"):
            q = BY_ID[EXAMPLES[int(q) - 1]]["question"]
        if not q:
            continue
        print(f"\n질문: {q}\n(A, B, C를 함께 실행하는 중...)")
        with ThreadPoolExecutor(3) as ex:
            res = dict(zip(VERSIONS, ex.map(lambda v: ask(v, q, cur["id"]), VERSIONS)))
        for v in VERSIONS:
            r, n = res[v], len(books[v].items)
            print(f"\n[{v}] {NAMES[v]} | 교훈 {n}개")
            if "error" in r:
                print("  " + r["error"])
                continue
            mark = "" if r["correct"] is None else ("  (정답)" if r["correct"] else f"  (오답, 정답은 {r['gold']})")
            print(f"  답: {r['answer']}{mark}")
            print(f"  사용한 교훈: {', '.join(r['used']) or '없음'}")
            print(f"  도구: {', '.join(r['tools'])}")
            print(f"  토큰: {r['tokens']:,} | {r['seconds']}초")
        if once:
            break


if __name__ == "__main__":
    main()

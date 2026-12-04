"""코드 도구 실험용 데이터: 아직 한 번도 쓰지 않은 (학생, 유형) 조합으로
새 테스트 50문제 (data/test_fresh.json, 유형별 10개, ids tf00~)를 만든다.
train/test/test_new와 겹치지 않는다.
실행: python data/make_fresh_test.py
"""
import json
import random
from collections import Counter
from pathlib import Path

import make_data as md

HERE = Path(__file__).parent
rng = random.Random(3030)

students = json.loads((HERE / "students.json").read_text(encoding="utf-8"))
for s in students:
    s["_last_regular"] = max(c["term"] for c in s["courses"] if c["term"][-1] in "12")

used = set()
for name in ("train", "test", "test_new"):
    for q in json.loads((HERE / f"{name}.json").read_text(encoding="utf-8")):
        used.add((q["student_id"], q["type"]))
        # 기존 정답이 지금 계산과 같은지 확인
        s = next(x for x in students if x["student_id"] == q["student_id"])
        assert md.TEMPLATES[q["type"]][1](s) == q["answer"], q


def pick(qtype, n):
    tmpl, fn = md.TEMPLATES[qtype]
    cands = [s for s in students if (s["student_id"], qtype) not in used
             and (qtype != "graduate" or s["semesters_completed"] >= 8)]
    if qtype in ("graduate", "scholarship"):
        yes = [s for s in cands if fn(s) == "예"]
        no = [s for s in cands if fn(s) == "아니오"]
        chosen = rng.sample(yes, min(n // 2, len(yes)))
        chosen += rng.sample(no, min(n - len(chosen), len(no)))
    else:
        chosen = rng.sample(cands, min(n, len(cands)))
    if len(chosen) < n:
        print(f"  주의: {qtype} 후보 부족 {len(chosen)}/{n}")
    out = []
    for s in chosen:
        used.add((s["student_id"], qtype))
        out.append({"type": qtype, "student_id": s["student_id"],
                    "question": tmpl.format(sid=s["student_id"]), "answer": fn(s)})
    return out


fresh = []
for qt in md.TEMPLATES:
    fresh += pick(qt, 10)
for i, q in enumerate(fresh):
    q["id"] = f"tf{i:02d}"

(HERE / "test_fresh.json").write_text(json.dumps(fresh, ensure_ascii=False, indent=1), encoding="utf-8")
print("test_fresh", len(fresh), dict(Counter(q["type"] for q in fresh)))
for qt in md.TEMPLATES:
    print("  ", qt, dict(Counter(q["answer"] for q in fresh if q["type"] == qt)))

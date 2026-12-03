"""학생 데이터는 그대로 두고, 아직 쓰지 않은 (학생, 유형) 조합으로 새 테스트 문제 30개를 만든다.

결과: data/test_new.json (유형별 6개). 기존 test.json 20개와 합치면 유형별 10개, 총 50개.
실행: python data/extend_test.py
"""
import json
import random
from pathlib import Path

import make_data as md

HERE = Path(__file__).parent
rng = random.Random(777)

students = json.loads((HERE / "students.json").read_text(encoding="utf-8"))
for s in students:
    regular = [c["term"] for c in s["courses"] if c["term"][-1] in "12"]
    s["_last_regular"] = max(regular)  # '2025-2' 형식이라 문자열 비교로 최신 학기를 찾을 수 있음

used = set()
for name in ("train", "test"):
    for q in json.loads((HERE / f"{name}.json").read_text(encoding="utf-8")):
        used.add((q["student_id"], q["type"]))

new = []
for qtype, (tmpl, fn) in md.TEMPLATES.items():
    cands = [s for s in students if (s["student_id"], qtype) not in used
             and (qtype != "graduate" or s["semesters_completed"] >= 8)]
    if qtype in ("graduate", "scholarship"):
        yes = [s for s in cands if fn(s) == "예"]
        no = [s for s in cands if fn(s) == "아니오"]
        chosen = rng.sample(yes, min(3, len(yes)))
        chosen += rng.sample(no, 6 - len(chosen))
    else:
        chosen = rng.sample(cands, 6)
    for s in chosen:
        new.append({"type": qtype, "student_id": s["student_id"],
                    "question": tmpl.format(sid=s["student_id"]), "answer": fn(s)})
for i, q in enumerate(new):
    q["id"] = f"tn{i:02d}"

# 기존 정답 계산과 일치하는지 확인 (기존 test.json 재계산)
by_id = {s["student_id"]: s for s in students}
for q in json.loads((HERE / "test.json").read_text(encoding="utf-8")):
    assert md.TEMPLATES[q["type"]][1](by_id[q["student_id"]]) == q["answer"], q

(HERE / "test_new.json").write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
from collections import Counter
print("new", len(new), Counter(q["type"] for q in new))
for qt in md.TEMPLATES:
    print(qt, Counter(q["answer"] for q in new if q["type"] == qt))

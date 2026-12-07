"""가상의 '가람대학교' 학사 데이터와 질문/정답을 만든다.

정답은 아래 규칙 함수로 계산하므로 항상 규정과 일치한다.
실행: python data/make_data.py
"""
import json
import random
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(2026)

GRADE_POINTS = {"A+": 4.5, "A0": 4.0, "B+": 3.5, "B0": 3.0, "C+": 2.5,
                "C0": 2.0, "D+": 1.5, "D0": 1.0, "F": 0.0}
LETTERS = list(GRADE_POINTS)

RULES = """# 가람대학교 학사 규정 (가상)

## 성적
1. 성적 평점: A+ 4.5, A0 4.0, B+ 3.5, B0 3.0, C+ 2.5, C0 2.0, D+ 1.5, D0 1.0, F 0.0
2. 평점평균(GPA) = Σ(과목 학점 × 평점) ÷ Σ(GPA에 반영되는 과목 학점)
3. P/F 과목은 GPA 계산에서 제외한다. P를 받으면 학점은 취득한 것으로 인정한다.
4. F를 받은 과목은 GPA 계산에 0.0으로 포함되지만, 취득학점에는 포함되지 않는다.
5. 재수강: 같은 과목을 다시 수강하면 이전 수강 기록은 GPA와 취득학점에서 모두 제외하고 재수강 기록만 반영한다.
6. 재수강 성적의 상한은 A0이다. 재수강에서 A+를 받으면 A0(4.0)으로 처리한다.
7. 계절학기(여름/겨울) 성적도 누적 GPA에 포함한다.
8. GPA는 소수점 셋째 자리에서 반올림하여 둘째 자리까지 표시한다.

## 졸업
1. 다음을 모두 충족해야 졸업할 수 있다.
   - 총 취득학점 130학점 이상
   - 전공 취득학점 60학점 이상
   - 교양 취득학점 30학점 이상
   - 누적 GPA 2.00 이상
   - 영어 인증: TOEIC 700점 이상 또는 영어졸업시험 합격
2. 일반선택 과목 학점은 총 취득학점에만 포함한다.

## 수강신청
1. 정규학기 최대 신청 학점은 기본 18학점이다.
2. 직전 정규학기의 학기 GPA가 4.00 이상이면 21학점까지 신청할 수 있다.
3. 직전 정규학기의 학기 GPA가 2.00 미만이면(학사경고) 15학점까지만 신청할 수 있다.
4. 학기 GPA는 그 학기에 수강한 과목만으로 계산하며, 성적 규정 3·4·6을 똑같이 적용한다.
5. 계절학기는 '직전 정규학기' 판단에 사용하지 않는다.

## 장학금 (성적우수장학금)
1. 직전 정규학기 학기 GPA가 3.50 이상이어야 한다.
2. 직전 정규학기 취득학점이 15학점 이상이어야 한다(P 과목 포함, F 과목 제외).
3. 직전 정규학기에 F가 하나라도 있으면 대상에서 제외한다.

## 휴학
1. 일반휴학은 재학 기간 동안 통산 6학기까지 사용할 수 있다.
2. 군휴학은 일반휴학 학기 수에 포함하지 않는다.
3. 창업휴학은 통산 2학기까지는 일반휴학 학기 수에 포함하지 않는다. 2학기를 넘는 창업휴학 학기는 일반휴학으로 계산한다.
"""

MAJOR = ["자료구조", "알고리즘", "운영체제", "데이터베이스", "컴퓨터네트워크", "인공지능", "기계학습",
         "컴파일러", "소프트웨어공학", "컴퓨터구조", "이산수학", "선형대수", "확률통계", "웹프로그래밍",
         "모바일프로그래밍", "정보보안", "분산시스템", "그래픽스", "자연어처리", "클라우드컴퓨팅",
         "객체지향프로그래밍", "시스템프로그래밍", "캡스톤디자인1", "캡스톤디자인2", "딥러닝", "빅데이터처리"]
GENED = ["글쓰기", "영어회화1", "영어회화2", "철학의이해", "현대사회와윤리", "경제학원론", "심리학개론",
         "한국사", "미술의이해", "음악감상", "과학기술과사회", "통계적사고", "리더십", "창의적사고",
         "세계문화", "법과생활"]
GENERAL = ["골프", "요가", "사진촬영", "창업실습", "봉사활동"]
PF = ["채플", "진로설계", "대학생활세미나", "사회봉사"]


def r2(x: float) -> str:
    return str(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def pick_grade(skill: float) -> str:
    # skill 0~1, 높을수록 좋은 성적
    w = []
    for i, g in enumerate(LETTERS):
        center = (1 - skill) * 7
        w.append(max(0.05, 3 - abs(i - center)))
    return rng.choices(LETTERS, weights=w)[0]


def make_student(idx: int, terms: int) -> dict:
    skill = rng.random()
    year0 = 2026 - terms // 2
    courses, taken = [], {}
    code_of = {}
    pool = [(n, "전공") for n in MAJOR] + [(n, "교양") for n in GENED] + [(n, "일반선택") for n in GENERAL]
    rng.shuffle(pool)
    seq = []
    for t in range(terms):
        y = year0 + t // 2
        seq.append(f"{y}-{1 + t % 2}")
        if t % 2 == 1 and rng.random() < 0.35:
            seq.append(f"{y}-{'여름' if rng.random() < .5 else '겨울'}")
    regular_terms = [s for s in seq if s[-1] in "12"]
    last_regular = regular_terms[-1]
    for term in seq:
        seasonal = term[-1] not in "12"
        n = rng.randint(1, 2) if seasonal else rng.randint(5, 7)
        local_skill = min(1, max(0, skill + rng.uniform(-.25, .25)))
        for _ in range(n):
            # 재수강: 정규학기에만, 이전에 C0 이하 받은 과목
            weak = [c for c in courses if c["code"] in taken and GRADE_POINTS.get(c["grade"], 9) <= 2.0
                    and c["term"] != term and not c.get("_retaken")]
            if not seasonal and weak and rng.random() < 0.18:
                old = rng.choice(weak)
                old["_retaken"] = True
                g = pick_grade(min(1, local_skill + .3))
                courses.append({"term": term, "code": old["code"], "name": old["name"], "category": old["category"],
                                "credits": old["credits"], "grade": g, "retake": "Y"})
                continue
            if not seasonal and rng.random() < 0.12:
                name = rng.choice(PF)
                code = f"PF{PF.index(name):02d}{term[:4][-2:]}{term[-1] if term[-1] in '12' else 'S'}{len(courses)}"
                grade = "P" if rng.random() < 0.9 else "F"
                courses.append({"term": term, "code": code, "name": name, "category": "일반선택",
                                "credits": 1, "grade": grade, "retake": "N", "pf": "Y"})
                continue
            if not pool:
                break
            name, cat = pool.pop()
            code = code_of.setdefault(name, f"{'MJ' if cat == '전공' else 'GE' if cat == '교양' else 'GN'}{len(code_of) + 100}")
            credits = 3 if cat != "일반선택" else 2
            courses.append({"term": term, "code": code, "name": name, "category": cat, "credits": credits,
                            "grade": pick_grade(local_skill), "retake": "N"})
            taken[code] = True
        if not pool:
            pool = [(f"{n}심화", "전공") for n in MAJOR] + [(f"{n}2", "교양") for n in GENED]
            rng.shuffle(pool)
    for c in courses:
        c.pop("_retaken", None)
        c.setdefault("pf", "N")
    leaves = []
    for _ in range(rng.choice([0, 1, 2, 3, 3, 4, 5])):
        leaves.append(rng.choices(["일반", "군", "창업"], weights=[4, 2, 3])[0])
    english = {"TOEIC": rng.choice([None, 620, 680, 700, 735, 790, 860]),
               "영어졸업시험": rng.choice(["합격", "불합격", "미응시"])}
    return {"student_id": f"2026{idx:04d}", "name": f"학생{idx:02d}", "semesters_completed": terms,
            "courses": courses, "leave_history": [{"type": t + "휴학", "semesters": 1} for t in leaves],
            "english": english, "_last_regular": last_regular}


# ---------- 규칙대로 정답 계산 ----------
def effective(courses):
    """재수강 규칙 적용: 같은 code는 마지막 수강만 남김."""
    last = {}
    for i, c in enumerate(courses):
        last[c["code"]] = i
    return [c for i, c in enumerate(courses) if last[c["code"]] == i]


def point(c):
    p = GRADE_POINTS[c["grade"]]
    if c["retake"] == "Y":
        p = min(p, 4.0)
    return p


def gpa(courses):
    num = den = 0.0
    for c in courses:
        if c["pf"] == "Y":
            continue
        num += c["credits"] * point(c)
        den += c["credits"]
    return num / den if den else 0.0


def earned(courses, cat=None):
    return sum(c["credits"] for c in courses if c["grade"] != "F" and (cat is None or c["category"] == cat))


def ans_gpa(s):
    return r2(gpa(effective(s["courses"])))


def last_term_courses(s):
    return [c for c in s["courses"] if c["term"] == s["_last_regular"]]


def ans_max_credits(s):
    g = float(r2(gpa(last_term_courses(s))))
    return "21" if g >= 4.0 else "15" if g < 2.0 else "18"


def ans_scholarship(s):
    cs = last_term_courses(s)
    ok = float(r2(gpa(cs))) >= 3.5 and earned(cs) >= 15 and not any(c["grade"] == "F" for c in cs)
    return "예" if ok else "아니오"


def ans_graduate(s):
    eff = effective(s["courses"])
    e = s["english"]
    eng = (e["TOEIC"] or 0) >= 700 or e["영어졸업시험"] == "합격"
    ok = (earned(eff) >= 130 and earned(eff, "전공") >= 60 and earned(eff, "교양") >= 30
          and float(r2(gpa(eff))) >= 2.0 and eng)
    return "예" if ok else "아니오"


def ans_leave(s):
    t = [l["type"] for l in s["leave_history"]]
    used = t.count("일반휴학") + max(0, t.count("창업휴학") - 2)
    return str(max(0, 6 - used))


TEMPLATES = {
    "gpa": ("학번 {sid} 학생의 누적 평점평균(GPA)은 얼마인가요? 소수점 둘째 자리까지 답하세요.", ans_gpa),
    "max_credits": ("학번 {sid} 학생이 다음 정규학기에 신청할 수 있는 최대 학점은 몇 학점인가요?", ans_max_credits),
    "scholarship": ("학번 {sid} 학생은 이번 성적우수장학금 대상인가요? 예 또는 아니오로 답하세요.", ans_scholarship),
    "graduate": ("학번 {sid} 학생은 현재 졸업 요건을 모두 충족하나요? 예 또는 아니오로 답하세요.", ans_graduate),
    "leave": ("학번 {sid} 학생이 앞으로 사용할 수 있는 일반휴학은 몇 학기인가요?", ans_leave),
}


def main():
    students = []
    for i in range(1, 81):
        terms = rng.choice([2, 3, 4, 5, 6, 7, 8, 8, 8, 8])
        students.append(make_student(i, terms))
    seniors = [s for s in students if s["semesters_completed"] >= 8]

    questions = []
    for qtype, (tmpl, fn) in TEMPLATES.items():
        cands = seniors if qtype == "graduate" else students
        if qtype in ("graduate", "scholarship"):
            yes = [s for s in cands if fn(s) == "예"]
            no = [s for s in cands if fn(s) == "아니오"]
            chosen = rng.sample(yes, min(5, len(yes)))
            chosen += rng.sample(no, 10 - len(chosen))
        else:
            chosen = rng.sample(cands, min(10, len(cands)))
        for s in chosen:
            questions.append({"type": qtype, "student_id": s["student_id"],
                              "question": tmpl.format(sid=s["student_id"]), "answer": fn(s)})
    train, test = [], []
    for qtype in TEMPLATES:
        qs = [q for q in questions if q["type"] == qtype]
        rng.shuffle(qs)
        train += qs[:6]
        test += qs[6:10]
    for i, q in enumerate(train):
        q["id"] = f"tr{i:02d}"
    for i, q in enumerate(test):
        q["id"] = f"te{i:02d}"
    rng.shuffle(train)

    public = [{k: v for k, v in s.items() if not k.startswith("_")} for s in students]
    (HERE / "rules.md").write_text(RULES, encoding="utf-8")
    (HERE / "students.json").write_text(json.dumps(public, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "train.json").write_text(json.dumps(train, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "test.json").write_text(json.dumps(test, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print("students", len(students), "seniors", len(seniors))
    print("train", len(train), Counter(q["type"] for q in train))
    print("test", len(test), Counter(q["type"] for q in test))
    for qt in TEMPLATES:
        print(qt, Counter(q["answer"] for q in questions if q["type"] == qt))


if __name__ == "__main__":
    main()

"""에이전트가 쓰는 도구: 학생 기록 조회, 규정 조회, 계산기, 코드 도구."""
import ast
import json
import operator
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
_STUDENTS = {s["student_id"]: s for s in json.loads((DATA / "students.json").read_text(encoding="utf-8"))}
_RULES = (DATA / "rules.md").read_text(encoding="utf-8")
_SECTIONS = {m.group(1).split()[0]: m.group(0).strip()
             for m in re.finditer(r"## (.+?)\n(?:(?!## ).*\n?)*", _RULES)}


def get_student_record(student_id: str) -> str:
    """학번으로 학생의 수강 기록, 휴학 이력, 영어 인증 정보를 조회한다.

    Args:
        student_id: 8자리 학번 (예: 20260012)
    """
    s = _STUDENTS.get(student_id.strip())
    if not s:
        return f"학번 {student_id}에 해당하는 학생이 없습니다."
    lines = [f"학번: {s['student_id']} / 이름: {s['name']} / 이수 정규학기: {s['semesters_completed']}",
             "수강 기록 (학기 | 과목코드 | 과목명 | 이수구분 | 학점 | 성적 | 재수강 | P/F과목):"]
    for c in s["courses"]:
        lines.append(f"{c['term']} | {c['code']} | {c['name']} | {c['category']} | {c['credits']} | "
                     f"{c['grade']} | {c['retake']} | {c['pf']}")
    leaves = ", ".join(l["type"] for l in s["leave_history"]) or "없음"
    lines.append(f"휴학 이력 (각 1학기): {leaves}")
    e = s["english"]
    lines.append(f"영어: TOEIC {e['TOEIC'] if e['TOEIC'] else '없음'} / 영어졸업시험 {e['영어졸업시험']}")
    return "\n".join(lines)


def get_rules(section: str) -> str:
    """가람대학교 학사 규정을 조회한다.

    Args:
        section: '성적', '졸업', '수강신청', '장학금', '휴학' 중 하나. '전체'를 주면 모든 규정을 돌려준다.
    """
    key = section.strip()
    for name, text in _SECTIONS.items():
        if name in key or key in name:
            return text
    return _RULES


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("허용되지 않는 식")


_SAFE_BUILTINS = {k: __builtins__[k] if isinstance(__builtins__, dict) else getattr(__builtins__, k)
                  for k in ("len", "sum", "min", "max", "round", "sorted", "set", "dict", "list", "tuple", "float",
                            "int", "str", "abs", "enumerate", "range", "zip", "any", "all", "bool", "print")}
_BANNED = ("import", "__", "open", "exec", "eval", "compile", "globals", "locals", "getattr", "setattr")


def analyze_courses(student_id: str, code: str) -> str:
    """학생의 수강 기록을 파이썬 코드로 직접 분석한다 (긴 기록을 손으로 옮겨 적지 않아도 된다).

    코드 안에서 변수 `courses`를 쓸 수 있다. 수강 기록 순서대로 된 dict 목록이며 각 dict의 키는
    term(학기, 예 '2024-1', '2024-여름'), code(과목코드), name(과목명), category(이수구분: 전공/교양/일반선택),
    credits(학점, 정수), grade(성적: A+ A0 B+ B0 C+ C0 D+ D0 F P), retake('Y'면 재수강 기록),
    pf('Y'면 P/F 과목) 이다. 규정은 코드 안에 직접 반영해야 한다. 최종 값을 변수 `result`에 넣는다.
    import 문은 쓸 수 없다.

    Args:
        student_id: 8자리 학번
        code: 실행할 파이썬 코드. 마지막에 result = ... 로 결과를 넣는다.
    """
    s = _STUDENTS.get(student_id.strip())
    if not s:
        return f"학번 {student_id}에 해당하는 학생이 없습니다."
    if any(b in code for b in _BANNED):
        return "허용되지 않는 코드입니다 (import, 이중 밑줄, open/exec/eval 등 금지)."
    env = {"__builtins__": _SAFE_BUILTINS, "courses": [dict(c) for c in s["courses"]]}
    box: dict = {}

    def run():
        try:
            exec(code, env)  # noqa: S102 - 로컬 실험용, 제한된 내장 함수만 허용
            box["out"] = env.get("result", "(result 변수가 없습니다)")
        except Exception as e:  # noqa: BLE001
            box["out"] = f"코드 오류: {type(e).__name__}: {e}"

    import threading
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(5)
    if t.is_alive():
        return "코드 실행 시간 초과 (5초)"
    return str(box.get("out"))[:3000]


def calculate(expression: str) -> str:
    """사칙연산 식을 계산한다. 예: '(3*4.5 + 3*3.0) / 6'

    Args:
        expression: 숫자, + - * / 와 괄호로 된 식
    """
    try:
        return str(_eval(ast.parse(expression, mode="eval")))
    except Exception as e:  # noqa: BLE001
        return f"계산 오류: {e}"

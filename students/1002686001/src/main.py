"""학사 상담 에이전트에게 질문 하나를 물어본다.

실행: python main.py "학번 20260060 학생의 누적 평점평균(GPA)은 얼마인가요? 소수점 둘째 자리까지 답하세요."
      python main.py --no-code-tool "..."   (코드 도구 없이, 기본 A)
"""
import asyncio
import os
import sys

from academic_agent.agent import build_agent
from core import _run

SAMPLE = "학번 20260060 학생의 누적 평점평균(GPA)은 얼마인가요? 소수점 둘째 자리까지 답하세요."


def main():
    args = sys.argv[1:]
    code_tool = "--no-code-tool" not in args
    question = " ".join(a for a in args if a != "--no-code-tool") or SAMPLE
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("GOOGLE_API_KEY가 없습니다. .env.example을 .env로 복사하고 키를 넣으세요.")
    print("질문:", question)
    out = asyncio.run(_run(build_agent(code_tool=code_tool), question))
    for c in out["calls"]:
        args_ = dict(c["args"])
        code = args_.pop("code", "")
        print(f"[도구] {c['tool']}({', '.join(f'{k}={v}' for k, v in args_.items())})")
        for line in code.strip().splitlines():
            print("    | " + line)
    print("\n" + out["final"])
    print(f"(토큰 {out['tokens']:,})")


if __name__ == "__main__":
    main()

"""MCP Server: 강의 정보 서버 (MCP Python SDK v2)"""
from typing import TypedDict

from mcp.server.mcpserver import Context, MCPServer

mcp = MCPServer("course-server", instructions="Agentic AI 강의 정보 서버")

class Lecture(TypedDict):
    title: str
    keywords: list[str]

LECTURES: dict[int, Lecture] = {
    3: {"title": "MCP와 도구 사용", "keywords": ["MCP", "Tool", "A2A"]},
    4: {"title": "하네스 엔지니어링", "keywords": ["Harness", "AHE", "RRSI"]},
}

# ① Tool: 모델이 호출하는 함수 (부수효과 가능)
@mcp.tool()
def search_lecture(week: int) -> Lecture:
    """주차 번호로 강의 제목과 키워드를 검색한다."""
    return LECTURES.get(week, {"title": "없음", "keywords": []})

@mcp.tool()
async def grade_quiz(answers: list[int], ctx: Context) -> str:
    """퀴즈 답안을 채점한다 (진행 상황 알림 포함)."""
    key = [2, 1, 3]
    score = 0
    for i, (a, k) in enumerate(zip(answers, key), start=1):
        score += int(a == k)
        await ctx.report_progress(i, len(key), f"{i}번 문항 채점")
    return f"{score}/{len(key)}점"

# ② Resource: 애플리케이션이 읽는 데이터 (URI로 식별)
@mcp.resource("syllabus://week/{week}")
def syllabus(week: int) -> str:
    """주차별 강의계획서"""
    lec = LECTURES.get(week)
    return f"{week}주차: {lec['title']}" if lec else "계획 없음"

# ③ Prompt: 사용자가 선택하는 프롬프트 템플릿
@mcp.prompt()
def review(topic: str) -> str:
    """복습 질문 생성 프롬프트"""
    return f"'{topic}'에 대한 복습 질문 3개를 만들어 주세요."

if __name__ == "__main__":
    mcp.run()  # 기본 전송: stdio

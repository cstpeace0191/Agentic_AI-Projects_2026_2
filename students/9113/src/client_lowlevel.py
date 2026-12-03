"""저수준 ClientSession: initialize 핸드셰이크 (레거시 서버 호환)"""
import asyncio

from mcp import ClientSession, StdioServerParameters, stdio_client

params = StdioServerParameters(command="python", args=["course_server.py"])


async def main() -> None:
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()   # 구버전 핸드셰이크
            print("프로토콜:", init.protocol_version)  # 2025-11-25

            tools = await session.list_tools()   # 도구 발견
            print("도구:", [t.name for t in tools.tools])

            result = await session.call_tool("search_lecture", {"week": 4})
            print("결과:", result.structured_content)

            res = await session.read_resource("syllabus://week/3")
            print("리소스:", res.contents[0].text)

            prompt = await session.get_prompt("review", {"topic": "MCP"})
            print("프롬프트:", prompt.messages[0].content.text)


asyncio.run(main())

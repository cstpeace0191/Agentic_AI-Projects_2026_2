"""MCP Client (최신 2026-07-28): 고수준 Client로 서버에 연결"""
import asyncio

from mcp import Client, StdioServerParameters

params = StdioServerParameters(command="python", args=["course_server.py"])


async def main() -> None:
    async with Client(params) as client:   # server/discover로 능력 확인
        print("프로토콜:", client.protocol_version)      # 2026-07-28

        tools = await client.list_tools()              # 도구 발견
        print("도구:", [t.name for t in tools.tools])

        r = await client.call_tool("search_lecture", {"week": 4})
        print("결과:", r.structured_content)

        res = await client.read_resource("syllabus://week/3")
        print("리소스:", res.contents[0].text)

        p = await client.get_prompt("review", {"topic": "MCP"})
        print("프롬프트:", p.messages[0].content.text)


asyncio.run(main())

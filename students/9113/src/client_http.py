"""원격 MCP 서버에 Streamable HTTP로 연결 (URL만 넘기면 됨)"""
import asyncio
import os
import sys

from mcp import Client

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("MCP_PORT", "8080"))


async def main() -> None:
    url = f"http://127.0.0.1:{PORT}/mcp"
    print(f"서버에 연결 시도: {url}")
    async with Client(url) as client:
        r = await client.call_tool("search_lecture", {"week": 3})
        print("HTTP 결과:", r.structured_content)


asyncio.run(main())

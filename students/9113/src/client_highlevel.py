"""고수준 Client: 인메모리 연결 + 진행률 알림 수신"""
import asyncio

from mcp import Client

from course_server import mcp as server  # 서버 객체 직접 연결


async def on_progress(progress, total, message) -> None:
    print(f"진행률 {progress:.0f}/{total:.0f} - {message}")


async def main() -> None:
    async with Client(server) as client:
        r = await client.call_tool("grade_quiz", {"answers": [2, 1, 1]},
                                   progress_callback=on_progress)
        print("채점:", r.content[0].text)


asyncio.run(main())

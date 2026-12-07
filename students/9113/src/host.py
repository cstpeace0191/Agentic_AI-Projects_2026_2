"""MCP Host: 여러 Client를 관리하고 LLM(Claude)과 도구 호출을 중개"""
import asyncio
from contextlib import AsyncExitStack

import anthropic
from mcp import Client, StdioServerParameters

SERVERS = {
    "course": StdioServerParameters(command="python", args=["course_server.py"]),
    "memo": StdioServerParameters(command="python", args=["memo_server.py"]),
}


class MCPHost:
    def __init__(self, llm, model: str = "claude-sonnet-5-5"):
        self.llm, self.model = llm, model
        self.stack = AsyncExitStack()
        self.clients: dict[str, Client] = {}   # 서버 1개 = Client 1개
        self.tools: list[dict] = []            # LLM에 넘길 통합 도구

    async def connect(self, name: str, params: StdioServerParameters) -> None:
        client = await self.stack.enter_async_context(Client(params))
        self.clients[name] = client
        # 이름 충돌 방지: "서버명__도구명"
        for t in (await client.list_tools()).tools:
            self.tools.append({"name": f"{name}__{t.name}",
                               "description": t.description or "",
                               "input_schema": t.input_schema})

    def approve(self, tool: str, args: dict) -> bool:
        """사용자 동의: 도구 실행 전 Host가 확인 (예제는 자동 승인)"""
        print(f"  [승인 요청] {tool} {args}")
        return True

    async def call(self, full_name: str, args: dict) -> str:
        server, tool = full_name.split("__", 1)
        if not self.approve(full_name, args):
            return "사용자가 거부함"
        # 해당 서버의 Client로 라우팅
        result = await self.clients[server].call_tool(tool, args)
        return "".join(c.text for c in result.content if c.type == "text")

    async def chat(self, user_text: str) -> str:
        messages = [{"role": "user", "content": user_text}]
        while True:
            resp = self.llm.messages.create(model=self.model, max_tokens=1024,
                                            tools=self.tools, messages=messages)
            if resp.stop_reason != "tool_use":
                return "".join(b.text for b in resp.content if b.type == "text")
            messages.append({"role": "assistant", "content": resp.content})
            results = []
            for b in resp.content:
                if b.type == "tool_use":
                    out = await self.call(b.name, b.input)
                    results.append({"type": "tool_result",
                                    "tool_use_id": b.id, "content": out})
            messages.append({"role": "user", "content": results})

    async def close(self) -> None:
        await self.stack.aclose()


async def main() -> None:
    host = MCPHost(anthropic.Anthropic())   # ANTHROPIC_API_KEY 필요
    for name, params in SERVERS.items():
        await host.connect(name, params)
    print("통합 도구:", [t["name"] for t in host.tools])
    print(await host.chat("4주차 강의 주제를 찾아서 메모로 저장해 줘"))
    await host.close()


if __name__ == "__main__":
    asyncio.run(main())

"""API 키 없이 Host 루프 검증: Anthropic 응답 타입으로 만든 가짜 LLM"""
import asyncio

from anthropic.types import Message, TextBlock, ToolUseBlock, Usage

import host


def msg(content, stop):
    return Message(id="m", type="message", role="assistant", model="fake", content=content,
                   stop_reason=stop, stop_sequence=None, usage=Usage(input_tokens=1, output_tokens=1))


class FakeLLM:
    def __init__(self):
        self.turn = 0
        self.messages = self

    def create(self, **kw):
        self.turn += 1
        if self.turn == 1:
            assert any(t["name"] == "course__search_lecture" for t in kw["tools"])
            return msg([ToolUseBlock(type="tool_use", id="t1", name="course__search_lecture", input={"week": 4})], "tool_use")
        if self.turn == 2:
            print("  LLM이 받은 도구 결과:", kw["messages"][-1]["content"][0]["content"].replace("\n", " "))
            return msg([ToolUseBlock(type="tool_use", id="t2", name="memo__save_memo", input={"text": "4주차: 하네스 엔지니어링"})], "tool_use")
        return msg([TextBlock(type="text", text="4주차 주제(하네스 엔지니어링)를 메모로 저장했습니다.")], "end_turn")


async def main():
    h = host.MCPHost(FakeLLM())
    for name, params in host.SERVERS.items():
        await h.connect(name, params)
    print("통합 도구:", [t["name"] for t in h.tools])
    print("응답:", await h.chat("4주차 강의 주제를 찾아서 메모로 저장해 줘"))
    await h.close()


asyncio.run(main())

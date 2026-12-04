"""Fake model for testing the graph without an API key."""
import json
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

REPLIES: dict[str, list] = {}
CALLS: dict[str, list] = {}


def call(name: str, **args) -> dict:
    """Make the fake model answer with a tool call, e.g. call('load_skill', skill_name='dark-tech')."""
    return {"__call__": name, "args": args}


class FakeLlm(BaseLlm):
    """Returns the canned replies in REPLIES[model] in order and records requests in CALLS[model]."""

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False
                                     ) -> AsyncGenerator[LlmResponse, None]:
        text = "\n".join(p.text for c in llm_request.contents for p in (c.parts or []) if p.text)
        images = sum(1 for c in llm_request.contents for p in (c.parts or []) if p.inline_data)
        tools = sorted(llm_request.tools_dict) if llm_request.tools_dict else []
        CALLS.setdefault(self.model, []).append({"text": text, "images": images, "tools": tools})
        reply = REPLIES[self.model].pop(0)
        if isinstance(reply, dict) and "__call__" in reply:
            part = types.Part(function_call=types.FunctionCall(name=reply["__call__"], args=reply["args"]))
        else:
            part = types.Part(text=json.dumps(reply))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))

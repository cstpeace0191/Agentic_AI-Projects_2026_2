"""A fake ADK model that plays back fixed replies, so tests need no API key."""
from google.adk.models._capabilities import LlmCapabilities
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field


class Scripted(BaseLlm):
    """script items: ("text", "..."), ("error", "CODE") or (tool_name, {args}). Every request is kept in .requests."""
    model: str = "scripted"
    script: list = Field(default_factory=list)
    requests: list = Field(default_factory=list)
    usage: dict = Field(default_factory=dict)   # e.g. {"prompt_token_count": 10}; empty = no usage

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=False)   # like Gemini with an API key

    async def generate_content_async(self, llm_request, stream=False):
        self.requests.append(llm_request)
        kind, value = self.script.pop(0)
        if kind == "error":
            yield LlmResponse(error_code=value, error_message="scripted error")
            return
        if kind == "text":
            part = types.Part.from_text(text=value)
        else:
            part = types.Part.from_function_call(name=kind, args=value)
        usage = types.GenerateContentResponseUsageMetadata(**self.usage) if self.usage else None
        yield LlmResponse(content=types.Content(role="model", parts=[part]), usage_metadata=usage)


def tool_names(llm_request) -> set[str]:
    tools = llm_request.config.tools or []
    return {fd.name for t in tools for fd in (t.function_declarations or [])}


def texts(llm_request) -> list[str]:
    return [p.text for c in llm_request.contents for p in c.parts if p.text]

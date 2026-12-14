"""Offline Anthropic responses for the original PostReviewer's two ADK tools."""
import json
import httpx


def post_reviewer_response(request, body, *, editorial_feedback=None):
    if "count_characters" not in {tool.get("name") for tool in body.get("tools", [])}:
        return None
    messages = body["messages"]
    first = messages[0]["content"]
    draft = json.loads(first if isinstance(first, str) else first[0]["text"])["draft"]
    called = [block["name"] for message in messages if isinstance(message["content"], list)
              for block in message["content"] if block.get("type") == "tool_use"]
    if not called:
        # The tool must measure the actual draft even if the LLM copies it incorrectly.
        block = {"type": "tool_use", "id": "count", "name": "count_characters", "input": {"text": "copy"}}
    elif not 1000 <= len(draft) <= 1500 or editorial_feedback:
        block = {"type": "text", "text": editorial_feedback or "Revise the length."}
    elif "exit_loop" not in called:
        block = {"type": "tool_use", "id": "exit", "name": "exit_loop", "input": {}}
    else:
        block = {"type": "text", "text": "Post meets all requirements."}
    return httpx.Response(200, request=request, json={
        "id": "quality", "type": "message", "role": "assistant", "model": body["model"],
        "content": [block], "stop_reason": "tool_use" if block["type"] == "tool_use" else "end_turn",
        "usage": {"input_tokens": 1, "output_tokens": 1},
    })

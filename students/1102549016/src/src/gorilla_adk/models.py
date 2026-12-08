"""Model handles for ADK: Gemini by name (with retries), or a local vLLM model via LiteLLM.

hosted_vllm/ names (the backup model, Qwen3-8B) talk to the server at VLLM_API_BASE
(default http://127.0.0.1:8001/v1). Their ADK capabilities are pinned to
output_schema_and_tools=False, so ADK uses the same structured-answer route as with Gemini:
the set_model_response tool when the agent has tools, plain JSON otherwise.

The API key comes from GOOGLE_API_KEY, or from the file named by
GORILLA_ADK_CREDENTIALS. It is never printed or written anywhere.
"""
import os
import re
from pathlib import Path

from google.genai import types

RETRY = types.HttpRetryOptions(attempts=6, initial_delay=5.0, max_delay=120.0, exp_base=2.0, jitter=1.0,
                               http_status_codes=[408, 429, 500, 502, 503, 504])


def _read_key(path: Path) -> str:
    lines = [ln.strip().strip("\"'`") for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(lines) == 2 and re.search(r"google|gemini", lines[0], re.I):
        return lines[1]
    if len(lines) == 1:
        m = re.fullmatch(r"(?:export\s+)?[A-Za-z_]+\s*[:=]\s*(.+)", lines[0])
        return (m.group(1) if m else lines[0]).strip("\"'")
    raise RuntimeError("could not read one key from the credentials file (details suppressed)")


def ensure_google_key() -> None:
    os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "FALSE")   # Gemini API key, not Vertex AI
    if os.environ.get("GOOGLE_API_KEY"):
        return
    path = os.environ.get("GORILLA_ADK_CREDENTIALS")
    if not path:
        raise RuntimeError("set GOOGLE_API_KEY or GORILLA_ADK_CREDENTIALS")
    os.environ["GOOGLE_API_KEY"] = _read_key(Path(path))


MAX_LOCAL_OUTPUT_TOKENS = 2048   # an answer needs < 600; stops a runaway answer after ~30 s instead of minutes


def _local_vllm(name: str):
    from google.adk.models._capabilities import LlmCapabilities
    from google.adk.models.lite_llm import LiteLlm

    class LocalVllm(LiteLlm):
        """Qwen on a local vLLM server, with the same structured-answer route as Gemini."""

        @property
        def capabilities(self) -> LlmCapabilities:
            return LlmCapabilities(output_schema_and_tools=False)

    return LocalVllm(model=name, api_base=os.environ.get("VLLM_API_BASE", "http://127.0.0.1:8001/v1"),
                     api_key="none", extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                     max_tokens=MAX_LOCAL_OUTPUT_TOKENS)


def make_model(name: str):
    if name.startswith("hosted_vllm/"):
        return _local_vllm(name)
    from google.adk.models.google_llm import Gemini
    ensure_google_key()
    return Gemini(model=name, retry_options=RETRY)

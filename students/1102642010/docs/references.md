# References

## Paper

- Jiaquan Zhang, Chaoning Zhang, Shuxu Chen, Zhenzhen Huang, Pengcheng Zheng, Zhicheng Wang, Ping Guo, Fan Mo, Sung-Ho Bae, Jie Zou, Jiwei Wei, Yang Yang. 2026. **Lightweight LLM Agent Memory with Small Language Models.** In *Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, pages 12914–12929. https://aclanthology.org/2026.acl-long.588/
  The memory design of LitePersonal (short/mid/long-term memory, fixed-budget two-stage retrieval, conflict resolution, offline consolidation with a capacity bound) is adapted from this paper. The paper evaluates on LoCoMo with F1 and compares with A-MEM; LitePersonal does not reproduce that evaluation (see [architecture.md](architecture.md) and the README).

## Official documentation

- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/ (agents, function tools, `Runner`, sessions, callbacks, `RunConfig`)
- Gemini API: https://ai.google.dev/gemini-api/docs (models, API keys, rate limits)
- FastAPI: https://fastapi.tiangolo.com/
- LiteLLM (used by ADK's `LiteLlm` wrapper for OpenAI and Ollama models): https://docs.litellm.ai/
- Ollama: https://ollama.com/

## Open-source software used

| Software | Used for | License |
|---|---|---|
| google-adk | Agent, tools, runner, sessions, callbacks | Apache-2.0 |
| google-genai | Gemini client (dependency of google-adk) | Apache-2.0 |
| FastAPI | Web backend | MIT |
| Uvicorn | ASGI server | BSD-3-Clause |
| pytest | Tests | MIT |
| LiteLLM (optional) | OpenAI and Ollama models through ADK | MIT |
| Ollama (optional) | Local models | MIT |
| Ruff (development) | Lint and format | MIT |
| SQLite (Python standard library) | Storage | Public domain |
| Inter, Space Grotesk (slides) | Typefaces | SIL Open Font License 1.1 |

No code was copied from other projects.

## AI tools used

- **Claude Code (Anthropic)** was used as a coding assistant: implementing and refactoring the code, writing tests, the web UI, the documentation, the draw.io diagrams and the slides. The author defined the project and its requirements, reviewed the changes, and ran the evaluation with Gemini.
- **Gemini 3.5 Flash-Lite (Google)** is the LLM inside the agent. It is the system under test, not a development tool.

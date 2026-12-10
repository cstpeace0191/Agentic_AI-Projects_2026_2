# References

## Paper

- Zhou et al. (Google). *Multi-Agent Design: Optimizing Agents with Better Prompts and Topologies* (MASS). arXiv:2502.02533, ICLR 2026. https://arxiv.org/abs/2502.02533

## Official documentation and services

- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/
- Gemini API: https://ai.google.dev/gemini-api/docs
- OpenCode Go (OpenAI-compatible endpoint used for the live runs): https://opencode.ai/docs/go/

## Open-source libraries

| Library | License |
|---|---|
| google-adk | Apache-2.0 |
| google-genai | Apache-2.0 |
| FastAPI | MIT |
| Uvicorn | BSD-3-Clause |
| HTTPX | BSD-3-Clause |
| Pydantic | MIT |
| python-dotenv | BSD-3-Clause |
| pytest | MIT |
| Mermaid (diagrams in `docs/`, rendered by GitHub) | MIT |

## Models used at run time

- `deepseek-v4.1-flash` through OpenCode Go (live mode, provider `opencode`), `gemini-3.1-flash-lite` through the Gemini API (live mode, provider `gemini`). Their use is subject to the providers' terms.

## AI tools used and how

- **Claude Code (Claude Sonnet 5.5)** was used as a coding assistant to implement and refactor the code under `src/`, to write the tests, and to draft the documents in `docs/` and the README. All behaviour described in these documents was checked by running the code (tests, the demo in Mock mode, and live requests to OpenCode Go and Gemini).
- The scenario, the mock simulator and the judge rubric were designed with that assistant; the Mock back end is *not* a real model.

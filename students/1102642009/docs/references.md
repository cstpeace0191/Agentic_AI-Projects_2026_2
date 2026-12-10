# References

## Paper

- **MASPO**: *Joint Prompt Optimization for LLM-based Multi-Agent
  Systems*, ICML 2026, arXiv:2605.06623. This project is a scaled-down
  re-implementation ("MASPO-lite") of its joint reward (Eqs. 5-6),
  trace-guided optimizer (Eq. 4), and evolutionary beam search with
  Beam Refresh (Algorithm 1, Eq. 7-8), applied to the paper's
  Hierarchical MAS baseline (Appendix D).

## Official documentation

- **Google Agent Development Kit (ADK)**:
  <https://google.github.io/adk-docs/> — used to build the actual
  multi-agent pipeline (`Agent`, `SequentialAgent`, `ParallelAgent`,
  `InMemoryRunner`).
- **Gemini API** (`google-genai`): <https://ai.google.dev/gemini-api/docs> —
  used both through ADK (the MAS agents) and directly
  (`maspo/llm.py`, for the optimizer's judge/candidate-generation
  calls).
- **FastAPI**: <https://fastapi.tiangolo.com/> — the web demo's
  backend framework.
- **Server-Sent Events (MDN)**:
  <https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events> —
  the streaming mechanism used by `/api/solve/stream` and the
  browser's `EventSource` in `webapp/static/index.html`.

## Open-source projects used

| Project | License | Used for |
| --- | --- | --- |
| [google-adk](https://pypi.org/project/google-adk/) | Apache-2.0 | The MAS agent graph and runner |
| [google-genai](https://pypi.org/project/google-genai/) | Apache-2.0 | Direct Gemini calls in the optimizer |
| [FastAPI](https://pypi.org/project/fastapi/) | MIT | Web demo backend |
| [uvicorn](https://pypi.org/project/uvicorn/) | BSD-3-Clause | ASGI server |
| [python-dotenv](https://pypi.org/project/python-dotenv/) | BSD-3-Clause | Loading `.env` config |

## AI tools used

- **Claude Code** (Anthropic): used throughout development as a
  pair-programming assistant — implementing the ADK agent pipeline and
  the generic `Topology` DAG abstraction, implementing the MASPO-lite
  optimizer modules (`maspo/judge.py`, `reward.py`, `optimizer.py`,
  `search.py`, `sim.py`) from the paper's equations/algorithm
  description, building the FastAPI + SSE web demo, debugging Gemini
  free-tier rate-limit handling, writing this documentation, and
  building the project's presentation slides.
- **Gemini** (`gemini-3.5-flash-lite`, via Google's Gemini API): the
  actual LLM powering every MAS agent and the optimizer's
  judge/candidate-generation calls at runtime — not a development
  tool, but the model the whole project is built around.

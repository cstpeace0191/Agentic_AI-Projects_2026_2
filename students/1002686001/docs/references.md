# References

## Papers

| Paper | How we used it |
|---|---|
| *Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models* (ACE), ICLR 2026, arXiv 2510.04618v3 | Main paper. Version B follows its method. |
| *Regularized Recursive Self-Improvement of Agent Harnesses* (RRSI), arXiv 2609.24972 | We added its idea of limits to ACE (version C). |

## Official documents

- Google ADK documentation: https://adk.dev/
- Gemini API documentation: https://ai.google.dev/gemini-api/docs

## Open source

| Project | License | Use |
|---|---|---|
| [google/adk-python](https://github.com/google/adk-python) | Apache-2.0 | Agent framework |
| [googleapis/python-genai](https://github.com/googleapis/python-genai) | Apache-2.0 | Gemini API calls |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) | MIT | Web server |
| [Kludex/uvicorn](https://github.com/Kludex/uvicorn) | BSD-3-Clause | Runs the web server |
| [theskumar/python-dotenv](https://github.com/theskumar/python-dotenv) | BSD-3-Clause | Reads `.env` |
| [ace-agent/ace](https://github.com/ace-agent/ace) | Apache-2.0 | Looked at how it works where the paper gives no detail. No code was copied. |
| [google-research/rrsi](https://github.com/google-research/rrsi) | Apache-2.0 | Not used. Only the idea in the paper was used. |

## AI tools

| Tool | What it was used for |
|---|---|
| Gemini (gemini-3.5-flash-lite, gemini-embedding-001) | The agent, Reflector and Curator, and finding similar lessons |
| Claude Code | Help with writing code, running and analyzing experiments, and writing the slides and these documents |

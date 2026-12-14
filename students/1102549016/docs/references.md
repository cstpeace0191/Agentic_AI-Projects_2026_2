# References

## Paper

- S. G. Patil, T. Zhang, X. Wang, J. E. Gonzalez. *Gorilla: Large Language Model Connected with Massive APIs.* NeurIPS 2024. The slides cite page numbers, figures and tables from this paper.

## Official documentation

- **Google Agent Development Kit (ADK), Python:**
  - https://google.github.io/adk-docs/
  - https://github.com/google/adk-python (Apache-2.0)
- **Kubernetes Python client v35.0.0:** https://github.com/kubernetes-client/python (Apache-2.0)
- **Kubernetes v1.35.2 OpenAPI specification:** https://github.com/kubernetes/kubernetes (Apache-2.0). The API docs in `data/apis.json` come from it.
- **vLLM:** https://docs.vllm.ai/ (Apache-2.0)
- **LiteLLM:** https://docs.litellm.ai/ (MIT)

## Open-source software used

| Software | Used for | Licence |
|---|---|---|
| google-adk 2.14.1 | Agents, tools, runner, `adk web` | Apache-2.0 |
| google-genai | Types and the Gemini client used by ADK | Apache-2.0 |
| LiteLLM | Connects ADK to the local vLLM server | MIT |
| scikit-learn | TF-IDF search | BSD-3-Clause |
| numpy | Numbers | BSD-3-Clause |
| pydantic | Answer schema | MIT |
| pytest | Tests | MIT |
| vLLM (Docker image `vllm/vllm-openai`) | Serves the local models | Apache-2.0 |

## Models

| Model | Licence | Role |
|---|---|---|
| gpt-oss-20b (`openai/gpt-oss-20b`) | Apache-2.0 | Main model |
| Qwen3-8B (`Qwen/Qwen3-8B`) | Apache-2.0 | Second model |
| Gemini 3.1 Flash-Lite | Google terms | Supported by the code; not used for the results (free-tier daily limit) |

## AI tools used and how

- **Claude Code (Anthropic, model Claude Opus)** was used throughout the project as a coding and writing assistant, under my direction:
  - **Code:** writing and testing the framework, scripts and tests, following a design and plan that I reviewed and approved.
  - **Experiments:** running the experiments (starting the vLLM containers, running the batches) and checking the records.
  - **Documents and slides:** drafting the slides, the speaker notes and these documents.
- **Checks I made:** I chose the project, the design decisions and the models. All numbers in the slides and documents come from the saved runs (`src/runs/`) through `scripts/score.py`. They can be rebuilt with `python scripts/score.py`.
- **AI models as research subjects:** gpt-oss-20b and Qwen3-8B are the models under test in the experiment, not writing tools.

# References and credits

## Research basis

Tianyu Yang, Xiaodan Zhu and Iryna Gurevych (2025). *Robust Utility-Preserving Text Anonymization Based on Large Language Models*. ACL 2025, pp. 28922–28941. RUPTA iteratively revises anonymized text using feedback on whether a reader can infer the person’s identity and whether the text retains the information needed for a specified task. Our partner-identification pilot adapts those questions to five fictional organizations and two technical lessons (the problem and its solution). For YB Company posts, Reader examines the draft for identifying clues, Utility looks for textual evidence of public facts, and CompanyReview checks project-specific disclosure rules. [ACL Anthology](https://aclanthology.org/2025.acl-long.1404/) · [DOI](https://doi.org/10.18653/v1/2025.acl-long.1404)

The authors’ public implementation informed how we pass evaluation feedback to the next revision and prompt the reader to infer candidate identities. We implemented the workflow in ADK and created fictional organizations and collaboration memos for the experiments. The RUPTA repository licenses its code under Apache-2.0. [Implementation](https://github.com/UKPLab/acl2025-rupta) · [Revision loop](https://github.com/UKPLab/acl2025-rupta/blob/main/reflexion.py) · [Prompts](https://github.com/UKPLab/acl2025-rupta/blob/main/people_prompt.py) · [License](https://github.com/UKPLab/acl2025-rupta/blob/main/LICENSE)

## Base project and our additions

| Component | How we used it | Source and license |
|---|---|---|
| VesperAkshay’s LinkedIn multi-agent example | Starting point for `src/Linked/linkedin_post_agent/`. We retained the writer, reviewer, refiner and character-counting structure. For natural-language requests, the original PostReviewer checks the length of every version and calls its exit tool to signal quality approval. The original PostRefinerAgent receives the revision feedback. | We found no explicit license in the upstream repository or the tree for base commit `c6b64a6577a106818673f004b63e1845323c766f`. Redistribution terms remain unconfirmed. [Upstream commit](https://github.com/VesperAkshay/Linkedin-Post-Multi-agent/tree/c6b64a6577a106818673f004b63e1845323c766f) |
| Project additions | Parallel review by Reader, Utility and CompanyReview, project-specific memos and rules, evidence validation, a live chart driven by ADK events, paired experiments on shared drafts, replay of recorded runs and regression tests. | [Architecture and file map](architecture.md) · [Main app source](../src/Linked/linkedin_post_agent/) · [Partner-identification pilot](../src/Linked/partner_privacy_agent/) |

## Runtime libraries and official documentation

| Project | Use in this project | License and official sources |
|---|---|---|
| Google Agent Development Kit for Python | ADK Web, sequential, loop and parallel agent graphs, and a separate Runner and session for each role. | Apache-2.0 · [Documentation](https://google.github.io/adk-docs/) · [Parallel agents](https://adk.dev/agents/workflow-agents/parallel-agents/) · [Repository](https://github.com/google/adk-python) |
| Google Gen AI Python SDK | Message types, generation settings and Gemini error handling. | Apache-2.0 · [Repository](https://github.com/googleapis/python-genai) |
| LiteLLM Python SDK | Adapter through which ADK calls Claude and OpenAI models. | The SDK code used here is MIT-licensed. The repository license gives the terms for separately covered components. [License](https://github.com/BerriAI/litellm/blob/main/LICENSE) · [Anthropic integration](https://docs.litellm.ai/docs/providers/anthropic) |
| Pydantic | Case and review-response schemas, and JSON validation. | MIT · [Documentation](https://docs.pydantic.dev/) · [Repository](https://github.com/pydantic/pydantic) |
| python-dotenv | Loading local environment settings for the command-line tools. | BSD-3-Clause · [Repository](https://github.com/theskumar/python-dotenv) |
| HTTPX | Mock HTTP requests and responses in transport-level tests. | BSD-3-Clause · [Documentation](https://www.python-httpx.org/) · [Repository](https://github.com/encode/httpx) |
| FastAPI, Starlette and Uvicorn | Serve ADK chat and the static review chart from a single server. Installed with ADK. | FastAPI (MIT) · [FastAPI](https://github.com/fastapi/fastapi) · Starlette (BSD-3-Clause) · [Starlette](https://github.com/Kludex/starlette) · Uvicorn (BSD-3-Clause) · [Uvicorn](https://github.com/Kludex/uvicorn) |

## Figures and evaluation materials

| Material | Source and interpretation |
|---|---|
| YB agent architecture | Project diagram prepared for the presentation. It shows how parallel review and the return path for revisions fit into the original LinkedIn writing, quality review and revision workflow. [Architecture diagram](../others/screenshots/linkedin-agent-architecture.png) · [LinkedIn brand resources](https://brand.linkedin.com/downloads) |
| Cold-chain live review screen | ADK Web screenshot from the presentation. The replay uses the draft, revision and judgments from the second recorded run. [Screenshot](../others/screenshots/yb-review-replay.jpg) · [Original text and judgments](../src/Linked/linkedin_post_agent/data/yb-cold-chain-review-replay.json) |
| Paper seminar figures and examples | The RUPTA overview shown in stages in the presentation is Figure 2 of Yang et al. (2025), p. 28925. The comparison of the original and anonymized passages about Jacques Brugnon also uses excerpts from that paper. [Paper PDF](https://aclanthology.org/2025.acl-long.1404.pdf) |
| Project evaluation results | The primary results report five live YB runs with version-level findings checked against the submission code. The earlier pilot and three cold-chain observations are separate datasets. [Current workflow results](../others/results/README.md) · [Final judgments for 20 pilot cases](../others/results/historical/pilot_summary.csv) · [Observations from three cold-chain runs](../others/results/historical/yb-company-review-observed.md) |

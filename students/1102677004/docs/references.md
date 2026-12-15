# References

## Paper

- S. Chen, Y. Liu, W. Han, W. Zhang, T. Liu. *A Survey on LLM-based Multi-Agent System: Recent Advances and New Frontiers in Application.* arXiv:2412.17481, 2024. https://arxiv.org/abs/2412.17481

  The project applies two collaboration patterns the survey describes for task solving: multi-stage work with separate roles, and review of results before moving on. The survey does not propose this presentation system.

Papers used as test input: arXiv 2412.17481, arXiv 2402.02716, arXiv 2602.14690. A copy of the first one is in `src/papers/` as the input of the offline tests; it is the authors' work, taken unchanged from arXiv.

## Documentation

- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/
- Gemini API: https://ai.google.dev/gemini-api/docs
- PyMuPDF: https://pymupdf.readthedocs.io/
- python-pptx: https://python-pptx.readthedocs.io/
- Streamlit: https://docs.streamlit.io/

## Open-source libraries

| Library | Use | License |
|---|---|---|
| google-adk | workflow graph, agents, skills, human input | Apache-2.0 |
| PyMuPDF | PDF text and image extraction, PDF pages to PNG | AGPL-3.0 |
| python-pptx | writing the PPTX | MIT |
| Streamlit | web UI | Apache-2.0 |
| python-dotenv | reading `.env` | BSD-3-Clause |
| Pillow | checking and resizing images | MIT-CMU |

## Model

- **Gemini** (`gemini-flash-latest`): the model the five agents run on.

# References

* Dang, H., Liu, T., Wu, Z., Yang, J., Jiang, H., Yang, T., Chen, P., Wang, Z., Wang, H., Li, H., Yin, B.,
  Jiang, M. *Improving Large Language Models Function Calling and Interpretability via
  Guided-Structured Templates.* EMNLP 2025. <https://aclanthology.org/2025.emnlp-main.1242/> ·
  arXiv:2509.18076 <https://arxiv.org/abs/2509.18076>
* Berkeley Function Calling Leaderboard (BFCL), Gorilla project, UC Berkeley.
  Dataset: <https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard> (Apache-2.0;
  the 281 cases used are redistributed unchanged in `src/data/bfcl_subset/`) ·
  Blog: <https://gorilla.cs.berkeley.edu/blogs/8_berkeley_function_calling_leaderboard.html>
* Google Agent Development Kit (ADK) documentation: <https://google.github.io/adk-docs/>
* Course lab code (ADK Labs): <https://github.com/cstpeace0191/ADK_Labs>
* McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or
  percentages. *Psychometrika*, 12(2), 153–157.

## Licenses of software and data used

| Component | Use | License |
|---|---|---|
| `google-adk` (Google Agent Development Kit) | Agent runtime, `adk web` demo | Apache-2.0 |
| `google-genai` (Google Gen AI SDK) | Gemini API client | Apache-2.0 |
| BFCL dataset (Gorilla project, UC Berkeley) | Benchmark cases and answers (subset bundled in `src/data/bfcl_subset/`) | Apache-2.0 |

## Use of AI tools

Code and documentation were written with the help of an AI coding assistant (Claude) and reviewed and
run by the author. All reported numbers come from the result files in `others/results_n20/` (see `docs/results.md`).

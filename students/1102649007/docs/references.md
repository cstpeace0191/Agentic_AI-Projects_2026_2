# References

**Course:** Agentic AI (Prof. 정선태), Soongsil University, Fall 2026
**Student:** Nguyen The Quy (1102649007)
**Date:** 2026-12-02

## Contents

1. [The reproduced paper](#1-the-reproduced-paper)
2. [Other papers](#2-other-papers)
3. [Datasets](#3-datasets)
4. [Software and documentation](#4-software-and-documentation)
5. [AI tools used and how](#5-ai-tools-used-and-how)

## 1. The reproduced paper

- Lei Wang, Wanyu Xu, Yihuai Lan, Zhiqiang Hu, Yunshi Lan, Roy Ka-Wei Lee, Ee-Peng Lim. "Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning by Large Language Models." ACL 2023. arXiv 2305.04091.
- The authors' repository: https://github.com/AGI-Edgerunners/Plan-and-Solve-Prompting, commit `9d5a176` (2023-05-23). It provides the prompt texts, the benchmark files and the authors' released model outputs. It has no licence file, so this project does not copy it. The setup step clones it (see [build.md](build.md)). The question format, trigger sentences, answer sentence and answer-reading rules in `src/pas/` are re-implemented from it to match its behaviour.

## 2. Other papers

- Takeshi Kojima et al. "Large Language Models are Zero-Shot Reasoners." NeurIPS 2022. arXiv 2205.11916. The "Let's think step by step" baseline and the two-call answer extraction.
- Xu Huang et al. "Understanding the Planning of LLM Agents: A Survey." arXiv 2402.02716, 2024. Where Plan-and-Solve fits among planning methods (slide 2). On the class paper list, topic 10.
- Wang Ling et al. "Program Induction by Rationale Generation: Learning to Solve and Explain Algebraic Word Problems." ACL 2017. The AQuA dataset.
- Karl Cobbe et al. "Training Verifiers to Solve Math Word Problems." arXiv 2110.14168, 2021. The GSM8K dataset.
- Arkil Patel et al. "Are NLP Models really able to Solve Simple Math Word Problems?" NAACL 2021. The SVAMP dataset (used only in the scorer check).
- Aida Amini et al. "MathQA: Towards Interpretable Math Word Problem Solving with Operation-Based Formalisms." NAACL 2019. Earlier evidence of flawed AQuA questions.
- Joshua Vendrow et al. "Do Large Language Model Benchmarks Test Reliability?" arXiv 2502.03461, 2025. GSM8K-Platinum, a cleaned GSM8K.
- Curtis Northcutt, Anish Athalye, Jonas Mueller. "Pervasive Label Errors in Test Sets Destabilize Machine Learning Benchmarks." NeurIPS 2021 Datasets and Benchmarks.
- Quinn McNemar. "Note on the sampling error of the difference between correlated proportions or percentages." Psychometrika, 1947. The paired test used to compare prompts.
- Course lecture notes, Agentic AI, Fall 2026: Week 9 (planning) and Weeks 10 to 13 (Google ADK 2.0 graph workflows, pp. 98–101).

## 3. Datasets

| Dataset | Licence | Use |
|---|---|---|
| AQuA (254 test questions) | Apache 2.0 | Full test set, three prompts, two models |
| GSM8K (1,319 test questions) | MIT | Fixed random sample: 100 questions for Flash Lite, 300 for Gemma (seed 2026) |
| SVAMP (1,000 questions) | MIT | Scorer check only, no model calls |

All three were read from the authors' repository, in the form the authors used.

## 4. Software and documentation

| Software | Version | Licence | Use |
|---|---|---|---|
| Google Agent Development Kit (ADK), https://github.com/google/adk-python | 2.14.1 | Apache 2.0 | Workflow, agents, runner, web interface |
| Google GenAI SDK, https://github.com/googleapis/python-genai | 2.34.0 | Apache 2.0 | Model access, generation settings |
| SciPy | 1.17.1 | BSD 3-Clause | Exact binomial test for McNemar |
| python-dotenv | 1.2.4 | BSD 3-Clause | Reads `src/.env` |
| Google AI Studio API (free tier) | — | Google API terms | Gemini 3.5 Flash Lite and Gemma 4 26B |

Documentation used: the ADK documentation (https://google.github.io/adk-docs/) and the Gemini API documentation (https://ai.google.dev/gemini-api/docs) for models, thinking levels and rate limits.

## 5. AI tools used and how

- **Claude (Anthropic), through Claude Code.** The student chose the paper, the models, the scope and every trade-off between cost and sample size, and reviewed the results. Claude helped at almost every stage. It wrote most of the code and ran the experiments under the student's settings. It drafted the analysis, the slides and these documents. For the error analysis, separate Claude sessions without other context labelled the wrong answers. One session re-solved the flawed questions independently, and another checked, without seeing which prompt was used, whether answers contained a plan. Claude then checked a sample of those labels by hand. The labels and their notes are in `src/results/analysis/`, so they can be checked. The limits of this labelling are stated in [results.md](results.md).
- **Gemini Deep Research (Google).** Used once, at the start, to compare candidate papers for reproduction. Its claims were checked before they were used.
- **The models under test** (Gemini 3.5 Flash Lite, Gemma 4 26B) were the subject of the experiment, not tools for writing it.

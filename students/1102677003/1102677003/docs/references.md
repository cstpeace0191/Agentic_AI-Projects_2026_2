# References

## Paper reproduced

- C.-Y. Chen, M. Shi, G. Zhang, H. Shi. *T2I-Copilot: A Training-Free Multi-Agent Text-to-Image System for Enhanced Prompt Interpretation and Interactive Generation.* ICCV 2025, pp. 19396-19405. [Paper](https://openaccess.thecvf.com/content/ICCV2025/html/Chen_T2I-Copilot_A_Training-Free_Multi-Agent_Text-to-Image_System_for_Enhanced_Prompt_Interpretation_ICCV_2025_paper.html) · [arXiv 2507.20536](https://arxiv.org/abs/2507.20536) · [Supplementary](https://openaccess.thecvf.com/content/ICCV2025/supplemental/Chen_T2I-Copilot_A_Training-Free_ICCV_2025_supplemental.pdf) · [Code](https://github.com/SHI-Labs/T2I-Copilot)

## Related work

- M3: Multi-Modal, Multi-Agent, Multi-Round T2I. arXiv 2602.06166 (2026).
- coDrawAgents. arXiv 2603.12829 (2026).
- SIDiffAgent. arXiv 2602.02051 (2026).
- A. Madaan et al. *Self-Refine: Iterative Refinement with Self-Feedback.* NeurIPS 2023. arXiv 2303.17651.
- N. Shinn et al. *Reflexion: Language Agents with Verbal Reinforcement Learning.* NeurIPS 2023. arXiv 2303.11366.
- Z. Lin et al. *Evaluating Text-to-Visual Generation with Image-to-Text Generation* (VQAScore). ECCV 2024.
- B. Li et al. *GenAI-Bench: Evaluating and Improving Compositional Text-to-Visual Generation.* 2024.
- C. Saharia et al. *Photorealistic Text-to-Image Diffusion Models with Deep Language Understanding* (DrawBench). NeurIPS 2022.
- Agentic AI course materials (Soongsil University, Fall 2026): weeks 1, 3, 4 (Harness Engineering), 5, 8, 9 and 10-13 (Google ADK); Agentic AI Literature Guide.

## Official documentation

- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/
- Gemini API and google-genai SDK: https://ai.google.dev/gemini-api/docs
- Gemini image generation: https://ai.google.dev/gemini-api/docs/image-generation

## Open-source software

| Package | Use | License |
| --- | --- | --- |
| google-adk | Agent workflow | Apache-2.0 |
| google-genai | Gemini API client | Apache-2.0 |
| pydantic | Structured agent outputs | MIT |
| Pillow | Image handling | MIT-CMU (HPND) |
| matplotlib | Figures | Matplotlib License (BSD-style) |
| pytest | Tests | MIT |
| t2v_metrics | VQAScore | see its GitHub repository (linzhiqiu/t2v_metrics) |

## AI tools used

- **Claude (Anthropic)** helped plan the reproduction, draft the code, tests and documentation, and draft the paper and slides. Experiment results come only from actual runs.
- **Gemini (Google)** models are part of the system itself (interpreter, engine, evaluator, image generation).

# References

The full reference list (with page numbers) is in the report, [`others/1002628901_report_KR.pdf`](../others/1002628901_report_KR.pdf).

## RAND ROMANCER (reports and code)

- Geist, E., Goldfeld, D. A., Briggs, G. J., Huerta, N., Mignano, J., & Miller, N. (2025). *The RAND Ontological Model for Assessing Nuclear Crisis Escalation Risk (ROMANCER): Theoretical Introduction and Background* (RR-A2673-1). RAND Corporation. <https://www.rand.org/t/RRA2673-1>
- Mignano, J., Briggs, G. J., Huerta, N., Geist, E., & Goldfeld, D. A. (2025). *ROMANCER: User Guide for Version 1.0* (TL-A2673-2). RAND Corporation. <https://www.rand.org/t/TLA2673-2>
- RAND Corporation. *ROMANCER* source code, commit `8c939e2` (14 Oct 2024). <https://github.com/RANDCorporation/ROMANCER> — **MIT License**. The files in `src/fixed_files/` are modified copies of RAND files under this license.

## Deterrence and escalation theory

- Schelling, T. C. (1960). *The Strategy of Conflict*. Harvard University Press.
- Schelling, T. C. (1966). *Arms and Influence*. Yale University Press.
- Kahn, H. (1965). *On Escalation: Metaphors and Scenarios*. Praeger.
- Jervis, R. (1976). *Perception and Misperception in International Politics*. Princeton University Press.
- Posen, B. R. (1991). *Inadvertent Escalation*. Cornell University Press.
- Acton, J. M. (2018). Escalation through entanglement. *International Security*, 43(1).

## Emotion, stress, and decision making

- Kahneman, D. (2011). *Thinking, Fast and Slow*. Farrar, Straus and Giroux.
- LeDoux, J. (1996). *The Emotional Brain*. Simon & Schuster.
- Janis, I. L., & Mann, L. (1977). *Decision Making*. Free Press.

## Case-based reasoning and simulation

- Aamodt, A., & Plaza, E. (1994). Case-based reasoning: Foundational issues, methodological variations, and system approaches. *AI Communications*, 7(1).
- Riesbeck, C. K., & Schank, R. C. (1989). *Inside Case-Based Reasoning*. Lawrence Erlbaum.
- Khong, Y. F. (1992). *Analogies at War*. Princeton University Press.
- Bonabeau, E. (2002). Agent-based modeling. *PNAS*, 99(suppl. 3).

## LLM war games (for comparison)

- Rivera, J.-P., et al. (2024). Escalation risks from language models in military and diplomatic decision-making. arXiv:2401.03408.
- Hua, W., et al. (2024). War and Peace (WarAgent): LLM-based multi-agent simulation of world wars. arXiv:2311.17227.

## Agent systems, harness, and memory

- Li, J., et al. (2026). Agent harness engineering: A survey. OpenReview. <https://openreview.net/forum?id=eONq7FdiHa>
- Lin, J., et al. (2026). Agentic harness engineering. arXiv:2604.25850.
- Sumers, T. R., Yao, S., Narasimhan, K., & Griffiths, T. L. (2023). Cognitive architectures for language agents (CoALA). arXiv:2309.02427.
- Russell, S., & Norvig, P. (2021). *Artificial Intelligence: A Modern Approach* (4th ed.). Pearson.

## Course materials (Agentic AI, Fall 2026, Soongsil University)

- Week 1: Introduction to AI Agents (agent definition, five features of MAS).
- Week 4: Harness Engineering (agent = model + harness, ETCLOVG).
- Week 5: Agent Memory.
- Week 6: Coding Agents.

## AI tools used

| Tool | What I used it for | What I did myself |
|---|---|---|
| **Claude (Anthropic)**, used as an AI coding agent | Reading and explaining the ROMANCER code; running the demo, tests, and checks; writing and running the fix and experiment scripts; drafting the slides, scripts, report text, and these documents | Choosing the topic and the research questions; deciding what to fix and what to test; reviewing every result against the logs and the code; interpreting the results and their policy meaning |

All numbers in this folder come from runs of the scripts in `src/`, not from the AI's own statements. The run logs and result files are in [`others/results/`](../others/results/).

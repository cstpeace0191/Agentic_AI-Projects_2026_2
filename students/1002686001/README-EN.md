# When Lessons Aren't Enough: ACE and RRSI on Google ADK

**One-line summary:** An academic advising agent that tries to learn from its own mistakes with ACE, with and without RRSI-style limits, compared against a calculation tool.

- **Student ID:** 1002686001
- **GitHub ID:** @inwoong32

## 📌 Overview

- **Problem:** Can an agent learn from its own mistakes without fine-tuning? The agent answers questions about GPA, maximum credits, scholarships, graduation and leave at a fictional university.
- **Agentic behavior:** The agent decides which tools to call (student record, rules, calculator) and how to calculate the answer. Before the test, a Reflector studies its work and a Curator writes lessons into a playbook.
- **What we tried to improve:** When ACE ran, the playbook grew and tokens ran out too fast. So we added RRSI-style limits to ACE. We also tested a code tool instead of lessons.

## 🏗️ Architecture

- **LLM / framework:** gemini-3.5-flash-lite, Google ADK
- **Agent design:** one ADK agent (the Generator), plus a Reflector and a Curator that call the same model
- **Tools:** `get_student_record`, `get_rules`, `calculate`, and `analyze_courses` (extra test only)
- **Memory / RAG:** a playbook of lessons added to the prompt. No RAG.

Details: [docs/architecture.md](docs/architecture.md)

## ⚙️ How to run

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # put your API key in .env (never commit .env)
python main.py
```

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key (required) |

The other variables are optional. See [docs/run.md](docs/run.md).

## 🎬 Demo

Input (questions are in Korean; this one asks for a student's cumulative GPA):

```text
학번 20260023 학생의 누적 평점평균(GPA)은 얼마인가요? 소수점 둘째 자리까지 답하세요.
```

Recorded answer with the code tool (the last line means "Answer: 3.67", which is correct):

```text
학번 20260023 학생의 누적 평점평균(GPA)은 **3.67**입니다.

정답: 3.67
```

## 📊 Results and evaluation

Main test: 50 questions × 2 runs. Code checks each answer.

| Version | Accuracy | Lessons | Test tokens vs A | Compared with A (sign test) |
|---|---|---|---|---|
| A. Baseline | 0.74 | 0 | 1.00× | - |
| B. ACE | 0.66 | 57 | 4.25× | p = 0.057 |
| C. ACE + RRSI limits | 0.74 | 4 | 1.33× | p = 1.00 |

Extra test: 50 other questions × 2 runs.

| Version | Accuracy | GPA questions | Compared with A (sign test) |
|---|---|---|---|
| A. Baseline | 0.70 | 0.15 | - |
| A + code tool | 0.96 | 0.90 | p < 0.001 |

**Limitations**

- C trained far less than B (B: 143 of 150 steps, C: 30 questions once). So we cannot say that RRSI is the reason for the difference.
- API tokens were limited, so the data is small and only one small model was used.
- A was measured earlier than B and C.
- We had already studied the errors on the 50 questions used for the tool test.
- The data is fictional. This is our own code based on the papers, not the official code. So these results do not show that the ACE paper is wrong.

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [src/](src/) |
| Slides (PPTX, PDF) | [presentation/](presentation/) |
| Documentation | [features](docs/features.md), [architecture](docs/architecture.md), [build](docs/build.md), [run](docs/run.md), [references](docs/references.md) |

## 📚 References

- ACE: *Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models*, ICLR 2026, arXiv 2510.04618
- RRSI: *Regularized Recursive Self-Improvement of Agent Harnesses*, arXiv 2609.24972

Full list: [docs/references.md](docs/references.md)

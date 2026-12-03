# Architecture

## Overview

```mermaid
flowchart TD
    Q[Question] --> G[Generator: ADK agent]
    P[Playbook] --> G
    G <--> T[Tools]
    G --> A[Answer]
    A --> S[Grading by code]
    S -->|training only| R[Reflector]
    R --> C[Curator]
    C -->|small additions, merged by code| P
```

The test uses only the top part: question, agent, tools, answer, grading. Learning happens before the test.

## Files

| File | Role |
|---|---|
| `src/main.py` | Asks the agent one question |
| `src/academic_agent/agent.py` | Builds the ADK agent and spaces out the model calls |
| `src/academic_agent/tools.py` | The four tools |
| `src/core.py` | Runs a question, grades it, counts tokens, sign test |
| `src/ace_paper.py` | Playbook, Reflector, Curator, training of B and C |
| `src/experiment.py` | Runs and reports A, B and C |
| `src/experiment_tool.py` | Runs and reports the code tool test |
| `src/data/` | Rules, students, questions, and the code that makes them |

## Tools

| Tool | What it does |
|---|---|
| `get_student_record` | Returns a student's courses, leave history and English scores |
| `get_rules` | Returns one section of the university rules |
| `calculate` | Calculates a formula with + - * / and parentheses |
| `analyze_courses` | Runs the agent's Python code on the course list (extra test only). It does not know the rules. |

`analyze_courses` allows only a few built-in functions and has a 5-second limit. It is for local experiments and is not a full security sandbox.

## LLM call flow

1. **Generator.** Reads the question and the playbook, calls tools, and answers. It also writes the IDs of the lessons it used.
2. **Reflector.** Sees the whole solution, the correct answer, and the lessons used. It finds the cause of the error and marks each lesson as helpful, harmful or neutral. If the answer was wrong, the agent tries again, up to 5 times.
3. **Curator.** Adds new lessons only. It never rewrites the whole playbook.
4. **Code.** Merges the new lessons, counts helpful and harmful marks, and combines similar lessons (embedding similarity of 0.90 or more).

Version B does this for every question. Version C uses groups of 10 questions and the three RRSI-style limits.

## Data flow

`data/*.json` → `core.solve` → graded result → `results/main/*.json` or `results/tool/*.json` → `summary.md`

| File | Questions | Used for |
|---|---|---|
| `train.json` | 30 | Training B and C |
| `test.json` + `test_new.json` | 20 + 30 | Main test |
| `test_fresh.json` | 50 | Code tool test |

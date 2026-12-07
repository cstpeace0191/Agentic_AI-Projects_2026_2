# Features

**Course:** Agentic AI (Prof. 정선태), Soongsil University, Fall 2026
**Student:** Nguyen The Quy (1102649007)
**Date:** 2026-12-02

## Contents

1. [The problem](#1-the-problem)
2. [Main features](#2-main-features)
3. [Usage scenarios](#3-usage-scenarios)
4. [Screenshots](#4-screenshots)
5. [Code pointers](#5-code-pointers)

## 1. The problem

A language model answers a math word problem better when the prompt asks it to reason before it answers. The classic way to ask is to add one sentence after the question: "Let's think step by step."

The Plan-and-Solve paper (Wang et al., ACL 2023) proposed a different sentence. It asks the model to first make a plan, then carry out the plan step by step. On GPT-3 this raised accuracy by up to 7 points on math benchmarks.

That result was measured on one OpenAI model that has since been retired. This project asks whether the gain still holds on current models. It rebuilds the paper's method as a Google ADK agent, runs it on two current Google models, and scores the answers the same way the paper did.

**The answer is no.** On Gemini 3.5 Flash Lite and Gemma 4 26B, the three prompts score within about one point of each other, and no difference is statistically significant. The details are in [results.md](results.md).

## 2. Main features

**The paper's method as an ADK 2.0 workflow.** One question passes through a small graph of six steps. Two steps call the model: one writes the reasoning, the other states the final answer. The other four are ordinary code: building the prompt, deciding whether the second model call is needed, reading the number or letter, and reporting it. Because the answer is read by code, not by the model, the result can be scored automatically. See [architecture.md](architecture.md).

**Three prompts, compared fairly.** The same agent runs with "Let's think step by step", the plan prompt, and the detailed plan prompt. The prompt text, the question format and the answer-reading rules are copied from the authors' released code. Every prompt sees the same questions.

**A checked scorer.** Before any model call, the scorer re-marked the authors' own released answers. It agreed with the authors' verdict on every answer. This shows that a difference in the results comes from the model, not from the scoring.

**A batch runner that is safe on a free API key.** The free Google AI Studio key allows only a few hundred calls a day. The runner paces the calls, counts them across runs in a call ledger, and stops before the daily limit. It saves each answer as soon as it arrives, so a stopped run continues where it left off and no call is paid for twice.

**Paired statistics and an error analysis.** A summary script reports accuracy, tokens and cost per question. It also runs a paired test (McNemar's test) for each pair of prompts, because every prompt answered the same questions. Every wrong answer was then sorted into a cause. Most turned out to be flawed benchmark questions, not model mistakes.

**A live demo in the ADK web interface.** The same workflow runs on one question in the browser. The audience sees the plan, the reasoning, the routing decision and the answer, step by step, in the Events and Graph tabs.

## 3. Usage scenarios

**Watch the method work on one question.** A user starts the demo and types a math word problem. The agent writes a plan and a solution, asks the model for the final answer, and prints "Final answer: 17.0". The user opens the Events tab to see what each step received and returned. Two model calls, about 10 seconds. See [run.md](run.md), section 2.

**Check the pipeline without spending quota.** A user runs the batch runner with a fake model. The whole pipeline runs, including routing, answer reading and saving, but no API call is made. This is the first thing to run after installation.

**Reproduce the scorer check.** A user re-marks the authors' released answers with this project's scorer. No model call is needed. The output matches the paper's Table 2 for GSM8K, and differs by one and six questions for AQuA and SVAMP.

**Re-read the results.** A user runs the summary script over the saved answers in `src/results/`. It prints the main table and the paired tests without calling the model.

**Run a new experiment.** A user picks a model, a dataset, a prompt and a sample size, and sets the pace and daily cap for their key. The runner collects answers until it finishes or reaches the cap, and continues on the next day.

## 4. Screenshots

The demo video in [`../others/`](../others/) shows the whole demo. The slides in [`../presentation/`](../presentation/) show each workflow step with its real input and output (slides 12 to 17).

## 5. Code pointers

| Feature | Where |
|---|---|
| Workflow and prompt texts | `src/pas/agent.py` |
| Answer reading and scoring | `src/pas/scoring.py` |
| Question loading and sampling | `src/pas/data.py` |
| Batch runner with pacing, cap, ledger, resume | `src/run_experiment.py` |
| Scorer check on the authors' outputs | `src/step1_check_scorer.py` |
| Fake model | `src/dryrun_fake.py` |
| Summary and paired tests | `src/summarize.py` |
| Demo agent and launcher | `src/ps_agent/agent.py`, `src/start_demo.sh` |

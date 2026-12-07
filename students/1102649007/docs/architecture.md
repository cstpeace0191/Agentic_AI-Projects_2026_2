# Software architecture

**Course:** Agentic AI (Prof. 정선태), Soongsil University, Fall 2026
**Student:** Nguyen The Quy (1102649007)
**Date:** 2026-12-02

## Contents

1. [Overview](#1-overview)
2. [The agent: one question through the workflow](#2-the-agent-one-question-through-the-workflow)
3. [Two ways to run the same agent](#3-two-ways-to-run-the-same-agent)
4. [Data flow](#4-data-flow)
5. [Design choices](#5-design-choices)
6. [Code pointers](#6-code-pointers)

## 1. Overview

The system has four actors.
- The **user** gives a math word problem, or a whole benchmark to run.
- The **agent** is a Google ADK 2.0 workflow. It turns one question into a predicted answer.
- The **model** is a Google model reached through the free Google AI Studio API: Gemini 3.5 Flash Lite or Gemma 4 26B.
- The **harness** is the code around the agent. It feeds questions to the agent, limits how fast and how often the model is called, saves the answers, and scores them.

There are no external tools, no memory store and no retrieval. The project tests a prompting method, so the agent's only outside contact is the model. Everything else is deterministic code, which keeps the measurement clean.

```mermaid
flowchart LR
    U[User] -->|question| H
    D[(Benchmark data<br/>authors' repository)] -->|questions + answer keys| H
    subgraph H[Harness]
        R[Batch runner<br/>pacing, daily cap, resume]
        W[ADK web interface<br/>live demo]
    end
    H -->|question + prompt choice| A[Agent:<br/>ADK 2.0 workflow]
    A <-->|1 or 2 calls| M[Google model<br/>AI Studio API]
    A -->|predicted answer| H
    R -->|one line per answer| F[(Results files)]
    R -->|one line per call| L[(Call ledger)]
    F --> S[Summary script<br/>accuracy, McNemar tests]
```

## 2. The agent: one question through the workflow

The paper's method makes up to two model calls per question. The agent rebuilds it as a graph with six nodes. Two nodes are model calls (ADK agents). Four are plain code (function nodes).

```mermaid
flowchart LR
    S((START)) --> B[1 Build prompt<br/><i>code</i>]
    B --> RS[2 Reason<br/><b>model call 1</b>]
    RS --> C{3 Answer already<br/>in the text?<br/><i>code</i>}
    C -->|INLINE| P[5 Read answer<br/><i>code</i>]
    C -->|ASK| AN[4 Answer<br/><b>model call 2</b>]
    AN --> P
    P --> DN[6 Done<br/><i>code</i>]
```

1. **Build prompt.** Writes the paper's input: "Q:", the question, a line break, "A:", then the trigger sentence. The trigger is "Let's think step by step", the plan prompt or the detailed plan prompt.
2. **Reason (model call 1).** The model writes its reasoning, for example a plan and then the solution. Up to 2,048 tokens.
3. **Is the answer already there?** If the reasoning contains "The answer is", the answer is taken from it and step 4 is skipped. Otherwise the text for step 4 is built: the prompt, the reasoning, and "Therefore,the answer is". This rule and its exact wording come from the authors' code.
4. **Answer (model call 2).** The model finishes the sentence with the answer only. At most 32 tokens, stopping at the first blank line.
5. **Read answer.** Code reads the last number in the reply, or the option letter A to E for multiple-choice questions.
6. **Done.** Reports "Final answer: 17.0 (answer read via second_call)", which records which path the question took.

The prompt choice and the dataset name travel in the session state, so the batch runner can set them per question. The demo uses the defaults: the plan prompt and number answers.

On current models, step 3 never found "The answer is" in 1,062 Flash Lite answers. So every question used both model calls.

## 3. Two ways to run the same agent

**Batch runner.** Runs the agent over hundreds of questions. It gives each question a fresh session and saves the result, then moves on. Two callbacks wrap every model call. The callback before the call waits long enough to stay under the per-minute limits and refuses the call if the day's cap is reached. The callback after the call records the tokens in the call ledger. When the first API key reaches its cap, the runner switches to the second key. When no key is left, it stops and prints when to resume.

**ADK web interface.** Runs the agent on one question typed by a person, for the live demo. It uses the same workflow, model and settings as the main run. The launcher script first checks the key and the network without spending quota, then starts the interface.

## 4. Data flow

- **Questions.** Read from the authors' repository, which is cloned next to the code. The question text is built exactly as the authors' code builds it, because any change to it would change the experiment. GSM8K uses a fixed random sample (seed 2026). AQuA is used in full.
- **Results files.** One file per model, dataset and prompt. One line per question: the question number, the prompt, the reasoning, the answer reply, the predicted and correct answers, whether it is correct, which answer path it took, the tokens and the time. A rerun reads this file and skips finished questions.
- **Call ledger.** One line per real model call: model, key label (never the key), quota day, tokens, finish reason. One line also for each quota error. The daily cap is counted from here, so it holds across separate runs.
- **Summary.** Reads all results files and prints accuracy per prompt, a second "fallback" accuracy, cost per question, and McNemar tests for each pair of prompts. The fallback score reads the answer from the end of the reasoning when step 4 gave none (see [results.md](results.md), section 3).
- **Error analysis.** The wrong answers were exported and labelled with a cause. The labels are saved next to the results.

## 5. Design choices

- **Workflow, not a single agent.** In a workflow, routing and answer reading are code, so they are the same on every question and visible in the demo. A single agent that decides by itself would add a source of variation the paper did not have.
- **Copy the authors' code, not the paper's text, where they differ.** The released answers came from the code, so the code is what the scorer check could verify. For example, the code skips the second call when the answer is already stated, and its answer sentence has no space after the comma. Each difference is reported.
- **Temperature 0 and a fixed "minimal" thinking level.** Current models can think before they answer. Fixing this level keeps the prompt as the only thing that changes between runs.
- **A 2,048-token reasoning limit instead of the paper's 256.** On current models, 256 tokens would have cut off 81 to 98 percent of AQuA answers, and the plan prompts more often than the baseline.
- **Keys from environment variables.** No key is in the code or the results. The ledger records only the labels key1 and key2.

## 6. Code pointers

| Part | File |
|---|---|
| Workflow, trigger sentences, answer sentence | `src/pas/agent.py` (`build`, `TRIGGERS`, `ANSWER_TRIGGER`) |
| Answer reading, correctness, fallback | `src/pas/scoring.py` (`extract`, `inline_answer_text`, `is_correct`, `fallback_from_reasoning`) |
| Question loading and sampling | `src/pas/data.py` (`load`, `sample`) |
| API keys | `src/pas/keys.py` |
| Batch runner, pacing, ledger, key switch | `src/run_experiment.py` (`Limiter`, `next_key`, `run`) |
| Demo agent | `src/ps_agent/agent.py` (`root_agent`) |
| Demo launcher | `src/start_demo.sh` |
| Summary and McNemar tests | `src/summarize.py` (`fallback_correct`, `mcnemar`) |
| Results files | `src/results/runs/<model>/<dataset>-<trigger>-think_<level>.jsonl` |
| Call ledger | `src/results/call_ledger.jsonl` |
| Error analysis | `src/results/analysis/` |

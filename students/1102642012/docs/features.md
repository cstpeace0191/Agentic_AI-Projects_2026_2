# Features

## Problem

Building a multi-agent system is more than "add more agents". Three choices interact: **how each agent is prompted**, **which agents exist**, and **how they are wired** (sequential, parallel, debate, ...). An agent that works well alone can fail inside another workflow, and the design space is too large to search by hand.

This project re-implements the idea of **MASS** (*Multi-Agent Design: Optimizing Agents with Better Prompts and Topologies*, Zhou et al., ICLR 2026) on **Google ADK** and walks through its three stages in an interactive demo.

**Task used in the demo:** turn raw customer feedback (14 lines from 5 channels of a fintech app in launch week) into a **prioritized product improvement brief**. The scenario has duplicates, praise, noise and one *subtle but critical* issue (a user saw another user's transactions), so different prompts and topologies produce visibly different briefs.

## Main features

| # | Feature | Where |
|---|---|---|
| 1 | **Stage 1: prompt optimization.** One agent (the Predictor) is improved round by round: *propose* a new prompt (LLM), *run* the agent, *judge* the brief, *accept or reject*. Accepted prompts are saved as versions. | tab 1 |
| 2 | **Stage 2: topology design.** Toggle agents (Summarizer, Tools, 3 parallel Predictors + Aggregator, Reflect, Debate). The workflow graph, the agent table and the request cost are shown *before* running. Each design is run once, judged and added to a comparison table (score, incremental influence); the winner is *selected*. | tab 2 |
| 3 | **Stage 3: workflow-level prompt optimization.** Every LLM agent of the selected workflow is an *optimization point*. A prompt is rewritten knowing its neighbours and is kept only if the **whole workflow's** score improves. | tab 3 |
| 4 | **Cost transparency.** Every button shows how many LLM requests it will send (stage 1: 2, then 3 per round; stage 2: agents + 1; stage 3: agents + 2). Hard per-step request caps, throttling, no automatic retry on 429. | all tabs |
| 5 | **Two back ends.** *Mock* (free, a content-aware simulator, no key) and *Live LLM* (OpenCode Go or Gemini). | header |
| 6 | **Persistent results.** Everything is saved to `src/demo/.state/<mode>.json`, so results are still there after the server is restarted. | automatic |
| 7 | **Auditable judging.** The judge returns which of the 8 gold issues are covered plus prioritization and specificity; the score formula is displayed. | tabs 1-3 |

## Usage scenario

1. Open the demo, stay on **Mock**. Open tab 1 and press the button 4 times: baseline 0.44, round 1 accepted (0.54), round 2 *rejected* (0.38, a deliberately over-compressed prompt), round 3 accepted (0.72).
2. Tab 2: press a preset (e.g. *Tools → Predict*) and run it; compare with *Summarize → Tools → Predict → Reflect* and *Predict×3 → Aggregate*. Select the best one.
3. Tab 3: press *Optimize* on the refiner/critic and watch the whole-workflow score being re-checked (0.896 → 0.934 in the saved mock run).
4. Switch to **Live LLM** to repeat the same steps with a real model.

## Screenshots

Stage 1, prompt optimization (each round = propose, run, judge, check):

![stage 1](images/stage1.png)

Stage 2, topology design (workflow graph, agent table, comparison table):

![stage 2](images/stage2.png)

Stage 3, workflow-level prompt optimization (optimization points and rounds):

![stage 3](images/stage3.png)

## Limits

- The Mock back end is a rule-based simulator; its scores illustrate the mechanism and are **not experimental evidence**.
- One scenario, one validation item, one run per design: scores are noisy (the paper uses 50-100 validation items and 3 runs).
- The prompt optimizer is propose-and-select, not MIPRO.

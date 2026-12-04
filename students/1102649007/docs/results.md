# Results and evaluation

**Course:** Agentic AI (Prof. 정선태), Soongsil University, Fall 2026
**Student:** Nguyen The Quy (1102649007)
**Date:** 2026-12-02. Runs from 2026-11-15 to 2026-11-23.

## Contents

1. [What was tested](#1-what-was-tested)
2. [Step 1: the scorer reproduces the authors' marking](#2-step-1-the-scorer-reproduces-the-authors-marking)
3. [Two scores: strict and with fallback](#3-two-scores-strict-and-with-fallback)
4. [Main result: Gemini 3.5 Flash Lite](#4-main-result-gemini-35-flash-lite)
5. [Why the answers are wrong](#5-why-the-answers-are-wrong)
6. [Second model: Gemma 4 26B](#6-second-model-gemma-4-26b)
7. [Conclusion and limits](#7-conclusion-and-limits)
8. [Code pointers](#8-code-pointers)

## 1. What was tested

**The claim.** On math word problems, a prompt that asks the model to plan first gives higher accuracy than "Let's think step by step", with no worked examples in the prompt (paper Table 2). In 2023, on GPT-3 (`text-davinci-003`), the detailed plan prompt beat "step by step" by 7.1 points on AQuA and 2.9 points on GSM8K.

**The set-up.**
- **Prompts:** "Let's think step by step" (the baseline), the plan prompt (PS) and the detailed plan prompt (PS+). Wording as in the authors' code.
- **Datasets:** AQuA in full (254 multiple-choice questions). GSM8K as a fixed random sample: 100 questions for Flash Lite and 300 for Gemma.
- **Models:** Gemini 3.5 Flash Lite, the main model, and Gemma 4 26B, an open-weights model. Both through the free Google AI Studio key.
- **Settings:** temperature 0, thinking level "minimal", reasoning up to 2,048 tokens.
- **Fairness:** the same questions for every prompt and model, and the same scoring script for every answer.
- **Statistics:** because every prompt answered the same questions, prompts are compared question by question with an exact McNemar test. A p-value below 0.05 counts as a real difference.

## 2. Step 1: the scorer reproduces the authors' marking

**Where the scorer comes from.** The scorer was written for this project. It re-implements the authors' answer-reading and marking rules from their released code. It is not the authors' own file, because their repository has no licence and is not copied here.

**What was checked.** Before any model call, the scorer re-marked the authors' released GPT-3 answers for the detailed plan prompt. For each answer it gave the same right-or-wrong verdict as the authors' own flag. This shows the marking rules are the same. It does not test the accuracy figure in the paper.

The table below counts the authors' own flags in the released files and compares the result with the paper.

| Dataset | Answers in the file | Accuracy recounted | Paper Table 2 |
|---|---|---|---|
| GSM8K | 1,317 of 1,319 | 59.3 | 59.3 |
| AQuA | 254 of 254 | 46.5 | 46.0 |
| SVAMP | 999 of 1,000 | 76.3 | 75.7 |

- The released files do not exactly match Table 2 for AQuA (one question) and SVAMP (six questions). The gap is in the authors' own flags, so the scorer is not the cause. The cause is unknown. One guess is that the table comes from an earlier run, but the authors' run logs would be needed to confirm it.
- The second model call matters. Reading the answer from the reasoning alone gives 51.9 percent on GSM8K instead of 59.3.

## 3. Two scores: strict and with fallback

The paper's second call sends the reasoning back with "Therefore,the answer is" and expects the model to finish the sentence. GPT-3, a completion model, did that. Current chat models often do not. They start explaining again and run out of the 32 tokens with no answer in the reply. Usually the reasoning itself already ended with the correct answer.

So two scores are reported:
- **Strict:** the authors' rule. No answer in the second reply counts as wrong.
- **With fallback:** one change. When the second reply has no answer, the last option letter or number in the reasoning is used instead.

On AQuA with Flash Lite, the second reply had no letter on 49, 56 and 63 of 254 questions for the three prompts. The plan prompts write longer reasoning, and the answer step fails more often after it. The strict score therefore penalises the plan prompts for an answer-reading problem, not a reasoning problem.

## 4. Main result: Gemini 3.5 Flash Lite

Accuracy in percent. The 2023 column is GPT-3 from the paper's Table 2.

| Dataset | Prompt | 2023 paper | 2026 strict | 2026 with fallback |
|---|---|---|---|---|
| AQuA (254) | Step by step | 38.9 | 76.8 | 87.8 |
| AQuA (254) | Plan (PS) | 42.5 | 74.8 | 88.6 |
| AQuA (254) | Detailed plan (PS+) | 46.0 | 72.4 | 88.2 |
| GSM8K (100 of 1,319) | Step by step | 56.4 | 95.0 | 95.0 |
| GSM8K (100 of 1,319) | Plan (PS) | 58.2 | 94.0 | 94.0 |
| GSM8K (100 of 1,319) | Detailed plan (PS+) | 59.3 | 95.0 | 95.0 |

**The gain does not reproduce.** With the fallback, the three AQuA prompts are within one point of each other, and each pair differs on only 7 to 9 questions. No McNemar test is significant. The closest is AQuA strict, where "step by step" beats the detailed plan (21 questions against 10, p = 0.07), which is the opposite of the paper's direction.

**Cost.** The plan prompts used more tokens: about 1,500 and 1,660 per AQuA question, against 1,280 for "step by step". The paper's 256-token limit would have cut off 81, 91 and 98 percent of AQuA answers.

**Cost of the experiment.** The call ledger records 2,127 Flash Lite calls, including the trial and the probes, over three days (2026-11-15 to 11-17). Gemma 4 26B used 4,129 calls over nine days. All calls were on the free tier, and no quota error happened.

## 5. Why the answers are wrong

Every Flash Lite answer still wrong with the fallback was sorted into a cause: 106 answers, counted once per prompt.

| Cause | Answers |
|---|---|
| Flawed question: wrong answer key, no correct option, or ambiguous | 89 (28 AQuA and 4 GSM8K questions) |
| Misunderstanding | 9 |
| Correct reasoning, answer read wrongly | 6 |
| Calculation | 1 |
| No answer | 1 |
| Missing step | 0 |

**Most wrong answers are flawed questions, not model mistakes.** A second, independent pass re-solved the flawed questions from scratch and agreed on 26 of 28 AQuA questions. About 10 to 11 percent of AQuA has a wrong key or no correct option, so about 89 to 90 percent is the ceiling for an honest solver.

**On the valid questions, the benchmarks are solved.**

| Dataset | Step by step | Plan (PS) | Detailed plan (PS+) |
|---|---|---|---|
| AQuA, 226 valid questions, with fallback | 98.2 | 98.2 | 97.8 |
| GSM8K, 96 valid questions | 99.0 | 97.9 | 99.0 |

The errors the plan prompts were designed to fix, calculation errors and missing steps, have almost disappeared: 1 and 0 in all 106. In 2023 the detailed plan prompt still made 5 calculation errors and 7 missing-step errors per 100 GSM8K answers.

**Does the model plan by itself?** In 100 random "step by step" answers, only 3 started with an explicit plan, but 91 were already organised as numbered or labelled steps. The organised, complete reasoning that the plan gave GPT-3 seems to be the default now. A control group of 20 plan-prompt answers was mixed in, and the labeller did not know which prompt produced each answer.

## 6. Second model: Gemma 4 26B

The weaker, open model was run to see whether planning helps where the model is less capable. AQuA is complete. GSM8K's detailed-plan run stopped at 248 of 300 because of server errors, which cannot change the result (see below). Flawed questions are left out, and only questions all three prompts answered are compared.

| Prompt | AQuA strict (226) | AQuA with fallback (226) | Flash Lite AQuA, fallback | GSM8K strict (244) | GSM8K with fallback (244) |
|---|---|---|---|---|---|
| Step by step | 72.6 | 96.5 | 98.2 | 95.1 | 96.7 |
| Plan (PS) | 76.5 | 97.3 | 98.2 | 97.5 | 98.0 |
| Detailed plan (PS+) | 47.8 | 93.4 | 97.8 | 96.3 | 96.7 |

- **Planning does not help Gemma either.** With the fallback, plan against step by step is 6 against 4 questions on AQuA (p = 0.75) and 3 against 0 on GSM8K (p = 0.25).
- **The strict score can fake the paper's gain.** Partway through the run, on 89 questions, the plan prompt beat step by step under the strict rule, 10 against 2 (p = 0.04). With the fallback it was 2 against 1. After a plan prompt, Gemma more often answered the 2023-style answer sentence properly. That is answer reading, not better reasoning. On the full set the strict gap is not significant (21 against 12, p = 0.16). With the paper's own pipeline and a small sample, a reproduction could have "confirmed" the claim for the wrong reason.
- **The detailed plan's 48 percent strict score is the same effect.** Its answer step gave no letter on 131 of 254 AQuA questions.
- **The GSM8K run that stopped early.** On the 52 missing questions, step by step got 50 right and the plan prompt got all 52. Even a perfect score on them would change the comparison by at most 2 questions.

## 7. Conclusion and limits

**On two current Google models, the plan-first prompt no longer changes accuracy on these benchmarks.** The idea was right for GPT-3. It removed real calculation and missing-step errors. Today's models already reason in organised steps, and they solve about 97 to 99 percent of the valid questions with any prompt. What is left is mostly flawed benchmark questions and an answer-reading step written for 2023 models.

**What this reproduction cannot check.**
- **Only one column of the paper can be re-marked.** The authors released answers for the detailed plan prompt only, so the other two columns of Table 2 cannot be checked.
- **The original model is gone.** `text-davinci-003` is retired, so this is a test of the claim on new models, not a rerun of the paper's experiment.
- **The samples are small.** Each question was asked once. Only 100 GSM8K questions were run on Flash Lite, too few to show a gap of a few points.
- **The error labels come from AI review.** One AI reviewer sorted the errors, and about a dozen labels are marked uncertain. A sample was checked by hand.
- **Only math benchmarks were tested.** The commonsense and symbolic benchmarks in the paper were not run.

## 8. Code pointers

| Item | Where |
|---|---|
| Scorer check report | `src/results/step1_scorer_check.json` |
| Every answer, per model, dataset and prompt | `src/results/runs/` |
| Printed summary of the main run | `src/results/main_summary_2026-11-17.txt`; current output of `src/summarize.py` |
| Wrong answers and their labelled causes | `src/results/analysis/flashlite_wrong.jsonl`, `flashlite_error_types.jsonl` |
| Independent re-solving of flawed questions | `src/results/analysis/flawed_blind_check.jsonl` |
| Does the model plan by itself: sample, hidden key, labels | `src/results/analysis/plan_check_input.jsonl`, `plan_check_key.jsonl`, `plan_check_labels.jsonl` |
| Run logs | `src/results/logs/` |
| Every model call | `src/results/call_ledger.jsonl` |

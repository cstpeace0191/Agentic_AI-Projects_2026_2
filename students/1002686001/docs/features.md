# Features

## Problem to solve

A university student asks about GPA or graduation. The agent must read a long course record, find the right rule, and calculate exactly. We test whether the agent gets better by learning lessons from its own mistakes.

## Main features

| Feature | Description |
|---|---|
| Academic advising | Answers five kinds of questions: GPA, maximum credits, scholarship, graduation, leave |
| ACE (version B) | Learns lessons from solved questions and keeps them in a playbook |
| ACE + RRSI limits (version C) | Adds three limits so that the playbook stays small |
| Code tool (extra test) | Lets the agent write Python code to calculate from the course record |
| Automatic grading | Code compares the last line of the answer with the correct value |
| Comparison report | Accuracy, tokens, and a p-value from a sign test |

### The three limits in version C

1. Fewer new lessons each step: 3, then 2, then 1.
2. A new playbook is used only if training accuracy does not go down.
3. The playbook has at most 8 lessons.

## Usage scenarios

1. **Ask one question.** Run `python main.py "..."`. The agent calls tools and answers.
2. **Compare A, B and C.** Run `python experiment.py`. It trains B and C, tests all three, and writes a report.
3. **Test the code tool.** Run `python experiment_tool.py`. It compares A with and without the tool.

## Recorded run

This is a real run from the extra test (question `tf01`).

1. Question: the cumulative GPA of student 20260023
2. Tools called: `get_student_record`, `get_rules`, `analyze_courses`
3. Answer: 3.67 (correct answer: 3.67)

## A and B on the same question

Both screens are one new live run of test question `tn06`. They were made with a small display script that is not in this folder. Each run used the same model and tools, without the code tool.

Version A has no playbook. It gets the question and answers.

![Version A: question and answer](images/run_A.png)

Version B also gets its learned playbook of 57 lessons. The screen shows the first 8 lessons and the 5 lessons the agent said it used. Long lessons are cut.

![Version B: question, playbook and answer](images/run_B.png)

This is one example, not a test result. Here both answers are correct. In the recorded experiment, A was right and B was wrong on this question in both test runs (B answered 18). Over the whole test, A scored 0.74 and B scored 0.66. See the README.

All students, IDs and rules are fictional.

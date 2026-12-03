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

A screenshot of `python main.py` (end of the output; the answer 3.63 is correct):

![Run of main.py](images/run.png)

All students, IDs and rules are fictional.

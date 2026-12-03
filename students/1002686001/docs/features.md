# Features

## Problem to solve

A university student asks about GPA or graduation. The agent must read a long course record, find the right rule, and calculate exactly. We test whether the agent gets better by learning lessons from its own mistakes.

## Main features

| Feature | Description |
|---|---|
| Web comparison | Sends one question to A, B and C and shows the answers side by side |
| Training program | Trains B and C and saves the playbooks only after both are finished |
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

1. **Compare A, B and C on a web page.** Double-click `execution_files/run_web.bat`. Click an example or type a question, then press Send.
1. **Make new playbooks.** Double-click `execution_files/train.bat`.
1. **Ask one question.** Run `python main.py "..."`. The agent calls tools and answers.
1. **Run the full experiment.** Run `python experiment.py`. It trains B and C, tests all three, and writes a report.
1. **Test the code tool.** Run `python experiment_tool.py`. It compares A with and without the tool.

## Web comparison

- Five example buttons fill in a question. You can also type your own.
- Each column shows the answer, tokens, time, tools, and the lessons used. B and C can also show their playbooks.
- Example and test questions are graded. Your own questions are not, because there is no saved correct answer.
- **Saved result** shows the two recorded runs of an example. It needs no API key.
- The playbook menu chooses which saved playbooks to use.
- The button at the top right switches Korean and English. Questions and answers stay in Korean.
- Each question is answered on its own. Earlier questions are not remembered.

Demo video: [YouTube](https://youtu.be/mTF4YSX9HNA) (original file: [others/1002686001_demo.mp4](../others/1002686001_demo.mp4))

## Training

`train.bat` trains B, then C. The work in progress stays in `src/train_work/`, which the web page never reads. When both are finished, B and C are saved to `src/playbooks.db` together. If training stops early, the database does not change, and the next start continues from the last finished step.

Set 1 in the database holds the playbooks from our presentation. New training adds a new set and keeps set 1.

## Recorded run

This is a real run from the extra test (question `tf01`).

1. Question: the cumulative GPA of student 20260023
2. Tools called: `get_student_record`, `get_rules`, `analyze_courses`
3. Answer: 3.67 (correct answer: 3.67)

## Screenshots

Both screens are from the [demo video](../others/1002686001_demo.mp4). It is one new run, so answers can change between runs.

**Leave question** (correct answer: 3)

![A, B and C on the leave question](images/demo_leave.png)

**Maximum credits question** (correct answer: 18)

![A, B and C on the maximum credits question](images/demo_max_credits.png)

These two examples do not show which version is better. For the test results, see the [README](../README-EN.md).
All students, IDs and rules are fictional.

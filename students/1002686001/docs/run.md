# How to run

Step-by-step guide for the first run: [README](../README-EN.md). Installing packages by hand: [build.md](build.md).

## Environment variables

Copy `src/.env.example` to `src/.env` and write your own key there. Never commit `.env`. On Windows, `run_web.bat` does this for you.

| Name | Required | Meaning | Default |
|---|---|---|---|
| `GOOGLE_API_KEY` | Yes | Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) | none |
| `GOOGLE_GENAI_USE_VERTEXAI` | No | Use Vertex AI instead of the API key | off |
| `MODEL` | No | Model name | `gemini-3.5-flash-lite` |
| `RPM` | No | Model calls per minute | 25 |
| `RUNS` | No | Test runs | 2 |
| `STOP_B`, `STOP_C` | No | Stop training B or C after this many tokens. `experiment.py` counts all tokens so far. `train.py` counts B and C separately. | `experiment.py`: 7,000,000 / 11,500,000, `train.py`: 7,000,000 / 1,900,000 |
| `PORT` | No | Port of the web page | 8765 |
| `TOKEN_CAP` | No | Stop everything after this many tokens | 14,500,000 (main), 2,000,000 (tool) |

## Start with a double-click (Windows 11 x64)

| File | How to use it |
|---|---|
| `execution_files/run_web.bat` | Double-click. The browser opens http://127.0.0.1:8765. Keep the black window open while you use the page. |
| `execution_files/train_quick.bat` | Double-click and type `y`. Short check with 4 questions, about 3 minutes and 0.1 million tokens. Saved in `playbooks_quick.db`. |
| `execution_files/run_web_quick.bat` | Opens the result of the short check at http://127.0.0.1:8766. |
| `execution_files/train.bat` | Double-click and type `y`. It took us about 1 hour 20 minutes and 9 million tokens, which can cost money. |

The web page opens only on your own computer. The API key stays in the server and is not sent to the page.

Training can be closed at any time. The saved playbooks do not change until B and C are both finished. A run counts as finished when it ends by its own rule: all passes done, the token limit reached, or (C only) no accepted change in one full pass. If the API gives an error, training stops and that step is thrown away.

## Make a new playbook

| File in `execution_files/` | What it does | Time and cost |
|---|---|---|
| `train_quick.bat` | Short check with 4 questions | about 3 minutes, 0.1 million tokens |
| `train.bat` | Full training with 30 questions | about 1 hour 20 minutes, 9 million tokens (can cost money) |

1. Double-click the file, type `y` and press Enter. It trains B, then C.
2. You can close the window at any time. The saved playbooks do not change. Start it again to continue from the last finished step.
3. The new playbooks are saved **only after B and C are both finished**.
4. Look at the result:
   - After `train.bat`: refresh the web page and choose the new set in the **Playbook** menu.
   - After `train_quick.bat`: double-click `run_web_quick.bat`. It uses a separate file, so the real playbooks stay the same.

To throw away an unfinished training and start again, run `train.bat --restart` in a terminal.

## If something goes wrong

| What you see | What to do |
|---|---|
| `Python 3.12 or newer was not found` | Do Step 2 of the README again and check "Add python.exe to PATH". |
| `API key not valid` | Check the key in `src/.env`. Then start the program again. |
| `429` or `RESOURCE_EXHAUSTED` | The limit of your key was reached. Wait, or write a smaller number such as `RPM=8` in `src/.env`. |
| "The program is not running" on the page | Start `run_web.bat` again and refresh the page. |
| Windows blocks the `.bat` file | Use the command line in the README. |
| `WinError 206` (the file name is too long) with the command line on Windows | Move the folder to a short path such as `C:\work` and try again. The `.bat` files do not have this problem. |

## Commands

Run these inside `src/`.

| Command | What it does | Tokens |
|---|---|---|
| `python app.py` | Opens the web page | small for each question |
| `python compare.py` | The same comparison in the terminal | small for each question |
| `python train.py` | Trains B and C and saves the playbooks | about 9 million |
| `python train.py --restart` | Throws away unfinished training and starts again | about 9 million |
| `python train.py --quick` | Very short training check, saved in a separate file | about 0.1 million |
| `python main.py` | Asks a sample question | small |
| `python main.py "question"` | Asks your question | small |
| `python main.py --no-code-tool "question"` | Same, without the code tool | small |
| `python experiment.py smoke` | Very short check of the whole flow | small |
| `python experiment.py` | Trains B and C, then tests A, B and C | about 14 million |
| `python experiment.py report` | Writes the report again from saved results | none |
| `python experiment_tool.py` | Compares A with and without the code tool | about 1.6 million |
| `python experiment_tool.py report` | Writes the tool report again | none |

`python experiment.py` can be stopped. Run it again and it continues.

Results are saved in `src/results/`. The report is `summary.md`.

The saved results of our runs are included: `src/results/main/` (A, B, C) and `src/results/tool/` (A and A + code tool). `python experiment.py report` and `python experiment_tool.py report` rebuild the two result tables of the README from them, with no API key. `python experiment.py` continues from the files in `src/results/main/`. They are already complete, so it only writes the report again. `python experiment_tool.py` stops if `src/results/tool/` already has results. To run an experiment again from the start, move that folder somewhere else first.

## Example

Input:

```text
학번 20260023 학생의 누적 평점평균(GPA)은 얼마인가요? 소수점 둘째 자리까지 답하세요.
```

Recorded answer (with the code tool):

```text
학번 20260023 학생의 누적 평점평균(GPA)은 **3.67**입니다.

정답: 3.67
```

`정답` means "Answer". The grading code reads this line.

## Execution files

See "Start with a double-click" above. The scripts are for Windows 11 x64. On other systems, use the commands.

## Known issues

- Answers can change a little between runs because an LLM makes them.
- The full experiment uses many tokens and costs money.
- The reported numbers come from our original runs. In this folder, the code was tidied and the measurement of A was added to `experiment.py` and `experiment_tool.py`. We recalculated the reports from the saved results and got the same numbers, but we did not run the full experiment again.
- Prompts and questions are in Korean.
- The accuracy in the README is for set 1, the presentation playbooks. New playbooks made with `train.py` have no measured accuracy yet.
- We checked `train.py` with the short `--quick` training. We did not run the full training again with it.
- Your question needs a student ID that exists in `data/students.json`.
- One question takes about 20 to 30 seconds because three versions share the call limit.

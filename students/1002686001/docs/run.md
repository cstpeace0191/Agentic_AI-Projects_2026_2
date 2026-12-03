# How to run

First install the packages. See [build.md](build.md).

## Environment variables

Copy `src/.env.example` to `src/.env` and write your own key there. Never commit `.env`.

| Name | Required | Meaning | Default |
|---|---|---|---|
| `GOOGLE_API_KEY` | Yes | Gemini API key | none |
| `GOOGLE_GENAI_USE_VERTEXAI` | No | Use Vertex AI instead of the API key | off |
| `MODEL` | No | Model name | `gemini-3.5-flash-lite` |
| `RPM` | No | Model calls per minute | 25 |
| `RUNS` | No | Test runs | 2 |
| `STOP_B`, `STOP_C` | No | Stop training B or C after this many total tokens | 7,000,000 / 11,500,000 |
| `TOKEN_CAP` | No | Stop everything after this many tokens | 14,500,000 (main), 2,000,000 (tool) |

## Commands

Run these inside `src/`.

| Command | What it does | Tokens |
|---|---|---|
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

There is no executable file. Use the commands above.

## Known issues

- Answers can change a little between runs because an LLM makes them.
- The full experiment uses many tokens and costs money.
- The reported numbers come from our original runs. In this folder, the code was tidied and the measurement of A was added to `experiment.py` and `experiment_tool.py`. We recalculated the reports from the saved results and got the same numbers, but we did not run the full experiment again.
- Prompts and questions are in Korean.

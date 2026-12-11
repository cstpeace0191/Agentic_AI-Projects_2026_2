# Run

All commands run from `src/t2i_copilot/` with the virtual environment active and `.env` loaded.

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `GOOGLE_API_KEY` | (required) | Gemini API key |
| `T2I_TEXT_MODEL` | `gemini-3.5-flash-lite` | Interpreter and engine |
| `T2I_JUDGE_MODEL` | `gemini-3.5-flash-lite` | Quality Evaluator (vision) |
| `T2I_IMAGE_MODEL` | `gemini-3.1-flash-image` | Generation and editing |
| `T2I_SCORE_THRESHOLD` | `8.0` | Accept when the evaluator's average score (0-10) reaches this |
| `T2I_MAX_ROUNDS` | `3` | Round cap for the refinement loop |
| `T2I_NOISE_DELTA`, `T2I_BETA0`, `T2I_BETA1` | `0.3`, `0.5`, `0.5` | Cost-aware stop rule (C6) |
| `T2I_HITL` | `1` | `0` turns off the clarification question in `adk web` |

## 1. Interactive demo (ADK)

```bash
adk web .            # open the printed URL, choose "t2i_copilot"
```

Example input: `a Mustang in the desert at sunset`
Expected: the agent asks "horse or car?", you answer, then it shows each round's score and the path of the best image, e.g. `runs/adk/<session>/round2_edit.png`.

Capture two screenshots for `docs/images/`: the clarification question and the final message.

## 2. Experiments

```bash
# Smoke test: 20 prompts, baseline vs. full system
python -m t2i_copilot.run_experiments --prompts data/drawbench.csv --conditions direct full --limit 20 --out runs/smoke

# Main runs
python -m t2i_copilot.run_experiments --prompts data/drawbench.csv \
    --conditions direct full no_interp no_loop no_edit cost_aware --out runs/drawbench
python -m t2i_copilot.run_experiments --prompts data/genaibench.csv --limit 300 \
    --conditions direct full no_interp no_loop no_edit cost_aware --out runs/genaibench

# Human-in-the-loop (C5): answers ambiguity questions at the terminal
python -m t2i_copilot.run_experiments --prompts data/ambiguous30.csv --conditions full hitl --out runs/hitl
```

Output per run folder: `<condition>/<id>.png` and `records.jsonl` (one JSON line per prompt and condition: rounds, actions, scores, token use, stop reason, or an error). Interrupted runs resume where they stopped.

## 3. Score (GPU) and analyse

```bash
python -m t2i_copilot.score_vqascore --run runs/drawbench          # on Kaggle/Colab
python -m t2i_copilot.analyze --run runs/drawbench --out results/drawbench
```

`results/<set>/summary.md` is the main table (VQAScore, gain vs. C0 with 95% CI, rounds, tokens, image calls, seconds); `score_vs_rounds.png` and `score_vs_tokens.png` are the figures. Copy them to `others/results/`.

## execution_files/run.sh

```bash
bash ../../execution_files/run.sh demo        # adk web
bash ../../execution_files/run.sh smoke       # 20-prompt smoke test
bash ../../execution_files/run.sh test        # offline tests
```

Works on macOS and Linux (and WSL on Windows).

## Known issues

- The image model can refuse a prompt; the run is recorded with an `error` field and counted in the table's `errors` column.
- Rate limits: the backend retries 3 times with back-off; for large runs, lower concurrency or wait and resume.
- VQAScore needs a GPU with enough memory for CLIP-FlanT5-XXL; use the smaller `clip-flant5-xl` (`--model`) if needed and report it.

# Architecture

## Evaluation pipeline

```
BFCL subset ──► Prompt builder ──► ADK LlmAgent + Runner ──► Parser ──► AST checker ──► Report
data.py         prompts.py         runner.py (Gemini)        parser.py   checker.py      report.py
(7 categories   (one wrapper,      fresh session per case,              strict + lenient  tables, McNemar,
 × 20 cases)     5 conditions)     no tools)                                              examples
                                        │  ▲
                                        ▼  │  feedback (template_reval / none_reval only)
                                    validator.py
```

Only the prompt builder differs between conditions, so differences in results come from the
reasoning instruction (and, for the `_reval` conditions, from the validator).

## Modules (`src/gst/`)

| Module | Responsibility |
|---|---|
| `data.py` | Read BFCL JSON Lines and possible answers; seeded subset saved to `data/subset_*.json`. |
| `prompts.py` | Shared wrapper (task, function JSON, output format) + reasoning section per condition; feedback message for the loop. The 7 steps are in `TEMPLATE_STEPS`. |
| `runner.py` | `AdkBackend` (LlmAgent + InMemoryRunner, callable instruction so JSON braces are not treated as ADK state templates, temperature 0, thinking level from `.env`); `MockBackend` (gold / noisy) for offline checks; `evaluate_case` (send, validate, retry, score, log tokens and latency); rate limiter and API backoff. |
| `parser.py` | Python `ast` parsing of the call list; strict and lenient modes; dotted names; JSON literals `true/false/null` accepted. |
| `checker.py` | BFCL-style AST comparison and error classification; `gold_calls` builds a correct answer from the key. |
| `validator.py` | Schema checks for the extension; uses only function documentation. |
| `stats.py` | Exact McNemar test. |
| `run_eval.py` | CLI, resumable output `results/<condition>.jsonl`. |
| `report.py` | `summary.md`, CSV tables, `examples.md`. |
| `fetch_bfcl.py` | Optional: download the full BFCL files from Hugging Face. The cases used are bundled in `data/bfcl_subset/`, used automatically when `data/bfcl/` is missing. |

## Record format (`results/<condition>.jsonl`, one line per case)

`id, category, condition, model, model_calls, validator_rounds, validator_errors, tokens_input,
tokens_output, tokens_thoughts, latency_s, api_retries, first_reply, final_reply,
strict_correct, strict_error, strict_calls, lenient_correct, lenient_error, lenient_calls,
first_strict_correct`

Every table and example in the slides can be rebuilt from these files without calling the model again.

## Demo agent (`src/agents/demo_agent/`)

```
user ─► LlmAgent (Gemini, instruction = shop assistant + reasoning mode)
          │ native function call
          ▼
   before_tool_callback ── invalid? ──► {"status": "rejected_by_validator", "problems": [...]} ─► model retries
          │ valid
          ▼
   calculator / search_faq / lookup_order (local mock data)
```

## Differences from the paper

* The paper does not publish the system prompt of its prompting experiments; the wrapper and the
  wording of the 7 steps are ours, following Appendix A.2.
* One model (`gemini-3.5-flash-lite`) instead of the paper's GPT-4o / Llama / Mistral / Qwen.
* Python AST categories of BFCL only, 40 seeded cases per category; our checker re-implements the
  BFCL rules, so scores are comparable across our conditions, not with the paper's numbers.
* Gemini's built-in thinking is set to the lowest level available; it may not be fully off.

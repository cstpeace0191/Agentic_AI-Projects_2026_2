# LitePersonal results - run-20261207-101722-gemini_3_5_flash_lite

Model `gemini-3.5-flash-lite` (backend `adk`) - 10 test cases x 10 turns - seed 0 - max_llm_calls 3 - retrieval budget K=3 - mean ± std over cases

## Main results

| Method | Cases | Task success | Preference accuracy | Memory accuracy | LLM calls / turn | Tokens / turn | Total LLM calls | Total tokens |
|---|---|---|---|---|---|---|---|---|
| B1 Standard ADK agent (no memory) | 10 | 90.0% ±10.0 | 0.0% ±0.0 | n/a | 1.06 ±0.09 | 855 ±79 | 106 | 85476 |
| B2 Static memory agent | 10 | 90.0% ±10.0 | 50.0% ±10.0 | 33.3% ±0.0 | 1.51 ±0.03 | 1622 ±34 | 151 | 162204 |
| LitePersonal (adaptive memory) | 10 | 90.0% ±10.0 | 90.0% ±10.0 | 100.0% ±0.0 | 1.08 ±0.07 | 1164 ±84 | 108 | 116431 |

## Preference accuracy by phase

| Method | Acquire (learned once) | After update (preference changed) | Retention (other preference kept) |
|---|---|---|---|
| B1 Standard ADK agent (no memory) | 0.0% ±0.0 | 0.0% ±0.0 | 0.0% ±0.0 |
| B2 Static memory agent | 80.0% ±24.5 | 0.0% ±0.0 | 90.0% ±30.0 |
| LitePersonal (adaptive memory) | 80.0% ±24.5 | 100.0% ±0.0 | 90.0% ±30.0 |

## Cost of scheduling requests

| Method | LLM calls / request | Tokens / request | Turns stopped by errors or the call limit |
|---|---|---|---|
| B1 Standard ADK agent (no memory) | 1.04 ±0.08 | 839 ±67 | 1 |
| B2 Static memory agent | 2.02 ±0.06 | 2193 ±68 | 0 |
| LitePersonal (adaptive memory) | 1.16 ±0.15 | 1259 ±169 | 0 |

## Definitions

- **Task success**: the requested event (right activity and date) or task (right due date) was created.
- **Preference accuracy**: the artifact also follows the preference active at that time (exact time window or priority).
- **Memory accuracy**: share of topics whose active stored value equals the final ground truth at the end of the case.
- **LLM calls / tokens**: counted per model call by an ADK `after_model_callback` (usage metadata from the provider).
- Every turn runs in a new ADK session, so earlier preferences are only available through long-term memory.
- Replay every turn in the web viewer: `python -m litepersonal serve`.

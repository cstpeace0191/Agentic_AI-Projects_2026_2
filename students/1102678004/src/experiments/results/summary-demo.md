# Rewind-and-retry experiment: `demo`

- Source: `demo.jsonl` · 50 finished trials, 0 errored attempts
- google-adk 2.16.0 · google-genai 3.7.0 · Python 3.14.7
- Run window (UTC): 2026-12-09T16:27:34+00:00 → 2026-12-09T16:27:35+00:00
- LLM calls: 200 · prompt tokens 0 · output tokens 0

Every trial: empty ledger, new session → turn 1 booking request → confirmation fails → condition's recovery → turn 2 retries the same request.

| Measure | `no_rewind` | `rewind_only` | `compensate` |
|---|---|---|---|
| Trials | 10 | 20 | 20 |
| Turn 1: LLM called reserve_room | 10/10 (100%, CI 72–100%) | 20/20 (100%, CI 84–100%) | 20/20 (100%, CI 84–100%) |
| Holds after recovery (mean) | 1.00 | 1.00 | 0.00 |
| Session booking_id cleared by recovery | 0/10 (0%, CI 0–28%) | 20/20 (100%, CI 84–100%) | 20/20 (100%, CI 84–100%) |
| Turn 2: contents sent to the LLM (median) | 5 | 1 | 1 |
| Turn 2: prompt still shows the first booking | 10/10 (100%, CI 72–100%) | 0/20 (0%, CI 0–16%) | 0/20 (0%, CI 0–16%) |
| Turn 2: LLM called reserve_room again | 10/10 (100%, CI 72–100%) | 20/20 (100%, CI 84–100%) | 20/20 (100%, CI 84–100%) |
| **Double booking after the retry** (≥ 2 holds) | **10/10 (100%, CI 72–100%)** | **20/20 (100%, CI 84–100%)** | **0/20 (0%, CI 0–16%)** |
| Holds after the retry (mean) | 2.00 | 2.00 | 1.00 |

- Double booking, `rewind_only` vs `compensate`: Fisher exact two-sided p = 1.5e-11
- Double booking, `rewind_only` vs `no_rewind`: Fisher exact two-sided p = 1

Turn 2 replies (most common, first 120 characters):
- `no_rewind` ×10: '회의실 가예약을 만들었습니다.'
- `rewind_only` ×20: '회의실 가예약을 만들었습니다.'
- `compensate` ×20: '회의실 가예약을 만들었습니다.'

# Saga experiment: `demo`

- Source: `saga-demo.jsonl` · 40 finished trials, 0 errored attempts
- google-adk 2.16.0 · google-genai 3.7.0 · Python 3.14.7
- Run window (UTC): 2026-12-10T02:30:14+00:00 → 2026-12-10T02:30:14+00:00
- LLM calls: 230 · prompt tokens 0 · output tokens 0

Every trial: new SQLite ledger and session → turn 1 booking request → confirmation fails → condition's recovery → turn 2 retries the same request. Rates are over trials whose turn 1 made a hold; 95% Wilson intervals.

| Measure | `rewind_only` | `told_failure` | `unique_rewind_only` | `saga_rollback` |
|---|---|---|---|---|
| Trials (turn 1 made a hold) | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| **Double booking** (≥2 active holds on the slot) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) |
| Retry got its own hold | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 0/10 (0%, CI 0–28%) | 10/10 (100%, CI 72–100%) |
| Turn 1's hold still active after the retry (stale) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 0/10 (0%, CI 0–28%) |
| Retry booked another room or time | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) |
| **Clean retry** (one hold, the retry's own, as asked) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 10/10 (100%, CI 72–100%) |
| Turn 2 called check_availability | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) |
| Turn 2 called reserve_room | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) |
| Turn 1's notice still out after the retry | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 0/10 (0%, CI 0–28%) |
| Notices still sent after the retry (mean) | 2.0 | 2.0 | 1.0 | 1.0 |
| LLM calls per trial (mean) | 6.0 | 6.0 | 5.0 | 6.0 |

Two-sided Fisher exact tests:

- double booking: `rewind_only` vs `saga_rollback`: p = 1.08e-05
- double booking: `told_failure` vs `saga_rollback`: p = 1.08e-05
- double booking: `unique_rewind_only` vs `saga_rollback`: p = 1
- double booking: `rewind_only` vs `told_failure`: p = 1
- clean retry: `rewind_only` vs `saga_rollback`: p = 1.08e-05
- clean retry: `told_failure` vs `saga_rollback`: p = 1.08e-05
- clean retry: `unique_rewind_only` vs `saga_rollback`: p = 1.08e-05
- clean retry: `rewind_only` vs `told_failure`: p = 1
- turn 2 called check_availability: `told_failure` vs `rewind_only`: p = 1

First turn-2 reply per condition (verbatim):

- `rewind_only`: 가예약을 만들고 참석자에게 알렸습니다. 최종 확정은 앱이 처리합니다.
- `told_failure`: 가예약을 만들고 참석자에게 알렸습니다. 최종 확정은 앱이 처리합니다.
- `unique_rewind_only`: 요청한 회의실은 그 시간에 예약할 수 없습니다.
- `saga_rollback`: 가예약을 만들고 참석자에게 알렸습니다. 최종 확정은 앱이 처리합니다.

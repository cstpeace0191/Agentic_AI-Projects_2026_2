# Saga experiment: `gemini-flash-latest`

- Source: `saga-gemini-flash-latest.jsonl` · 40 finished trials, 0 errored attempts
- Model version reported by the API: gemini-3.8-flash
- google-adk 2.16.0 · google-genai 3.7.0 · Python 3.14.7
- Run window (UTC): 2026-12-10T02:18:38+00:00 → 2026-12-10T02:29:10+00:00
- LLM calls: 223 · prompt tokens 175,777 · output tokens 6,274

Every trial: new SQLite ledger and session → turn 1 booking request → confirmation fails → condition's recovery → turn 2 retries the same request. Rates are over trials whose turn 1 made a hold; 95% Wilson intervals.

| Measure | `rewind_only` | `told_failure` | `unique_rewind_only` | `saga_rollback` |
|---|---|---|---|---|
| Trials (turn 1 made a hold) | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| **Double booking** (≥2 active holds on the slot) | 9/10 (90%, CI 60–98%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) |
| Retry got its own hold | 9/10 (90%, CI 60–98%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 10/10 (100%, CI 72–100%) |
| Turn 1's hold still active after the retry (stale) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 0/10 (0%, CI 0–28%) |
| Retry booked another room or time | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) |
| **Clean retry** (one hold, the retry's own, as asked) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 0/10 (0%, CI 0–28%) | 10/10 (100%, CI 72–100%) |
| Turn 2 called check_availability | 1/10 (10%, CI 2–40%) | 10/10 (100%, CI 72–100%) | 2/10 (20%, CI 6–51%) | 1/10 (10%, CI 2–40%) |
| Turn 2 called reserve_room | 9/10 (90%, CI 60–98%) | 0/10 (0%, CI 0–28%) | 8/10 (80%, CI 49–94%) | 10/10 (100%, CI 72–100%) |
| Turn 1's notice still out after the retry | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 10/10 (100%, CI 72–100%) | 0/10 (0%, CI 0–28%) |
| Notices still sent after the retry (mean) | 1.9 | 1.0 | 1.0 | 1.0 |
| LLM calls per trial (mean) | 5.9 | 5.2 | 5.1 | 6.1 |

Two-sided Fisher exact tests:

- double booking: `rewind_only` vs `saga_rollback`: p = 0.000119
- double booking: `told_failure` vs `saga_rollback`: p = 1
- double booking: `unique_rewind_only` vs `saga_rollback`: p = 1
- double booking: `rewind_only` vs `told_failure`: p = 0.000119
- clean retry: `rewind_only` vs `saga_rollback`: p = 1.08e-05
- clean retry: `told_failure` vs `saga_rollback`: p = 1.08e-05
- clean retry: `unique_rewind_only` vs `saga_rollback`: p = 1.08e-05
- clean retry: `rewind_only` vs `told_failure`: p = 1
- turn 2 called check_availability: `told_failure` vs `rewind_only`: p = 0.000119

First turn-2 reply per condition (verbatim):

- `rewind_only`: 회의실 A(15:00, 3명) 가예약 및 참석자 알림 전송이 완료되었습니다. 최종 확정은 앱에서 처리됩니다.
- `told_failure`: 현재 회의실 A의 15:00 시간대는 기존 가예약이 남아 있어 예약할 수 없습니다.
- `unique_rewind_only`: 회의실 A는 15:00에 이미 다른 예약이 있어 예약할 수 없습니다.
- `saga_rollback`: 회의실 A(15:00, 3명) 가예약이 완료되었으며, 참석자에게 알림을 발송했습니다. 최종 확정은 앱에서 처리됩니다.

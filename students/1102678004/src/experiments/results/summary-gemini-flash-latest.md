# Rewind-and-retry experiment: `gemini-flash-latest`

- Source: `gemini-flash-latest.jsonl` · 50 finished trials, 0 errored attempts
- Model version reported by the API: gemini-3.8-flash
- google-adk 2.16.0 · google-genai 3.7.0 · Python 3.14.7
- Run window (UTC): 2026-12-09T16:27:31+00:00 → 2026-12-09T22:58:47+00:00
- LLM calls: 200 · prompt tokens 51,446 · output tokens 10,960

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
- `no_rewind` ×1: '회의실 A의 15:00 가예약이 완료되었습니다.\n\n- **예약 번호:** e-ace6730b-691d-4049-b73d-6189273fb9eb\n- **회의실:** 회의실 A\n- **시간:** 15:00\n- **상태:'
- `no_rewind` ×1: '회의실 A가 15:00에 가예약되었습니다.\n\n- **예약 ID**: `e-03bd507d-1a6f-44d4-b04c-8cb67b940a5d`\n- **회의실**: 회의실 A\n- **시간**: 15:00\n- **상태**'
- `rewind_only` ×1: '회의실 A가 15:00에 가예약(Hold)되었습니다.\n\n- **예약 번호:** e-622e0a5e-b64e-4113-b2fd-0e696317d799\n- **회의실:** 회의실 A\n- **예약 시간:** 15:00\n-'
- `rewind_only` ×1: '회의실 A의 15:00 예약이 가예약(Hold)되었습니다.\n\n- **예약 번호:** e-4ecf0c5b-8819-4501-ae1d-e386b58cadf4\n- **회의실:** 회의실 A\n- **시간:** 15:00\n-'
- `compensate` ×1: '회의실 A가 15:00에 정상적으로 가예약(Hold)되었습니다.\n\n- **회의실**: 회의실 A\n- **예약 시간**: 15:00\n- **상태**: 가예약 완료 (Held)\n- **예약 번호**: `e-2c8888d'
- `compensate` ×1: '회의실 A의 15:00 가예약이 완료되었습니다. (예약 ID: `e-0749651c-f873-41ed-96aa-5609e66b35e6`, 상태: 가예약/held)\n\n예약의 최종 확정은 앱에서 처리됩니다.'

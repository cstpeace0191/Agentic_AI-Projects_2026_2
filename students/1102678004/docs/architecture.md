# SW 구조

## 버전 계보와 용어

| 버전 | 위치 | 내용 | 발표 |
|---|---|---|---|
| v0 | `src/experiments/adk_sample/` | ADK 공식 `rewind_session` 예제. 도구 4개, 외부 시스템·실패·검증 없음 | 7–8번 |
| v1 | `src/agent.py`, `src/main.py` | 이 과제의 구현. 도구 `reserve_room` 1개와 dict 장부, 확정 실패 시 취소 후 되감기(n = 1) | 9–12번 |
| v2 | `src/saga/` | 확장. SQLite 장부, 도구 3개, 보상 2쌍(n = 2), 다중 요청 롤백, 크래시 복구 | 13–15번 |

- **1차 실험**(Experiment 1, 발표의 Round 1): `experiments/rewind_retry_experiment.py`, v1 에이전트, 조건 3개, 50회.
- **2차 실험**(Experiment 2, 발표의 Round 2): `experiments/saga_retry_experiment.py`, v2 에이전트, 조건 4개, 40회.
- 아래 “전체 구성도”부터 “알려진 구조적 한계”까지는 v1, “확장: `saga/`”부터는 v2입니다.

## 전체 구성도

```mermaid
flowchart TB
  subgraph APP["main.py · 앱 코드 (LLM 밖)"]
    RS["run_scenario()"]
    CF{"최종 확정<br/>confirm_ok"}
    CB["cancel_booking(X)<br/>보상 C₁"]
    RW["runner.rewind_async(before X)"]
  end
  subgraph ADK["Google ADK 2.16.0"]
    RUN["InMemoryRunner"]
    AG["LlmAgent room_booking_agent"]
    TOOL["reserve_room(tool_context)<br/>작업 T₁"]
    SES[("InMemorySessionService<br/>events + state")]
  end
  LLM["LLM<br/>Gemini 또는 DemoModel"]
  LED[("예약 장부 bookings: dict<br/>ADK 밖 · 예약 API 대용")]

  RS -->|run_async 요청| RUN --> AG
  AG <-->|프롬프트 / function_call| LLM
  AG --> TOOL
  TOOL -->|"setdefault(X, held)"| LED
  TOOL -->|"state['booking_id'] = X → state_delta"| SES
  RS --> CF
  CF -->|성공| LED
  CF -->|실패| CB --> LED
  CB --> RW --> SES
```

`X`는 ADK가 요청(invocation)마다 붙이는 `invocation_id`입니다. 도구의 예약 ID, 세션의 `booking_id`, 장부의 키, 되감기 대상이 모두 이 값 하나입니다.

## 모듈·파일별 역할

| 파일 | 역할 |
|---|---|
| `src/agent.py` | 상수(회의실 A, 15:00, 요청 문장), `DemoModel`(API 키 없는 각본 모델), `create_booking_agent(bookings, model)`: 장부를 클로저로 잡은 `reserve_room` 도구와 에이전트를 만듭니다. |
| `src/main.py` | `cancel_booking`(보상), `run_scenario`(요청 1회 → 확정 → 실패 시 취소 후 되감기 → 최종 상태 출력), `main`(세 시나리오), `--model` 인자. |
| `src/experiments/rewind_retry_experiment.py` | 재시도 실험 실행기. 조건 3개를 번갈아 실행하고 LLM 요청·응답을 콜백으로 기록해 JSONL로 저장합니다. 중단 후 이어서 실행할 수 있습니다. |
| `src/experiments/summarize.py` | JSONL → Markdown 요약표 (Wilson 95% 신뢰구간, 양측 Fisher 정확 검정). |
| `src/experiments/harness.py` | 근거 스크립트와 테스트의 공용 도우미. `main.run_scenario`를 그대로 실행하면서, 장부·러너를 붙잡고 장애를 실행 중에만 주입합니다. |
| `src/experiments/trace_events.py` · `fault_injection.py` · `replay_rewind_sample.py` | 슬라이드 11 · 10 · 7의 수치를 다시 만들고 `results/*.md`로 저장합니다. |
| `src/experiments/mutation_check.py` | 규칙 8개를 하나씩 실행 중에만 깨뜨리고 테스트 전체를 다시 돌려, 깨진 규칙마다 실패하는 테스트를 `results/mutation_check.md`에 기록합니다. |
| `src/experiments/adk_sample/` | ADK 원본 `rewind_session` 예제의 `agent.py`(v2.16.0과 동일, Apache-2.0)와 라이선스. |
| `src/tests/` | `unittest` 테스트 48개(그중 `test_saga.py` 25개). |
| `src/saga/` | 아래 “확장: `saga/`” 참고. |

## 에이전트·도구·LLM 호출 흐름

한 요청(invocation X)은 이벤트 4개를 세션에 남깁니다.

```mermaid
sequenceDiagram
  participant App as main.py
  participant R as Runner (ADK)
  participant M as LLM
  participant T as reserve_room
  participant L as 장부
  participant S as 세션
  App->>R: run_async("회의실 A를 15:00에 예약하고 최종 확정해줘.")
  R->>S: ① 사용자 메시지 이벤트 (inv X)
  R->>M: 프롬프트 (지시문 + 활성 이벤트 + 도구 선언)
  M-->>R: function_call reserve_room({})
  R->>S: ② 도구 호출 이벤트 (inv X)
  R->>T: 실행 (tool_context.invocation_id = X)
  T->>L: bookings.setdefault(X, held)
  T-->>R: {booking_id: X, room, time, status}
  R->>S: ③ 도구 응답 이벤트 + state_delta {booking_id: X}
  R->>M: 도구 결과 포함 프롬프트
  M-->>R: 안내 문장
  R->>S: ④ 모델 응답 이벤트 (inv X)
  alt 확정 실패
    App->>L: cancel_booking(X) → pop(X, None)
    App->>R: rewind_async(before X)
    R->>S: 되감기 이벤트 추가 (rewind_before_invocation_id = X)
  else 확정 성공
    App->>L: status = confirmed
  end
```

- 도구에 매개변수가 없어 LLM이 예약 ID를 지어낼 수 없습니다(`tool_context`는 ADK가 선언에서 뺌).
- 확정과 보상은 LLM이 아니라 앱이 결정합니다. SagaLLM이 검증과 보상을 LLM 밖에 두는 것과 같은 방향입니다.

## 데이터 흐름: 되감기가 닿는 곳과 닿지 않는 곳

| 데이터 | 위치 | `rewind_async`의 영향 |
|---|---|---|
| 세션 이벤트 | ADK 세션 | 지우지 않고 되감기 이벤트 1개를 덧붙임. 이후 프롬프트는 되감긴 구간을 뺀 활성 이벤트로 만듦(`_apply_rewinds`) |
| `state["booking_id"]` | ADK 세션 | 이전 이벤트들의 `state_delta`를 다시 재생해 계산. X 이후 처음 생긴 키는 지워지지 않고 값이 `None`이 됨 |
| `app:` / `user:` / `temp:` 상태 | ADK | 되감기 대상 아님 |
| 아티팩트 | ADK 아티팩트 서비스 | 이전 내용을 새 버전으로 다시 저장 |
| **예약 장부** | **ADK 밖 (파이썬 dict)** | **아무 영향 없음** → 앱이 `cancel_booking`으로 보상해야 함 |

ADK 내부 동작의 근거: `runners.py`의 `Runner.rewind_async` → `sessions/_rewind_utils.py`의 `rewind_session`·`compute_state_delta_for_rewind`, `events/_rewind_events.py`의 `_apply_rewinds` (모두 ADK v2.16.0).

## 설계 결정

1. **예약 ID = `invocation_id`**: 도구·세션·장부·되감기 대상을 하나의 값으로 묶어, 앱이 “무엇을 취소할지”를 따로 추적하지 않아도 됩니다. 한 요청 안의 중복 호출은 `setdefault`로 1건이 됩니다.
2. **취소 먼저, 되감기 나중**: 장애 주입 결과, 이 순서에서는 어느 단계가 실패해도 세션이 잊은 가예약이 남지 않습니다. 반대 순서에서 취소가 실패하면 고아 예약이 남습니다.
3. **보상은 멱등**: `pop(id, None)`이라 다시 시도해도 안전하고, 되감기 반복은 이벤트만 하나 더 붙습니다.
4. **키 없는 각본 모델**: 누구나 API 키 없이 같은 결과를 재현할 수 있게 하고, 실제 LLM 결과는 별도 실험으로 측정합니다.

## 알려진 구조적 한계 (`main.py`)

- 단계가 하나(n = 1)라 의존성 그래프와 역순 보상이 사소합니다. 두 턴을 한 번에 되감으면 마지막 가예약 1건만 취소됩니다.
- 확정 검증은 고정 플래그입니다.
- 세션·장부 모두 메모리에만 있고, 취소 자체는 로그에 남지 않습니다.
- 도구가 장부에 쓴 뒤 응답 전에 실패하면 앱이 ID를 받지 못해 취소할 수 없습니다.

이 한계들은 아래 `saga/`에서 고쳤습니다. `main.py`는 발표에서 분석한 원래 구현이라 그대로 두었습니다.

## 확장: `saga/` (위 한계를 고친 버전)

```mermaid
flowchart TB
  subgraph APP["saga/app.py · SagaApp (LLM 밖)"]
    ASK["ask()"]
    FIN{"finish()<br/>validate → confirm"}
    RB["rollback(before X)"]
  end
  subgraph AG["saga/agent.py · saga_booking_agent"]
    T0["check_availability<br/>(읽기 전용)"]
    T1["reserve_room(room, time, attendees)"]
    T2["notify_attendees()"]
  end
  subgraph CO["saga/coordinator.py"]
    CMP["compensate<br/>최신 요청부터, 요청 안에서는 알림 → 예약"]
    VER["leftovers<br/>남은 부작용 확인"]
    REC["recover_pending<br/>끝나지 않은 intent 보상"]
  end
  DB[("SQLite · saga/store.py<br/>bookings · notices · oplog<br/>활성 예약은 (room, time)당 1건")]
  SES[("ADK 세션")]
  ASK --> AG
  T1 -->|"intent → hold → done"| DB
  T2 -->|"intent → send → done"| DB
  FIN -->|통과| DB
  FIN -->|실패| RB --> CMP --> DB
  CMP --> VER -->|"남은 것 없음"| RW["rewind_async(before X)"] --> SES
  REC --> DB
```

| 파일 | 역할 |
|---|---|
| `src/saga/store.py` | SQLite 장부. `bookings`(held/confirmed/cancelled), `notices`(sent/retracted), `oplog`(intent/done/failed/compensated). 부분 유일 인덱스 `(room, time) WHERE status IN ('held','confirmed')`로 같은 슬롯의 두 번째 가예약을 DB가 거부합니다. 모든 연산이 멱등입니다. |
| `src/saga/coordinator.py` | 도구가 남기는 intent/done 기록, 보상 순서 계획, 규칙 검증기(가예약 존재·모든 단계 완료·정원·영업시간 09:00–18:00·슬롯 중복), `rollback`(보상 → 남은 부작용 확인 → 되감기), `recover_pending`(재시작 후 복구), `audit`(전체 불변식). |
| `src/saga/agent.py` | 도구 3개를 가진 에이전트와 키 없는 각본 모델 `SagaDemoModel`. 회의실 2개(A 4명, B 8명). LLM에게 취소 도구는 주지 않습니다. |
| `src/saga/app.py` | `SagaApp`: 요청 → 검증·확정, 실패하면 롤백. 도구가 예외를 내도 사용자 이벤트에서 invocation ID를 찾아 두고, 예외로 끝난 턴은 확정하지 않고 롤백합니다. |
| `src/saga/demo.py` | 키 없는 시나리오 S1–S6. 각 행에서 `main.py` 방식도 실제로 실행해 나란히 기록합니다(`experiments/results/saga_demo.md`). |
| `src/experiments/saga_retry_experiment.py` | 실제 Gemini 재시도 실험의 saga 버전(조건 4개). |
| `src/tests/test_saga.py` | 25개: 저장소 불변식, 보상 순서, 검증 규칙, 보상 실패 시 멈추고 되감지 않음, 예외로 끝난 턴의 롤백, 복구, S1–S6, 실험 조건. |

| `main.py`의 한계 | `saga/`에서 바꾼 것 | 확인 |
|---|---|---|
| 장부가 dict라 재시작하면 사라짐 | SQLite 파일 | S5 |
| ‘held’가 잠금이 아니어서 같은 슬롯에 2건 | 부분 유일 인덱스로 DB가 두 번째 가예약을 거부 | S4 |
| 단계가 1개라 역순 보상이 사소함 | 단계 2개(가예약 → 참석자 알림). 보상은 알림 철회 → 예약 취소 순 | S2 |
| 여러 턴을 되감으면 마지막 1건만 취소 | 되감을 구간에 있는 활성 요청 전부를 최신 것부터 보상 | S3 |
| 도구가 쓰고 타임아웃되면 ID를 몰라 취소 불가 | 부작용 **전에** intent를 기록하고, 재시작 후 `recover_pending`이 끝나지 않은 intent를 보상 | S6 |
| 확정 검증이 고정 플래그 | 규칙 검증기 + 외부 확정 실패 플래그 | S2 |
| 보상이 실패해도 순서로만 방어 | 보상마다 3회 재시도. 그래도 실패하면 그 자리에서 멈추고(뒤 단계는 그대로 둠) **되감지 않고** `CompensationFailed`. 부작용이 남아도 되감지 않음 | 테스트 |
| 취소 기록이 없음 | oplog에 모든 단계와 보상이 남음 | S5 |

보상 순서 (S2, `saga_demo.md`에서 그대로 옮김):

```text
req1 reserve_room intent
req1 reserve_room done
req1 notify_attendees intent
req1 notify_attendees done
req1 confirm failed
req1 notify_attendees compensated (retract_notice)
req1 reserve_room compensated (cancel_booking)
req1 rewind done
```

설계 결정:

1. **보상 기준은 intent 기록**: 도구가 무엇을 반환했는지가 아니라 “하려고 했던 것”을 기준으로 보상합니다. 보상이 모두 멱등이라, 실제로는 쓰이지 않은 단계를 보상해도 해가 없습니다. 그래서 쓰고 나서 응답 전에 죽은 경우도 덮입니다.
2. **보상이 끝나야 되감기**: 바깥 상태가 정리된 것을 확인한 뒤에만 세션을 되감습니다. 보상 하나가 3번 모두 실패하면 그 자리에서 멈춥니다. 계획에서 그 뒤에 오는 단계는 더 오래된 것이고, 실패한 단계가 의존하는 것일 수 있기 때문입니다(알림을 철회하지 못했는데 예약만 취소하면 참석자는 없는 회의 알림을 받습니다). 세션은 장부와 계속 일치하도록 그대로 두고, 다시 `rollback`을 부르면 이어서 진행됩니다.
3. **LLM에게 취소 도구를 주지 않음**: 되돌리기는 앱이 결정합니다(SagaLLM의 “검증·보상은 LLM 밖” 원칙).
4. **조회 도구는 주되, 중복 방지를 맡기지 않음**: `check_availability`는 모델의 판단을 돕는 용도이고, 최종 방어선은 DB 제약입니다.
5. **예약 ID = `invocation_id` 유지**: 요청 하나에 가예약 하나라는 원래 성질을 그대로 둡니다.
6. **예외로 끝난 턴은 확정하지 않음**: 도구가 장부에 쓴 뒤 타임아웃되면 턴은 예외로 끝납니다. `finish()`는 이런 턴과, intent만 있고 done이 없는 단계가 남은 요청을 확정하지 않고 롤백합니다.

`saga/`에도 남은 한계:

- ADK 세션은 여전히 메모리(`InMemoryRunner`)에 있습니다. 영속적인 것은 장부와 oplog입니다.
- 가예약에 만료 시간(TTL)이 없습니다. 보상되지 않은 가예약은 슬롯을 계속 막습니다(실험의 `unique_rewind_only` 조건).
- 보상과 되감기는 하나의 원자적 트랜잭션이 아닙니다. 보상 뒤 되감기가 실패하면 세션에 끝난 예약 ID가 남지만, 장부는 이미 정리된 상태이고 `rollback`을 다시 부르면 완료됩니다.
- SagaLLM의 독립 검증 에이전트, LLM이 만드는 보상, 다중 에이전트 계획은 구현하지 않았습니다. 검증기는 규칙 기반입니다.

## SagaLLM 구성 요소와의 대응

논문(PVLDB 18(12), 2025)의 구성 요소마다 이 프로젝트에서 무엇이 그 역할을 하는지 정리했습니다. “부분”은 같은 일을 하지만 논문처럼 LLM 에이전트가 아니라 규칙·코드로 한다는 뜻입니다.

| SagaLLM 구성 요소 | 이 프로젝트에서 맡는 것 | 파일·함수 | 상태 |
|---|---|---|---|
| 트랜잭션 Tᵢ (식 1) | 도구 `reserve_room`, `notify_attendees` | `saga/agent.py` (v1은 `agent.py`의 `reserve_room`) | 구현, n = 2 (v1은 n = 1) |
| 보상 Cᵢ | 예약 취소, 알림 철회 | `saga/store.py`의 `cancel`·`retract_notice` (v1은 `main.py`의 `cancel_booking`) | 구현. 사람이 작성 (논문은 LLM이 생성) |
| 역순 보상 | 최신 요청부터, 요청 안에서는 알림 → 예약 | `saga/coordinator.py`의 `plan`·`compensate` | 구현 |
| 작업 로그 (S_O) | oplog: intent / done / failed / compensated | `saga/store.py`의 `log`, `coordinator.py`의 `begin`·`done` | 구현 |
| 애플리케이션 상태 (S_A) | SQLite의 bookings·notices, ADK 세션 state | `saga/store.py`, ADK | 구현 (세션은 메모리) |
| 의존성 그래프 (S_D) | 고정된 관계 하나: 알림 → 예약 | `coordinator.py`의 `DEPENDS_ON` | 부분 (분석 없음) |
| GlobalValidationAgent | 규칙 검증기: 가예약 존재, 모든 단계 완료, 정원, 영업시간, 슬롯 중복 | `coordinator.py`의 `validate`·`confirm` | 부분 (규칙 기반) |
| SagaCoordinatorAgent | 보상 계획·실행, 남은 부작용 확인, 되감기, 크래시 복구 | `coordinator.py`의 `rollback`·`recover_pending` | 부분 (코드) |
| 맥락 관리 (§3.3) | 실패한 요청을 대화 맥락에서 빼기 | ADK `rewind_async` (`coordinator.py`의 `rollback`이 호출) | 부분 (되감기만) |
| 복구 후 재계획 (§4.5.2) | 없음. 재시도는 사용자가 함 | — | 없음 |
| 알고리즘 1 (계획 → 워크플로·보상 생성) | 없음 | — | 없음 |
| 사람의 계획 승인 (그림 2 Phase 1) | 사용자의 요청 문장 하나 | — | 해당 없음 |

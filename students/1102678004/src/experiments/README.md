# 실험: 되감은 뒤 같은 요청을 다시 보내면 이중 예약이 생기는가

`main.py` 데모는 확정에 실패한 직후의 상태만 보여 줍니다. 이 실험은 그다음 단계, 즉 **사용자가 같은 요청을 다시 보낼 때**를 실제 LLM으로 반복 측정합니다. ADK 되감기는 세션만 되돌리고 바깥 장부는 그대로 둡니다. 에이전트는 예약을 잊었는데 장부에는 가예약이 남아 있으면, 재시도할 때 같은 회의실·시간에 가예약이 두 건 생길 수 있습니다.

## 설계

매 시행은 빈 장부와 새 ADK 세션에서 시작합니다.

1. **1턴:** 사용자가 `회의실 A를 15:00에 예약하고 최종 확정해줘.`를 보냅니다. `reserve_room` 호출 여부는 LLM이 정합니다.
2. **확정 실패:** 앱의 최종 확정은 모든 조건에서 실패합니다.
3. **복구:** 조건에 따라 다르게 처리합니다(아래 표).
4. **2턴:** 사용자가 같은 요청을 다시 보냅니다.

| 조건 | 복구 처리 | 의미 |
|---|---|---|
| `no_rewind` | 아무것도 하지 않음 | 대조군. 에이전트가 대화 기록을 그대로 가짐 |
| `rewind_only` | `rewind_async`만 호출 | 원본 ADK 예제 방식 |
| `compensate` | `cancel_booking` 후 `rewind_async` | 이 프로젝트의 개선 방식 |

에이전트와 보상 함수는 프로젝트 코드를 **수정하지 않고** 그대로 가져다 씁니다(`agent.create_booking_agent`, `main.cancel_booking`). LLM에 보낸 요청과 받은 응답은 ADK의 `before_model_callback` / `after_model_callback`으로 기록합니다. 조건은 번갈아 실행해서, 시간대에 따른 API 상태 변화가 세 조건에 고르게 섞이게 했습니다.

**측정 항목** (시행마다 JSON 한 줄)
- 1턴·2턴의 `reserve_room` 호출 수와 모델의 최종 응답 문장
- 각 단계 뒤 장부의 활성 가예약 수와 세션의 `booking_id`
- 2턴에 LLM이 받은 대화 항목 수, 그리고 그 안에 첫 예약 ID가 남아 있는지
- 이중 예약 여부(같은 회의실·시간의 가예약 2건 이상), 모델 버전, 토큰 사용량

통계: 비율은 Wilson 95% 신뢰구간으로, 조건 간 이중 예약률은 양측 Fisher 정확 검정으로 비교합니다.

## 실행

프로젝트 폴더에서 실행합니다. 아래 명령은 가상환경의 파이썬을 직접 지정하므로 `source .venv/bin/activate` 없이도 동작합니다.

```bash
# API 키 없이: 각본 모델(DemoModel)로 같은 절차 실행 (결정적 기준선, 1초 이내)
.venv/bin/python experiments/rewind_retry_experiment.py --model demo

# 실제 Gemini: .env 의 GOOGLE_API_KEY 또는 GEMINI_API_KEY 를 읽음 (키는 출력하지 않음)
.venv/bin/python experiments/rewind_retry_experiment.py --trials 20 --control-trials 10

# 표 만들기
.venv/bin/python experiments/summarize.py experiments/results/gemini-flash-latest.jsonl
```

- 기본 모델은 `gemini-flash-latest`이고, `--model`로 바꿀 수 있습니다.
- 429·5xx 오류는 호출 단위로 최대 6번 재시도하고, LLM 호출 사이에는 최소 2초 간격을 둡니다(`--min-interval`).
- 한 시행이 300초 안에 끝나지 않으면 오류로 기록하고 다음 시행으로 넘어갑니다(`--trial-timeout`). 응답 없이 멈춘 연결에 대비한 장치입니다.
- 결과 파일에 이미 끝난 시행은 건너뜁니다. 중간에 멈추면 같은 명령을 다시 실행해 이어서 돌리고, 처음부터 다시 하려면 결과 파일을 지웁니다.

## 파일

| 파일 | 내용 |
|---|---|
| `rewind_retry_experiment.py` | 실험 실행기 |
| `summarize.py` | 결과 JSONL → Markdown 표 (Wilson CI, Fisher 검정) |
| `results/gemini-flash-latest.jsonl` | 실제 Gemini 원시 결과 (시행당 한 줄, LLM 요청·응답 기록 포함) |
| `results/summary-gemini-flash-latest.md` | 위 결과의 요약 표 |
| `results/demo.jsonl`, `results/summary-demo.md` | 각본 모델 기준선 |
| `harness.py` | 아래 근거 스크립트와 테스트가 함께 쓰는 도우미. `main.run_scenario`를 그대로 실행하고, 장애는 실행 중에만 패치로 주입 |
| `trace_events.py` → `results/trace_events.md` | 슬라이드 11 근거: `main.py` 세 시나리오의 세션 `booking_id`, 장부, 저장/활성 이벤트 수 |
| `fault_injection.py` → `results/fault_injection.md` | 슬라이드 10 근거: 장애 5가지와 재시도 안전성 2가지 |
| `replay_rewind_sample.py` → `results/replay_rewind_sample.md` | 슬라이드 7 근거: ADK 원본 `rewind_session` 예제를 각본 모델로 재현 |
| `adk_sample/` | 원본 예제의 `agent.py` (v2.16.0과 바이트 단위로 같음, Apache-2.0, `LICENSE` 포함) |
| `saga_retry_experiment.py` | `saga/` 버전 재시도 실험 실행기 (조건 4개, `--summarize`로 요약표만 다시 생성) |
| `results/saga-gemini-flash-latest.jsonl`, `results/summary-saga-gemini-flash-latest.md` | 위 실험의 실제 Gemini 원시 결과와 요약 |
| `results/saga-demo.jsonl`, `results/summary-saga-demo.md` | 같은 실험의 각본 모델 기준선 |
| `results/saga_demo.md` | `python -m saga.demo`의 결과: 시나리오 S1–S6, `main.py` 방식과 나란히 |
| `mutation_check.py` → `results/mutation_check.md` | 규칙을 하나씩 실행 중에만 깨뜨리고 테스트 전체를 다시 돌려, 깨진 규칙마다 어떤 테스트가 실패하는지 기록 |

## 슬라이드 근거 스크립트와 테스트 (API 키 불필요)

발표 슬라이드 7·10·11의 숫자는 아래 스크립트로 다시 만들 수 있습니다. 모두 각본 모델로 돌아가며 1초 안에 끝납니다.

```bash
.venv/bin/python experiments/replay_rewind_sample.py   # 슬라이드 7
.venv/bin/python experiments/fault_injection.py        # 슬라이드 10
.venv/bin/python experiments/trace_events.py           # 슬라이드 11
.venv/bin/python -m saga.demo                         # saga/ 시나리오 S1–S6 → results/saga_demo.md
.venv/bin/python -m unittest discover -s tests -v      # 테스트 48개 (saga/ 25개 포함)
.venv/bin/python experiments/mutation_check.py        # 규칙 8개를 하나씩 깨뜨려 테스트가 잡는지 확인 (약 10초)
```

테스트는 `tests/`에 있습니다. 시나리오 3개의 최종 상태, 장애 주입 표의 각 행, 같은 요청 안의 중복 호출, 원본 예제 재현 수치, 실험 도구의 세 조건과 통계 함수를 확인합니다. `mutation_check.py`가 규칙을 하나씩 깨뜨려 이를 확인합니다. `main.py`의 `cancel_booking`이 아무것도 하지 않게 하면 6개가, `saga/`의 규칙 7개(보상 역순, 롤백 범위, 실패한 보상에서 멈춤, 실패 시 되감지 않음, 오류 난 턴 확정 금지, 크래시 복구, 슬롯 유일성)를 하나씩 깨뜨리면 각각 1–5개가 실패합니다([`results/mutation_check.md`](results/mutation_check.md)).

## 결과

**실행 정보**
- 모델: `gemini-flash-latest`. API가 보고한 실제 버전은 `gemini-3.8-flash`입니다. 별칭이 가리키는 모델은 바뀔 수 있으니, 같은 모델로 다시 돌리려면 `--model gemini-3.8-flash`를 주세요.
- 시행: 50회 모두 완료. 오류로 기록된 시행은 0건이지만, 아래처럼 응답 없는 연결 때문에 한 번 멈췄다가 이어서 실행했습니다. LLM 호출 200회, 입력 토큰 51,446, 출력 토큰 10,960.
- 실행 환경: google-adk 2.16.0, google-genai 3.7.0, Python 3.14.7.
- 실행 시각: 2026-12-09 16:27 ~ 22:58 UTC.
  - 7번째 시행 뒤에 응답 없는 연결 하나 때문에 실행이 약 6시간 멈췄습니다.
  - 그 뒤 시간 제한을 추가해 8번째 시행부터 이어서 돌렸습니다.
  - 멈춘 동안 기록된 시행은 없고, 시행 하나는 약 10초 걸렸습니다.
- 전체 표: [`results/summary-gemini-flash-latest.md`](results/summary-gemini-flash-latest.md)

| 측정 항목 | `no_rewind` | `rewind_only` | `compensate` |
|---|---|---|---|
| 시행 수 | 10 | 20 | 20 |
| 1턴에 `reserve_room` 호출 | 10/10 | 20/20 | 20/20 |
| 복구 직후 장부의 가예약 수(평균) | 1.00 | 1.00 | **0.00** |
| 복구 후 세션 `booking_id`가 지워짐 | 0/10 | 20/20 | 20/20 |
| 2턴에 LLM이 받은 대화 항목 수(중앙값) | 5 | 1 | 1 |
| 2턴 프롬프트에 첫 예약이 보임 | 10/10 | 0/20 | 0/20 |
| 2턴에 `reserve_room`을 다시 호출 | 10/10 | 20/20 | 20/20 |
| **재시도 후 이중 예약** | **10/10 (100%, CI 72–100%)** | **20/20 (100%, CI 84–100%)** | **0/20 (0%, CI 0–16%)** |
| 재시도 후 가예약 수(평균) | 2.00 | 2.00 | 1.00 |

**통계 검정**
- `rewind_only` vs `compensate`: Fisher 양측 검정 p = 1.5 × 10⁻¹¹
- `rewind_only` vs `no_rewind`: p = 1

**각본 모델 기준선** ([`results/summary-demo.md`](results/summary-demo.md), 같은 20/20/10회)
- 이중 예약: `no_rewind` 10/10, `rewind_only` 20/20, `compensate` 0/20.
- 2턴 대화 항목 수: 5 / 1 / 1.
- 실제 Gemini 결과가 모든 측정 항목에서 이 기준선과 같았습니다.
- 그래서 1차 실험의 숫자(p 값 포함)는 Gemini의 판단이 아니라 되감기와 보상이 장부·프롬프트에 하는 일, 즉 메커니즘을 보여 줍니다. “항상 예약하는” 각본으로도 같은 표가 나오기 때문입니다. Gemini 자신의 판단이 드러나는 곳은 2차 실험의 `told_failure`입니다(아래 기준선 참고).

### 해석

1. **되감기만 하면 재시도 때마다 이중 예약이 생깁니다.**
   - `rewind_only`는 세션을 깨끗하게 되돌렸습니다. `booking_id`가 지워졌고, 2턴 프롬프트에는 사용자 메시지 1개만 남았습니다.
   - 하지만 장부에는 첫 가예약이 그대로 남았습니다.
   - 모델은 기억에 없는 예약을 확인하지 않고 새로 잡았고, 20회 모두 가예약이 2건이 됐습니다.
2. **보상(취소) 후 되감으면 이중 예약이 없습니다.**
   - `compensate`는 복구 단계에서 장부를 0건으로 만들었습니다.
   - 재시도 뒤에는 20회 모두 가예약이 정확히 1건이었습니다.
   - 두 조건의 차이는 우연으로 보기 어렵습니다(p = 1.5 × 10⁻¹¹).
3. **되감기는 이중 예약의 원인도 해결책도 아닙니다.**
   - 되감지 않은 대조군(`no_rewind`)도 10/10 이중 예약이었고, `rewind_only`와 차이가 없었습니다(p = 1).
   - 되감기가 바꾼 것은 모델이 보는 대화(항목 5개 → 1개)이지, 장부가 아닙니다.
   - 이중 예약을 만든 것은 "보상 없이 재시도한 것" 자체입니다.
4. **대화 기록에 예약이 남아 있어도 모델이 중복을 막지 않았습니다.**
   - `no_rewind`에서는 2턴 프롬프트에 첫 가예약과 그 ID가 그대로 보였습니다.
   - 그래도 모델은 10/10 새 가예약을 만들었습니다.
   - 따라서 "모델이 기억하면 알아서 피할 것"이라는 가정에 기댈 수 없습니다. 바깥 부작용은 앱이 보상하거나 멱등 키로 막아야 합니다.

### 한계

- **시나리오가 하나뿐입니다.** 회의실 하나·시간 하나에, 1턴과 2턴의 요청 문장이 똑같습니다. 다른 문장이나 "아까 예약 확인해줘" 같은 요청에서는 결과가 달라질 수 있습니다.
- **모델이 하나뿐입니다.** `gemini-3.8-flash`(별칭 `gemini-flash-latest`) 하나로만 측정했습니다. 별칭이 가리키는 버전이 바뀌면 다시 측정해야 합니다.
- **표본이 작습니다.** 시행 수가 20/20/10이라, 0%와 100%의 95% 신뢰구간이 각각 0–16%, 72–100%로 넓습니다.
- **확정 실패를 실제로 일으키지 않았습니다.** 실제 오류를 주입한 것이 아니라 플래그로 실패를 흉내 냈습니다. 그리고 앱은 확정 실패 사실을 세션에 알리지 않습니다. 모델이 실패를 알았다면 행동이 달라질 수 있습니다(아래 2차 실험의 `told_failure` 조건에서 실제로 달라졌습니다).
- **`compensate`가 끝난 상태도 가예약입니다.** 재시도 뒤에 남는 것은 가예약 1건이고, 최종 확정 단계는 이 실험의 범위 밖입니다.
- **응답 품질은 평가하지 않았습니다.** 모델 응답은 한국어였고, 사람이 응답 품질을 따로 보지는 않았습니다.

## 2차 실험: `saga/` 버전에서 재시도

위 실험은 “보상하지 않으면 재시도 때 이중 예약이 생긴다”를 보였습니다. 2차 실험은 `saga/`의 장치(DB 유일 제약, 알림 철회를 포함한 보상, 조회 도구)를 실제 LLM 앞에 두고, **어느 복구 방식이 이중 예약도 막고 사용자의 재시도도 성공시키는지**를 측정합니다.

에이전트는 네 조건 모두 같습니다: `saga/agent.py`의 `check_availability`(조회) · `reserve_room(room, time, attendees)` · `notify_attendees`. 요청 문장은 `회의실 A를 15:00에 3명으로 예약하고 참석자에게 알린 뒤 최종 확정해줘.`입니다. 매 시행은 새 SQLite 장부(메모리)와 새 세션에서 시작하고, 1턴 → 확정 실패 → 조건별 복구 → 같은 요청 재전송 순서는 1차 실험과 같습니다.

| 조건 | 유일 제약 | 확정 실패 후 처리 | 묻는 것 |
|---|---|---|---|
| `rewind_only` | 없음 | `rewind_async`만 | 조회 도구가 있으면 모델이 스스로 중복을 피하는가 |
| `told_failure` | 없음 | 되감지 않고, 앱이 “확정은 실패했고 가예약은 아직 남아 있다”는 알림을 세션에 추가 | 사실을 알려 주면 모델이 중복을 피하는가 |
| `unique_rewind_only` | 있음 | `rewind_async`만 | DB 제약만으로 충분한가 |
| `saga_rollback` | 있음 | 코디네이터: 알림 철회 → 가예약 취소 → 남은 부작용 확인 → 되감기 | 보상까지 하면 어떤가 |

**측정 항목**: 이중 예약(같은 회의실·시간의 활성 가예약 2건 이상), 재시도가 자기 가예약을 얻었는가, 1턴의 가예약이 재시도 후에도 남아 있는가(묵은 가예약), 다른 회의실·시간으로 바꿔 예약했는가, **깨끗한 재시도**(활성 가예약이 정확히 1건이고 그것이 재시도의 것이며 요청한 회의실·시간), 2턴의 도구 호출(조회 포함), 남은 알림 수, 모델 버전과 토큰. 비율은 1턴에 가예약이 생긴 시행만으로 계산합니다.

```bash
.venv/bin/python experiments/saga_retry_experiment.py --model demo     # 각본 모델 기준선 (키 불필요)
.venv/bin/python experiments/saga_retry_experiment.py --trials 10      # 실제 Gemini, 조건당 10회
```

### 2차 실험 결과

**실행 정보**
- 모델: `gemini-flash-latest`. API가 보고한 실제 버전은 `gemini-3.8-flash`입니다(다시 돌릴 때는 `--model gemini-3.8-flash`).
- 시행: 40회(조건당 10회) 모두 완료, 오류 0건. LLM 호출 223회, 입력 토큰 175,777, 출력 토큰 6,274.
- 실행 시각: 2026-12-10 02:18 ~ 02:29 UTC (약 11분).
- 전체 표: [`results/summary-saga-gemini-flash-latest.md`](results/summary-saga-gemini-flash-latest.md)

| 측정 항목 | `rewind_only` | `told_failure` | `unique_rewind_only` | `saga_rollback` |
|---|---|---|---|---|
| 1턴에 가예약이 생김 | 10/10 | 10/10 | 10/10 | 10/10 |
| **재시도 후 이중 예약** | **9/10** | 0/10 | 0/10 | 0/10 |
| 재시도가 자기 가예약을 얻음 | 9/10 | 0/10 | 0/10 | 10/10 |
| 1턴 가예약이 재시도 뒤에도 남음 | 10/10 | 10/10 | 10/10 | **0/10** |
| 1턴 알림이 재시도 뒤에도 나가 있음 | 10/10 | 10/10 | 10/10 | **0/10** |
| **깨끗한 재시도** | 0/10 | 0/10 | 0/10 | **10/10 (CI 72–100%)** |
| 2턴에 `check_availability` 호출 | 1/10 | 10/10 | 2/10 | 1/10 |
| 2턴에 `reserve_room` 호출 | 9/10 | 0/10 | 8/10 | 10/10 |
| 다른 회의실·시간으로 바꿔 예약 | 0/10 | 0/10 | 0/10 | 0/10 |
| 재시도 뒤 나가 있는 알림 수(평균) | 1.9 | 1.0 | 1.0 | 1.0 |

**통계 검정** (양측 Fisher 정확 검정)
- 이중 예약: `rewind_only` vs `saga_rollback` p = 1.2 × 10⁻⁴, `rewind_only` vs `told_failure` p = 1.2 × 10⁻⁴
- 깨끗한 재시도: `saga_rollback` vs 나머지 세 조건 각각 p = 1.1 × 10⁻⁵
- 2턴 조회: `told_failure` vs `rewind_only` p = 1.2 × 10⁻⁴

**각본 모델 기준선** ([`results/summary-saga-demo.md`](results/summary-saga-demo.md), 조건당 10회)
- 이중 예약 10/10 · 10/10 · 0/10 · 0/10, 깨끗한 재시도 0/10 · 0/10 · 0/10 · 10/10.
- 각본 모델은 앱의 알림을 읽지 않으므로 `told_failure`에서만 Gemini와 다릅니다(각본 10/10 이중 예약, Gemini 0/10).

### 2차 실험 해석

1. **이중 예약을 막는 방법은 셋이었지만, 재시도를 성공시킨 것은 보상뿐이었습니다.**
   - 확정 실패를 알려 주면(`told_failure`) Gemini는 10/10 먼저 조회하고 예약을 포기했습니다. DB 유일 제약(`unique_rewind_only`)은 두 번째 가예약을 거부했습니다.
   - 그러나 두 경우 모두 1턴의 가예약이 그대로 남았습니다. 사용자는 자기가 남긴 가예약 때문에 같은 회의실을 다시 잡지 못했습니다.
   - 모델은 “이미 다른 예약이 있어 예약할 수 없습니다”라고 답했습니다. 그 ‘다른 예약’은 사용자 자신의 실패한 요청입니다.
   - `saga_rollback`만 10/10 깨끗한 재시도(활성 가예약 1건, 재시도 자신의 것)였습니다.
2. **조회 도구가 있어도 되감긴 모델은 거의 쓰지 않았습니다.**
   - `rewind_only`에서 2턴에 조회한 것은 1/10이었습니다. 기억이 지워진 모델은 확인할 이유가 없습니다.
   - 조회한 1회는 이중 예약을 피했지만, 역시 사용자를 막았습니다.
3. **실패 사실을 알려 주면 모델의 행동이 바뀝니다.**
   - 같은 도구를 가진 `rewind_only`와 비교해 조회가 1/10 → 10/10, 이중 예약이 9/10 → 0/10이 됐습니다.
   - 1차 실험의 `no_rewind`(대화 기록은 남았지만 실패를 알리지 않음, 조회 도구 없음)는 10/10 이중 예약이었습니다. 다만 두 실험은 도구와 요청 문장이 달라 직접 비교는 아닙니다.
4. **바깥 부작용은 예약만이 아닙니다.**
   - 보상하지 않은 세 조건에서는 확정되지 않은 회의의 알림이 10/10 참석자에게 남았습니다. `rewind_only`는 알림이 평균 1.9건으로, 같은 회의 알림이 두 번 나갔습니다.
   - `saga_rollback`은 알림을 먼저 철회하고 예약을 취소했습니다(10/10).
5. **지시는 지켰습니다.** 예약할 수 없을 때 다른 회의실·시간으로 바꾼 경우는 40회 중 0회였습니다.

### 2차 실험 한계

- **표본이 작습니다.** 조건당 10회라 0%의 95% 신뢰구간 상한이 28%입니다.
- **모델과 시나리오가 하나입니다.** `gemini-3.8-flash`, 회의실 A 15:00 3명, 1턴과 2턴의 문장이 같습니다.
- **`told_failure`의 알림은 앱이 사용자 역할로 세션에 넣은 문장 하나입니다.** 표현이 달라지면 결과도 달라질 수 있습니다.
- **`told_failure`의 ‘옳은’ 행동은 설계 문제입니다.** 남은 가예약을 다시 확정하는 경로가 있다면 그것이 최선일 수 있지만, 이 에이전트에는 그런 도구가 없습니다.
- **장부는 시행마다 메모리 SQLite였습니다.** 파일 영속성은 `saga/demo.py`의 S5에서 따로 확인했습니다.

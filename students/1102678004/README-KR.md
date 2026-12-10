# AI가 잡은 회의실, Ctrl+Z로 취소할 수 있을까?

> 한 줄 소개: Google ADK 에이전트가 회의실을 가예약한 뒤 확정에 실패하면, 세션 되감기(rewind)만으로는 회의실이 풀리지 않는다는 것을 보이고, SagaLLM의 보상 트랜잭션(취소 후 되감기)으로 이를 해결·측정합니다.

- **학번**: 1102678004
- **GitHub ID**: @YHKOO95
- **이름**: 구영회 (Koo Young Hoi) · Cyber Security Research Center 석사연구생

## 📌 프로젝트 개요

- **문제 정의**: ADK의 `rewind_async`는 세션(이벤트·상태)만 되돌리고 바깥 시스템은 건드리지 않습니다. 에이전트가 외부 예약 장부에 가예약을 만든 뒤 확정이 실패해 세션을 되감으면, 에이전트는 예약을 잊었는데 회의실은 계속 잡혀 있습니다. 사용자가 같은 요청을 다시 보내면 이중 예약이 생깁니다.
- **에이전트의 역할**: LLM이 사용자 요청을 해석해 `reserve_room` 도구를 호출할지 정하고, 결과를 안내합니다. 확정·보상·되감기는 앱 코드가 맡습니다(SagaLLM처럼 검증과 보상을 LLM 밖에 둠).
- **차별점**: 원본 ADK `rewind_session` 예제에는 외부 시스템도, 실패도, 검증도 없습니다. 이 프로젝트는 (1) 도구·세션·장부를 ADK의 `invocation_id` 하나로 묶고, (2) 확정 실패 시 같은 ID로 **먼저 취소하고 그다음 되감으며**, (3) 장애 주입과 실제 Gemini 반복 실험으로 그 효과를 측정합니다. (4) 확장 버전 `saga/`에서는 SQLite 장부, DB 유일 제약, 참석자 알림 단계와 역순 보상, 여러 턴 롤백, 재시작 후 복구를 더해 남은 한계를 고치고 다시 측정합니다.

## 🏗️ 시스템 구조

- 사용한 LLM / 프레임워크: Google ADK 2.16.0 · Gemini(`gemini-flash-latest`, 실험 당시 `gemini-3.8-flash`) 또는 API 키 없는 각본 모델 `DemoModel`
- 에이전트 구성: 단일 에이전트 `room_booking_agent` (LlmAgent)
- 사용한 도구(Tools) / 외부 API / MCP 서버: `reserve_room` 도구 1개(매개변수 없음). 외부 예약 API는 파이썬 딕셔너리 장부로 대신함. MCP 없음
- 확장 `saga/`: 에이전트 `saga_booking_agent`, 도구 3개(`check_availability`, `reserve_room(room, time, attendees)`, `notify_attendees`), SQLite 장부(예약·알림·작업 로그), 보상 코디네이터
- 메모리 / RAG 구성: ADK `InMemorySessionService` 세션(이벤트 + `state["booking_id"]`). RAG 없음
- 버전 계보: **v0** ADK 공식 `rewind_session` 예제(`src/experiments/adk_sample/`) → **v1** 이 프로젝트의 `agent.py` + `main.py`(발표에서 분석한 구현) → **v2** 확장 `saga/`. 1차 실험은 v1 에이전트, 2차 실험은 v2 에이전트로 돌렸습니다

```mermaid
flowchart LR
  U[사용자 요청] --> R[ADK Runner]
  R --> A[room_booking_agent]
  A <--> M[Gemini 또는 DemoModel]
  A --> T[reserve_room]
  T -->|booking_id = X| S[(ADK 세션)]
  T -->|"X: held"| L[(예약 장부 · ADK 밖)]
  APP[main.py 앱 코드] -->|"확정 실패: cancel_booking X"| L
  APP -->|그다음 rewind_async before X| S
```

자세한 구조는 [docs/architecture.md](docs/architecture.md)에 있습니다.

## ⚙️ 실행 방법

```bash
cd src
python3 -m venv .venv            # Python 3.11 이상 필요 (3.11–3.14에서 확인)
source .venv/bin/activate        # Windows: .venv\Scripts\activate · 프롬프트 앞에 (.venv)가 보여야 함
pip install -r requirements.txt

python main.py                    # API 키 없이 시연 (각본 모델, 1초 이내)
python -m saga.demo               # 확장 버전 시나리오 S1–S6 (키 불필요)
python -m unittest discover -s tests -v   # 테스트 48개

cp .env.example .env              # Gemini를 쓸 때만: .env 에 키 입력 (.env 는 절대 커밋 금지)
python -m dotenv run -- python main.py --model gemini-flash-latest
```

| 환경 변수 | 설명 |
|---|---|
| `GOOGLE_API_KEY` | Gemini 모드에서만 필요. `GEMINI_API_KEY`도 인식합니다. 키 없는 시연·테스트에는 필요 없음 |

실행 스크립트는 [`execution_files/`](execution_files/), 자세한 방법과 알려진 문제는 [docs/run.md](docs/run.md)에 있습니다.

## 🎬 데모

- 데모 영상: [https://drive.google.com/file/d/1i12jhjiwHzXFTB154d-r9Sm36DQQAzFG/view?usp=sharing](https://drive.google.com/file/d/1i12jhjiwHzXFTB154d-r9Sm36DQQAzFG/view?usp=sharing)
- 실행 예시 (`python main.py`, 각 블록의 마지막 줄이 결과):

```text
[기본 되감기]
  확정 결과  실패
  ADK 세션 되감기 완료
  최종 상태  세션 예약 ID 없음 · 활성 예약 1건     ← 세션은 비었지만 회의실은 계속 잡혀 있음

[보상 후 되감기]
  확정 결과  실패
  보상 트랜잭션  해당 가예약 취소
  ADK 세션 되감기 완료
  최종 상태  세션 예약 ID 없음 · 활성 예약 0건     ← 회의실도 풀림

[정상 확정]
  확정 결과  성공
  최종 상태  세션 예약 ID 있음 · 활성 예약 1건
```

## 📊 결과 및 평가

### 1차 실험: 실제 Gemini, v1 에이전트(`main.py`)

50회 모두 완료했고 오류로 기록된 시행은 없습니다(응답 없는 연결 하나 때문에 약 6시간 멈췄다가 다음 시행부터 이어서 실행). 절차: 가예약 → 확정 실패 → 복구 → 같은 요청 재전송.

| 복구 방식 | 재시도 후 이중 예약 | 95% 신뢰구간 |
|---|---|---|
| 되감기 안 함 | 10/10 | 72–100% |
| 되감기만 (원본 ADK 방식) | 20/20 | 84–100% |
| 취소 후 되감기 (이 프로젝트) | **0/20** | 0–16% |

- 되감기만 vs 취소 후 되감기: Fisher 정확 검정 p = 1.5 × 10⁻¹¹. 되감기만 vs 되감기 안 함: p = 1.
- 되감기는 모델이 보는 대화를 바꿀 뿐(다음 프롬프트 5개 → 1개 항목) 장부를 바꾸지 않습니다. 첫 예약이 프롬프트에 그대로 보여도 Gemini는 10/10 다시 예약했습니다.
- “항상 예약하는” 각본 모델로 돌려도 이 표가 그대로 나옵니다([`summary-demo.md`](src/experiments/results/summary-demo.md)). 그래서 1차 실험은 Gemini의 판단이 아니라 되감기와 보상이 장부·프롬프트에 하는 일, 즉 메커니즘을 잰 것입니다.

### 2차 실험: 실제 Gemini, v2 에이전트(`saga/`)

40회 모두 오류 없이 완료. 같은 절차를 조회·예약·알림 도구를 가진 에이전트로 반복했습니다.

| 확정 실패 후 처리 | 이중 예약 | 1턴 가예약·알림이 남음 | 깨끗한 재시도 |
|---|---|---|---|
| 되감기만 | 9/10 | 10/10 | 0/10 |
| 실패 사실을 모델에게 알림 | 0/10 | 10/10 | 0/10 |
| DB 유일 제약 + 되감기 | 0/10 | 10/10 | 0/10 |
| saga 롤백 (알림 철회 → 예약 취소 → 되감기) | 0/10 | **0/10** | **10/10** |

- 실패를 알려 주면 Gemini는 10/10 먼저 조회하고 예약을 포기했고, DB 제약은 두 번째 가예약을 거부했습니다. 그러나 1턴의 가예약이 남아 사용자가 자기 예약에 막혔습니다(“이미 다른 예약이 있어 예약할 수 없습니다”). 재시도를 성공시킨 것은 보상뿐입니다(saga 롤백 vs 나머지 각각 p = 1.1 × 10⁻⁵).
- Gemini 자신의 판단은 “실패 사실을 모델에게 알림” 행에서 드러납니다. Gemini는 10/10 먼저 조회하고 포기했지만, 같은 조건에서 항상 예약하는 각본은 10/10 이중 예약합니다([`summary-saga-demo.md`](src/experiments/results/summary-saga-demo.md)).
- 키 없는 시나리오(`python -m saga.demo`): 요청 2건을 한 번에 되감으면 `main.py` 방식은 가예약 1건·알림 2건을 남기고 `saga/`는 0건. 같은 슬롯 두 세션은 dict 장부 2건 vs DB 거부 1건. 장부에 쓰고 타임아웃된 가예약은 재시작 후 작업 로그로 찾아 취소합니다.

### API 키 없이 하는 검증

- **장애 주입**: `main.py`의 순서(취소 → 되감기)에서는 취소가 실패하든 되감기가 실패하든 세션이 모르는 가예약(고아 예약)이 남지 않습니다. 순서를 뒤집고 취소가 실패하면 고아 예약이, 도구가 장부에 쓴 뒤 타임아웃되면 취소되지 않는 예약이, 같은 슬롯에 요청이 두 번 오면 가예약 2건이 남습니다.
- **테스트**: 48개(1초 이내). `experiments/mutation_check.py`가 규칙을 하나씩 실행 중에만 깨뜨리고 테스트를 다시 돌립니다. `main.py`의 보상을 깨뜨리면 6개가, `saga/`의 규칙 7개(보상 역순, 롤백 범위, 계속 실패하는 보상에서 멈춤, 실패 시 되감지 않음, 오류 난 턴 확정 금지, 크래시 복구, 슬롯당 활성 예약 1건)를 하나씩 깨뜨리면 각각 1–5개가 실패합니다([`mutation_check.md`](src/experiments/results/mutation_check.md)).
- **한계**: 실험은 시나리오 1개(같은 문장)와 모델 1개, 조건당 10–20회입니다. Gemini는 별칭 `gemini-flash-latest`로 불렀고 API는 `gemini-3.8-flash`로 보고했습니다. 같은 모델로 다시 돌리려면 `--model gemini-3.8-flash`를 주세요. 확정 실패는 플래그로 흉내 냈습니다. `main.py`의 장부는 메모리 dict라 영속성·격리가 없고, 이는 `saga/`에서 SQLite와 유일 제약으로 고쳤습니다. `saga/`도 ADK 세션은 메모리에 있고, 가예약 만료가 없으며, 검증기는 규칙 기반입니다(SagaLLM의 독립 검증 에이전트·LLM 생성 보상은 없음).

전체 수치는 [`src/experiments/README.md`](src/experiments/README.md)와 [docs/features.md](docs/features.md)에 있습니다.

## 📂 제출물

| 항목 | 위치 |
|---|---|
| 소스 코드 | [`src/`](src/) |
| 발표 자료 (PPTX, PDF) | [`presentation/`](presentation/) |
| **실행 방법** | [docs/run.md](docs/run.md) (설치: [docs/build.md](docs/build.md)) |
| **SW 구조** | [docs/architecture.md](docs/architecture.md) |
| 그 밖의 문서 (기능, 참고 문헌) | [docs/features.md](docs/features.md) · [docs/references.md](docs/references.md) |
| 실행 파일 | [`execution_files/`](execution_files/) |
| 기타 파일 (실험 결과 파일 안내) | [`others/`](others/) |

## 📚 참고 자료

- E. Y. Chang, L. Geng. *SagaLLM: Context Management, Validation, and Transaction Guarantees for Multi-Agent LLM Planning*. PVLDB 18(12):4874–4886, 2025. <https://www.vldb.org/pvldb/vol18/p4874-chang.pdf>
- Google ADK `rewind_session` 예제 (v2.16.0, Apache-2.0): <https://github.com/google/adk-python/tree/v2.16.0/contributing/samples/context_management/rewind_session>
- ADK Rewind 문서: <https://adk.dev/sessions/session/rewind/>
- 전체 목록과 AI 도구 사용 범위: [docs/references.md](docs/references.md)

# Talk to Your Factory: 안전 중심 산업용 멀티 에이전트 어시스턴트

Google Agent Development Kit(ADK)를 기반으로 개발한 산업용 멀티 에이전트 어시스턴트입니다. 사용자는 자연어로 질문하여 시뮬레이션 엔진 데이터, 잔여 유효 수명(RUL), 온도 이상 및 유지보수 계획에 관한 정보를 확인할 수 있습니다.

본 시스템은 루트 에이전트가 데이터 에이전트와 유지보수 에이전트를 조정하는 구조를 사용합니다. 또한 SQLite 기반 영구 메모리와 시뮬레이션 엔진 정지를 위한 사람의 승인 절차를 포함합니다.

## 학생 정보

- **학번:** 1102646006
- **GitHub:** bismahbintesabeeh-bit
- **과목 프로젝트:** Agentic AI
- **프레임워크:** Google Agent Development Kit (ADK)
- **언어 모델:** gemini-3.5-flash-lite

## 1. 프로젝트 개요

산업 현장의 운영자는 센서 데이터를 확인하고, 엔진 상태를 검토하며, 유지보수를 계획하고, 위험 가능성이 있는 작업이 적절하게 통제되는지 확인해야 합니다.

본 프로젝트는 자연어 인터페이스를 통해 이러한 작업을 수행할 수 있는 멀티 에이전트 어시스턴트를 구현합니다.

본 시스템은 소프트웨어 시뮬레이션 및 교육용 프로토타입입니다. 실제 엔진이나 물리적 산업 장비에 연결되거나 이를 제어하지 않습니다.

### 주요 목표

- 선택한 엔진의 최신 센서 데이터 조회
- 제공된 FD001 RUL 데이터 파일에서 엔진의 잔여 유효 수명(RUL) 조회
- 선택된 온도 센서의 통계적 이상 여부 확인
- 유지보수 작업 추천 및 계획 관련 예상 정보 제공
- 운영 이벤트, 에이전트 결정, 작업 기록 및 검증 기록을 SQLite에 저장
- 시뮬레이션 엔진 정지 실행 전에 별도의 승인 절차 적용

## 2. 멀티 에이전트 아키텍처

루트 에이전트는 사용자의 요청을 해석하고 전문 에이전트에게 작업을 위임합니다.

| 에이전트 | 역할 | 주요 도구 |
|---|---|---|
| `root_agent` | 대화를 조정하고 전문 에이전트에 작업을 위임하며 보호된 엔진 정지 및 승인 작업을 처리 | `safe_stop_engine`, `show_pending_approvals`, `approve_shutdown`, `reject_shutdown` |
| `data_agent` | 엔진 데이터, RUL 및 이력을 조회하고 온도 분석을 수행 | `get_engine_data_json`, `predict_engine_rul`, `get_engine_history_context`, `check_engine_temperature` |
| `maintenance_agent` | 유지보수 작업을 추천하고 비용, 인력 및 일정 정보를 준비 | `suggest_maintenance_action`, `estimate_maintenance_cost`, `assign_maintenance_staff`, `schedule_maintenance_task` |

현재 구현에서 세 에이전트 모두 `gemini-3.5-flash-lite` 모델을 사용합니다.

### 요청 처리 흐름

1. 운영자가 자연어로 요청을 입력합니다.
2. 루트 에이전트가 요청을 해석합니다.
3. 요청에 따라 데이터 에이전트 또는 유지보수 에이전트에 작업을 위임합니다.
4. 전문 에이전트가 도구를 사용하여 정보를 조회하거나 추천을 준비합니다.
5. 관련 운영 기록이 SQLite에 저장됩니다.
6. 엔진 정지가 요청되면 승인 요청이 생성됩니다.
7. 사람이 요청을 검토하고 승인하거나 거부합니다.
8. 승인된 요청은 보호된 시뮬레이션 엔진 정지 도구를 통해 실행할 수 있습니다.
9. 도구 실행 결과를 검증하고 기록합니다.

### 확장 아키텍처 다이어그램

다음 이미지는 프로젝트 발표 자료에 포함된 확장 시스템 아키텍처입니다.

**확장된 Talk to Your Factory 아키텍처**

![Extended architecture diagram](docs/images/extended_architecture_1.png)

## 3. 도구 및 주요 기능

### 엔진 데이터 조회

`get_engine_data_json(engine_id)`는 `data/test_FD001.txt` 파일을 읽고 선택한 엔진의 가장 최근 사이클 데이터를 반환합니다. 해당 엔진 ID가 데이터에 존재하지 않으면 오류를 반환합니다.

### 잔여 유효 수명(RUL)

`predict_engine_rul(engine_id)`는 `data/RUL_FD001.txt` 파일에서 해당 엔진의 RUL 값을 조회합니다.

함수 이름과 달리 현재 구현은 제공된 데이터셋의 값을 조회하는 방식입니다. 새로운 머신러닝 RUL 예측 모델을 학습하거나 실행하지 않습니다.

### 온도 이상 탐지

`check_engine_temperature(engine_id)`는 최신 엔진 센서 데이터를 가져와 안전 모니터에 전달합니다. 온도 모니터는 선택된 온도 채널에 대해 z-score를 계산하며, 설정된 임계값은 3.0입니다.

- 이상이 감지되면 점검 중심의 권고 사항을 제공합니다.
- 온도 이상이 자동으로 엔진 정지로 이어지지는 않습니다.
- 센서 값이 없거나 유효하지 않으면 UNKNOWN 결과가 반환될 수 있습니다.
- 기준 통계값은 잠정적인 값이며 산업용 경보 한계로 검증되지 않았습니다.

### 유지보수 계획

유지보수 도구는 RUL 값을 기준으로 권장 작업을 선택합니다.

| RUL 조건 | 권장 작업 | 우선순위 |
|---|---|---|
| RUL ≤ 20 cycles | STOP | critical |
| 20 < RUL ≤ 60 cycles | REPAIR | high |
| RUL > 60 cycles | MONITOR | low |

도구는 예상 비용과 작업 시간을 계산하고, 우선순위에 따라 고정된 인력 그룹에서 담당자를 배정하며, 권장 일정 범위를 생성합니다.

이러한 값은 프로토타입을 위한 규칙 기반 계획 추정치이며, 실제 작업 지시나 확정된 인력 예약이 아닙니다.

### 시뮬레이션 엔진 정지

`stop_engine(engine_id)`는 시뮬레이션 엔진 정지 메시지를 반환합니다. 실제 장비에 정지 명령을 전송하지 않습니다.

보호된 래퍼 함수인 `safe_stop_engine(engine_id, approval_request_id)`는 다음 작업을 수행합니다.

- 요청 ID가 제공되지 않으면 승인 요청을 생성합니다.
- 승인 요청이 동일한 엔진에 속하고 `stop_engine` 작업인지 확인합니다.
- 승인 상태가 approved인지 확인합니다.
- 이미 실행된 승인 요청의 재사용을 방지합니다.
- 시뮬레이션 엔진 정지 함수를 호출합니다.
- 도구 실행 결과를 검증하고 SQLite 작업 기록을 업데이트합니다.

`approve_shutdown`을 통한 승인은 승인 상태만 기록합니다. 엔진 정지를 직접 실행하지는 않습니다. 실제 시뮬레이션 실행을 위해서는 별도의 보호된 실행 호출이 필요합니다.

## 4. 안전 제어, 승인 및 검증

안전 계층은 읽기 전용 작업과 위험도가 높은 작업을 구분합니다.

- 엔진 ID가 누락되면 추가 확인이 필요합니다.
- 읽기 전용 데이터 조회는 허용될 수 있습니다.
- 엔진 정지는 승인이 필요한 보호된 작업으로 처리됩니다.
- 알 수 없거나 허용되지 않은 작업은 차단될 수 있습니다.
- 온도 이상은 자동 정지가 아닌 점검 안내를 발생시킵니다.

승인 관리자는 요청과 승인 상태를 SQLite에 저장합니다. 검증 구성 요소는 소프트웨어 도구의 실행 결과, 승인 상태 및 예상 엔진 ID를 확인한 후 검증 상태를 기록합니다.

**중요한 제한 사항:** 검증은 도구가 반환한 결과를 기반으로 합니다. 실제 엔진이 정지했는지 확인하는 물리적 센서 피드백은 없습니다. 승인 절차는 프로토타입 워크플로이며 산업용 수준의 사용자 신원 확인이나 권한 관리 시스템은 아닙니다.

## 5. 영구 메모리(Persistent Memory)

프로젝트는 다음 경로에 SQLite 데이터베이스를 사용합니다.

`factory_agent/memory/industrial_memory.db`

데이터베이스에는 다음 기록이 저장됩니다.

- `engine_events`
- `agent_decisions`
- `action_records`
- `maintenance_history`
- `verification_records`

메모리 계층은 에이전트에게 이전 작업과 관련된 문맥을 제공할 수 있습니다. 현재 센서 데이터와 안전 규칙은 과거 기록보다 우선합니다.

## 6. 기술 스택

| 구성 요소 | 기술 |
|---|---|
| 에이전트 오케스트레이션 | Google ADK |
| 언어 모델 | Gemini `gemini-3.5-flash-lite` |
| 프로그래밍 언어 | Python |
| 표 형식 데이터 처리 | pandas |
| 영구 저장소 | SQLite |
| 엔진 데이터셋 | NASA C-MAPSS FD001 파일 |
| 개발 환경 | Visual Studio Code / 터미널 |

## 7. 프로젝트 구조

```text
1102646006/
├── README.md
├── docs/
│   ├── architecture.md
│   ├── build.md
│   ├── features.md
│   ├── references.md
│   ├── run.md
│   └── images/
└── src/
    ├── .env.example
    ├── requirements.txt
    └── factory_agent/
        ├── agent.py
        ├── prompts.py
        ├── data/
        │   ├── RUL_FD001.txt
        │   └── test_FD001.txt
        ├── memory/
        │   ├── industrial_memory.db
        │   └── memory_manager.py
        ├── safety/
        │   ├── approval_manager.py
        │   ├── safety_monitor.py
        │   ├── safety_rules.py
        │   └── temperature_monitor.py
        ├── tools/
        │   ├── check_temperature.py
        │   ├── get_data.py
        │   ├── maintanance.py
        │   ├── manage_approvals.py
        │   ├── predict_rul.py
        │   ├── safe_stop_engine.py
        │   └── stop_engine.py
        └── verification/
            └── decision_verifier.py
```

위 구조는 문서화를 위해 확인한 주요 파일을 나타냅니다. 저장소에는 다른 지원 파일도 포함될 수 있습니다.

## 8. 설치 및 실행 방법

아래 명령어는 Windows PowerShell 환경을 기준으로 합니다. 터미널은 `students\1102646006` 프로젝트 폴더에서 실행해야 합니다.

### 사전 요구 사항

- Python 설치
- Google AI Studio API Key
- Git
- Visual Studio Code (권장)

### 1단계: 프로젝트 폴더로 이동

```powershell
cd students\1102646006
```

### 2단계: 가상 환경 생성

```powershell
python -m venv .venv
```

### 3단계: 가상 환경 활성화

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4단계: 필요한 패키지 설치

```powershell
pip install -r src\requirements.txt
```

### 5단계: 환경 변수 설정

`src/.env.example` 파일을 참고하여 `src/.env` 파일을 생성하고 Google AI Studio API Key를 설정합니다.

```env
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_google_api_key_here
```

실제 API Key가 포함된 `.env` 파일은 GitHub에 업로드하지 마십시오.

### 6단계: 프로젝트 실행

프로젝트의 실행 스크립트 또는 ADK 실행 명령을 사용합니다. 실행 환경과 작업 디렉터리에 따라 명령어가 달라질 수 있으므로 `execution_files/README.md`의 안내를 따르십시오.

## 9. 사용 예시

다음은 시스템에 입력할 수 있는 요청의 예시입니다.

- Show the latest sensor data for engine 5.
- What is the remaining useful life of engine 5?
- Check the temperature condition of engine 5.
- What maintenance action is recommended for engine 5?
- Estimate the maintenance cost for engine 5.
- Show the maintenance history of engine 5.
- Request shutdown for engine 5.
- Show pending shutdown approvals.

엔진 정지 요청은 승인 절차를 거쳐야 합니다.

## 10. 구현 결과

프로젝트 구현 및 테스트 과정에서 다음 기능을 확인했습니다.

- 루트 에이전트와 전문 에이전트 간 작업 위임
- 엔진 센서 데이터 조회
- 제공된 데이터 파일을 이용한 RUL 조회
- z-score 기반 온도 이상 확인
- 규칙 기반 유지보수 추천
- SQLite 기반 운영 기록 저장
- 엔진 정지 승인 요청 및 승인 상태 관리
- 보호된 시뮬레이션 엔진 정지 및 실행 결과 검증

이 결과는 개발 환경에서 수행한 프로토타입 테스트를 기반으로 합니다. 실제 산업 설비에서의 성능이나 안전성을 의미하지 않습니다.

### 화면 캡처

프로젝트 실행 화면과 결과 이미지는 저장소의 문서 및 이미지 폴더에서 확인할 수 있습니다.

## 11. 평가 및 시연

### 프로젝트 시연 영상

[Talk to Your Factory - Project Demonstration](https://youtu.be/y9WGps_YCHI)

시연 영상에서는 자연어 요청, 멀티 에이전트 작업 위임, 엔진 데이터 조회 및 안전 승인 워크플로를 확인할 수 있습니다.

## 12. 제한 사항 및 향후 개선 방향

### 현재 제한 사항

- 본 프로젝트는 실제 산업 장비가 아닌 시뮬레이션 데이터를 사용합니다.
- RUL 값은 학습된 예측 모델이 아닌 제공된 데이터 파일에서 조회합니다.
- 온도 이상 감지의 기준 통계값은 잠정적이며 산업 현장에서 검증되지 않았습니다.
- 유지보수 비용, 인력 및 일정은 규칙 기반 추정치입니다.
- 엔진 정지 및 검증은 소프트웨어 시뮬레이션 수준에서 수행됩니다.
- 현재 승인 워크플로는 산업용 인증 및 접근 제어 시스템을 대체하지 않습니다.

### 향후 개선 방향

- 실제 산업용 센서 데이터와의 통합
- 더 많은 엔진 데이터 및 운영 조건 지원
- 머신러닝 기반 RUL 예측 모델 개발
- 온도 이상 탐지 기준의 검증 및 개선
- 유지보수 계획의 현실성 향상
- 사용자 인증 및 역할 기반 접근 제어 추가
- 실제 피드백을 활용한 실행 결과 검증 강화

## 13. 참고 자료

- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/
- NASA Prognostics Center of Excellence: https://www.nasa.gov/intelligent-systems-division/
- NASA C-MAPSS Dataset: https://data.nasa.gov/

## 제출 자료

- 프로젝트 소스 코드
- 프로젝트 문서
- 실행 및 환경 설정 파일
- 최종 발표 자료
- 프로젝트 시연 영상

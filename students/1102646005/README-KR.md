# 다중 에이전트 공 혼합 최적화 디지털 트윈
(Multi-Agent Ball Mixing Optimization Digital Twin)

> 한 줄 요약: 전문화된 에이전트 역할, 시뮬레이션 피드백, 실험 메모리, 안전성 검증 및 사용자 피드백을 통해 공 혼합을 최적화하는 에이전틱 AI 디지털 트윈 시스템입니다.

- **학생 ID**: 1102646005
- **GitHub ID**: [@wajeehariaz5](https://github.com/wajeehariaz5)
- **이름**: Wajeeha Riaz

## 개요 (Overview)

- **문제 정의**: 가벼운 공, 보통 무게의 공, 무거운 공을 균일하게 혼합하려면 고정된 흔들기 전략이나 무작위 흔들기만으로는 충분하지 않습니다. 시스템은 현재 공의 배치를 관찰하고, 적절한 동작을 선택하며, 시뮬레이션 결과를 평가하고, 이전 실험 정보를 활용하여 의사결정을 수행해야 합니다.

- **에이전틱 AI 동작 (Agentic Behavior)**:
  - **사용자 지시 이해 (Instruction Understanding)**: 자연어 요청을 해석하고 시뮬레이션 설정값을 추출합니다.
  - **메모리 검색 (Memory Retrieval)**: SQLite에 저장된 이전 실험 기록과 학습 내용을 검색합니다.
  - **상태 관찰 (Observation)**: 현재 시뮬레이션 상태와 혼합 관련 지표를 분석합니다.
  - **계획 및 의사결정 (Planning and Decision-Making)**: 관찰 결과와 활용 가능한 실험 정보를 바탕으로 적절한 흔들기 동작을 선택합니다.
  - **도구 실행 (Tool Execution)**: Python 시뮬레이션 함수를 사용하여 흔들기 동작을 실행하고 공의 분포 변화를 확인합니다.
  - **안전성 검증 (Safety Validation)**: 평가 전에 후보 상태와 시뮬레이션 제약 조건을 검사합니다.
  - **결과 평가 (Evaluation)**: 최적화 목적 함수를 사용하여 후보 결과를 비교하고 개선된 결과를 수용합니다.
  - **사용자 참여 피드백 (Human-in-the-Loop Feedback)**: "Use 2 shakes" 또는 "Avoid 3 shakes"와 같은 사용자 지시를 통해 최적화 과정에 영향을 줄 수 있습니다.
  - **결과 요약 (Summarization)**: 최적화 결과, 점수 변화 및 실험 정보를 사용자에게 제공합니다.

- **기존 방식 대비 개선점 (Why It Is Better)**:
  - **무작위 흔들기 방식 대비**: 시뮬레이션 관찰 결과와 계획을 기반으로 동작을 결정합니다.
  - **고정된 전략 대비**: 시뮬레이션 피드백을 사용하여 후보 동작의 결과를 평가합니다.
  - **메모리가 없는 최적화 방식 대비**: 지속적으로 저장되는 실험 메모리를 통해 이전 실험에서 얻은 정보를 이후 실행에 활용할 수 있습니다.
  - **완전 자율 최적화 방식 대비**: 사용자가 피드백을 제공하여 의사결정에 직접 참여할 수 있습니다.

## 시스템 아키텍처 (Architecture)

- **LLM / 프레임워크**: Google Gemini와 Google Agent Development Kit(ADK)을 연동합니다. Python은 시뮬레이션 및 최적화 로직을 구현합니다.
- **에이전트 설계**: 각 역할에 특화된 다중 에이전트 워크플로를 사용합니다.

| 에이전트 / 구성 요소 | 주요 역할 |
|---|---|
| Instruction Agent | 자연어 지시를 이해하고 시뮬레이션 설정값을 추출합니다. |
| Memory | 이전 실험을 검색하고 새로운 경험을 저장합니다. |
| Observation | 시뮬레이션 상태와 혼합 지표를 분석합니다. |
| Planning | 다음 흔들기 동작을 선택합니다. |
| Safety | 후보 상태와 시뮬레이션 제약 조건을 검증합니다. |
| Evaluation | 후보 결과가 목적 함수를 개선하는지 판단합니다. |
| Human Feedback | 사용자의 지시를 반영하여 최적화 의사결정을 조정합니다. |
| Summarization Agent | 최적화 결과를 요약합니다. |

- **시뮬레이션 환경**: 10 × 10 크기의 컨테이너와 세 가지 공 유형을 사용합니다.
  - 가벼운 공 (Light): ID 1
  - 보통 무게의 공 (Normal): ID 2
  - 무거운 공 (Heavy): ID 3

  위 숫자는 공의 종류를 구분하기 위한 ID이며, 실제 무게 단위인 kg을 의미하지 않습니다.

- **사용 가능한 동작 (Available Actions)**: 최적화 과정에서는 일반적으로 1회, 2회, 3회 흔들기를 후보 동작으로 고려합니다. 수동 시뮬레이션 인터페이스에서는 최대 4회까지 흔들 수 있습니다.
- **도구 / 외부 API / MCP 서버**:
  - Google Gemini API: LLM 연동
  - Google ADK: 에이전트 개발 및 관리
  - Python 시뮬레이션 함수: 흔들기 동작 실행
  - Flask 및 Flask-SocketIO: 웹 인터페이스와 실시간 통신
- **메모리 / RAG**: SQLite에 실험 기록, 후보 동작 결과 및 학습 내용을 저장하며, 이후 계획 수립에 필요한 정보를 검색할 수 있습니다.
- **평가 목적 함수 (Evaluation Objective)**:

  `Objective = 0.7 × Mixing Score + 0.3 × Spatial Uniformity`

  Spatial Uniformity는 컨테이너의 여러 영역에 공이 얼마나 균일하게 분포되어 있는지를 측정합니다.

### 시스템 아키텍처 다이어그램

![System Architecture](docs/images/architecture.png)

## 에이전틱 AI 워크플로 (Agentic AI Workflow)

시스템은 폐쇄 루프(Closed-Loop) 방식의 에이전틱 AI 워크플로를 따릅니다. 먼저 디지털 트윈의 상태를 관찰하고, SQLite에서 이전 학습 내용을 검색한 다음, 사용 가능한 경우 Gemini를 활용하여 동작을 계획합니다. 이후 안전성 검증을 수행하고 흔들기 동작을 실행한 뒤 결과를 평가합니다.

각 실험 결과는 메모리에 저장되어 이후 반복 과정에서 이전 경험을 활용할 수 있도록 합니다. 더 이상 유용한 동작이 없을 때까지 이 과정을 반복하며, 최종적으로 가장 좋은 결과를 사용자에게 제공합니다.

![Agentic AI Workflow](docs/images/agentic_workflow.png)

### 애플리케이션 화면 (Application Screenshot)

아래 화면은 Multi-Agent Ball Mixing Optimization Digital Twin의 메인 인터페이스입니다. 사용자는 자연어 지시를 입력하고 시뮬레이션 및 최적화 진행 상황을 확인할 수 있습니다.

![Application Screenshot](docs/images/project.png)

*다중 에이전트 공 혼합 최적화 디지털 트윈의 메인 인터페이스입니다.*

## 실행 방법 (How to Run)

### 1. 저장소 복제 (Clone the Repository)

```bash
git clone https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2.git
cd Agentic_AI-Projects_2026_2
```

### 2. 소스 코드 디렉터리로 이동

```bash
cd students/1102646005/src
```

### 3. 가상환경 생성 및 활성화

```bash
python -m venv .venv
```

**Linux / macOS / WSL:**

```bash
source .venv/bin/activate
```

**Windows:**

```bash
.venv\Scripts\activate
```

### 4. 필요한 패키지 설치

```bash
pip install -r requirements.txt
```

### 5. 환경 변수 설정

`.env.example` 파일을 `.env` 파일로 복사한 후 본인의 API 키를 입력합니다.

```bash
cp .env.example .env
```

`.env` 파일에 다음 값을 설정합니다.

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
FLASK_SECRET_KEY=your_secret_key
ADK_SESSION_DB=data/adk_sessions.db
EXA_API_KEY=
```

실제 `.env` 파일이나 API 키를 GitHub에 업로드하지 마세요.

### 6. 애플리케이션 실행

```bash
python app.py
```

웹 브라우저에서 아래 주소로 접속합니다.

[http://127.0.0.1:5000](http://127.0.0.1:5000)

## 환경 변수 (Environment Variables)

| 환경 변수 | 설명 |
|---|---|
| `LLM_PROVIDER` | 사용할 LLM 제공자를 선택합니다. |
| `GOOGLE_API_KEY` | Google Gemini API 키입니다. |
| `GEMINI_MODEL` | 애플리케이션에서 사용하는 Gemini 모델입니다. |
| `FLASK_SECRET_KEY` | Flask 세션을 위한 비밀 키입니다. |
| `ADK_SESSION_DB` | ADK 세션 정보를 저장하는 SQLite 데이터베이스 경로입니다. |
| `EXA_API_KEY` | 해당 기능을 사용하는 경우 필요한 선택적 Exa API 키입니다. |

## 데모 (Demo)

- **시연 영상 (Google Drive)**: [시연 영상 보기](https://drive.google.com/file/d/1p_ODf5Wf06mlAaJ029-Oo4QGa-OPKwr-/view?usp=sharing)
- **애플리케이션 스크린샷**: [화면 보기](docs/images/project.png)
- **소스 코드**: [GitHub 프로젝트 폴더 보기](https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2/tree/main/students/1102646005)
- **발표 자료**: [PPTX 및 PDF 폴더 보기](presentation/)

### 실행 예시 (입력 → 출력)

**입력 (Input):**

`Optimize the mixing of 2 light, 3 normal, and 5 heavy rows.`

**출력 (Output):**

시스템은 사용자의 요청을 해석하고 디지털 트윈을 초기화합니다. 이후 관련 실험 메모리를 검색하고 공의 현재 분포를 관찰합니다. 다음으로 흔들기 동작을 계획하고, 후보 상태를 검증한 뒤 통합 목적 함수를 사용하여 개선 여부를 평가합니다.

### 애플리케이션 실행 과정 (Application Walkthrough)

1. **사용자 지시 (User Instruction)**: 원하는 공의 배치를 설명하는 자연어 요청을 입력합니다.
2. **지시 이해 (Instruction Understanding)**: 필요한 시뮬레이션 매개변수를 추출합니다.
3. **시뮬레이션 (Simulation)**: 요청된 공의 배치에 따라 디지털 트윈을 초기화합니다.
4. **메모리 검색 (Memory Retrieval)**: 이전 실험에서 얻은 학습 내용과 유사한 실행 기록을 검색합니다.
5. **관찰 및 계획 (Observation and Planning)**: 현재 상태를 분석하고 흔들기 동작을 선택합니다.
6. **안전성 및 평가 (Safety and Evaluation)**: 후보 상태를 검증하고 결과를 평가한 후 개선된 결과를 수용합니다.
7. **사용자 피드백 (Human Feedback)**: 이후 최적화 의사결정에 사용자 지시를 반영합니다.
8. **결과 요약 (Summarization)**: 최적화 결과와 실험 정보를 사용자에게 표시합니다.

## 결과 및 평가 (Results and Evaluation)

시스템은 다음 지표를 사용하여 공의 혼합 품질을 평가합니다.

| 평가 지표 | 목적 |
|---|---|
| Mixing Score | 공이 얼마나 잘 혼합되었는지 측정합니다. |
| Spatial Uniformity | 컨테이너 영역별 공의 분포가 얼마나 균일한지 측정합니다. |
| Objective Score | Mixing Score와 Spatial Uniformity를 결합한 점수입니다. |
| Accepted Rounds | Evaluation 단계에서 수용된 개선 후보의 수를 계산합니다. |
| Rejected Rounds | Evaluation 단계에서 거부된 후보 결과의 수를 계산합니다. |
| Evaluations | 최적화 과정에서 수행된 시뮬레이션 평가 횟수를 계산합니다. |

- **메모리 평가 (Memory Evaluation)**: 이전 실험 기록과 학습 내용을 검색하여 계획 수립에 활용할 수 있습니다.
- **안전성 평가 (Safety Evaluation)**: 후보 시뮬레이션 상태가 검증 제약 조건을 만족하는지 확인합니다.
- **사용자 피드백 평가 (Human Feedback Evaluation)**: 사용자 지시를 통해 이후 최적화 의사결정에 영향을 줄 수 있습니다.
- **종합 평가 (Overall Evaluation)**: 시뮬레이션 제약 조건과 공의 개수를 유지하면서 통합 점수를 개선하는 것을 목표로 합니다.

### 한계점 (Limitations)

- 결과는 초기 공의 배치와 시뮬레이션 조건에 따라 달라질 수 있습니다.
- Gemini API의 사용 가능 여부와 할당량에 따라 LLM 기반 기능이 영향을 받을 수 있습니다.
- 영구 저장소가 설정되지 않은 경우 호스팅 재시작이나 재배포 이후 SQLite 데이터가 유지되지 않을 수 있습니다.
- 본 프로젝트는 시뮬레이션 기반 디지털 트윈을 구현한 것으로, 실제 산업용 혼합 장비와 연결되어 있지 않습니다.
- 사용 가능한 동작과 최적화 전략은 현재 구현된 시뮬레이션 로직으로 제한됩니다.

## 제출 파일 (Deliverables)

| 항목 | 위치 |
|---|---|
| 소스 코드 | [`src/` 폴더](src/) |
| 발표 자료 (PPTX, PDF) | [`presentation/` 폴더](presentation/) |
| 문서 (기능, 아키텍처, 빌드, 실행, 참고 문헌) | [`docs/` 폴더](docs/) |
| 실행 파일 | [`execution_files/` 폴더](execution_files/) |
| 기타 파일 (압축 파일 등) | [`others/` 폴더](others/) |
| 애플리케이션 스크린샷 | [`docs/images/` 폴더](docs/images/) |

### 주요 프로젝트 문서 (Important Project Files)

- [영문 README](README-EN.md)
- [국문 README](README-KR.md)
- [아키텍처 문서](docs/architecture.md)
- [프로젝트 상세 문서](docs/documentation.md)
- [빌드 안내](docs/build.md)
- [주요 기능](docs/features.md)
- [실행 안내](docs/run.md)
- [참고 문헌](docs/references.md)

## 참고 문헌 (References)

1. Xia, Y., Dittler, D., Jazdi, N., Chen, H., and Weyrich, M. (2024). *LLM Experiments with Simulation: Large Language Model Multi-Agent System for Simulation Model Parametrization in Digital Twins.*

   - [연구 논문 (arXiv)](https://arxiv.org/abs/2405.18092)
   - [원본 연구 구현 코드 (GitHub)](https://github.com/YuchenXia/LLMDrivenSimulation)
   
## 테스트 결과 (업데이트)

현재 코드 형식에 맞게 테스트 데이터를 수정한 후, 총 3개의 단위 테스트가 모두 성공적으로 통과했습니다.

![단위 테스트 결과](docs/images/test_results.png)
# 다중 에이전트 기반 볼 믹싱 최적화 디지털 트윈

> 여러 AI 에이전트, 시뮬레이션 도구, 영구 메모리 및 사용자 피드백을 활용하여 디지털 트윈 환경에서 볼 믹싱을 최적화하는 Agentic AI 시스템입니다.

- **학번:** 1102646005
- **GitHub ID:** @wajeehariaz5
- **이름:** Wajeeha Riaz

##  개요 (Overview)

본 프로젝트는 디지털 트윈 환경에서 서로 다른 무게의 볼을 균일하게 혼합하기 위한 다중 에이전트 기반 최적화 시스템입니다.

사용자는 자연어로 원하는 볼의 구성과 시뮬레이션 조건을 입력할 수 있습니다. 시스템은 입력을 해석하고, 현재 시뮬레이션 상태를 관찰하며, 최적화 작업을 계획하고 실행합니다. 실행 결과는 평가 에이전트에 의해 검증되며, 이전 실험에서 얻은 지식은 메모리에 저장되어 이후 의사결정에 활용됩니다.

본 시스템은 단순한 대화형 챗봇이 아니라 다음과 같은 Agentic AI 작업 흐름을 구현합니다.

**관찰 → 추론 → 계획 → 실행 → 평가 → 반복**

기존의 단순 챗봇과 달리 시뮬레이션 도구를 직접 실행하고, 결과를 평가하며, 메모리와 사용자 피드백을 바탕으로 다음 행동을 조정할 수 있습니다.

##  시스템 아키텍처 (Architecture)

### LLM 및 프레임워크
- Google Gemini
- Google Agent Development Kit (ADK)
- Gemini 사용이 불가능한 경우를 위한 로컬 대체 처리 방식

### 에이전트 구성
- **Instruction Agent:** 사용자의 자연어 입력을 해석합니다.
- **Memory Agent:** 이전 실험 기록과 학습된 내용을 검색합니다.
- **Observation Agent:** 현재 시뮬레이션 상태와 결과를 분석합니다.
- **Planning Agent:** 다음 최적화 작업과 흔들기 횟수를 결정합니다.
- **Safety Agent:** 시뮬레이션 데이터와 실행 작업의 유효성을 검증합니다.
- **Evaluation Agent:** 실행 결과가 기존 결과보다 개선되었는지 평가합니다.
- **Summarization Agent:** 실험 결과와 진행 상황을 요약합니다.

### 도구 (Tools)
- Python 기반 볼 믹싱 시뮬레이션
- NumPy를 활용한 수치 연산
- Flask 및 Flask-SocketIO 기반 웹 인터페이스
- Google Gemini 및 ADK를 활용한 AI 처리

### 메모리 (Memory)
- SQLite 기반 영구 실험 메모리
- 이전 실험 결과 및 학습된 교훈 저장
- 유사한 과거 실험을 검색하여 계획 수립에 활용

자세한 내용은 [시스템 아키텍처 문서](docs/architecture.md)를 참고하세요.

##  실행 방법 (How to Run)

### 1. 프로젝트 디렉터리로 이동

```bash
cd src
```

### 2. 가상 환경 생성 및 활성화

```bash
python -m venv .venv
source .venv/bin/activate
```

Windows 환경에서는 다음 명령어를 사용합니다.

```bash
.venv\Scripts\activate
```

### 3. 필요한 패키지 설치

```bash
pip install -r requirements.txt
```

### 4. 환경 변수 파일 생성

```bash
cp .env.example .env
```

`.env` 파일에 본인의 Google API 키를 입력합니다.

### 5. 애플리케이션 실행

```bash
python app.py
```

브라우저에서 다음 주소를 엽니다.

```text
http://127.0.0.1:5000
```

### 환경 변수 (Environment Variables)

| 변수 | 설명 |
|---|---|
| `LLM_PROVIDER` | 사용할 LLM 제공자 |
| `GOOGLE_API_KEY` | Google Gemini API 키 |
| `GEMINI_MODEL` | 사용할 Gemini 모델 |
| `FLASK_SECRET_KEY` | Flask 애플리케이션 보안 키 |
| `ADK_SESSION_DB` | ADK 세션 데이터베이스 경로 |
| `EXA_API_KEY` | 선택 사항인 Exa API 키 |

실제 API 키와 비밀 정보는 `.env` 파일에만 저장해야 합니다. `.env` 파일은 GitHub에 업로드하지 마세요.

## 🎥 데모 (Demo)

현재 별도의 데모 영상은 제공하지 않습니다. 프로젝트 실행 후 웹 인터페이스에서 직접 시뮬레이션을 진행할 수 있습니다.

**예시 입력:**

- 가벼운 볼: 2개
- 보통 무게의 볼: 4개
- 무거운 볼: 4개

시스템은 입력된 볼 구성을 바탕으로 시뮬레이션을 초기화하고, 에이전트의 계획에 따라 볼을 혼합합니다. 각 실행 결과는 평가되며, 개선된 상태가 다음 단계에 반영됩니다.

##  실험 결과 및 평가 (Results & Evaluation)

### 최적화 목표

본 프로젝트는 혼합 품질과 공간적 균일성을 함께 고려합니다.

최종 목적 함수는 다음과 같습니다.

\[
O = 0.7M + 0.3U
\]

- **M (Mixing Score):** 인접한 볼 사이의 다양성을 기반으로 혼합 정도를 측정합니다.
- **U (Uniformity):** 시뮬레이션 영역별 볼 분포의 균일성을 측정합니다.
- **O (Objective Score):** 혼합 점수와 공간적 균일성을 결합한 최종 최적화 점수입니다.

### 주요 구현 및 평가 항목

- **에이전트 기반 계획:** 현재 상태를 관찰하고 다음 실행 작업을 결정합니다.
- **영구 메모리:** 이전 실험 결과와 학습된 교훈을 이후 계획에 활용합니다.
- **안전성 검증:** 잘못된 데이터, 유효하지 않은 값 및 볼의 개수 등을 검증합니다.
- **결과 평가:** 새로운 시뮬레이션 결과가 기존 결과보다 개선되었는지 확인합니다.
- **사용자 피드백:** 사용자가 제안한 작업을 계획에 반영하며, 안전성 및 결과 평가 절차를 유지합니다.

### 한계점

- 본 프로젝트는 실제 산업 장비가 아닌 시뮬레이션 환경에서 검증되었습니다.
- 최적화 결과는 시뮬레이션 조건과 평가 목적 함수에 영향을 받습니다.
- AI 기반 처리 성능은 LLM의 응답 가능 여부와 품질에 영향을 받을 수 있습니다.
- Gemini를 사용할 수 없는 경우 로컬 대체 처리 방식이 사용됩니다.

##  제출 파일 (Deliverables)

| 디렉터리 / 파일 | 설명 |
|---|---|
| `src/` | 애플리케이션 소스 코드, 시뮬레이션 및 에이전트 구현 |
| `presentation/` | 최종 발표 자료 (PPTX 및 PDF) |
| `docs/` | 시스템 아키텍처, 기능 및 실행 관련 문서 |
| `execution_files/` | 실행 관련 파일 (해당하는 경우) |
| `others/` | 기타 참고 자료 (해당하는 경우) |

##  참고 문헌 (References)

1. Xia, Y., Dittler, D., Jazdi, N., Chen, H., & Weyrich, M. (2024). *LLM Experiments with Simulation: Large Language Model Multi-Agent System for Simulation Model Parametrization in Digital Twins*. IEEE ETFA 2024. [arXiv:2405.18092](https://arxiv.org/abs/2405.18092)
2. [원본 연구 프로젝트 GitHub](https://github.com/YuchenXia/LLMDrivenSimulation)
3. [Google Agent Development Kit (ADK) 문서](https://google.github.io/adk-docs/)
4. [Google Gemini API 문서](https://ai.google.dev/gemini-api/docs)
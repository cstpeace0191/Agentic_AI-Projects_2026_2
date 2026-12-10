# Google ADK 기반 MASS: 3단계 멀티 에이전트 설계

> 한 줄 소개: MASS 논문의 세 단계(프롬프트 최적화, 토폴로지 설계, 워크플로 수준 프롬프트 최적화)를 Google ADK로 재구현한 인터랙티브 데모로, 고객 피드백을 우선순위가 매겨진 제품 개선 브리프로 바꿉니다.

- **학번**: 1102642012
- **GitHub ID**: Thanhdatms
- **이름**: Dang Thanh Dat

## 📌 프로젝트 개요

- **문제 정의**: 멀티 에이전트 시스템은 좋은 프롬프트와 좋은 토폴로지가 모두 필요하며 둘은 서로 영향을 줍니다. 수작업 탐색은 느립니다.
- **에이전트의 역할**: Proposer가 프롬프트를 다시 쓰고, Judge가 결과를 채점하며, 수락/거절을 반복합니다. 에이전트는 순차·병렬·토론·반성 워크플로로 조합되고, Python 도구 에이전트가 검증 가능한 근거를 제공합니다. 각 설계는 실제 ADK 에이전트 트리입니다.
- **차별점**: 단일 프롬프트(데모 시나리오 0.44)에서 프롬프트 최적화(0.72), 에이전트 선택(0.90), 워크플로 내 프롬프트 조정(0.93)으로 단계별 개선을 측정하여 보여 줍니다(Mock 실행 기준).

## 🏗️ 시스템 구조

- 사용한 LLM / 프레임워크: **Google ADK**, 실제 LLM은 **OpenCode Go**(`deepseek-v4.1-flash`) 또는 **Gemini API**, 무료 데모용 오프라인 **Mock** 모델.
- 에이전트 구성: 멀티 에이전트. Summarizer, Predictor(1개 또는 3개 병렬), Critic+Refiner, Debator, Aggregator, 최적화용 Proposer와 Judge.
- 사용한 도구(Tools) / 외부 API / MCP 서버: Python 피드백 분석 도구(`ToolAgent`), OpenCode Go / Gemini HTTP API. MCP 서버 없음.
- 메모리 / RAG 구성: RAG 없음. 결과와 프롬프트 버전은 `src/demo/.state/*.json`에 저장.

![architecture](docs/images/stage2.png)

자세한 구조도는 [`docs/architecture.md`](docs/architecture.md)를 참고하세요.

## ⚙️ 실행 방법

```bash
cd src
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # Mock 모드는 생략 가능. 한 공급자의 키만 입력 (.env 는 절대 커밋 금지)
uvicorn demo.server:app --port 8000
```

http://localhost:8000 을 여세요(또는 `sh execution_files/run.sh`). 자세한 내용은 [`docs/run.md`](docs/run.md).

| 환경 변수 | 설명 |
|---|---|
| `PROVIDER` | `opencode` 또는 `gemini` (라이브 모드) |
| `OPENCODE_API_KEY` | OpenCode Go 키 |
| `OPENCODE_MODEL` | 모델 ID (기본 `deepseek-v4.1-flash`) |
| `GOOGLE_API_KEY` | Gemini 키 |
| `MODEL` | Gemini 모델 ID |

## 🎬 데모

- 데모 영상: (추가 예정)
- 실행 예시 (입력 → 출력): 입력은 고객 피드백 14줄. 탭 1에서 Predictor 프롬프트 개선(0.44 → 0.72, 제안 1건 거절), 탭 2에서 워크플로 비교 후 *Tools → Predict → Reflect* 선택(0.90), 탭 3에서 refiner 프롬프트 조정(0.90 → 0.93). 스크린샷은 [`docs/features.md`](docs/features.md).

## 📊 결과 및 평가

- 평가: LLM 심판이 8개 정답 이슈를 채점(커버리지 60%, 우선순위 20%, 구체성 20%). 저장된 Mock 실행은 메커니즘을 보여 주는 시뮬레이션이며 실험적 증거가 아닙니다. 저장된 실제 실행(OpenCode Go)은 기준 0.64, 제안 1건 거절(0.345).
- 한계: 시나리오 1개, 검증 항목 1개, 설계당 1회 실행(잡음 큼), MIPRO 대신 제안-선택 방식, UI의 2단계는 사람이 안내. 오프라인 단위 테스트 8개 통과.

## 📂 제출물

| 항목 | 위치 |
|---|---|
| 소스 코드 | [`src/`](src/) |
| 발표 자료 (PPTX, PDF) | [`presentation/`](presentation/) |
| 문서 (기능, SW 구조, 컴파일·실행 방법, 참고 문헌) | [`docs/`](docs/) |
| 실행 파일 | [`execution_files/`](execution_files/) |
| 기타 파일 (압축 파일 등) | [`others/`](others/) |

## 📚 참고 자료

- Zhou et al., *Multi-Agent Design: Optimizing Agents with Better Prompts and Topologies*, arXiv:2502.02533 (ICLR 2026).
- Google ADK, Gemini API, OpenCode Go. 라이선스와 사용한 AI 도구는 [`docs/references.md`](docs/references.md).

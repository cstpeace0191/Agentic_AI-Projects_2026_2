# MASPO-lite

> 한 줄 소개: 어려운 수학 서술형 문제를 푸는 Google ADK 멀티 에이전트 시스템과, MASPO(ICML 2026, arXiv:2605.06623) 논문을 축소 재구현해 파이프라인 전체의 정확도가 높아지도록 모든 에이전트의 프롬프트를 자동으로 다시 쓰는 최적화기로 구성된 프로젝트입니다.

- **학번**: 1102642009
- **GitHub ID**: @JohnnysGithubAccount
- **이름**: LE THANH TAI

## 📌 프로젝트 개요

- **문제 정의**: 멀티 에이전트 LLM 시스템은 보통 각 에이전트의 프롬프트를 따로따로 튜닝해서 만들지만, 이는 개별 에이전트는 최적화되더라도 파이프라인 전체 성능은 오히려 해칠 수 있습니다. 이 프로젝트는 5개 에이전트로 구성된 파이프라인으로 어려운 다단계 수학 서술형 문제를 풀고, 개별 에이전트가 아니라 시스템 전체의 정확도가 높아지도록 모든 에이전트의 프롬프트를 자동으로, 공동으로(jointly) 최적화합니다.
- **에이전트의 역할**: 문제 분석기(Problem Analyzer) 에이전트가 사람의 개입 없이 스스로 질문을 분해합니다 (목표, 주어진 값, 숨겨진 함정, 핵심 관계). 그 다음 3개의 전문가 에이전트가 분석기의 출력만을 근거로 서로 다른 방법(대수 / 산술 / 검증)으로 병렬적으로 독립적인 풀이를 스스로 결정합니다. 집계기(Aggregator) 에이전트는 세 개의 독립적인 풀이를 비교하고, 스스로 불일치를 해소해 최종 답을 결정합니다. 이와 별도로 MASPO-lite 최적화기(LLM 심사자 + LLM 후보 생성기)는 사람의 개입 없이 각 에이전트의 출력을 스스로 평가하고, 자체적으로 학습 신호(불일치 사례)를 채굴하며, 진화적 빔 탐색 루프 전체에 걸쳐 모든 에이전트의 프롬프트를 자율적으로 다시 씁니다.
- **차별점**: 단순 챗봇이나 단일 LLM 호출은 이런 어려운 다단계 문제에서 스스로의 추론 오류를 잡아낼 방법이 없습니다. 이 시스템은 답을 내기 전에 독립적으로 추론된 3개의 풀이를 서로 교차 검증합니다. 그리고 사람이 직접 튜닝한 멀티 에이전트 프롬프트 세트와 달리, 프롬프트 자체가 개별 에이전트 휴리스틱이 아니라 파이프라인의 엔드투엔드 정확도를 기준으로 자동 최적화되며, 한 에이전트의 출력이 다음 에이전트에 미치는 영향을 명시적으로 고려하는 보상 함수를 사용합니다.

## 🏗️ 시스템 구조

- 사용한 LLM / 프레임워크: Google Gemini (`gemini-3.5-flash-lite`)를 Google Agent Development Kit (ADK)를 통해 MAS에 사용하고, MASPO-lite 최적화기의 심사/후보 생성 호출에는 `google-genai`를 통해 직접 사용합니다.
- 에이전트 구성: 멀티 에이전트, 5개의 실제 ADK `Agent` 노드를 `SequentialAgent([분석기, ParallelAgent([전문가 3개]), 집계기])`로 구성 -- MASPO 논문의 계층형(Hierarchical) MAS 베이스라인(부록 D)입니다. 문제 분석기 → 3개의 병렬 전문가(대수 / 산술 / 검증) → 집계기.
- 사용한 도구(Tools) / 외부 API / MCP 서버: Google Gemini API (`google-genai`) 외 별도의 외부 도구/MCP 서버는 사용하지 않는, 순수 추론 파이프라인입니다.
- 메모리 / RAG 구성: 없음 -- 각 실행은 상태를 유지하지 않으며(stateless), 에이전트 간 컨텍스트 전달은 영속적인 메모리 저장소가 아니라 ADK의 세션 상태 템플릿 기능(각 에이전트의 출력이 이후 에이전트의 프롬프트에 주입됨)을 통해 이루어집니다.

전체 다이어그램과 모듈별 설명: [`docs/architecture.md`](docs/architecture.md).

## ⚙️ 실행 방법

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # .env 에 본인 API 키 입력 (.env 는 절대 커밋 금지)
python main.py solve "What is 17 * 24?"
```

| 환경 변수 | 설명 |
|---|---|
| `GOOGLE_API_KEY` | https://aistudio.google.com/apikey 에서 발급받은 Gemini API 키 |
| `GOOGLE_GENAI_USE_VERTEXAI` | Vertex AI가 아닌 Gemini API를 직접 사용하려면 `FALSE` |
| `MAS_MODEL` | 모든 MAS 에이전트와 최적화기가 사용하는 Gemini 모델 id (기본값: `gemini-3.5-flash-lite`) |

그 외 명령어: `python main.py eval` (20개 문제 풀에 대한 정확도 평가), `python main.py optimize` (MASPO-lite 프롬프트 최적화 실행), `python -m uvicorn webapp.server:app --reload --port 8000` (실시간 웹 데모). 자세한 내용: [`docs/build.md`](docs/build.md), [`docs/run.md`](docs/run.md).

## 🎬 데모

- 라이브 데모 (설치 불필요): https://maspo-demo.onrender.com/ (무료 티어 -- 일정 시간 미사용 후 첫 접속 시 30~50초 정도 걸릴 수 있습니다)
- 실행 예시 (입력 → 출력):
  ```
  > python main.py solve "What is 17 * 24?"
  [Problem Analyzer] 1. Objective: Compute the product of 17 and 24. ...
  [Algebra Specialist] ...
  [Arithmetic Specialist] ...
  [Sanity-Check Specialist] ...
  [Aggregator] ...
  Final answer: 408
  ```

## 📊 결과 및 평가

- **평가 방법**: `main.py eval`은 직접 검증한 20개 샘플 문제(`data/questions.json`) 전체를 파이프라인에 실행하고, (구두점 제거 후) 정답과 엄격한 문자열 비교를 수행해 문제별 OK/MISS와 최종 `Accuracy: X/20`을 출력합니다.
- **결과**: 베이스라인(내장 기본 프롬프트) 정확도는 `python main.py eval --defaults-only`로, 이후 `python main.py optimize` 실행 후 `python main.py eval`로 MASPO-lite 최적화 후 정확도를 확인하고 두 값을 비교하세요 -- 이것이 이 프로젝트가 보여주는 핵심 결과(공동 프롬프트 최적화가 엔드투엔드 정확도를 높인다는 것)입니다.
- **한계점**: 평가 지표가 LLM 심사 기반 보상이 아니라 엄격한 문자열 일치이므로, 수학적으로는 맞지만 표현 형식이 다른 답은 MISS로 처리될 수 있습니다 (최종 퍼센트뿐 아니라 문제별 줄도 반드시 확인할 것). 또한 최적화기는 Gemini 무료 티어의 일일 요청 할당량 내에서 동작하도록 빔 크기/라운드/에포크를 작게 기본값으로 설정했기 때문에, 논문 방법론의 전체 규모 재현이 아니라 축소("-lite") 재구현입니다.

## 📂 제출물

| 항목 | 위치 |
|---|---|
| 소스 코드 | [`src/`](src/) |
| 발표 자료 (PPTX, PDF) | [`presentation/`](presentation/) |
| 문서 (기능, SW 구조, 컴파일·실행 방법, 참고 문헌) | [`docs/`](docs/) |
| 실행 파일 | [`execution_files/`](execution_files/) |
| 기타 파일 (압축 파일 등) | [`others/`](others/) |

## 📚 참고 자료

- MASPO: *Joint Prompt Optimization for LLM-based Multi-Agent Systems*, ICML 2026, arXiv:2605.06623
- Google Agent Development Kit (ADK): https://google.github.io/adk-docs/
- 전체 참고 자료, 라이선스, AI 도구 사용 내역: [`docs/references.md`](docs/references.md)

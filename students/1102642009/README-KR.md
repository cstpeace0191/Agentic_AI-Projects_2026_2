# MASPO-lite

어려운 수학 서술형 문제를 푸는 Google ADK 멀티 에이전트 시스템과,
*Joint Prompt Optimization for LLM-based Multi-Agent Systems*
(ICML 2026, arXiv:2605.06623) 논문을 축소 재구현한 **MASPO-lite**
최적화기로 구성된 프로젝트입니다. MASPO-lite는 각 에이전트를 따로
따로가 아니라, 파이프라인 전체의 정확도가 높아지도록 모든 에이전트의
프롬프트를 자동으로 다시 작성합니다.

영문 요약은 [README-EN.md](README-EN.md)를 참고하세요.

**라이브 데모:** <https://maspo-demo.onrender.com/> (무료 티어 --
일정 시간 미사용 후 첫 접속 시 30~50초 정도 걸릴 수 있습니다)

## 개요

- **5개 에이전트로 구성된 계층형(Hierarchical) MAS** (MASPO 논문 부록
  D): 문제 분석기가 질문을 상세히 분해하면, 3개의 병렬 전문가(대수 /
  산술 / 검증)에게 전달되고, 집계기가 이를 종합해 최종 답을 산출합니다.
- **MASPO-lite 최적화기**: LLM 심사자가 각 에이전트의 출력을 평가하고,
  불일치 사례를 채굴한 뒤, 진화적 빔 탐색으로 전체 파이프라인의
  정확도를 높이는 방향으로 모든 에이전트의 프롬프트를 다시 씁니다.
- **직접 검증한 20개의 난이도 높은 샘플 문제**를 평가와 최적화 모두에
  사용합니다.
- **실시간 웹 데모** (FastAPI + Server-Sent Events): 모든 에이전트의
  출력을 실시간으로 스트리밍하고, 기본 프롬프트와 최적화된 프롬프트를
  비교할 수 있습니다.

전체 기능 목록은 [docs/features.md](docs/features.md), 아키텍처
설명은 [docs/architecture.md](docs/architecture.md)를 참고하세요.

## 빠른 시작

```powershell
cd src
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# .env 파일을 열어 https://aistudio.google.com/apikey 에서 발급받은 키를 입력

..\.venv\Scripts\python.exe main.py solve "What is 17 * 24?"
```

전체 설치/빌드/실행 방법과 문제 해결 가이드:
[docs/build.md](docs/build.md), [docs/run.md](docs/run.md).

## 폴더별 내용

| 폴더 | 내용 |
| --- | --- |
| `src/` | 전체 소스 코드: `main.py` (CLI), `mas/` (ADK 에이전트 파이프라인 + 범용 DAG 토폴로지 엔진), `maspo/` (MASPO-lite 최적화기), `webapp/` (FastAPI + SSE 웹 데모), `data/questions.json` (샘플 문제), `requirements.txt`, `.env.example` |
| `presentation/` | 발표 슬라이드 (`.pptx`, `.pdf`) |
| `docs/` | `features.md`, `architecture.md`, `build.md`, `run.md`, `references.md` |
| `execution_files/` | 해당 없음 -- 이 프로젝트는 소스 코드 + 호스팅된 웹 서비스 형태로 제공됩니다. [docs/build.md](docs/build.md) 참고 |
| `others/` | (사용하지 않음) |

배포 설정 파일(`Dockerfile`, `render.yaml`)은 Render가 저장소
루트에서 빌드하기 때문에 이 폴더들과 함께 루트에 위치합니다.

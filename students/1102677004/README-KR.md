# 논문 발표 준비 에이전트 (Google ADK)

> 한 줄 소개: 논문 PDF를 넣으면 발표 슬라이드(PPTX)와 슬라이드별 대본을 만들고, 단계마다 코드 규칙과 공통 검증 에이전트가 확인한 뒤에야 다음 단계로 넘어갑니다.

- **학번**: 1102677004
- **GitHub ID**: @junn0s
- **이름**: (선택)

[English README](README-EN.md)

## 📌 프로젝트 개요

- **문제 정의**: 논문 발표를 준비하려면 PDF를 읽고, 핵심을 고르고, 슬라이드를 짜고, 대본을 써야 합니다. LLM에 한 번에 시키면 앞에서 틀린 숫자나 잘못 잘린 그림이 그대로 마지막 슬라이드까지 갑니다.
- **에이전트의 역할**:
  - **역할이 나뉜 LLM 에이전트 5개**가 Google ADK `Workflow` 그래프 하나에서 일합니다: `designer`, `organizer`, `slide_planner`, `script_writer`, 공통 `verifier`.
  - **검증을 통과해야 다음 단계**: 4단계(추출 → 내용 정리 → 슬라이드 구성 → 대본) 모두 코드 규칙 검사와 검증 에이전트를 거칩니다. 실패하면 문제 목록을 그 단계에 돌려주고 다시 시킵니다(최대 2회).
  - **도구 사용**: `designer`는 ADK `SkillToolset`으로 스타일 스킬 5개의 목록을 보고 맞는 것 하나를 읽은 뒤 디자인을 고릅니다. 검증 에이전트가 잘못 잘린 그림의 올바른 위치를 돌려주면 코드가 다시 자릅니다.
  - **사람에게 묻기** (ADK `RequestInput`): 디자인 승인에서 한 번, 재시도 뒤에도 실패한 단계에서 한 번 실행을 멈추고 사람의 답을 받습니다.
- **차별점**:
  - *단순 챗봇과 비교*: 단계 결과를 매번 논문 원문과 대조하고, 요약 문장마다 근거 쪽을 남기며, 실패한 단계는 넘기지 않고 다시 합니다.
  - *규칙 기반 방법과 비교*: 셀 수 있는 것(쪽 수, 장 수, 단어 수, 원문에 없는 숫자)은 코드가, 읽고 판단해야 하는 것(뜻의 왜곡, 그림과 설명의 불일치)은 검증 에이전트가 맡습니다.
  - 발표 논문(arXiv 2412.17481)이 정리한 단계별 과제 수행과 결과 검토 방식을 응용했습니다. 논문이 이 시스템을 제안한 것은 아닙니다.

## 🏗️ 시스템 구조

- **사용한 LLM / 프레임워크**: Gemini (기본 `gemini-flash-latest`, `ADK_MODEL`로 변경) + **Google ADK 2.14** (`Workflow`, `Agent`, `Event`, `RequestInput`, `SkillToolset`). 화면은 Streamlit.
- **에이전트 구성**: 멀티 에이전트. 그래프 하나에 노드 20개(함수 노드 15개 + LLM 에이전트 5개). 실행 순서, 분기, 재시도 횟수는 코드가 정하고, 에이전트는 내용 작성과 품질 판단만 합니다.

  | 에이전트 | 역할 | 답의 형식 |
  |---|---|---|
  | `designer` | 스타일 스킬 하나를 읽고 디자인을 고른다 | `DesignSpec` |
  | `organizer` | 논문을 근거 쪽이 붙은 핵심 문장으로 정리한다 | `PaperSummary` |
  | `slide_planner` | 장마다 제목, 문장, 배치, 그림을 정한다 | `SlidePlan` |
  | `script_writer` | 슬라이드마다 대본을 쓴다 | `Script` |
  | `verifier` | 모든 단계를 그 단계의 기준과 논문 원문으로 확인한다 | `Verdict` (`passed`, `issues`) |

- **사용한 도구(Tools) / 외부 API / MCP 서버**: Gemini API, ADK `SkillToolset`(스타일 스킬 5개, `src/paper_agent/skills/`), PyMuPDF(PDF 추출), Chrome + python-pptx(슬라이드 그리기). MCP 서버는 쓰지 않습니다.
- **메모리 / RAG 구성**: 없습니다. 단계 결과는 ADK 세션 상태(`ctx.state`)로 전달하고, 모든 요청·결과·검증 결과는 `runs/<실행 이름>/`에 파일로 남깁니다.

![architecture](docs/images/architecture.png)

자세한 내용: [docs/architecture.md](docs/architecture.md) (영어)

## ⚙️ 실행 방법

macOS의 Python 3.13과 Linux의 Python 3.11에서 확인했습니다(Google ADK가 Python 3.11 이상을 요구합니다). 실제 실행에는 Google Chrome(또는 Chromium, Edge)이 필요합니다. 슬라이드를 HTML로 그려 Chrome으로 찍기 때문입니다. 테스트에는 필요 없습니다.

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m tests.test_offline     # 가짜 모델로 그래프 전체를 확인
python -m tests.test_ui          # 화면의 사람 답 버튼 확인
# 둘을 한 번에:  pytest
```

테스트에는 API 키, 인터넷, Chrome이 모두 필요 없습니다. 입력 논문은 저장소에 들어 있습니다(`src/papers/2412.17481.pdf`). Chrome이 없거나 실행되지 않는 환경에서는 슬라이드를 단순한 자리표시 쪽으로 그려 그래프 흐름을 그대로 확인합니다. 각 명령은 `PASSED`로 시작하는 줄로 끝납니다.

오프라인 테스트 결과를 보려면 `PA_EXTRA_RUNS="$PWD/.cache/test_runs" streamlit run app.py`를 실행하고 **지난 실행 → `a_rework` → 다시 보기**를 선택하세요.

Gemini로 새 발표 자료를 만들려면 `.env`에 키를 설정한 뒤 화면 또는 명령줄 실행 방법을 선택하세요.

```bash
cp .env.example .env             # .env 에 본인 Gemini API 키 입력 (.env 는 절대 커밋 금지)
streamlit run app.py             # 화면으로 실행
python run_pipeline.py papers/2412.17481.pdf --minutes 10    # 명령줄로 실행
```

자동 채점처럼 터미널 입력 없이 실행할 때는 명령줄 옵션에 `--auto-approve`를 추가하면 디자인을 자동 승인합니다.

| 환경 변수 | 설명 |
|---|---|
| `GOOGLE_API_KEY` | Gemini API 키 ([Google AI Studio](https://aistudio.google.com/app/apikey)). 실제 실행에 필요하고, 오프라인 테스트에는 필요 없습니다. |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE` (Vertex AI가 아니라 Gemini API 사용) |
| `ADK_MODEL` | 선택. 모델 이름, 기본 `gemini-flash-latest` |
| `CHROME_PATH` | 선택. Chrome이 기본 위치에 없을 때 실행 파일 경로 |

옵션과 출력 예시: [docs/run.md](docs/run.md) (영어)

## 🎬 데모

- 데모 영상: [others/demo_1.8x.mp4](others/demo_1.8x.mp4) (32초, 녹화된 실행을 1.8배속으로 다시 보기)
- [YouTube 데모 영상 (1배속)](https://youtu.be/1OGKIlbyK9U)
- 실행 예시 (입력 → 출력), 서베이 논문 arXiv 2412.17481, 10분 발표:

  ```text
  입력     papers/2412.17481.pdf  --minutes 10         (13쪽)
  1단계    13쪽, 그림·표 4개                            검증: 통과
  디자인   academic-classic 스킬, evergreen 색          사람: 승인
  2단계    섹션 6개, 핵심 문장 19개                     검증: 통과
  3단계    슬라이드 10장, 그림 1장                      검증: 통과
  4단계    대본 10개, 1108단어                          검증: 통과
  출력     slides.pptx + script.md + report.md         (2분 17초)
  ```

  이 실행의 결과 파일은 [others/sample_run/](others/sample_run/)에 있습니다.

## 📊 결과 및 평가

- **평가 방법**: 벤치마크는 없습니다. 오프라인 테스트와 논문 3편의 실제 실행 기록으로 확인했습니다.
- **오프라인 테스트**: 가짜 모델로 정상 흐름(재작업 포함), 중단, 계속 진행 분기와 화면의 사람 답 버튼을 확인합니다. 모두 통과합니다.
- **실제 실행** (Gemini, 2026-11-29):

  | 논문 | 시간 | 모델 호출 | 결과 | 검증이 한 일 |
  |---|---|---|---|---|
  | arXiv 2412.17481 (13쪽) | 2분 17초 | 10번 | 슬라이드 10장, 대본 1108단어 | 모든 단계가 첫 시도에 통과 |
  | arXiv 2602.14690 (10쪽) | 3분 43초 | 14번 | 슬라이드 9장, 대본 1175단어 | 1단계에서 그림 5에 그림 4가 섞여 잘린 것을 검증 에이전트가 잡고 올바른 위치를 돌려줌 → 코드가 다시 자름 → 두 번째 검증 통과. 사람이 디자인 수정을 한 번 요청 |

- **잡아낸 틀린 숫자** (2026-11-19 실행): 원문은 10⁶ agents인데 PDF 글자 추출에서 위 첨자가 사라져 "106 agents"가 됐습니다. 2단계 검증은 놓쳤고 3단계 검증이 잡아 슬라이드가 10^6으로 고쳐졌습니다.
- **한계점**:
  - 검증 에이전트도 LLM이라 틀릴 수 있습니다(위 사례).
  - 숫자 검사는 글자 비교입니다. 그 숫자가 원문에 있는지만 알고, 맞는 뜻으로 쓰였는지는 모릅니다.
  - 그림 영역은 캡션 주변 그래픽으로 추정하므로 붙어 있는 그림이 섞일 수 있습니다.
  - 슬라이드 한 장이 그림 한 장이라 PowerPoint에서 글자를 고칠 수 없습니다.
  - Chrome이 필요하고, 세션이 메모리에만 있어 중간에 꺼지면 이어서 실행할 수 없습니다.

## 📂 제출물

| 항목 | 위치 |
|---|---|
| 소스 코드 | [`src/`](src/) |
| 발표 자료 (PPTX, PDF) | [`presentation/`](presentation/) |
| 문서 (기능, SW 구조, 컴파일·실행 방법, 참고 문헌) | [`docs/`](docs/) |
| 실행 파일 | [`execution_files/`](execution_files/) (없음: 소스에서 바로 실행) |
| 기타 파일 (데모 영상, 예시 실행 결과) | [`others/`](others/) |

## 📚 참고 자료

- S. Chen, Y. Liu, W. Han, W. Zhang, T. Liu. *A Survey on LLM-based Multi-Agent System: Recent Advances and New Frontiers in Application.* arXiv:2412.17481. https://arxiv.org/abs/2412.17481
- Google Agent Development Kit (ADK) 문서: https://google.github.io/adk-docs/
- 전체 목록 (라이브러리, 사용한 AI 도구): [docs/references.md](docs/references.md)

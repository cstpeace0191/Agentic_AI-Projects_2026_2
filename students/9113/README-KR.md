# 프로젝트 이름

> 한 줄 소개: 이 에이전트가 무엇을 하는지 한 문장으로 적어 주세요.

- **학번**: 9113
- **GitHub ID**: @your-github-id
- **이름**: (선택)

## 📌 프로젝트 개요

- **문제 정의**: 어떤 문제를 해결하나요?
- **에이전트의 역할**: 에이전트가 스스로 계획하고 판단하고 도구를 쓰는 부분은 무엇인가요?
- **차별점**: 단순 챗봇이나 규칙 기반 방법과 비교해 무엇이 나은가요?

## 🏗️ 시스템 구조

- 사용한 LLM / 프레임워크: (예: Claude API, LangGraph, Google ADK, OpenAI Agents SDK ...)
- 에이전트 구성: (단일 / 멀티 에이전트, 각 에이전트의 역할)
- 사용한 도구(Tools) / 외부 API / MCP 서버:
- 메모리 / RAG 구성:

![architecture](docs/architecture.png)

## ⚙️ 실행 방법

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # .env 에 본인 API 키 입력 (.env 는 절대 커밋 금지)
python main.py
```

| 환경 변수 | 설명 |
|---|---|
| `ANTHROPIC_API_KEY` | 예시 |

## 🎬 데모

- 데모 영상: (YouTube / Google Drive 링크)
- 실행 예시 (입력 → 출력):

## 📊 결과 및 평가

- 평가 방법, 결과, 한계점

## 📂 제출물

| 항목 | 위치 |
|---|---|
| 소스 코드 | [`src/`](src/) |
| 발표 자료 (PPTX, PDF) | [`presentation/`](presentation/) |
| 문서 (기능, SW 구조, 컴파일·실행 방법, 참고 문헌) | [`docs/`](docs/) |
| 실행 파일 | [`execution_files/`](execution_files/) |
| 기타 파일 (압축 파일 등) | [`others/`](others/) |

## 📚 참고 자료

-

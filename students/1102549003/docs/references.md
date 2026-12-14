# 참고 문헌과 데이터 출처

## 관련 연구

Xiao, Y., Sun, E., Luo, D., & Wang, W. (2024, 개정 2025). *TradingAgents: Multi-Agents LLM Financial Trading Framework*. 금융 분석 역할을 나누고 상반된 견해를 토론시키는 선행 연구다. Ticklab과 비교할 지점은 어떤 근거를 다음 역할에 전달하고 최종 결정을 어디서 검증하는가이다. [논문](https://arxiv.org/abs/2412.20138)

## 시세 및 기업 자료

- 토스 모드는 토스증권 Open API의 시세, 호가, 종목·거래일 정보를 사용한다. [토스증권 Open API](https://developers.tossinvest.com/docs)
- 시연 모드는 LOBSTER가 공개한 2012년 6월 21일 AAPL Level 1 표본에서 얻은 확정 1분봉 130개와 일부 호가의 패턴을 사용한다. 원본은 Nasdaq Historical TotalView-ITCH 기반이다. 코드가 종목별 가격·거래량 규모와 시연 달력을 적용하므로 대시보드의 다른 종목 가격은 재구성한 값이다. [공개 표본](https://php.lobsterdata.com/info/DataSamples.php) · [메시지·호가 형식](https://php.lobsterdata.com/info/DataStructure.php)
- 시연 기업 리포트는 종목별 기업 발표·공시·펀드 설명 자료를 짧게 요약해 발행일과 원문 URL을 보관한다. 삼성전자 뉴스룸, Apple Newsroom, NVIDIA Investor Relations, SEC 자료 등이 포함된다. [전체 근거 목록](../src/trader/reports/sample_evidence.py)
- 토스 모드 리포트는 미국 SEC 회사 재무자료, 한국 OpenDART, Perplexity 뉴스 검색, Firecrawl 원문 조회를 사용한다. 결과에는 해당 시점에 확보한 출처를 표시한다. [SEC EDGAR API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [OpenDART](https://opendart.fss.or.kr/) · [Perplexity 문서](https://docs.perplexity.ai/) · [Firecrawl 문서](https://docs.firecrawl.dev/)

## 사용한 오픈소스

버전은 제출본의 의존성 목록에 기록했다. 아래 표는 주요 패키지에 적용되는 라이선스를 정리한 것이다. 코드 설치 시 각 배포본과 함께 설치되는 라이선스 원문을 확인할 수 있다. [의존성 목록](../src/requirements.txt)

| 프로젝트 | 용도 | 라이선스 |
|---|---|---|
| [Google ADK Python](https://github.com/google/adk-python) · [Google Gen AI Python SDK](https://github.com/googleapis/python-genai) | 에이전트 실행, 역할 세션, 스킬 로드, 메시지 형식 | Apache-2.0 |
| [OpenAI Python SDK](https://github.com/openai/openai-python) | Responses API 호출 | Apache-2.0 |
| [FastAPI](https://github.com/fastapi/fastapi) · [Pydantic](https://github.com/pydantic/pydantic) | API 규격 및 주문·모델 출력 검증 | MIT |
| [Starlette](https://github.com/Kludex/starlette) · [Uvicorn](https://github.com/Kludex/uvicorn) | 웹 요청 처리와 ASGI 서버 | BSD-3-Clause |
| [HTTPX](https://github.com/encode/httpx) · [websockets](https://github.com/python-websockets/websockets) | 비동기 HTTP 조회, 시세 스트림 | BSD-3-Clause |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | 로컬 환경 설정 읽기 | BSD-3-Clause |
| [ReportLab Toolkit](https://www.reportlab.com/dev/opensource/) | 기업 리포트 차트 및 PDF 생성 | BSD 계열, 배포본의 LICENSE 참조 |
| [Nanum Gothic Regular](https://github.com/google/fonts/tree/1c96438dec81b2b5078557d91315e31fb29b9462/ofl/nanumgothic) | 시스템 한글 글꼴이 없을 때 PDF에 임베드하는 동봉 글꼴 | [SIL Open Font License 1.1](../src/trader/reports/fonts/OFL.txt) |

## AI 도구 활용 범위

앱에서는 OpenAI 모델이 기술·거래흐름 분석, 양측 제안과 반론, 최종 판단, 기업 리포트 초안을 작성한다. 현금·보유량 계산과 모의체결은 Python 코드에서 처리한다. 개발 과정에서는 Codex를 이용해 역할별 스킬 연결, 대시보드 구현, 테스트 작성·실행 및 제출 문서 정리를 진행했다. 자동화 테스트는 모델 API의 응답을 통제하므로 실모델의 수익률이나 종목 선별 능력을 측정한 결과로 해석하지 않는다.

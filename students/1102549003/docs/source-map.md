# 폴더와 파일 길잡이

Ticklab에서 버튼을 누르면 `web/`의 JavaScript가 FastAPI 서버에 요청을 보낸다. 서버는 `trader/`에서 시세를 읽고 필요한 에이전트를 호출한다. 주문이 체결되면 계좌 장부에 기록하고, 기업 리포트 요청은 PDF로 돌려준다.

## 세 가지 기능을 코드에서 따라가기

| 기능 | 화면에서 결과까지 |
|---|---|
| AI 자동매매 | [자동매매 설정 화면](../src/web/automation.js) → [감시할 종목과 판단 시각 결정](../src/trader/strategy/council_desk.py) → [분석·매수·매도 토론과 최종 계획](../src/trader/agents/council.py) → [후속 호가를 확인해 모의체결](../src/trader/accounts/council_book.py) |
| AI 단기투자 | [단기투자 세션 화면](../src/web/operations.js) → [세션 예산·남은 시간·확정 1분봉 확인 및 전담 전략가 호출](../src/trader/strategy/intraday.py) → [계좌별 수량과 체결 기록](../src/trader/accounts/council_book.py) |
| 기업 리포트 | [기업 리포트 요청 화면](../src/web/council.js) → [생성 작업 관리](../src/trader/reports/council_reports.py) → [기업 자료 수집](../src/trader/reports/council_research.py) → [분석·인용 검토 및 종합](../src/trader/agents/council.py) → [PDF 작성](../src/trader/reports/council_pdf.py) |

## 제출 폴더와 실행 환경

| 폴더 또는 파일 | 용도 |
|---|---|
| [README-KR.md](../README-KR.md) · [README-EN.md](../README-EN.md) | 프로젝트 소개와 빠른 실행 방법을 한국어와 영어로 제공한다. |
| [execution_files/run.py](../execution_files/run.py) | 학번 폴더에서 실행하는 시작 파일이다. 가상환경과 의존성을 준비한 뒤 웹 서버를 연다. |
| [src/main.py](../src/main.py) | 웹 서버의 시작점이다. 토스 모드와 시연 모드별 시세 공급자·모의계좌·리포트 서비스를 연결하고, 브라우저에 화면과 API를 제공한다. |
| [src/requirements.txt](../src/requirements.txt) | 실행에 필요한 Python 패키지와 버전을 담는다. |
| [src/.env.example](../src/.env.example) · [src/.gitignore](../src/.gitignore) | 전자는 `src/.env`로 복사하는 설정 양식이다. 후자는 개인 키, 생성된 장부, 가상환경 등을 Git에서 제외한다. |
| [docs/](./) | [첫 실행·키 설정](run.md), [세 기능 사용법](features.md), [SW 구조도·에이전트·스킬](architecture.md), [설치와 테스트](build.md), [출처·라이선스](references.md), 이 길잡이를 모아 둔다. [images/](images/)에는 [시연 홈](images/sample-home.png)과 [에이전트 활동 화면](images/agent-roles.png)이 있다. |
| [presentation/](../presentation/) · [others/](../others/) | 각각 발표 자료와 기타 제출 자료를 넣는 폴더다. `.gitkeep`은 빈 폴더를 Git에 유지한다. |

실행 후에는 기본 설정에서 `src/.venv/`에 Python 환경이, `src/data/`에 장부와 생성한 PDF가 생긴다. 시연 모드의 기록은 `src/data/sample/`에 따로 쌓인다.

## src/trader — 서버 코드

각 하위 폴더의 `__init__.py`는 Python이 그 폴더를 패키지로 인식하게 한다.

### agents — 에이전트와 모델

| 파일 | 역할 |
|---|---|
| [council.py](../src/trader/agents/council.py) | 에이전트별 역할과 응답 형식을 정의한다. 일반 토론에서는 양측의 제안·반론을 전략가에게 전달하고, 리포트에서는 분석 결과와 인용 자료를 검증한다. |
| [llm.py](../src/trader/agents/llm.py) | Google ADK에서 역할별 지침과 입력을 OpenAI 모델에 보내고, 구조화된 응답과 사용량을 받는다. |
| [role_skills.py](../src/trader/agents/role_skills.py) | 역할 이름을 해당 `SKILL.md`에 연결하고 지침을 읽는다. |

### strategy — 자동매매와 단기투자 운영

| 파일 | 역할 |
|---|---|
| [council_api.py](../src/trader/strategy/council_api.py) | 전략실의 감시 설정, 단기투자 세션, 활동 조회, 리포트 생성·다운로드 요청을 받는 API다. |
| [council_desk.py](../src/trader/strategy/council_desk.py) | 설정한 시장과 계좌를 감시한다. 목표가격 조건을 확인하고, AI 판단 대상이면 토론을 시작하며, 진행 상태를 화면에 제공한다. |
| [intraday.py](../src/trader/strategy/intraday.py) | 단기투자 세션의 시작·종료·예산을 관리한다. 조건을 충족한 분마다 전담 전략가가 내린 매수·매도·관망 판단을 수량으로 바꾸고 종료 시 잔량을 처리한다. |

### marketdata — 시세와 지표

| 파일 | 역할 |
|---|---|
| [feed.py](../src/trader/marketdata/feed.py) | 토스 REST API와 WebSocket에서 가격·호가·봉을 읽어 앱에서 사용하는 형식으로 바꾼다. |
| [sample_feed.py](../src/trader/marketdata/sample_feed.py) | 시연 모드에 종목별 모의 시세·호가·거래 달력을 공급한다. 입력 자료는 [AAPL 시연 표본](../src/web/samples/aapl-20120621.json)이다. |
| [market.py](../src/trader/marketdata/market.py) | 시장별 종목 코드 형식을 검사하고, 분 단위 가격·거래량을 5분봉으로 묶는다. |
| [catalog.py](../src/trader/marketdata/catalog.py) | 국내 상장 종목의 코드와 이름을 관리해 종목 검색에 제공한다. |
| [analysis.py](../src/trader/marketdata/analysis.py) | 확정봉으로 RSI, 상대거래량, 지지·저항을 계산한다. 기술분석가는 이 값을 해석한다. |
| [chart.py](../src/trader/marketdata/chart.py) | 사용자가 선택한 분봉·일봉·주봉·월봉에 맞춰 차트 데이터를 구성한다. |
| [council_market.py](../src/trader/marketdata/council_market.py) | 에이전트의 판단 시점에 맞춰 확정봉, 상대거래량, 장 상태, 호가와 잔량을 한 묶음으로 준비한다. |

### dashboard — 홈과 종목 화면에 제공하는 정보

| 파일 | 역할 |
|---|---|
| [engine.py](../src/trader/dashboard/engine.py) | 현재 선택한 국내 종목의 시세 구독·재연결, 차트 갱신 및 수동주문 체결 확인을 조율한다. |
| [home.py](../src/trader/dashboard/home.py) | 홈 화면의 시장 지표·순위·관심종목 시세와 미국 종목 상세 화면에 필요한 데이터를 구성한다. |
| [activity.py](../src/trader/dashboard/activity.py) | 종목별 뉴스·공시, 거래현황, 커뮤니티 화면에 표시할 정보와 링크를 구성한다. |
| [company.py](../src/trader/dashboard/company.py) · [company_facts.json](../src/trader/dashboard/company_facts.json) | Python 코드는 시세와 기업 재무자료를 조합해 종목정보 탭을 채운다. JSON에는 일부 기업의 재무 수치, 기준일과 출처가 들어 있다. |

### accounts — 모의주문과 계좌 장부

| 파일 | 역할 |
|---|---|
| [council_book.py](../src/trader/accounts/council_book.py) | 일반 자동매매·단기투자·미국 수동매매의 계좌 장부를 관리한다. 잔고·보유량·호가를 확인해 가능 수량을 체결하고 SQLite에 기록한다. |
| [manual.py](../src/trader/accounts/manual.py) | 국내 수동매매의 원화 주문장이다. 시장가·지정가 주문, 자금 예약, 정정·취소, 체결과 수수료를 처리한다. |
| [manual_us.py](../src/trader/accounts/manual_us.py) | 미국 수동 시장가 주문과 주문 내역 API다. 최신 호가를 읽어 달러 수동계좌 장부에 전달한다. |
| [paperdesk.py](../src/trader/accounts/paperdesk.py) | 국내 수동 주문장과 종목별 호가를 연결해 미체결 주문과 보유 주식의 평가액을 갱신한다. |
| [account_migration.py](../src/trader/accounts/account_migration.py) | 이전 버전에서 사용하던 공용계좌의 현금·주식·거래 내역을 수동·자동·단기투자 계좌에 배분한다. |

### reports — 기업 근거 자료와 PDF

| 파일 | 역할 |
|---|---|
| [council_reports.py](../src/trader/reports/council_reports.py) | 리포트 작업의 대기·진행·완료·실패 상태를 기록하고 근거 수집, AI 분석, 파일 생성을 순서대로 진행한다. |
| [council_research.py](../src/trader/reports/council_research.py) | 토스 모드에서 사용 가능한 뉴스 검색·원문 수집·국내외 공시 조회 결과를 출처별로 정리한다. 시연 모드에서는 동봉한 기업 자료를 읽는다. |
| [sample_evidence.py](../src/trader/reports/sample_evidence.py) | 시연용 기업 발표와 펀드 자료의 요약, 기준일, 원문 주소를 담는다. 기업 리포트와 종목 상세 화면에서 함께 사용한다. |
| [council_pdf.py](../src/trader/reports/council_pdf.py) | ReportLab으로 분석 문장, 가격 차트와 인용 출처를 PDF에 배치한다. |

## src/skills — 에이전트가 읽는 일곱 지침

각 폴더의 `SKILL.md`에 그 역할이 확인할 자료와 답변 기준이 적혀 있다. 일반 토론에서는 기술·거래흐름 분석, 매수·매도 양측과 투자전략가가 참여한다. 기업 리포트는 기술·거래흐름·정보 분석과 전략가 종합을 거치며, 단기투자 세션은 전담 전략가가 판단한다. [일곱 스킬 원문](../src/skills/) · [역할별 입력·결과와 호출 순서](architecture.md)

## src/web — 브라우저 화면

| 파일 | 역할 |
|---|---|
| [index.html](../src/web/index.html) · [app.js](../src/web/app.js) | HTML은 페이지의 화면 구조를, JavaScript는 페이지 전환·뒤로가기, 데이터 모드 선택, 공통 API 요청과 차트 갱신을 담당한다. |
| [home.js](../src/web/home.js) · [instrument.js](../src/web/instrument.js) | 전자는 홈의 지수·순위·관심종목을 그리고, 후자는 국내 종목 검색·전환과 현재 가격 표시를 맡는다. |
| [security.js](../src/web/security.js) · [us-stock.js](../src/web/us-stock.js) | 전자는 종목정보·뉴스·공시·거래현황 탭을, 후자는 미국 종목 차트와 달러 주문창을 표시한다. |
| [orders.js](../src/web/orders.js) | 국내 수동 주문의 입력·확인·정정·취소와 계좌 내역을 관리한다. |
| [council.js](../src/web/council.js) | 전략실의 토론 결과·거래 일지와 기업 리포트 생성 상태·PDF 다운로드를 표시한다. |
| [automation.js](../src/web/automation.js) · [operations.js](../src/web/operations.js) | 전자는 종목별 자동매매·목표가격·위임 설정을, 후자는 시장별 스위치·에이전트 활동·단기투자 세션 제어를 담당한다. |
| [language.js](../src/web/language.js) · [messages.js](../src/web/messages.js) | 전자는 한글·영어 선택을 적용하고, 후자는 주문·오류 등 서버 메시지를 해당 언어로 표시한다. |
| [style.css](../src/web/style.css) · [home.css](../src/web/home.css) · [orders.css](../src/web/orders.css) · [council.css](../src/web/council.css) | 각각 공통 디자인, 홈, 수동주문·계좌, AI 전략실의 배치를 담당한다. |
| [samples/aapl-20120621.json](../src/web/samples/aapl-20120621.json) | 2012년 6월 21일 AAPL의 분봉과 호가 표본이다. 시연 공급자가 여러 종목의 모의 가격 움직임을 구성할 때 사용한다. |

## src/tests — 동작 검증

| 파일 | 확인하는 동작 |
|---|---|
| [test_council.py](../src/tests/test_council.py) | 역할별 모델 요청, 양측 반론 전달, 전략가의 주문 계획과 리포트 인용 검증 |
| [test_intraday.py](../src/tests/test_intraday.py) | 분할 매매·관망, 계좌 예산, 중복 체결 방지, 세션 종료와 재시작 |
| [test_sample_feed.py](../src/tests/test_sample_feed.py) | 시연 종목·거래일·봉·호가 사이의 일관성과 주문에 사용할 수 있는 호가 제공 |
| [test_sample_runtime.py](../src/tests/test_sample_runtime.py) | 토스·시연 장부 분리, 목표가격 주문, 시연 데이터와 테스트용 모델 응답으로 토론부터 단기투자·리포트 생성까지 이어지는 흐름 |

테스트를 실행할 명령은 [설치와 검증](build.md)에 있다.

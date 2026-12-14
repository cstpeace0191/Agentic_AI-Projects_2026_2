# 소프트웨어 구조와 에이전트

Ticklab은 한 대의 컴퓨터에서 실행한다. 브라우저에서 운용 범위·세션·리포트 생성을 설정하면 FastAPI 서버가 시세를 모으고 역할별로 분석을 요청한다. AI의 출력은 조건부 주문 계획, 분봉별 판단, 출처가 붙은 분석문 중 하나다. 주문을 체결하고 장부에 기록하는 주체는 서버의 모의주문 코드다.

## 소프트웨어 구조도

```mermaid
flowchart TD
    Web["web · 브라우저"] --> API["main.py · FastAPI"]
    API --> Dash["dashboard · 홈과 종목 정보"]
    API --> Auto["strategy · AI 자동매매"]
    API --> Minute["strategy · 단기투자 세션"]
    API --> Report["reports · 기업 리포트 요청"]
    Feed["토스 시세 또는 동봉 시연 표본"] --> Market["marketdata · 확정봉·거래량·호가"]
    Market --> Dash
    Market --> Auto
    Market --> Minute
    Market --> Report
    Sources["시연 기업 자료 또는 뉴스·공시"] --> Report
    Auto -->|분석·제안·반론| Agents["agents · 역할별 Google ADK 실행"]
    Minute -->|분봉 판단| Agents
    Report -->|근거 분석·종합| Agents
    Skills["skills · 역할별 SKILL.md"] --> Agents
    Agents <-->|입력과 구조화된 응답| Model["OpenAI Responses API"]
    Agents -->|자동·단기투자 판단| Book["accounts · 잔고·가격 조건·호가 검증 및 모의체결"]
    API -->|수동 주문| Book
    Auto -->|목표가격 주문| Book
    Book --> Ledger["SQLite · 계좌·체결·일지"]
    Agents -->|리포트 분석문| PDF["reports · 인용 검증을 거친 분석문을 PDF로 저장"]
```

## 기능마다 어떤 에이전트가 실행되는가

| 기능 | 한 번의 판단 과정 | 결과 |
|---|---|---|
| AI 자동매매 | 기술·거래흐름 분석을 동시에 진행 → 매수·매도 측이 각각 첫 제안 작성 → 상대 제안에 각각 반론 → 투자전략가가 결정. 전체 토론 기준 5개 역할, 모델 호출 7회다. | 관망·보유 의견 또는 주문 계획. 승인된 계획은 이후 호가에서 조건과 잔고를 확인한 뒤 체결한다. |
| AI 단기투자 | 세션에 배정한 예산·시간, 보유 수량, 최근 확정 1분봉과 호가를 전담 전략가에게 전달한다. 사전 점검을 통과한 분에 모델을 1회 호출한다. | 매수·매도·관망 및 비중. 서버가 정수 주식 수로 바꾸고 요청량과 체결량을 분별로 기록한다. |
| 기업 리포트 | 기술·거래흐름·정보 분석을 동시에 진행 → 투자전략가가 종합한다. 총 4개 역할, 모델 호출 4회다. | 인용한 출처 ID를 서버가 확인하고 가격 차트와 원문 링크를 포함한 PDF를 만든다. |

## 일곱 역할과 담당 스킬

| 역할 | 담당 스킬 | 어느 단계에서 무엇을 반환하나 |
|---|---|---|
| 기술분석가 | [read-price-structure](../src/skills/read-price-structure/SKILL.md) | 확정봉·RSI·지지·저항을 읽고 추세와 해석을 철회할 조건을 제출한다. |
| 거래흐름분석가 | [assess-order-flow](../src/skills/assess-order-flow/SKILL.md) | 상대거래량, 스프레드, 잔량을 근거로 체결 여건을 설명한다. |
| 매수전문가 | [argue-entry](../src/skills/argue-entry/SKILL.md) | 진입 조건과 무효화 조건을 제안하고, 매도 측 제안을 받아 유지·수정·철회를 결정한다. |
| 매도전문가 | [challenge-exposure](../src/skills/challenge-exposure/SKILL.md) | 보유 축소·청산이나 신규 진입 보류를 검토하고 매수 측 제안에 반론한다. |
| 투자전략가 | [chair-investment-debate](../src/skills/chair-investment-debate/SKILL.md) | 두 의견과 반론, 보유량·이전 계획을 종합해 실행 조건을 정한다. 리포트에서는 근거별 단락을 편집한다. |
| 정보분석가 | [review-company-evidence](../src/skills/review-company-evidence/SKILL.md) | 리포트의 공시·기사 주장과 관측 시점을 확인하고 인용 가능한 자료 ID를 돌려준다. |
| 분봉 단기투자 전략가 | [manage-intraday-position](../src/skills/manage-intraday-position/SKILL.md) | 별도 세션에서 최근 확정 1분봉 최대 30개와 예산·잔여 시간을 읽고 행동과 비중을 결정한다. |

투자전략가 아래에 다섯 전문 역할이 등록되고, 단기투자 전략가는 단기투자 세션이 별도로 호출한다. 한 역할의 입력은 공통 지침, 그 역할의 스킬 본문, 해당 시점의 자료와 앞 단계의 결과로 구성된다. 예를 들어 매도전문가가 반론할 때는 자기 첫 제안과 매수전문가의 첫 제안을 모두 받는다. 서버가 단계 순서와 병렬 실행을 제어하며 ADK는 각 호출에 독립 세션을 연다. [토론 순서](../src/trader/agents/council.py) · [역할과 스킬 연결](../src/trader/agents/role_skills.py) · [실제 모델 호출](../src/trader/agents/llm.py)

## 데이터와 계좌가 저장되는 곳

시연 모드와 토스 모드는 같은 화면과 코드 경로를 사용하고 각각 독립된 장부를 연다. 각 모드 안에서도 수동·자동·단기투자 계좌의 현금과 보유 수량이 구분된다. 서버는 SQLite에 기록된 이전 계획·현재 잔고·보유 수량 중 이번 판단에 필요한 값을 읽어 모델에 전달한다. PDF 생성 상태와 결과물도 모드별로 보관한다. [서버 시작과 모드 연결](../src/main.py) · [계좌 장부](../src/trader/accounts/council_book.py)

각 기능을 조작하려면 [세 기능 사용법](features.md)을, 화면에서 계산·장부까지 이어지는 파일을 찾으려면 [폴더와 파일 길잡이](source-map.md)를 참고한다.

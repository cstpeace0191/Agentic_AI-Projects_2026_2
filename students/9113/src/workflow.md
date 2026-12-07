# MCP Sample Codes 워크플로우 및 실행 가이드 (Workflow & Execution Guide)

이 문서는 `MCP_Sample_Codes` 디렉토리에 포함된 파이썬 예제 파일들의 기능 명세, 아키텍처 구조 및 실행 절차를 정리한 가이드입니다.

---

## 1. 아키텍처 구조

본 예제들은 Model Context Protocol (MCP)의 핵심 구성 요소인 **Server**, **Client**, **Host**, 그리고 **LLM 에이전트 루프**를 단계별로 실습할 수 있도록 구성되어 있습니다.

```mermaid
flowchart TB
    subgraph Host_Agent ["Host & Agent Layer"]
        Host["host.py (MCPHost)"]
        TestHost["test_host.py (FakeLLM Mock Test)"]
        Claude["Anthropic Claude API"]
        Host <--> Claude
        TestHost -.-> Host
    end

    subgraph Client_Layer ["Client Layer"]
        ClientStdio["client.py (High-level Stdio)"]
        ClientHigh["client_highlevel.py (In-memory + Progress)"]
        ClientLow["client_lowlevel.py (Low-level Session)"]
        ClientHttp["client_http.py (Streamable HTTP)"]
    end

    subgraph Server_Layer ["Server Layer"]
        CourseServer["course_server.py\n- Tools: search_lecture, grade_quiz\n- Resource: syllabus://\n- Prompt: review"]
        MemoServer["memo_server.py\n- Tool: save_memo\n(Stateful In-memory)"]
        ServerHttp["server_http.py\n(Streamable HTTP Host: 127.0.0.1:8080 기본)"]
    end

    Host -->|Stdio| CourseServer
    Host -->|Stdio| MemoServer
    ClientStdio -->|Subprocess Stdio| CourseServer
    ClientHigh -->|Direct Object Import| CourseServer
    ClientLow -->|Subprocess Stdio| CourseServer
    ServerHttp -->|Wraps| CourseServer
    ClientHttp -->|HTTP POST/SSE| ServerHttp
```

---

## 2. 파일 목록 및 기능 정리 표

| 파일명 | 역할 구분 | 전송 방식 (Transport) | 주요 기능 및 특징 |
| :--- | :--- | :--- | :--- |
| [`course_server.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/course_server.py) | **MCP Server** | Stdio (기본) | 강의 정보 제공 서버.<br>• **Tool**: `search_lecture` (강의 검색), `grade_quiz` (퀴즈 채점 및 진행률 알림)<br>• **Resource**: `syllabus://week/{week}` (주차별 강의계획서)<br>• **Prompt**: `review` (복습 질문 생성 프롬프트) |
| [`memo_server.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/memo_server.py) | **MCP Server** | Stdio (기본) | 메모 저장 서버 (상태 저장형).<br>• **Tool**: `save_memo` (메모 추가 및 총 개수 반환)<br>• `ToolAnnotations`로 부수효과(readOnly/destructive) 메타데이터 명시 |
| [`server_http.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/server_http.py) | **MCP Server (HTTP)** | Streamable HTTP | `course_server.py`의 `mcp` 인스턴스를 원격 HTTP 서비스로 구동.<br>• 기본 `http://127.0.0.1:8080/mcp` 호스팅 (인자/환경변수로 포트 변경 가능) |
| [`client.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/client.py) | **MCP Client** | Stdio (서브프로세스) | 최신 고수준 `mcp.Client` 사용 예제.<br>• `course_server.py`를 서브프로세스로 띄워 연결<br>• 도구 목록 조회, 도구 실행, 리소스 읽기, 프롬프트 생성 호출 |
| [`client_highlevel.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/client_highlevel.py) | **MCP Client** | In-Memory (직접 객체) | 서버 프로세스 분리 없이 파이썬 객체로 직접 연결하는 초고속 클라이언트.<br>• `grade_quiz` 호출 시 `progress_callback`을 통한 실시간 진행률 수신 |
| [`client_lowlevel.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/client_lowlevel.py) | **MCP Client** | Stdio (저수준 세션) | `ClientSession`과 `stdio_client`를 활용한 저수준 클라이언트.<br>• `session.initialize()` 핸드셰이크 명시적 수행 및 프로토콜 버전 확인<br>• 레거시 MCP 서버 호환 및 세부 세션 제어 방식 학습용 |
| [`client_http.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/client_http.py) | **MCP Client (HTTP)** | Streamable HTTP | 원격 HTTP 엔드포인트(`http://127.0.0.1:8080/mcp`)에 연결하는 클라이언트.<br>• 인자로 포트 지정 가능, 원격 `search_lecture` 도구 호출 |
| [`host.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/host.py) | **MCP Host & Agent** | Stdio (다중 서버) | 멀티 서버를 연결하고 LLM(Claude)과 도구 호출을 중개하는 오케스트레이터.<br>• 다중 서버 관리 (`course_server`, `memo_server`)<br>• 도구 네임스페이스 격리 (`{서버명}__{도구명}`)<br>• Human-in-the-loop 사용자 승인 로직(`approve`)<br>• Claude Tool-use 대화 루프 (`chat`) |
| [`test_host.py`](file:///d:/Lecture%20Notes/2026-1_Agent/MCP/MCP_Sample_Codes/test_host.py) | **Test / Mock** | Stdio (다중 서버) | Anthropic API 키 없이 `host.py`의 전체 에이전트 루프를 검증하는 모의 테스트.<br>• `FakeLLM`을 모킹하여 2단계 Tool Calling (검색 후 메모 저장) 시뮬레이션 |

---

## 3. 사전 요구사항 및 환경 준비

### 필수 패키지 설치
MCP Python SDK 및 Anthropic SDK가 필요합니다. 터미널(PowerShell 또는 bash)에서 설치합니다:

```bash
pip install mcp anthropic
```

> [!NOTE]
> HTTP 서버 실행(`server_http.py`) 시 내부적으로 Starlette/Uvicorn이 필요할 수 있습니다:
> ```bash
> pip install uvicorn starlette
> ```

### 환경 변수 설정 (실제 LLM 호출 시)
`host.py`를 실행하여 실제 Claude 모델과 통신하려면 Anthropic API Key가 필요합니다:

- **Windows PowerShell**:
  ```powershell
  $env:ANTHROPIC_API_KEY="your-api-key-here"
  ```
- **Windows CMD**:
  ```cmd
  set ANTHROPIC_API_KEY=your-api-key-here
  ```

---

## 4. 단계별 실행 시나리오 (Workflow)

학습 및 테스트 목적에 따라 아래 5가지 시나리오 순서로 실행해 볼 수 있습니다.

### 시나리오 1: API 키 없이 호스트 & 다중 서버 루프 검증 (가장 권장)
API 키 없이도 멀티 서버 연결, 도구 네임스페이스 변환, 에이전트 루프가 정상 동작하는지 바로 확인합니다.

```powershell
python test_host.py
```
- **작동 방식**:
  1. `test_host.py`가 `course_server.py`와 `memo_server.py`를 각각 서브프로세스로 실행하여 연결.
  2. 통합 도구 목록(`course__search_lecture`, `course__grade_quiz`, `memo__save_memo`) 생성.
  3. `FakeLLM`이 4주차 강의 검색(`course__search_lecture`) 요청 -> 결과 수신.
  4. 검색 결과를 메모로 저장(`memo__save_memo`) 요청 -> 결과 수신.
  5. 최종 사용자 답변 출력.

---

### 시나리오 2: 고수준 인메모리 클라이언트 및 진행률 수신
서브프로세스 오버헤드 없이 동일 파이썬 프로세스 내에서 직접 서버 객체를 연결하고, 도구 실행 중 진행률(Progress) 알림을 수신합니다.

```powershell
python client_highlevel.py
```
- **결과 확인**:
  - `grade_quiz` 함수가 실행되면서 `진행률 1/3 - 1번 문항 채점`, `진행률 2/3 - 2번 문항 채점` 등의 콜백이 순차적으로 찍히고 최종 점수(예: `2/3점`)가 반환됩니다.

---

### 시나리오 3: Stdio 기반 단일 클라이언트-서버 통신
`course_server.py`의 핵심 3대 프리미티브(Tool, Resource, Prompt)를 클라이언트가 서브프로세스 stdio로 호출합니다.

#### 방법 A: 고수준 클라이언트 (최신 방식)
```powershell
python client.py
```
- 프로토콜 버전 확인
- 도구(`search_lecture`) 호출
- 리소스(`syllabus://week/3`) 조회
- 프롬프트(`review`) 템플릿 생성

#### 방법 B: 저수준 세션 클라이언트 (핸드셰이크 상세 학습용)
```powershell
python client_lowlevel.py
```
- 저수준 `ClientSession`과 `stdio_client`를 이용해 명시적 `initialize()` 핸드셰이크 과정을 관찰할 수 있습니다.

---

### 시나리오 4: Streamable HTTP 기반 원격 클라이언트-서버 통신
원격 환경 배포 시 사용되는 Streamable HTTP(SSE/HTTP) 전송 방식을 실습합니다. (터미널 2개 필요)
기본 포트는 `8080`이며, 명령행 인자나 `MCP_PORT` 환경변수로 변경할 수 있습니다.

1. **터미널 1 (HTTP 서버 구동)**:
   ```powershell
   python server_http.py
   # 또는 포트를 직접 지정할 경우 (예: 8088):
   # python server_http.py 8088
   ```
   *(지정된 포트에서 대기 상태 유지)*

2. **터미널 2 (HTTP 클라이언트 실행)**:
   ```powershell
   python client_http.py
   # 서버 포트를 변경했다면 동일한 포트 인자 전달:
   # python client_http.py 8088
   ```
   - `http://127.0.0.1:8080/mcp` 엔드포인트로 접속하여 `search_lecture` 도구를 원격 호출하고 결과를 출력합니다.

> [!TIP]
> **Windows에서 `[Errno 13] ... access forbidden` 오류가 발생할 때:**
> Windows의 Hyper-V / WSL2 / WinNAT 서비스가 특정 포트 범위를 예약하여 바인딩이 차단될 수 있습니다.
> 이 경우 `python server_http.py 8088` 및 `python client_http.py 8088`과 같이 다른 포트 번호(예: `8088`, `9000` 등)를 인자로 넘겨 실행하시면 됩니다.

---

### 시나리오 5: 실제 LLM(Claude) 연동 완전한 에이전트 실행
Anthropic API Key를 설정한 상태에서 사용자의 자연어 명령을 처리하는 MCP Host를 구동합니다.

```powershell
python host.py
```
- 자연어 질의: `"4주차 강의 주제를 찾아서 메모로 저장해 줘"`
- 에이전트 루프:
  1. Claude가 `course__search_lecture` 호출 결정
  2. Host가 `course_server`로 도구 호출 라우팅 후 결과 수신
  3. Claude가 결과를 바탕으로 `memo__save_memo` 호출 결정
  4. Host가 `memo_server`로 메모 저장 라우팅
  5. Claude가 최종 결과를 한국어로 응답

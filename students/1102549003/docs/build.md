# 설치와 검증

이 프로젝트의 검증 환경은 CPython 3.12다. FastAPI가 브라우저용 HTML·CSS·JavaScript 파일을 직접 제공하고 계좌와 리포트 내역은 로컬 SQLite에 저장한다. 처음에는 Python 가상환경을 만들 수 있는 배포판, 패키지를 내려받을 인터넷 연결, 웹 브라우저를 준비한다. 시연 모드·API 키를 선택하고 첫 화면을 여는 방법은 [처음 실행하기](run.md)에 있다.

## 실행기를 사용하는 경우

저장소의 학번 폴더에서 다음 명령을 실행한다.

```sh
python3.12 execution_files/run.py
```

Windows에서는 `py -3.12 execution_files/run.py`로 실행한다. 실행기는 자신의 위치를 기준으로 `src/`를 찾고 다음 순서로 동작한다. [실행기 소스](../execution_files/run.py)

1. Python 버전을 확인한다. 실행기는 3.11 이상을 허용하며, 제출본을 재현할 때는 3.12를 권장한다.
2. 프로젝트 전용 `src/.venv/`에 Python 실행 파일이 없으면 가상환경을 만든다.
3. 가상환경의 Python으로 `pip install -r requirements.txt`를 실행하고 같은 Python으로 `src/main.py`를 시작한다. 설치된 패키지가 지정 버전이면 기존 설치를 사용한다. [패키지 목록](../src/requirements.txt)

실행기에는 별도의 명령행 옵션이 없다. 포트나 데이터 디렉터리를 바꾸려면 `src/.env`의 `PAPER_PORT`, `TICKLAB_DATA_DIR`에 값을 지정하고 다시 시작한다. 기본 접속 주소는 [로컬 홈](http://127.0.0.1:8768/home)이다.

## 가상환경을 직접 관리하는 경우

학번 폴더에서 시작한다. macOS·Linux에서는 다음과 같이 실행한다.

```sh
cd src
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Windows PowerShell에서는 아래 명령을 사용한다.

```powershell
cd src
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## 제출 코드의 회귀 테스트

서버와 테스트는 별도의 프로세스로 실행한다. 설치 후 `src/`에서 다음 명령을 실행한다. Windows에서는 `.venv/bin/python` 자리에 `.\.venv\Scripts\python.exe`를 사용한다.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s tests -v
```

| 검증 대상 | 확인하는 동작 |
|---|---|
| 시연 시세 | 분봉·일봉 집계, 거래일 전환, 유효한 호가, 거래량 비교 시점 |
| 토론·리포트 | 반대편 원래 제안 전달, 역할별 지침·출력 형식, 유효하지 않은 주문 계획·인용 거절 |
| 단기투자 | 잔액과 비중으로 가능한 정수 주식 수, 관망과 미체결 기록, 후속 호가에서의 부분 거래 |
| 통합 | 한 대시보드의 토스·시연 계좌 분리, 목표가격 주문, 모델 요청부터 모의체결 및 PDF 파일까지의 흐름 |

통합 테스트는 임시 장부와 정해 둔 모델 응답을 사용한다. API 키나 모델 크레딧 없이 반복할 수 있다. `pip check`가 의존성 문제를 보고하지 않고, 테스트 출력이 마지막에 `OK`로 끝나면 검증이 통과한 것이다. PDF 테스트는 시스템 한글 글꼴과 사용자 설정이 없을 때 동봉된 나눔고딕이 결과 파일에 임베드되는지도 확인한다. [글꼴 및 운영 설정](run.md)

# 컴파일·빌드

파이썬 프로젝트라 컴파일 단계는 없습니다. 가상환경을 만들고 의존성을 설치하면 바로 실행됩니다.

## 개발·검증 환경

| 항목 | 버전 |
|---|---|
| OS | macOS 27.2 (Apple Silicon, arm64) |
| Python | 3.14.7 (python.org 배포판) · google-adk 2.16.0이 3.11 이상을 요구 (macOS 기본 `/usr/bin/python3` 3.9는 사용 불가) |
| 다른 버전 확인 | 3.11.18 · 3.12.16 · 3.13.18 · 3.14.7 (macOS arm64). 제출 폴더를 새로 복사해 새 가상환경에서 아래 “의존성 설치”대로 설치한 뒤 시연·`saga.demo`·테스트 48개·뮤테이션 검사·근거 스크립트·실험 기준선이 모두 통과했고, 결과 수치는 제출본과 같았습니다. `requirements.txt`만 쓰면 google-genai 3.9.0이 설치되며, 이 상태에서도 동작합니다. Windows에서는 실행해 보지 못했습니다. |
| google-adk | 2.16.0 |
| google-genai | 3.7.0 (google-adk 의존성) |
| python-dotenv | 1.2.4 (google-adk 의존성) |
| LLM (선택) | Gemini API, 별칭 `gemini-flash-latest` (실험 당시 `gemini-3.8-flash`) |

## 의존성 설치

```bash
cd src
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # google-adk==2.16.0
```

실험 때와 완전히 같은 버전이 필요하면 고정 목록을 제약 조건으로 함께 줍니다.

```bash
pip install -r requirements.txt -c requirements-lock.txt
```

- `requirements.txt`: 직접 의존성 (`google-adk==2.16.0`)
- `requirements-lock.txt`: 검증한 환경의 `pip freeze` 결과 (51개 패키지)
- `saga/`의 장부는 파이썬 표준 라이브러리 `sqlite3`만 씁니다. 추가 설치는 없습니다.

## 설치 확인

```bash
python main.py                              # 세 시나리오 출력, 1초 이내
python -m unittest discover -s tests -v     # 48개 통과
```

## `execution_files/`의 실행 파일

컴파일된 바이너리는 없고, 위 과정을 한 번에 해 주는 셸 스크립트를 둡니다. 스크립트는 `src/.venv`가 없으면 만들고 고정 버전으로 설치한 뒤 실행합니다.

| 스크립트 | 하는 일 |
|---|---|
| `run_demo.sh` | 키 없는 시연 (`python main.py`) |
| `run_tests.sh` | 테스트 48개 |
| `run_evidence.sh` | 슬라이드 7·10·11 근거 스크립트 3개, `saga/` 시나리오 S1–S6, 뮤테이션 검사 실행, `src/experiments/results/*.md` 갱신 |
| `run_experiment.sh` | 실제 Gemini 재시도 실험 (키 필요, 새 결과 파일에 저장 후 요약표 생성) |
| `run_saga_experiment.sh` | `saga/` 버전의 실제 Gemini 재시도 실험 (키 필요, 조건 4개 × 10회) |

스크립트는 소스만 감싸므로 따로 빌드할 것이 없습니다. 내용을 바꾸면 그대로 다시 실행하면 됩니다.

## 주의

- 가상환경(`.venv`)은 만든 경로가 실행 파일 안에 박히므로, 폴더를 옮긴 뒤에는 `.venv`를 지우고 다시 만드세요. 옮긴 가상환경에서는 `source .venv/bin/activate`가 엉뚱한 경로를 가리킵니다.
- `.env`(API 키)는 저장소에 올리지 않습니다. 변수 이름은 `src/.env.example`에 있습니다.

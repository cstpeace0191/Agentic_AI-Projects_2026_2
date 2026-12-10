# 실행 방법

모든 명령은 `src/` 폴더에서, [build.md](build.md)대로 가상환경을 활성화한 상태를 기준으로 합니다.

## 필요한 환경 변수

| 이름 | 언제 필요한가 |
|---|---|
| `GOOGLE_API_KEY` (또는 `GEMINI_API_KEY`) | Gemini 모드와 재시도 실험에서만. 키 없는 시연·근거 스크립트·테스트는 필요 없음 |

키는 `src/.env`에 넣습니다(`cp .env.example .env`, Windows는 `copy .env.example .env` 후 값 입력). `.env`는 절대 커밋하지 않습니다.

## 실행 명령

```bash
# 1) 키 없는 시연: 세 시나리오 (각본 모델, 1초 이내)
python main.py

# 2) 실제 Gemini로 같은 시연
python -m dotenv run -- python main.py --model gemini-flash-latest

# 3) 테스트 48개, 그리고 규칙을 하나씩 깨뜨려 테스트가 잡는지 확인 (약 10초)
python -m unittest discover -s tests -v
python experiments/mutation_check.py           # → experiments/results/mutation_check.md

# 4) 슬라이드 근거 다시 만들기 (키 불필요, 결과는 experiments/results/*.md)
python experiments/replay_rewind_sample.py     # 슬라이드 7: 원본 ADK 예제 재현
python experiments/fault_injection.py          # 슬라이드 10: 장애 주입
python experiments/trace_events.py             # 슬라이드 11: 세션·장부·이벤트 추적

# 5) 재시도 실험
python experiments/rewind_retry_experiment.py --model demo                      # 키 없이 기준선
python experiments/rewind_retry_experiment.py --trials 20 --control-trials 10 \
    --out experiments/results/rerun.jsonl                                       # 실제 Gemini (약 10분)
python experiments/summarize.py experiments/results/rerun.jsonl                 # 요약표

# 6) saga/ 확장: 키 없는 시나리오 S1–S6 (결과는 experiments/results/saga_demo.md)
python -m saga.demo

# 7) saga/ 재시도 실험 (조건 4개)
python experiments/saga_retry_experiment.py --model demo --out experiments/results/saga-demo-rerun.jsonl   # 키 없이 기준선
python experiments/saga_retry_experiment.py --trials 10 --out experiments/results/saga-rerun.jsonl       # 실제 Gemini
```

- `main.py`는 `.env`를 스스로 읽지 않으므로 2)처럼 `python -m dotenv run --`으로 감싸거나 키를 환경 변수로 export합니다. 실험 스크립트는 `.env`를 직접 읽습니다(값은 출력하지 않음).
- 실험은 결과 파일에 이미 끝난 시행을 건너뛰므로, 새로 돌릴 때는 `--out`으로 새 파일을 지정합니다. 제출본의 `experiments/results/gemini-flash-latest.jsonl`은 50회가 모두 끝난 원본 결과입니다.

## 입력·출력 예시

입력은 코드에 고정된 요청 `회의실 A를 15:00에 예약하고 최종 확정해줘.`입니다. 각 블록의 마지막 줄이 결과입니다.

```text
[기본 되감기]
  ...
  최종 상태  세션 예약 ID 없음 · 활성 예약 1건      # 세션은 비었는데 회의실은 잡혀 있음
[보상 후 되감기]
  ...
  최종 상태  세션 예약 ID 없음 · 활성 예약 0건      # 취소 후 되감기: 회의실도 풀림
[정상 확정]
  ...
  최종 상태  세션 예약 ID 있음 · 활성 예약 1건
```

전체 출력은 [features.md](features.md#실행-화면)에 있습니다.

재시도 실험 실행 중에는 시행마다 한 줄씩 출력합니다. 아래는 실제 실행 로그의 두 줄입니다(앞의 7회가 끝난 뒤 이어서 실행한 부분).

```text
[  1/43] rewind_only #2  t1 calls=1 holds 1->1->2  t2 prompt=1 double=True  10.29s
[  2/43] compensate  #2  t1 calls=1 holds 1->0->1  t2 prompt=1 double=False  9.78s
```

`holds a->b->c`는 1턴 후, 복구 후, 재시도 후의 가예약 수입니다.

## `execution_files/` 실행 방법

| 환경 | 방법 |
|---|---|
| macOS / Linux (bash) | `bash execution_files/run_demo.sh` · `run_tests.sh` · `run_evidence.sh` · `run_experiment.sh` · `run_saga_experiment.sh` |
| Windows | 스크립트 대신 위 “실행 명령”을 `src\.venv\Scripts\activate` 후 그대로 실행 |

스크립트는 `src/.venv`가 없으면 `python3`로 만들고 고정 버전을 설치합니다(처음 한 번은 인터넷 연결 필요). Python 3.11 이상이 필요하며, `python3`가 더 낮은 버전이면(예: macOS 기본 `/usr/bin/python3` 3.9) 멈추고 안내합니다. 이때는 `PYTHON=python3.12 bash execution_files/run_demo.sh`처럼 인터프리터를 지정합니다. `run_experiment.sh`와 `run_saga_experiment.sh`는 `src/.env`에 키가 있어야 합니다.

## 알려진 문제

- **`zsh: command not found: python`**: macOS에는 `python` 명령이 없고 `python3`만 있습니다. 가상환경이 켜져 있지 않다는 뜻이므로, `src/`에서 `source .venv/bin/activate`를 실행해 프롬프트 앞에 `(.venv)`가 붙는지 확인하세요. `.venv`가 아직 없으면 [build.md](build.md)대로 만들거나 `bash execution_files/run_demo.sh`를 먼저 실행합니다. 활성화 없이 `.venv/bin/python main.py`처럼 직접 불러도 됩니다.
- **`main.py`의 구조적 한계**(같은 슬롯 이중 예약, 쓰고 타임아웃된 가예약, 여러 턴 되감기 시 마지막 1건만 취소)는 `main.py`에 그대로 있습니다. 이 셋은 `saga/`에서 고쳤습니다([architecture.md](architecture.md#확장-saga-위-한계를-고친-버전)).
- **`saga/`의 가예약에는 만료 시간이 없습니다**: 보상되지 않은 가예약은 그 슬롯을 계속 막습니다.
- **Gemini 모드에서 도구를 부르지 않으면** `main.py`가 “ADK 도구가 가예약을 만들지 못했습니다.” 오류로 멈춥니다(실험 50회에서는 매번 호출함).
- **`gemini-flash-latest`는 별칭**이라 가리키는 모델이 바뀔 수 있습니다. 실험 결과는 `gemini-3.8-flash` 기준입니다.
- **429/5xx와 멈춘 연결**: 실험 스크립트는 호출 단위로 최대 6번 재시도하고, 한 시행이 300초를 넘기면 오류로 기록한 뒤 다음 시행으로 넘어갑니다. 일일 할당량을 넘으면 멈추고, 같은 명령으로 이어서 실행할 수 있습니다.
- **출력이 한국어**입니다(`main.py`). 영어 대응표는 [README-EN](../README-EN.md#-demo)에 있습니다.
- **옮긴 가상환경**: 폴더를 옮기면 `.venv`를 다시 만들어야 합니다([build.md](build.md#주의)).

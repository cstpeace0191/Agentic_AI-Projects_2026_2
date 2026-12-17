# 실행 방법

환경 변수는 필수가 아닙니다. 선택 항목은 `src/.env.example`에 이름만 적어 두었습니다 (`JETSON_HOST`, `JETSON_DIR`, `SSP_MODEL`, `SSP_HOST`, `SSP_PORT`, `HF_HOME`). `JETSON_DIR`는 Jetson 홈 아래 작업 폴더 이름이고 기본값은 `screenspot-pro`입니다. API 키는 쓰지 않습니다.

## 1. 라이브 데모

**(a) Jetson에서 실행하고 맥 브라우저로 보기 (발표에 쓴 방식)**

```bash
# Jetson 쪽에 ssp-demo:26.05 이미지와 ~/.cache/huggingface 에 모델이 있어야 합니다 (build.md)
JETSON_HOST=<ssh-alias> ./execution_files/run_demo.sh start   # 약 20초 뒤 브라우저가 열림
JETSON_HOST=<ssh-alias> ./execution_files/run_demo.sh stop    # 끝나면 GPU 반납
```

**(b) 한 대에서 바로 실행 (CUDA GPU 또는 Apple Silicon)**

```bash
cd src && python fetch_data.py examples && python demo/app.py   # http://127.0.0.1:7860
```

- 입력: 예시 선택 또는 스크린샷 붙여넣기(⌘V), 영어 지시문, 호출당 토큰 상한, 방식(둘 다 / 축소 / 확대)
- 출력: 정답 박스(예시일 때)·축소 결과(빨간 X)·확대 결과(초록 원)를 그린 이미지, 확대 컷, 호출별 이미지 토큰·비전·prefill·decode 시간 표

예시 출력 (Thor, Windows 설정 예시, 호출당 1,280토큰):

| 호출 | 이미지 토큰 | 비전 | prefill | decode | 합계 |
|---|---|---|---|---|---|
| 축소 (한 번에) ✅ | 1,222 | 0.36s | 0.22s | 0.42s | 1.00s |
| 확대 탐색 합계 (3단계) ✅ | 3,090 | 0.88s | 0.57s | 1.25s | 2.71s |

## 2. 실험 재현 (Jetson)

Jetson의 작업 폴더 구성:

```
~/screenspot-pro/
├── ScreenSpot-Pro-GUI-Grounding/   # 공식 저장소 clone
├── data/ScreenSpot-Pro/            # fetch_data.py dataset
├── src/experiments/ 의 *.py 와 scripts/*.sh 를 이 폴더에 복사
└── results/
```

| 실험 | 명령 (Jetson의 ~/screenspot-pro 에서) | 소요 (Thor MAXN) |
|---|---|---|
| E1·E2 해상도 스윕 | `./run_sweep.sh` | 약 40분 |
| 검증 (공식 코드) | `python run_official_subset.py --repo ... --data ... --n 200 --out results/verify/official_native.jsonl` (컨테이너 안) | 약 25분 |
| E3 축소 vs 확대 | `./run_e3.sh` | 약 37분 |
| E4 에너지·SM 제한 | `./run_e4.sh` 후 `./run_e4b.sh` | 약 85분 |
| E5 GPU 공유 | `./run_e5.sh` (C5는 `./run_e5_c5_retry.sh`) | 약 60분 |

모든 스크립트는 `setsid nohup ./run_xxx.sh &` 로 띄우면 SSH가 끊겨도 계속 돌고, 진행 상황은 `results/<실험>/STATUS`에 남습니다.

## 3. 분석 다시 하기 (어디서나, GPU 불필요)

학번 폴더(`students/1102686029/`)에서 실행합니다.

```bash
python3.12 -m venv .venv && source .venv/bin/activate && pip install -r src/requirements.txt
python src/fetch_data.py annotations --out data/ScreenSpot-Pro   # 정답 박스 JSON만 (약 1 MB, 대상 크기 표에 필요)
./execution_files/reproduce_analysis.sh     # others/results 의 로그로 모든 표·그래프 재생성 (약 1분)
```

- 정답 박스 JSON이 없으면 `reproduce_analysis.sh`가 자동으로 받고, 받지 못하면 에러를 내고 멈춥니다.
- 스크립트는 `PYTHONUTF8=1`로 실행되므로 Windows(Git Bash/WSL)에서도 같은 표가 나옵니다.
- 그래프의 한글은 설치된 한국어 글꼴(AppleGothic, 맑은 고딕, 나눔고딕, Noto Sans CJK KR)로 그립니다. 한국어 글꼴이 없는 Linux에서는 `sudo apt install fonts-nanum`을 먼저 실행하세요.

## 4. ADK 에이전트 (`src/agent/`)

준비: Google AI Studio에서 Gemini API 키를 만들어 `src/agent/.env`에 `GOOGLE_API_KEY=...` 한 줄을 넣습니다(`.env`는 올리지 않음).

```bash
cd src/agent
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
JETSON_HOST=<ssh-alias> ./start_ground_server.sh        # Jetson에서 위치 찾기 서버 + SSH 터널 (7861)
.venv/bin/adk web .                                      # 브라우저 UI: http://127.0.0.1:8000 → gui_agent
.venv/bin/python run_agent.py vivado_windows_54 --slo 3  # 터미널에서 한 샘플 실행 (단계별 호출 출력)
.venv/bin/python run_agent.py --ids-file eval_ids.txt --slo 3 --out results/agent_slo3.jsonl   # 33개 평가
```

입력 예: `Sample vivado_windows_54. Use the instruction stored with the sample. SLO: 3 seconds of on-device time.`
출력 예: `load_screen → check_resources → select_config → propose_regions → ground_on_device → verify_click ×2 → submit_click`, 최종 좌표와 기기 내 GPU 시간(약 1.6초).

## 알려진 문제

- **공식 Qwen2.5-VL 래퍼의 `max_length=2048`**: transformers 4.57에서 원본 해상도 입력(모두 2,048토큰보다 김: 이미지 토큰 2,691~26,015개)이 들어오면 `ValueError`로 멈춥니다. `run_official_subset.py`는 이 값만 40,000으로 늘립니다.
- **Jetson Thor + MPS**: Qwen2.5-3B를 SM 8개·10개(MPS 40~55%)로 제한하면 `CUBLAS_STATUS_EXECUTION_FAILED`가 납니다. 4개·12개는 정상입니다. 재현: `scripts/be_pct_probe.sh`.
- **맥(16 GB)에서 직접 실행**: 호출당 15~30초 걸리고 메모리 부족으로 시스템이 느려질 수 있습니다. 데모는 Jetson에서 돌리는 것을 권장합니다.
- **VIN 센서**: INA238 VIN 값이 GPU+CPU 레일 합보다 작게 나와 에너지 계산에서 제외했습니다.
- **Gemini 무료 등급**: 요청이 몰리면 503/429가 나며, 에이전트가 자동으로 재시도합니다(요청 하나 20~50초). `gemini-2.5-flash`는 새 키에서 쓸 수 없어 `gemini-3.5-flash-lite`를 씁니다(`AGENT_MODEL`로 변경 가능).
- **에이전트 결과의 변동**: 계획·검증을 맡는 Gemini는 `temperature=0`에서도 답이 매번 완전히 같지 않습니다. 그래서 `run_agent.py`를 다시 돌리면 샘플별 정답 여부와 33개 정확도가 실행마다 조금 달라질 수 있습니다. 발표에 쓴 실행 기록은 `others/results/agent/`에 있습니다.
- 첫 호출은 GPU 커널 준비 때문에 느립니다. 데모 앱은 시작할 때 워밍업합니다.

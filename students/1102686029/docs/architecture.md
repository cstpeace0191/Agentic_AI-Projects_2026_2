# SW 구조

## 전체 구성

```
                    ┌──────────────── Jetson AGX Thor (컨테이너: NVIDIA PyTorch 26.05 + transformers 4.57.1) ────────────────┐
 ScreenSpot-Pro     │                                                                                                         │
 images/ + annot. ──┼─► experiments/ssp_profile.py   해상도 상한별 1회 그라운딩 + 단계별 시간 (비전 hook, TTFT streamer)        │
                    │   experiments/ssp_zoom.py      확대 탐색 (quad / center, 깊이 1~3), 호출별 시각·좌표·정답 기록              │
                    │   experiments/run_official_subset.py  공식 래퍼·채점 함수로 같은 샘플 재실행 (검증)                        │
                    │   experiments/be_llm.py        BE 부하: Qwen2.5-3B 배치 생성 반복, 반복마다 시각 기록                     │
                    │   scripts/*_inner.sh           컨테이너 안 MPS 데몬(전용 pipe 디렉터리) + SM 비율 설정                     │
                    │                                                                                                         │
                    │ (호스트) experiments/power_sampler.py   INA3221/INA238 전력 센서 20 ms 샘플링 → CSV                        │
                    └──────────────────────────────┬──────────────────────────────────────────────────────────────────────────┘
                                                   │ JSONL (샘플별·호출별) + power.csv + STATUS
                                                   ▼
                    analysis/analyze_sweep.py · analyze_e3.py · analyze_e4.py · analyze_e5.py · viz_cases.py   → 요약표(.md) + 그래프
                    analysis/p1_sim.py   로그 재생 정책 시뮬레이터 (고정 / anytime / P1 자원 무시·인지 / 조기 종료)

 데모:  Mac 브라우저 ──SSH 터널(7860)──► Thor 컨테이너 demo/app.py (Gradio) ─► demo/grounder.py (Qwen2.5-VL-3B)
```

## 모듈·파일별 역할

| 파일 | 역할 |
|---|---|
| `src/experiments/ssp_profile.py` | 공식 프롬프트(`get_qwen2_5vl_prompt_msg`)와 같은 입력으로 1회 그라운딩. `--max_pixels`로 해상도 상한. 비전 인코더에 forward hook, `generate()`에 streamer를 달아 비전 / prefill / decode 시간을 CUDA 동기화 후 측정 |
| `src/experiments/ssp_zoom.py` | 1단계는 전체 화면 축소, 이후 단계는 찍은 점 주변을 잘라 다시 질의. `quad`(공식 IterativeFocusing과 같은 4분할)과 `center`(점 중심 절반 크기) 전략. 호출마다 wall-clock 시각을 남겨 전력 로그와 맞춤 |
| `src/experiments/run_official_subset.py` | 저장소의 `Qwen2_5VLModel`과 `eval_sample_positive_gt`를 그대로 import해 같은 샘플을 실행 (변경: 오프라인 캐시 경로, `max_length`) |
| `src/experiments/power_sampler.py` | sudo 없이 sysfs hwmon에서 VDD_GPU, VDD_CPU_SOC_MSS, VIN 읽기 |
| `src/experiments/be_llm.py` | Best-effort GPU 부하. 준비되면 `.ready` 파일을 만들어 MC 측정을 시작하게 함 |
| `src/experiments/scripts/` | 실험별 실행 스크립트 (E2 `run_sweep.sh`, E3 `run_e3.sh`, E4 `run_e4*.sh`, E5 `run_e5*.sh`), MPS 시험 `mps_test.sh`, SM 개수별 cuBLAS 실패 탐지 `be_pct_probe.sh` |
| `src/experiments/docker/` | 실험 이미지(`Dockerfile`)와 데모 이미지(`Dockerfile.demo`, + gradio) |
| `src/analysis/*.py` | 결과 표와 그래프. `p1_sim.py`는 2-fold 교차검증으로 정책을 정하고 평가 |
| `src/demo/grounder.py` | 데모용 그라운더: 장치 자동 선택(cuda / mps / cpu), 단계별 시간, center 확대 탐색 |
| `src/demo/app.py` | Gradio UI: 예시 선택 / 스크린샷 붙여넣기, 축소 vs 확대 비교, 결과 그림과 시간 표. 시작 시 워밍업 |
| `src/demo/demo_thor.sh` | 코드 동기화 → Thor 컨테이너 실행 → 워밍업 대기 → SSH 터널 → 브라우저 열기 |

## 에이전트 관점의 호출 흐름 (확대 탐색)

```
지시문 + 스크린샷
  └─ 1단계: 전체 화면을 토큰 상한에 맞게 축소 → Qwen2.5-VL → <tool_call> left_click (x, y)
       └─ 2단계: (x, y) 중심으로 가로·세로 절반 크기 영역을 잘라 다시 질의 → 좌표를 원래 화면 좌표로 변환
            └─ 3단계: 다시 절반 → 최종 클릭 좌표
  (anytime: 지연 목표가 오면 그때까지 끝난 단계의 좌표를 반환)
```

실험과 Gradio 데모는 외부 API를 호출하지 않습니다. 모든 모델은 로컬에서 실행합니다. 외부 API(Gemini)를 쓰는 것은 아래 ADK 에이전트뿐입니다.

## ADK 에이전트 (`src/agent/`)

P1(SLO·자원 인지 설정 선택)을 Google ADK로 만든 실제 에이전트입니다. 논문의 ScreenSeekeR처럼 **계획하는 LLM**과 **위치를 찾는 모델**을 나누고, 위치 찾기는 기기 안(Jetson)에서 합니다.

```
 노트북: Google ADK LlmAgent (Gemini 3.5 Flash-Lite, temperature 0)
   │  before_tool_callback = slo_guardrail   ← 남은 SLO 예산보다 비싼 Thor 호출을 막음
   ├─ load_screen(sample_id)          ─┐
   ├─ check_resources()                │  HTTP (SSH 터널 7861)
   ├─ select_config(slo, sm_share)     │  E3·E4 측정 프로파일에서 토큰 상한·확대 깊이 선택 (P1)
   ├─ propose_regions(instruction)     │  Gemini 비전: 전체 화면에서 후보 영역 1~3개
   ├─ ground_on_device(...)           ─┼─► Jetson AGX Thor: thor/ground_server.py (FastAPI)
   ├─ verify_click(x, y)               │        └─ Qwen2.5-VL-3B center 확대 탐색 (demo/grounder.py)
   └─ submit_click(x, y)              ─┘  Gemini 비전: 클릭 주변 확대 화면 검증, 틀리면 보정 좌표 제안
```

| 파일 | 역할 |
|---|---|
| `src/agent/gui_agent/agent.py` | `root_agent`(LlmAgent), 도구 7개, SLO 가드레일 콜백, 측정 프로파일 표 |
| `src/agent/thor/ground_server.py` | Jetson에서 도는 위치 찾기 서버: `/load`, `/preview`, `/ground`(영역 안 확대 탐색), `/resources`, `/score`(평가 전용, 에이전트에는 노출하지 않음) |
| `src/agent/run_agent.py` | ADK `InMemoryRunner`로 샘플을 돌리고 단계별 호출과 정답 여부를 JSONL로 기록 |
| `src/agent/start_ground_server.sh` | Jetson 컨테이너에서 서버 실행 + SSH 터널 |

- 세션 상태(`tool_context.state`): `image_id`, `regions`, `slo_s`, `sm_share`, `on_device_s`(누적 GPU 시간), `last_point`, `final_point`
- SLO는 **기기 안 GPU 시간** 기준입니다. Gemini 호출 시간은 포함하지 않고 따로 기록합니다.

## 데이터 흐름과 형식

- 샘플 선택: 분야별 층화 추출, `random.Random(0)`. `--n 200` → 198개, `--n 96` → 96개, `--n 48` → 48개
- JSONL 한 줄 = 한 샘플: `id, group, ui_type, img_size, cap, steps{strategy:[{view, point, correct, t, tok, epoch}]}`
- `power.csv`: `epoch, gpu_mW, cpu_soc_mW, vin_mW`
- E5 BE 로그: `epoch_start, epoch_end, tokens` (반복마다)

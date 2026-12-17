# ScreenSpot-Pro를 온디바이스에서: 고해상도 GUI 그라운딩의 지연·에너지·GPU 공유 분석

**학번 1102686029 · 에이전틱 AI (2026 가을) 벤치마크 논문 리뷰 + 오픈소스 실행 과제**

**한국어** | [English](README-EN.md)

- 논문: Li et al., *ScreenSpot-Pro: GUI Grounding for Professional High-Resolution Computer Use* (2025, arXiv:2504.07981)
- 오픈소스: [likaixin2000/ScreenSpot-Pro-GUI-Grounding](https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding)

## 한 줄 요약

GUI 에이전트의 "눈"인 그라운딩 모델(Qwen2.5-VL-3B)을 **Jetson AGX Thor에서 직접 돌려**, 고해상도 화면에서 정확도·지연·에너지가 어떻게 바뀌는지 측정했습니다. 그리고 다른 AI 작업과 GPU를 같이 쓸 때의 간섭을 측정해, **지연 목표(SLO)와 GPU 자원 상태에 맞춰 해상도와 탐색 깊이를 고르는 방향(P1)**을 제안했습니다. 마지막으로 P1을 **Google ADK 에이전트**로 구현해, Gemini가 계획·검증하고 Thor가 위치를 찾는 구조에서 SLO 안에 정확도를 18% → 55%로 올렸습니다.

## 주요 결과 (Thor MAXN, 같은 샘플 재사용)

| 실험 | 결과 |
|---|---|
| E1·E2 해상도 스윕 (198개) | 토큰 상한 1,280 → 4,096: 정확도 5.6% → **16.2%**. 원본 해상도는 오히려 14.1%, 지연 4.2초(p95 10초). 원본에서 비전 인코더가 지연의 63% |
| 검증 | 공식 평가 코드와 198개 전부 같은 좌표·같은 판정 |
| E3 축소 vs 확대 탐색 | 점 중심 확대 3단계(호출당 1,280토큰): **20.2%**, 2.57초. 공식 4분할 방식은 깊어질수록 하락(11.1%) |
| E4 에너지·SM 제한 | 정답 1개당 에너지: 축소 4,096 837 J vs 확대 658 J. SM 25%에서 축소는 3.3배, 확대는 2.4배 느려짐 |
| E5 GPU 공유 (BE = 배치 LLM) | 분할 없음: 그라운딩 ×2.73. MPS + BE 25% 제한: ×1.22로 3초 목표 유지. Thor MPS에서 SM 8·10개 할당 시 cuBLAS 실패 발견 |
| **E6 ADK 에이전트** (33개, SLO 3초) | Gemini 계획 + Thor 위치 찾기 + 검증·보정 + SLO 가드레일: 정확도 18.2% → **54.5%**, 기기 내 GPU 시간 33개 모두 3초 이내 |
| P1 정책 시뮬레이션 | 자원을 무시한 설정 선택은 SM 50%·3초 목표에서 7%로 붕괴, 자원 인지 선택은 16% 유지. 같은 정확도에서 에너지 15~18% 절감 |

자세한 내용은 [docs/features.md](docs/features.md)를 보세요.

## 빠른 실행

```bash
cd src && pip install -r requirements.txt
python fetch_data.py examples          # 데모용 스크린샷 6장
python demo/app.py                     # 로컬 GPU/Apple Silicon에서 데모 (http://127.0.0.1:7860)
JETSON_HOST=<ssh-alias> ./demo/demo_thor.sh start   # Jetson에서 실행하고 맥 브라우저로 보기
```

Jetson 쪽 작업 폴더는 `JETSON_DIR` 환경 변수로 바꿀 수 있습니다(기본값 `screenspot-pro`). 실험 재현과 실행 환경은 [docs/build.md](docs/build.md), [docs/run.md](docs/run.md)를 보세요.

## 결과 재현

분석 표와 그래프는 GPU 없이 학번 폴더에서 다시 만들 수 있습니다.

```bash
pip install -r src/requirements.txt
./execution_files/reproduce_analysis.sh
```

- 대상 크기 표에 필요한 정답 박스 JSON(약 1 MB)은 스크립트가 자동으로 받습니다. 받지 못하면 빈 표를 만들지 않고 에러를 내고 멈춥니다.
- **E1~E5와 P1의 표(`summary.md`)는 몇 번을 실행해도 같은 파일로 나옵니다.** macOS, Linux(x86, ARM), 한국어 Windows 인코딩(cp949) 환경, 여러 `PYTHONHASHSEED`에서 확인했습니다.
- 그래프(`.png`)는 설치된 한국어 글꼴(AppleGothic, 맑은 고딕, 나눔고딕 등)로 그리기 때문에 운영체제마다 모양이 조금 다를 수 있지만 값은 같습니다. 한국어 글꼴이 없는 Linux에서는 `sudo apt install fonts-nanum`을 먼저 실행하세요.
- P1 표에서 두 fold가 서로 다른 설정을 고르면 "고른 설정" 줄에 둘 다 표시합니다(예: `zoom1280×3/zoom2048×2`).
- **E6 ADK 에이전트는 실행할 때마다 결과가 똑같이 나오지 않을 수 있습니다.** 계획·검증에 클라우드 LLM(Gemini)을 쓰는데, `temperature=0`으로 설정해도 Gemini의 답이 매번 같지는 않기 때문입니다. 그래서 다시 실행하면 샘플별 정답 여부와 33개 정확도(발표: 54.5%)가 조금 달라질 수 있습니다. 발표에 쓴 실행 기록(샘플별 결과, 도구 호출 순서)은 [others/results/agent/](others/results/agent/)에 그대로 있습니다.

(2026-12-17: 교수님 피드백을 반영해 P1 표가 실행마다 같게 나오도록 고쳤습니다. 숫자 결과는 바뀌지 않았습니다.)

## 폴더 안내

| 폴더 | 내용 |
|---|---|
| `src/experiments/` | 측정 스크립트 (해상도 스윕, 확대 탐색, 전력 샘플러, BE 부하, 실행 셸 스크립트, Dockerfile) |
| `src/analysis/` | 결과 분석·그래프·P1 정책 시뮬레이터 |
| `src/agent/` | **Google ADK 에이전트** (Gemini 계획 + Jetson 위치 찾기 서버, SLO 가드레일) |
| `src/demo/` | 라이브 데모 (Gradio): 축소 vs 확대 탐색, 단계별 지연 표시 |
| `presentation/` | 발표 자료 `1102686029_final.pptx`, `1102686029_final.pdf` |
| `docs/` | 기능, 구조, 빌드, 실행, 참고 문헌 |
| `execution_files/` | 실행 스크립트 (`run_demo.sh`, `reproduce_analysis.sh`) |
| `others/results/` | 실험 원본 로그 (샘플별 JSONL, 전력 CSV, 요약표) |
| `others/demo/` | 데모 영상 ([others/README.md](others/README.md) 참고) |

모델 가중치와 데이터셋은 올리지 않았습니다. `src/fetch_data.py`로 내려받습니다.

데모 영상 (Google Drive): https://drive.google.com/drive/folders/1gS-QhFFcZ1tXcvhvYAWkyrJMVIVMbi3n?usp=sharing

데모 영상: [others/demo/demo_zoom_search.mp4](others/demo/demo_zoom_search.mp4) (13초, Thor 실행 기록(E3)을 재구성한 영상, 발표 자료 13쪽에도 포함)

ADK 에이전트 실행 녹화: [others/demo/demo_adk_agent.mp4](others/demo/demo_adk_agent.mp4) (23초, `adk web`에서 에이전트가 도구를 차례로 호출하는 화면, 발표 자료 27쪽)

실제 실행 녹화: [others/demo/demo_live_thor.mp4](others/demo/demo_live_thor.mp4) (47초, Thor에서 데모 앱(`src/demo/app.py`)을 실제로 실행한 화면. PowerPoint·VS Code 예시)

# 참고 문헌과 사용한 도구

## 논문

- K. Li et al., "ScreenSpot-Pro: GUI Grounding for Professional High-Resolution Computer Use," arXiv:2504.07981, 2025.
- S. Bai et al., "Qwen2.5-VL Technical Report," arXiv:2502.13923, 2025.

## 오픈소스와 데이터 (라이선스)

| 이름 | 사용한 부분 | 라이선스 |
|---|---|---|
| [ScreenSpot-Pro-GUI-Grounding](https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding) | 공식 Qwen2.5-VL 프롬프트(`models/qwen2_5vl.py`, `src/demo/third_party/`에 사본), 채점 함수, IterativeFocusing 탐색 방식 | 저장소의 LICENSE 파일 참고 |
| [ScreenSpot-Pro 데이터셋](https://huggingface.co/datasets/likaixin/ScreenSpot-Pro) | 평가 이미지·정답 (저장소에는 올리지 않음) | 데이터셋 카드 참고 |
| [Qwen2.5-VL-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct), [Qwen2.5-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) | 그라운딩 모델, BE 부하 모델 | 모델 카드의 라이선스 참고 |
| [Hugging Face Transformers](https://github.com/huggingface/transformers) 4.57.1 | 모델 실행 | Apache-2.0 |
| [PyTorch](https://pytorch.org) / NVIDIA PyTorch 컨테이너 26.05 | 실행 환경 | BSD-3 / NVIDIA 라이선스 |
| [Gradio](https://github.com/gradio-app/gradio) 6.17.3 | 데모 UI | Apache-2.0 |
| CUDA MPS (NVIDIA) | SM 비율 제한 | NVIDIA 드라이버 구성 요소 |
| [Google ADK (Agent Development Kit)](https://github.com/google/adk-python) 2.15.1 | 에이전트 구현 (`LlmAgent`, 함수 도구, `before_tool_callback`, `InMemoryRunner`, `adk web`) | Apache-2.0 |
| [Google Gen AI SDK](https://github.com/googleapis/python-genai) 2.34.0 / Gemini API (`gemini-3.5-flash-lite`) | 에이전트의 LLM, 영역 제안·클릭 검증용 비전 호출 | Apache-2.0 / Gemini API 약관 |
| [FastAPI](https://github.com/fastapi/fastapi) | Jetson 위치 찾기 서버 | MIT |

## 공식 문서

- NVIDIA, *Multi-Process Service* 문서 (`CUDA_MPS_ACTIVE_THREAD_PERCENTAGE`)
- NVIDIA Jetson Linux 개발자 가이드: 전력 모드(nvpmodel), 전력 모니터(INA3221)
- Google ADK 문서 (adk.dev): Agents, Function Tools, Callbacks, `adk web` / 강의 자료 10~13주 "Google ADK Agent Programming"

## 사용한 AI 도구와 활용 범위

- **Claude Code (Anthropic)**: 실험 스크립트·분석 스크립트·데모 코드 작성, Jetson 원격 실행 관리, 결과 표·그래프 정리, 문서와 발표 자료 초안 작성에 사용했습니다.
- **Gemini (Google)**: ADK 에이전트 안에서 계획(영역 제안)과 클릭 검증을 하는 모델로 사용했습니다(실행 시 호출, 개발 도구 아님).
- 실험 설계(어떤 조건을 비교할지), 연구와의 연결 방향, 결과 해석과 최종 판단은 학생이 했습니다.
- 모든 수치는 실제 측정 로그(`others/results/`)에서 나왔고, 분석 스크립트로 다시 만들 수 있습니다.

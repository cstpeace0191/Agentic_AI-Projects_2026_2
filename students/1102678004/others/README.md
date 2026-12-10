# 기타 파일

실험 원본 결과와 요약표는 소스와 함께 [`../src/experiments/results/`](../src/experiments/results/)에 있습니다.

| 결과 파일 | 내용 |
|---|---|
| `gemini-flash-latest.jsonl` | 실제 Gemini 재시도 실험 원본 (50회, 시행당 한 줄, LLM 요청·응답 기록 포함) |
| `summary-gemini-flash-latest.md` | 위 결과의 요약표 (Wilson 신뢰구간, Fisher 검정) |
| `demo.jsonl`, `summary-demo.md` | 같은 절차를 각본 모델로 돌린 기준선 |
| `replay_rewind_sample.md`, `fault_injection.md`, `trace_events.md` | 슬라이드 7·10·11 근거 |
| `saga-gemini-flash-latest.jsonl`, `summary-saga-gemini-flash-latest.md` | 2차 실험(`saga/`, 조건 4개 × 10회) 원본과 요약표 |
| `saga-demo.jsonl`, `summary-saga-demo.md` | 2차 실험의 각본 모델 기준선 |
| `saga_demo.md` | `saga/` 시나리오 S1–S6 (`main.py` 방식과 나란히) |
| `mutation_check.md` | 규칙 8개를 하나씩 깨뜨렸을 때 실패하는 테스트 (`experiments/mutation_check.py`) |

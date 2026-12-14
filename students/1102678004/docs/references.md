# 참고 문헌

## 논문

1. Edward Y. Chang, Longling Geng. **SagaLLM: Context Management, Validation, and Transaction Guarantees for Multi-Agent LLM Planning.** *PVLDB* 18(12):4874–4886, 2025. doi:10.14778/3750601.3750611. <https://www.vldb.org/pvldb/vol18/p4874-chang.pdf>
   - 이 프로젝트가 적용한 부분: Saga 정의(식 1, §3.1), 보상 트랜잭션, 검증을 LLM 밖에 두는 원칙(§3.2), 복구 프로토콜(§4.5). 평가(§5, REALM-Bench 사례 연구)는 발표에서 비판적으로 검토했습니다.
2. Hector Garcia-Molina, Kenneth Salem. **Sagas.** *Proceedings of the 1987 ACM SIGMOD International Conference on Management of Data*, pp. 249–259, 1987. doi:10.1145/38713.38742
   - `saga/`에 적용한 부분: 단계 T₁…Tₙ마다 보상 C를 짝짓고, 실패하면 실행의 역순으로 보상하며, 보상은 여러 번 실행해도 안전해야 한다는 정의.
3. Longling Geng, Edward Y. Chang. **REALM-Bench: A Real-World Planning Benchmark for LLMs and Multi-Agent Systems.** arXiv:2502.18836, 2025. (SagaLLM의 평가에 쓰인 벤치마크)
4. Edward Y. Chang, Longling Geng. **ALAS: A Stateful Multi-LLM Agent Framework for Disruption-Aware Planning.** arXiv:2505.12501, 2025. (SagaLLM이 세부 구현을 미룬 후속 논문)

## 공식 문서

- Google ADK Rewind (세션 되감기, 한계 포함): <https://adk.dev/sessions/session/rewind/>
- Google ADK Gemini 모델 설정: <https://adk.dev/agents/models/google-gemini/>
- ADK 소스 (v2.16.0) — 발표에서 분석한 파일: `runners.py`(`rewind_async`), `sessions/_rewind_utils.py`, `events/_rewind_events.py`, `agents/context.py`, `sessions/state.py`, `flows/llm_flows/tools/_caller.py`: <https://github.com/google/adk-python/tree/v2.16.0/src/google/adk>

## 참고·사용한 오픈소스

| 이름 | 버전 | 라이선스 | 사용 방식 |
|---|---|---|---|
| Google ADK (`google-adk`) | 2.16.0 | Apache-2.0 | 에이전트·러너·세션·되감기 |
| ADK `rewind_session` 예제 | v2.16.0 | Apache-2.0 | 원본 프로젝트. `agent.py`를 그대로 `src/experiments/adk_sample/`에 포함(라이선스 전문 동봉). 이 프로젝트의 `main.py`는 이 예제의 실행 흐름을 바탕으로 작성 |
| Google Gen AI SDK (`google-genai`) | 3.7.0 | Apache-2.0 | Gemini 호출, 메시지 타입 |
| python-dotenv | 1.2.4 | BSD-3-Clause | 실험 스크립트의 `.env` 읽기, `python -m dotenv run` |
| SQLite (파이썬 표준 라이브러리 `sqlite3`) | 3.50 | Public domain | `saga/store.py`의 장부. 부분 인덱스(`CREATE UNIQUE INDEX … WHERE`)와 `ON CONFLICT … DO UPDATE` 사용 |

전체 의존성 목록은 `src/requirements-lock.txt`에 있습니다.

## 통계 방법

- 비율의 95% 신뢰구간: Wilson score interval
- 조건 간 비교: 양측 Fisher 정확 검정
- 두 함수 모두 `src/experiments/summarize.py`에 표준 라이브러리(`math.comb`)로 직접 구현했고, `tests/test_retry_experiment.py`가 보고된 값을 검사합니다.

## 사용한 AI 도구와 활용 범위

- **Claude Code (Anthropic, Claude Opus 5.5)**를 다음 작업에 사용했습니다.
  - 코드 분석: 프로젝트 코드와 ADK 소스(`rewind_async` 내부 동작) 읽기, 동작 추적
  - 실험·검증 코드 작성: `src/experiments/`의 재시도 실험·요약 스크립트, 근거 스크립트 3개, 뮤테이션 검사(`mutation_check.py`), `src/tests/` 테스트
  - 검토와 수정: 프로젝트 전체 검토, 그 결과로 찾은 `saga/`의 버그 수정(보상이 계속 실패하면 그 자리에서 중단, 예외로 끝난 턴은 확정하지 않고 롤백)
  - 확장 구현: `src/saga/`(SQLite 장부, 보상 코디네이터, 3도구 에이전트, 시나리오 S1–S6)와 `saga_retry_experiment.py`
  - 실험 실행: 실제 Gemini 재시도 실험 2종(키는 `.env`에서만 읽고 출력하지 않음)
  - 문서·발표 자료: 발표 슬라이드 제작과 발표자 노트, 이 `docs/` 문서와 README 초안
- 모든 수치는 위 스크립트를 실제로 실행해 얻은 값이며, 결과 파일(`src/experiments/results/`)이 함께 제출됩니다.

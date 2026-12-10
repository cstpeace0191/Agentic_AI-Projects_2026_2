# AI가 잡은 회의실, Ctrl+Z로 취소할 수 있을까?

Google ADK 에이전트가 회의실 A를 가예약한 뒤 최종 확정에 실패하는 상황을 시연합니다. 예약 ID는 ADK 세션에, 회의실을 점유하는 가예약은 별도의 파이썬 딕셔너리에 기록합니다. 앱은 이 장부를 가상의 예약 시스템으로 사용합니다.

## 실행

Python 3.11 이상에서 실행합니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

기본 모드는 정해진 모델 응답으로 ADK의 도구 호출, 세션 저장, 되감기를 실행합니다. API 키 없이 같은 시연 결과를 반복할 수 있습니다. Gemini API를 연결하려면 `GOOGLE_API_KEY`를 설정하고 `python main.py --model gemini-flash-latest`로 실행합니다. [ADK Gemini 설정](https://adk.dev/agents/models/google-gemini/)

## 시연 순서와 기대 결과

세 번 모두 빈 세션과 빈 장부에서 같은 예약을 요청합니다. 최종 확정 응답은 각 시나리오에서 정해 둔 성공 또는 실패 값입니다.

| 시나리오 | 최종 확정 | ADK 세션의 예약 ID | 장부의 활성 예약 |
|---|---|---|---:|
| 기본 되감기 | 실패 | 없음 | 1건 |
| 보상 후 되감기 | 실패 | 없음 | 0건 |
| 정상 확정 | 성공 | 있음 | 1건 |

`agent.py`의 `reserve_room`은 요청마다 ADK의 `invocation_id`를 예약 ID로 사용합니다. `main.py`는 확정에 실패하면 같은 요청 ID로 `rewind_async`를 호출합니다. ADK는 해당 요청 전의 세션 상태를 복구합니다. [원본 ADK `rewind_session` 예제](https://github.com/google/adk-python/tree/v2.16.0/contributing/samples/context_management/rewind_session) · [ADK Rewind 문서](https://adk.dev/sessions/session/rewind/)

## 논문을 적용한 부분

*SagaLLM*은 여러 단계의 작업이 실패했을 때 이미 완료한 작업의 효과를 상쇄할 수 있도록 작업별 보상 절차를 둡니다. 이 프로젝트는 가예약에 `cancel_booking`을 짝지었습니다. 개선 버전에서 확정이 실패하면 앱이 해당 ID의 가예약을 해제한 뒤 세션을 되감습니다. 발표에서 검증할 규칙은 **실패한 요청은 자리를 비우고, 성공한 요청은 자리를 유지한다**는 것입니다. [SagaLLM §4.4–4.5 · PVLDB 2025](https://www.vldb.org/pvldb/vol18/p4874-chang.pdf#page=7)

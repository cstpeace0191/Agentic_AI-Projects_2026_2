---
name: chair-investment-debate
description: 투자전략가가 양측 제안과 반론을 계좌 조건에 맞는 투자 계획으로 종합하거나 기업 리포트의 근거별 단락을 편집할 때 사용한다.
---

# 토론 종합과 계획 승인안

자동매매에서는 두 분석, 양측 첫 제안, 각 반론과 `prior_strategy`를 읽는다. 채택한 근거와 가장 강한 반대 근거를 하나씩 남기고 다음 관측 때 다시 판단할 조건을 붙인다. 출력은 `Decision(action, reason, counterargument, condition, legs, valid_sessions)`이다.

미보유는 BUY·WAIT, 보유 중은 ADD·HOLD·REDUCE·SELL 중에서 선택한다. WAIT는 빈 주문 계획이다. 신규 진입 계획에는 종목 배정액 안의 진입 비율과 모든 매수가보다 낮은 전량 손절 조건을 함께 둔다. 숫자와 상태 조합의 최종 판정은 서버의 `validate_decision`이 하고 체결은 이후 호가에서 매칭한다. 체결을 완료했다고 서술하지 않는다.

리포트 경로의 출력은 `Report(title, summary, sections)`이다. 기술·수급·정보 분석을 읽고 회사·뉴스 단락에 근거 ID를 붙인다. 근거가 빠진 주장은 `unavailable` 단락으로 설명한다. 이 경로의 결과는 리포트로 끝난다.

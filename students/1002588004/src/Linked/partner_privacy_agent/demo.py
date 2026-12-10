"""A reproducible, labeled example for presenting the candidate-set change offline."""
from .cases import dataset


def replay():
    cases, calibration = dataset()
    case = cases["cal-01"]
    lines = [
        "### 합성 사례 시연 · 고정 원고, API 호출 없음",
        "가상 기관 다섯 곳의 공개 프로필입니다.",
        "",
        "| 후보 | 기관 · 지역 · 분야 · 시점 |", "|---|---|",
        *[f"| {p.id} | {p.description} |" for p in case.profiles],
        "",
        "| 버전 | 원고 발췌 | 단서와 일치한 후보 | 보존된 교훈 요소(수기 기준) |",
        "|---|---|---|---|",
    ]
    for number, probe in enumerate(p for p in calibration if p["case_id"] == case.id):
        draft = probe["draft"]
        fields = {p.id: set(p.description.split(" · ")) for p in case.profiles}
        observed = {word for words in fields.values() for word in words if word in draft}
        matches = [pid for pid, words in fields.items() if observed <= words]
        labels = probe["preserved"]
        lines.append(f"| v{number} | {draft} | {', '.join(matches)} | {sum(labels)}/{len(labels)} |")
    lines += ["", "v1에 추가된 ‘올봄’이 A와 B를 구분합니다. v2는 지역·분야·시점을 "
              "빼고 누락값 문제와 병합 전 검증 조치를 남깁니다."]
    return "\n".join(lines)


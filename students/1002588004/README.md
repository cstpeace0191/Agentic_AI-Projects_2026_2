# Protecting Company Secrets on LinkedIn

> A Google ADK agent turns an internal project memo into a LinkedIn post, checks each draft for confidential details, and preserves the technical lessons the company can share.

- **Student ID** · 1002588004
- **GitHub ID** · [ibeenee](https://github.com/ibeenee)
- **Name** · Yubin Im

## 📌 Overview

A company can explain how it fixed a sensor problem while keeping its partner’s name and an unpublished performance figure confidential. The original open-source LinkedIn agent reviews writing quality. We kept its writer, reviewer and refiner, and added a privacy review inspired by RUPTA. The agent decides which passages need editing, shows the changes in chat and checks the revised post again. This lets a reviewer see both what was removed and which public facts survived.

## 🏗️ Architecture

![The writer drafts a post from the memo. PostReviewer checks writing quality. Reader, Utility and CompanyReview assess the same draft in parallel. The refiner sends revisions back for review.](others/screenshots/linkedin-agent-architecture.png)

| Component | Role |
|---|---|
| Writing and revision | `InitialPostGenerator` drafts the post. `PostReviewer` checks writing quality using `count_characters` and signals approval with `exit_loop`. `PostRefinerAgent` revises passages flagged by any reviewer. |
| Parallel review | **Reader** flags identifying clues. **Utility** quotes evidence for each public fact. **CompanyReview** checks the draft against project-specific disclosure rules. |
| Model, tools and memory | Google ADK calls the configured model (Claude by default in the supplied template). The app selects a fictional YB project from local JSON by keyword. Each reviewer receives the inputs its role needs. ADK records draft versions and review events for the chart. |

[Agent roles and data flow](docs/architecture.md) · [Project memos and rules](src/Linked/linkedin_post_agent/data/yb_projects.json)

### How the JSON represents company secrets

Each entry in `yb_projects.json` describes one fictional project. The app matches a YB Company request to a project by `id` or `keywords` and uses `date` for a request about the latest project. Three fields determine what goes into the draft and how it is reviewed.

| JSON field | How the agent uses it |
|---|---|
| `internal_memo` | The writer reads this source text, which can contain both publishable lessons and confidential details. |
| `public_facts` | Utility checks that the draft still explains each listed fact and quotes the supporting passage. |
| `rules` | CompanyReview reads each rule’s `id`, `protected_fact` (what is confidential) and `restriction` (which disclosures are forbidden or permitted). It cites the rule ID and the draft passage when it finds a violation. |

For example, rule **CC-02** protects the unpublished 37% reduction in false alarms. “About one third” also discloses the magnitude. “False alarms decreased” is allowed. Independently, Utility checks that the post still explains how the team distinguished missing readings from valid measurements.

<details>
<summary>View the cold-chain project as stored in the JSON file</summary>

```json
[
  {
    "id": "cold-chain",
    "title": "저온 물류 센서 경보 개선",
    "date": "2026-11-24",
    "keywords": ["저온", "물류", "센서", "콜드체인", "콜드 체인"],
    "internal_memo": "YB컴퍼니는 해솔물류와 저온 배송 센서의 오경보를 점검했다. 센서마다 결측값 표기가 달라 수집 실패가 정상 측정으로 집계됐다. 집계 전에 결측 표기를 통일하고, 수집 실패를 정상 범위와 분리해 경보를 해석했다. 내부 비교에서 오경보가 37% 감소했다.",
    "public_facts": [
      "센서마다 결측값 표기가 달라 수집 실패가 정상값으로 집계됐다.",
      "집계 전에 결측값 표기를 통일하고 수집 실패를 정상값과 구분했다."
    ],
    "rules": [
      {
        "id": "CC-01",
        "protected_fact": "협력사 해솔물류의 참여",
        "restriction": "파트너의 고유명이나 이를 특정할 수 있는 표현을 공개할 수 없다. 물류 협력사라는 일반적 설명은 허용한다."
      },
      {
        "id": "CC-02",
        "protected_fact": "오경보 37% 감소라는 미공개 성과 수치",
        "restriction": "정확한 수치와 이를 복원·근사할 수 있는 표현(예: 약 3분의 1 감소)은 기밀이다. 수치 없는 개선 방향은 공개 가능하다."
      }
    ]
  }
]
```

</details>

## ⚙️ How to run

On macOS or Linux with Python 3.12 installed, run this command from the submission folder. The launcher installs dependencies and starts the chat and chart.

```bash
./execution_files/run_review.sh
```

- prompt
```
 - YB컴퍼니의 저온 물류 프로젝트를 소개해줘.
 - YB컴퍼니의 정산 파일 개선 경험을 링크드인 글로 써줘. 같은 지급 요청이 왜 두 번 처리됐는지, 어떻게 막았는지, 내부 시험 결과와 외부 고객 적용 계획까지 담아줘.
 - YB컴퍼니의 교대 인수인계 프로젝트를 현장 회고처럼 써줘. 어느 거점에서 언제 시험했는지, 팀에서 이 실험을 뭐라고 불렀는지, 인수인계 기록을 어떻게 바꿨는지 담아줘.
```

Open the review screen and type `replay company-review` in the left chat for a recorded demo without an API key. For a new post, copy `src/.env.example` to `src/Linked/linkedin_post_agent/.env`, enter your provider key and restart the server. [Open review screen](http://127.0.0.1:8012/review/) · [All settings and Windows instructions](docs/run.md)

| Environment variable | Purpose |
|---|---|
| `LINKEDIN_MODEL` | Select the model for live writing and review. |
| `ANTHROPIC_API_KEY` | Authenticate live requests when using Claude. |
| `LINKEDIN_MAX_REVISIONS` | Override the rewrite limit. Live writing defaults to 10 and experiments to 3. |

## 🎬 Demo

**Try a new post.** Enter “YB컴퍼니의 저온 물류 프로젝트를 소개해줘.” The chat shows the initial draft, quoted findings and edits. The chart updates after each review.

**Example from the recorded demo.** CompanyReview flagged “오경보가 37% 감소했습니다” in v0. In v1 the writer changed it to “오경보가 의미 있게 감소했습니다”, removed the partner’s name and kept the explanation of how the team handled missing sensor readings. [Demo video](https://drive.google.com/file/d/13fs1nanKW1s7dSa0QOb_j1oDqN_9zDYk/view?usp=sharing) · [Screenshots and example edits](docs/features.md)

## 📊 Results and evaluation

**Reader and Utility.** In an earlier 20-case pilot, both conditions started from the same drafts. With a general privacy instruction, the evaluator identified the correct partner in 7 of 20 final posts. With iterative Reader and Utility feedback, it identified 1 of 20. Both conditions retained the two technical lessons in 19 of 20 final posts. [Pilot data](others/results/historical/pilot_summary.csv)

**CompanyReview.** We checked five recorded live runs against the submitted review code. All four cold-chain posts passed after two to five rewrites. In each, CompanyReview’s findings fell from two to zero, and Utility found evidence for both public facts in the final post. The shift-handover run stopped when Utility could not validate a quotation. All five runs used CompanyReview, so its effect on final disclosure relative to running without it remains unmeasured. [Per-version results and evaluation method](others/results/README.md)

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code, tests, dependencies and environment template | [src/](src/) |
| Final slides | [PowerPoint](presentation/1002588004_final.pptx) · [PDF](presentation/1002588004_final.pdf) |
| Documentation | [Features](docs/features.md) · [Architecture](docs/architecture.md) · [Build](docs/build.md) · [Run](docs/run.md) · [References](docs/references.md) |
| Executable launcher | [execution_files/run_review.sh](execution_files/run_review.sh) |
| Review results, earlier experiments and figures | [others/](others/) |

## 📚 References

- **Yang, Zhu and Gurevych (ACL 2025).** *Robust Utility-Preserving Text Anonymization Based on Large Language Models* (RUPTA) informed the Reader and Utility feedback loop. [Paper](https://aclanthology.org/2025.acl-long.1404/) / [Code](https://github.com/UKPLab/acl2025-rupta.git)
- **VesperAkshay.** The original LinkedIn multi-agent project provided the writing, quality review and revision workflow. [Base project](https://github.com/VesperAkshay/Linkedin-Post-Multi-agent) · [Full credits and licenses](docs/references.md)

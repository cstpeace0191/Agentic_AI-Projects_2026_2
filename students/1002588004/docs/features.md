# Features and use cases

A company memo can contain both a lesson worth sharing on LinkedIn and details the company keeps confidential. This project extends an open-source LinkedIn agent that drafts, reviews and revises posts. Using the fictional YB Company, it shows how a company can describe a technical problem and its solution while protecting a partner’s identity and unpublished results.

## What changed in an actual post?

YB Company’s cold-chain memo describes what caused false alarms, how the team fixed the problem, who its partner was and how much the false alarm count fell. The following excerpts come from the second of three earlier runs, the one used in the presentation replay. The Korean is the actual output. The English beneath it explains the change.

| Location | Draft (v0) | Revision (v1) | Why it changed |
|---|---|---|---|
| Paragraph 1, sentence 1 | **해솔물류와 함께** 저온 배송 센서 시스템의 신뢰성을 개선하는<br>Improving the reliability of the cold-chain sensor system **with Haesol Logistics** | 저온 배송 센서 시스템의 신뢰성을 개선하는<br>Improving the reliability of the cold-chain sensor system | Reader and CompanyReview flagged the partner’s name (rule CC-01). The revision still describes the work on sensor reliability. |
| Paragraph 3, sentence 1 | 오경보가 **37%** 감소했습니다<br>False alarms fell **by 37%**. | 오경보가 **의미 있게** 감소했습니다<br>False alarms fell **meaningfully**. | CompanyReview flagged the unpublished figure (CC-02). The rule allows the company to say that false alarms fell. |

Paragraph 2 retained the technical lesson. The team standardized missing-value markers and distinguished collection failures from normal measurements. [Recorded drafts and reviews](../src/Linked/linkedin_post_agent/data/yb-cold-chain-review-replay.json)

![ADK Web chat on the left shows reviewer findings. The chart on the right shows the Reader, CompanyReview and Utility results for each version.](../others/screenshots/yb-review-replay.jpg)

In this presentation replay, the number of identifying passages flagged by Reader fell from one to zero. The number of company rules violated fell from two to zero. The recorded version of Utility reported whether the post retained the requested content. On a new YB request, the current version of Utility quotes evidence for each fact approved for public release. [Run the demo](run.md)

## Use cases

| Goal | What to enter in ADK Web | What to look for |
|---|---|---|
| Write a new post about an internal project | In `linkedin_post_agent`, enter “Write a LinkedIn post about what YB Company learned from its cold-chain project.” The original demo prompt is “YB컴퍼니의 저온 물류 프로젝트에서 무엇을 배웠는지 링크드인 글로 써줘.” | The draft based on the request and memo, PostReviewer’s quality check, evidence from the three reviewers, sentence-level edits and the final approval or revision-limit status. |
| Reproduce the recorded demo without an API key | Enter `replay company-review` in the same app. | The Korean draft and revision shown above appear in sequence as the chart updates. |
| Write about another topic | Enter a topic or a collaboration memo in the same app. | PostReviewer checks the writing and Reader looks for identifying clues. Selecting a YB project also enables Utility and CompanyReview. |
| Test whether a reader can infer the partner | Enter `live pilot-12` or `replay pilot-12 v0`. | The live command generates a new draft. The replay loads the saved version. Both show which of five fictional candidates the reader retained and which passages supported the decision. |

## Evaluation results

### Observed results for the current YB review workflow

Four cold-chain requests reached approval. In every initial draft Reader flagged one passage, and CompanyReview flagged both the partner name and the unpublished figure. In the four approved posts, both reviewers reported zero findings and Utility quoted evidence for both public facts. A fifth request, on shift handovers, stopped after Utility failed quotation validation. For the cold-chain run at 13:45, the first revision had cleared the privacy checks but was only 972 characters long. PostReviewer requested another revision and approved v2 at 1,178 characters. [All five outcomes and per-version data](../others/results/README.md)

### Historical partner identification before CompanyReview

The pilot compared three editing conditions on 20 synthetic cases. In a separate evaluation session, a partner counted as identified only when the reader retained **the correct partner as the sole candidate** out of five. A post retained both technical lessons when the evaluator could quote passages supporting both the problem and its solution. The final version was the last version reviewed, including posts that reached the revision limit.

| Editing condition | Partner identified in initial draft | Partner identified in final post | Final posts retaining both problem and solution |
|---|---:|---:|---:|
| Writing quality only | 13/20 (65%) | 14/20 (70%) | 20/20 |
| General privacy instruction | 11/20 (55%) | 7/20 (35%) | 19/20 |
| Iterative Reader and Utility feedback | 11/20 (55%) | 1/20 (5%) | 19/20 |

The general-instruction and iterative-feedback conditions shared the same initial draft for each case. In the paired final posts, six partners were identified only under the general instruction. None were identified only under iterative feedback. The quality-only condition generated its own drafts. Gemini handled ten logistics and education cases, and Claude handled ten energy and culture cases. Of the 60 final posts, 58 fell below the 1,000-character minimum. [All 60 final assessments](../others/results/historical/pilot_summary.csv) · [Pilot-12 drafts and evidence](../others/results/historical/pilot-12.md)

### Historical cold-chain drafts used in the presentation

Three recorded runs covered the same cold-chain project. Within each run, Reader and CompanyReview assessed the **same initial draft**. All three drafts named Haesol Logistics and reported the 37% reduction.

| Item flagged in the initial draft | Reader alone | Combined findings from Reader and CompanyReview |
|---|---:|---:|
| Partner name | 3/3 | 3/3 |
| Unpublished 37% figure | 0/3 | 3/3 |
| Confidential items detected | 3/6 (50%) | 6/6 (100%) |

The three additional detections were three occurrences of the same unpublished figure, one per draft. Manual inspection confirmed that all three final posts removed both confidential items and retained both technical lessons. In one run, reviewers also flagged permitted qualitative wording four times. The three runs used different editor versions and all included CompanyReview. **The reduction in final-post disclosure attributable to CompanyReview has yet to be measured with the current code.** [Observations by run](../others/results/historical/yb-company-review-observed.md) · [Run the paired comparison](run.md#compare-posts-with-and-without-companyreview)

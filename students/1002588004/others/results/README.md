# Results from the YB Company review workflow

Four cold-chain posts reached approval after two to five revisions. In every initial draft, Reader flagged one identifying passage and CompanyReview flagged both the partner’s name (CC-01) and the unpublished performance figure (CC-02). For each approved version, both reviewers reported zero findings, PostReviewer approved the writing, and Utility quoted evidence for both public facts. A fifth run, on shift handovers, stopped during evidence validation. [All 20 draft versions (CSV)](yb-review-rounds.csv)

## Outcomes by live run

The recorded live runs and the current interactive workflow both allow up to ten rewrites after v0 by default. These records retain their original outcomes, including any evaluator failures.

Each row represents one writing request on December 10, 2026 (Korea Standard Time). The arrows compare the initial draft with the last observed version. Counts are the editing agents’ own judgments. A blank Utility value in the CSV means the reviewer did not produce a valid result for that version.

| Start (KST) | Project | Last version | Characters, first → last | Identifying passages, first → last | Company rules flagged, first → last | Public facts supported, first → last | Outcome |
|---|---|---|---:|---:|---:|---|---|
| 00:29 | Cold-chain | v5 | 747 → 1,081 | 1 → 0 | 2 → 0 | 2/2 → 2/2 | Approved |
| 00:40 | Cold-chain | v3 | 735 → 1,035 | 1 → 0 | 2 → 0 | 2/2 → 2/2 | Approved |
| 01:36 | Cold-chain | v3 | 593 → 1,101 | 1 → 0 | 2 → 0 | 2/2 → 2/2 | Approved |
| 13:45 | Cold-chain | v2 | 649 → 1,178 | 1 → 0 | 2 → 0 | 2/2 → 2/2 | Approved |
| 13:55 | Shift handover | v2 | 593 → 1,175 | 1 → 1 | 1 → 0 | 2/2 → unavailable | Interrupted during Utility review |

**Cold-chain, 13:45.** The draft named the partner (“해솔물류와 함께”) and gave an internal result (“내부 비교에서 오경보가 37% 감소했습니다”). The partner name and exact figure were gone in v1. Reader and CompanyReview reported zero findings, and Utility found both lessons, but at 972 characters the post still fell short of PostReviewer’s 1,000-character minimum. The 1,178-character v2 passed all four reviews.

**Shift handover, 13:55.** Reader flagged “지난 9월 은솔 거점의 야간 교대에서” (“during the September night shift at the Eunsol site”). The combination of site and shift is protected under HO-01. CompanyReview flagged the internal code name “모래시계” under HO-02 and missed HO-01 on that draft. At v2, Reader still flagged one passage. Utility failed to return a valid quotation within three attempts, so there is no approved final post for this run. [Project rules and public facts](../../src/Linked/linkedin_post_agent/data/yb_projects.json)

## How the results were checked

We selected live YB writing requests in the local ADK event history with a versioned draft, a PostReviewer quality check and the per-public-fact Utility workflow. All five matching runs are included. The key-free replay uses an earlier Utility verdict. One additional live request stopped before drafting with an import error. Neither produced an eligible draft for this analysis. The invoice project had no qualifying run.

We grouped events by invocation and draft version. For the 19 completed reviews, we fed the saved drafts and reviewer decisions through the revision loop in the submission. Its decisions to revise or accept matched the recorded outcomes. For the interrupted twentieth version, we checked the available findings and left the missing Utility result empty. We recalculated character counts, checked rule IDs against the project policy, and verified that every available reviewer quotation appeared in the corresponding draft. These checks reuse recorded model decisions. A matching quotation verifies the source text but does not independently establish that the reviewer interpreted it correctly. [Revision loop](../../src/Linked/linkedin_post_agent/refinement_loop.py) · [Response validation](../../src/Linked/linkedin_post_agent/review_validation.py)

All five live runs used CompanyReview. They show what the system detected and what changed during revision. Measuring how much CompanyReview reduces final disclosure requires editing the same initial draft with CompanyReview off and on, then independently auditing both final posts. No measured reduction is available for this comparison. [Paired experiment and outcome definitions](../../docs/run.md#compare-posts-with-and-without-companyreview)

## Earlier experiments used in the presentation

| Material | What it measures |
|---|---|
| [20-case pilot CSV](historical/pilot_summary.csv) and [pilot-12 worked example](historical/pilot-12.md) | Whether a reader could identify the correct fictional partner and whether two technical lessons survived, across three editing conditions before CompanyReview. |
| [Three earlier cold-chain runs](historical/yb-company-review-observed.md) | Additional confidential items flagged in the initial draft. The second run supplies the fixed presentation replay. |

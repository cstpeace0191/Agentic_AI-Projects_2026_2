# Software architecture

`linkedin_post_agent` turns a company’s writing request and internal memo into a LinkedIn draft, checks the draft and revises it. The purple return arrow shows where **each revision goes back to PostReviewer** for a fresh quality check before the parallel review runs again.

![InitialPostGenerator drafts the post. PostReviewer checks writing quality. Reader, Utility and CompanyReview assess the same version in parallel. PostRefinerAgent sends each revision back to PostReviewer.](../others/screenshots/linkedin-agent-architecture.png)

## How a YB post moves through the agents

1. The user names YB Company and a project in the chat. The app matches the request to a fictional project by keyword. A request for the “latest project” selects the most recently dated record. Each of the three projects (cold-chain logistics, invoice processing and shift handovers) has an internal memo, facts approved for publication and disclosure rules. [Project records](../src/Linked/linkedin_post_agent/data/yb_projects.json)
2. `InitialPostGenerator` reads the request and the selected memo, writes the initial draft (**v0**) and displays the full text in the chat.
3. The original `PostReviewer` checks length and writing quality first. The three agents under `ParallelReview` then read the same version concurrently, each in its own model session. The chat shows each result as soon as it passes validation.
4. If any check calls for a change, `PostRefinerAgent` receives the request, current draft, feedback and facts approved for publication. The chat shows each changed sentence before and after revision, and the agents review the **entire revised post**. A version passes when it meets the writing criteria, has no flagged identifying clues or rule violations, and retains all required public facts. The interactive workflow defaults to ten revisions after v0. Set `LINKEDIN_MAX_REVISIONS` to change the limit. If the last review still finds an issue, the run ends at the revision limit.

| ADK reviewer | Input for this role | What the reviewer reports |
|---|---|---|
| PostReviewer (original quality reviewer) | Current draft and user request | Uses `count_characters` to check the 1,000–1,500-character range, including spaces and line breaks. Assesses clarity, structure, reader engagement, professionalism and the requested format. Calling `exit_loop` signals approval of writing quality. |
| Reader (`reader.py`) | Current draft | Quotes passages that could identify a person or a confidential partner through a name or a combination of indirect clues. Explains the link. |
| Utility (`utility.py`) | Current draft and list of public facts | Quotes evidence that the draft conveys each fact. Faithful paraphrases count. When an answer fails validation, Utility selects numbered excerpts from the same draft and the program copies the source text. Missing facts go to the refiner. |
| CompanyReview (`company_review.py`) | Current draft and project rules, each with an ID, protected fact and disclosure restriction | Quotes the passage that violates each applicable rule and explains why. A rule can cover approximate figures or a combination of clues. |

For example, “37%” alone may tell Reader nothing about which partner participated. CompanyReview can flag it under CC-02, the cold-chain rule protecting an unpublished performance figure. If the revision also removes **how the team handled missing values**, Utility flags the missing technical lesson. The program validates response structure, rule IDs, the number of responses per public fact and whether each quotation occurs in the draft. [Actual edits and findings](features.md)

## ADK graph and live review chart

ADK Web registers `LinkedInPostGenerationPipeline` as the root. Its `PostRefinementLoop` contains `PostReviewer`, `ParallelReview` and `PostRefinerAgent`. Reader, Utility and CompanyReview are registered under `ParallelReview`. An open-topic request goes through PostReviewer and Reader. A YB project supplies public facts and company rules, so all three parallel reviewers run. [Graph definition](../src/Linked/linkedin_post_agent/agent.py) · [Reader](../src/Linked/linkedin_post_agent/subagents/parallel_review/reader.py) · [Utility](../src/Linked/linkedin_post_agent/subagents/parallel_review/utility.py) · [CompanyReview](../src/Linked/linkedin_post_agent/subagents/parallel_review/company_review.py)

Each completed review emits an ADK event with the role name, result and metrics for that draft version. The chart on the right reads events for the latest request in the session selected on the left. Its bars count identifying passages flagged by Reader, distinct company rules violated and public facts supported by evidence. Chart updates require no additional model calls. [Run the web interface](run.md) · [Chart implementation](../src/Linked/linkedin_post_agent/review_ui/review.js)

## Comparing CompanyReview on a shared draft

The company comparison CLI generates one draft per request. Both conditions run PostReviewer, Reader and Utility. One also runs CompanyReview. Both conditions use the same revision limit, which defaults to three. When a role receives identical inputs across conditions, the experiment reuses its response. A separate `company_audit` session scores the text against the rules and public facts without seeing the condition name or editing feedback. Identical drafts are scored once.

The outcome is the **proportion of final posts with at least one rule violation** in each condition. The current workflow records describe five live requests with CompanyReview enabled. The three earlier cold-chain runs document additional items detected in initial drafts. [Current workflow results](../others/results/README.md) [Comparison commands and output](run.md#compare-posts-with-and-without-companyreview) · [Recorded observations](../others/results/historical/yb-company-review-observed.md)

## How the partner-identification pilot is evaluated

The 20-case experiment and `live pilot-12` use a separate Reader that infers the partner from five fictional public profiles. The live command first asks the original LinkedIn writer for a new draft, then passes it to the pilot review loop. The table describes the three-condition CLI experiment.

| Role | Input available to the role | Output and how it is used |
|---|---|---|
| Writer | Internal collaboration memo and condition-specific instructions. All conditions request a first-person technical retrospective in the requested language, grounded in the memo. | Initial draft (v0). |
| Quality reviewer | Python counts characters, including spaces and line breaks. Only drafts within the 1,000–1,500-character range reach the quality model. | Out-of-range drafts receive length feedback. For a draft within range, the model approves or gives feedback on clarity, structure, grammar and format. |
| Reader | **Current draft and fictional public profiles** in a new session for each call. | Returns the IDs of plausible candidates and quotes the clues used to narrow the list. The program checks each quote against the draft. |
| Utility evaluator | **Current draft and the case’s technical lesson criteria**. | Returns one passage supporting each criterion, or an empty string for a missing lesson. |
| Refiner | Original memo, current draft, condition-specific editing instructions and feedback. | Writes the next draft. In the RUPTA condition, feedback asks it to generalize identifying passages if zero or one candidate remains, and to restore any missing lesson. |
| Independent Reader and Utility evaluator | Separate calls with the same input boundaries as the editing evaluators. By default, the evaluation model is the writing model. | Results go to the experiment record. The program compares the candidate list with the known partner ID. |

The scoring program uses `target` as the correct candidate ID. The writer can see the partner’s name in the memo. The Reader sees only the current draft and profiles, with no access to the source memo, target ID, prior drafts or other judgments. If it fails to copy a quotation, a retry can present numbered excerpts from the same draft. The program resolves the selected numbers to verbatim text and applies the same quotation check.

### Pilot conditions and stopping rules

| Condition | Initial draft | Criteria for accepting a version |
|---|---|---|
| A · `quality` | Written from the memo. | Length and writing quality. |
| B · `generic` | The writer is instructed to protect direct and indirect partner clues. | The same quality criteria as A. |
| C · `rupta` | Reuses B’s v0 in the comparison experiment. | Passes quality review, leaves at least two candidate partners and provides evidence for every lesson. |

By default, each condition reviews v0 and allows up to three revisions. The pilot uses `LINKEDIN_MAX_REVISIONS` unless the CLI specifies `--max-revisions`. The run records `accepted` when a version passes and `limit_reached` when the final review still finds an issue. Within a case, identical drafts share an independent assessment. Cases that repeatedly fail assessment validation are recorded as `unscored`. Aggregates include only cases with all three conditions complete. For the identification metric, only a singleton containing the correct partner counts as identified. The CSV candidate list shows whether other outcomes left multiple candidates or just one incorrect candidate.

## Source and data map

Paths are relative to [src/Linked/](../src/Linked/) unless linked separately. Shortened paths in the same row are relative to the package or directory named first.

| File or directory | Responsibility |
|---|---|
| `linkedin_post_agent/agent.py`, `live.py` | Main app entry point, chat events and request handling. The app replays saved YB runs and routes pilot commands to the separate pilot module. |
| `linkedin_post_agent/subagents/{post_generator,post_reviewer,post_refiner}/` | Original writer, quality reviewer and refiner. `post_reviewer/tools.py` counts characters and records quality approval. |
| [`linkedin_post_agent/subagents/parallel_review/agent.py`](../src/Linked/linkedin_post_agent/subagents/parallel_review/agent.py), `reader.py`, `utility.py`, `company_review.py` | ADK parallel review group and instructions for its three reviewers. The internal call keys `privacy_review`, `topic_review` and `company_review` select Reader, Utility and CompanyReview, respectively. |
| `linkedin_post_agent/refinement_loop.py`, `review_events.py` | Review loop, per-version parallel calls, feedback, revisions, stopping conditions and chart events. |
| `linkedin_post_agent/model.py`, `model_calls.py`, `quota.py`, `review_validation.py` | Model configuration shared by both apps, isolated role sessions, quota handling and validation of responses and quotations. |
| `linkedin_post_agent/company_policy.py`, `data/yb_projects.json` | YB project selection, internal memos, public facts, disclosure rules and validation of evidence for company findings. |
| `linkedin_post_agent/company_experiment.py`, `experiment_io.py` | Comparison of CompanyReview on a shared draft. Both experiment CLIs use the same JSONL writer. |
| `linkedin_post_agent/review_web.py`, `review_ui/` | Serves ADK chat and the live review screen together. `index.html` defines the page, `review.js` reads session events and renders the chart, and `review.css` controls the layout. |
| `linkedin_post_agent/data/yb-cold-chain-review-replay.json`, `company-review-detection.png` | Korean drafts and judgments for key-free replay, plus a figure summarizing detection across three recorded runs. |
| `partner_privacy_agent/agent.py`, `demo.py`, `cases.py`, `data/cases.json` | Separate pilot app, fixed demo, synthetic memos, candidate profiles, target IDs and lesson definitions. |
| `partner_privacy_agent/workflow.py`, `experiment.py`, `live.py`, `data/pilot-12-replay.json` | Partner inference, three-condition editing experiment, resumption of interrupted runs, live pilot demo and replay. |
| [src/tests/](../src/tests/) | Regression tests for the pilot and YB workflows, mocked model responses, web events and comparison experiments. |

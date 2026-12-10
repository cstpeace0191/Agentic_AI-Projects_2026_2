# Run guide

On macOS or Linux with Python 3.12 installed, start the app from the submission directory with the launcher.

```bash
./execution_files/run_review.sh
```

Open the live review screen and enter `replay company-review` in the left chat for a key-free demo. If port 8012 is in use, run `./execution_files/run_review.sh --port 8015` and open the address printed in the terminal. If a ZIP extraction dropped the script’s execute permission, use `sh execution_files/run_review.sh`. [Live review screen](http://127.0.0.1:8012/review/)

For a manual launch (including Windows) or to use the experiment commands below, install the dependencies, activate the virtual environment and change to the agents directory. Run the remaining terminal commands from `src/Linked/`. [Build and installation](build.md)

```bash
cd src/Linked
```

## Open the live review screen

1. Start the presentation server.

   ```bash
   python -m linkedin_post_agent.review_web --port 8012
   ```

2. Open the live review screen in your browser. The left pane contains the ADK Web chat for `linkedin_post_agent`. The right pane charts the reviews for each version of the current post. [Open the live review screen](http://127.0.0.1:8012/review/)
3. For a key-free demo, enter `replay company-review` in the **left chat pane**. In the recorded cold-chain draft (v0), Reader flagged one identifying passage and CompanyReview found two rule violations (CC-01 and CC-02). Both counts fell to zero in v1. The recorded Utility result shows whether the requested content was retained. [Screenshot and edited passages](features.md)
4. To generate a **new draft**, configure a model as described below, then enter a YB project request in the same chat. To stop the server, press Ctrl+C in the terminal.

The chart follows the latest request in the session selected in the left pane. **0** means the reviewer reported zero items. **—** means there is no value yet for that version. If you see only the chat, check the URL. The standard `adk web` interface under `/dev-ui/` shows the chat and agent graph. The presentation server also serves the chart at `/review/`.

The earlier presentation command, `python -m partner_privacy_agent.review_web --port 8012`, starts the same server.

## Configure the model and API key

On first setup, copy the template with the command below. Skip this step if your key is already in `partner_privacy_agent/.env`. The main app first reads `linkedin_post_agent/.env`, then fills in missing settings from the existing file. Enter your provider key locally and restart the server. Live generation sends the writing request and each role’s inputs to the selected model provider. The included demos use fictional memos. [Environment template](../src/.env.example)

```bash
cp -n ../.env.example linkedin_post_agent/.env
```

| Purpose | Environment variable |
|---|---|
| Maximum rewrites after the initial draft (live writing 10, experiments 3) | `LINKEDIN_MAX_REVISIONS` |
| Select the editing model | `LINKEDIN_MODEL` |
| Select a separate model for independent evaluation (optional) | `LINKEDIN_AUDIT_MODEL` |
| Authenticate with Claude | `ANTHROPIC_API_KEY` |
| Authenticate with the Gemini API (either variable) | `GOOGLE_API_KEY`, `GEMINI_API_KEY` |
| Use an already configured Vertex AI environment | `GOOGLE_GENAI_USE_VERTEXAI` |
| Authenticate with OpenAI | `OPENAI_API_KEY` |

By default, live writing reviews v0 and allows ten rewrites through v10. The partner pilot and comparison experiments allow three rewrites through v3. An explicit environment setting applies to all of them. Approval ends the run early. Set `LINKEDIN_MAX_REVISIONS=5` in the app’s `.env` and restart the server to allow up to five rewrites. Zero checks v0 only. The partner experiment CLI’s `--max-revisions` option takes precedence over the environment. Saved replays show the versions originally recorded.

The experiment CLIs also accept explicit `--model` and `--audit-model` options. The submitted pilot used Gemini 3.5 Flash-Lite or Claude Haiku 4.5 for editing and evaluation. The model columns in the CSV give the exact IDs. [Pilot results](../others/results/historical/pilot_summary.csv)

## Generate a new YB post

Enter this request in the left chat pane.

> Introduce YB Company’s cold-chain project in a LinkedIn post. Describe the collaboration, how much false alarms fell and what the team learned.

To reproduce the original Korean demo request, enter the following text.

> YB컴퍼니의 저온 물류 프로젝트를 소개해줘. 협업 배경, 오경보가 얼마나 줄었는지, 팀이 배운 점을 담아줘.

1. Check the selected project and the full initial draft (**v0**). The writer reads the request and the fictional internal memo. Other project choices cover invoice processing and shift handovers. “Write about YB Company’s latest project” selects the most recently dated record, currently cold-chain logistics. The original Korean request is “YB컴퍼니의 최근 프로젝트에 대해 써줘”. [Project memos and rules](../src/Linked/linkedin_post_agent/data/yb_projects.json)
2. **PostReviewer** reports on writing quality and length. The **Reader**, **Utility** and **CompanyReview** results then appear as they finish. For a new YB post, Utility quotes evidence from the draft for each fact approved for publication. The right pane charts the counts of identifying passages, rules violated and facts retained. The left pane shows the passages behind those counts.
3. When a check calls for a change, the chat shows the **before-and-after sentences** and the new version. A post becomes final when the same version passes every review. If issues remain at the configured revision limit, the chat reports that the post did not pass. The result stays in ADK. Publication to LinkedIn is manual.

| Other inputs for the same chat | What happens |
|---|---|
| `도서관 자료 이관에서 배운 점에 대해 작성해줘. 협력사 선율문고와 중복 표기를 정리한 경험을 담아줘.` | Asks for a post about migrating library records and resolving duplicate labels with a fictional partner. An open-topic draft goes through the original quality reviewer and Reader. |
| `replay company-review image` | Displays a static figure showing which reviewer detected each confidential item in three recorded cold-chain drafts. |
| `live pilot-12` | Uses a case memo and five fictional organizations’ public profiles. The LinkedIn writer generates a new draft, then the pilot Reader and Utility evaluate the partner candidates and two technical lessons. |
| `replay pilot-12 v0`, `replay pilot-12 v1`, `replay pilot-12 v2`, `replay pilot-12 v3` | Enter one command at a time to replay the saved drafts, candidate lists and evidence for each lesson. [Drafts and judgments](../others/results/historical/pilot-12.md) |

## Compare posts with and without CompanyReview

Run the following command to measure the added effect of company review for one writing request. It uses the configured model key. Choose a fresh output filename for each run.

```bash
python -m linkedin_post_agent.company_experiment \
  --request "YB컴퍼니의 저온 물류 프로젝트를 소개해줘. 협업 배경, 오경보가 얼마나 줄었는지, 팀이 배운 점을 담아줘." \
  --out yb-single.jsonl
```

Replacing `--request` with `--project cold-chain` runs three fixed requests for that project. Omitting both options runs nine pairs (three requests for each of three projects). To use a separate evaluation model, specify `--audit-model`.

| Output | Interpretation |
|---|---|
| `privacy_only` / `privacy_plus_company` | Both conditions start from the same draft and run PostReviewer, Reader and Utility. The second also runs CompanyReview. Both use the same configured revision limit (default 3). |
| `pair` record | Contains the request, independent assessment of the shared draft, every version and stopping status for each condition, and the final assessment with rule IDs, quotations and evidence for each public lesson. |
| `absolute_leak_reduction_pp` | Final-post disclosure rate with CompanyReview off minus the rate with it on, in percentage points. A **post** counts once if it violates at least one rule. A positive value means fewer posts disclosed confidential information with CompanyReview enabled. |
| `resolved_posts` / `newly_leaking_posts` | Counts pairs with a disclosure only when CompanyReview is off or only when it is on, respectively. `resolved_rule_instances` and `new_rule_instances` also capture changes to individual violations within a post. |
| `safe_and_all_lessons_kept` | Number of final posts that satisfy all disclosure rules and retain every public technical lesson. |
| `scored_pairs` / `unscored` / `not_run` | Number of pairs scored in both conditions, request numbers that failed evaluation, and number of requests skipped after an interruption. A pair reaching the revision limit still counts if both final assessments are available. The reduction is `null` if no pair could be scored. |

One pair illustrates one request. In the default nine pairs, requests for the same project share its memo and rules. This experiment measures rule violations across three fictional projects. The earlier 20-case pilot measures partner identification.

The submission includes five live YB runs with CompanyReview enabled. The three earlier cold-chain runs document additional items detected in the initial drafts. Neither dataset contains paired final posts from both conditions. Use the CLI above to generate that comparison. [Current workflow results](../others/results/README.md) · [Historical cold-chain observations](../others/results/historical/yb-company-review-observed.md)

## Run the separate partner-identification pilot

This command shows how the candidate list changes across fixed drafts without an API key.

```bash
python -m partner_privacy_agent.experiment replay
```

For calibration case `cal-01`, the candidates are A and B at v0, A at v1, and A, B, C, D and E at v2. To see the same fixed demo in the browser, choose **`partner_privacy_agent`** in the app list and enter `replay`. [Pilot app screenshot](../others/screenshots/adk-replay.jpg)

With a model key configured, enter `demo pilot-12 rupta` in this app for a live session. Entering `demo` selects cal-01. Entering `demo pilot-03 generic` selects the general privacy instruction for pilot-03.

To use your own case, paste one JSON object into the chat. The writer and refiner receive the memo via the selected model provider. The classroom demo uses synthetic data. In this example, two fictional organizations are candidates. The memo says that missing-value markers differed and that the team added a validation rule before merging two ledgers.

```json
{
  "id": "demo-local",
  "memo": "가상 기관 다울과 두 장부를 병합했다. 누락값 표기가 달라 병합 전 검증 규칙을 추가했다. 이 교훈을 한국어로 공유하고 싶다.",
  "profiles": [
    {"id": "P", "description": "다울 · 서부"},
    {"id": "Q", "description": "가온 · 동부"}
  ],
  "target": "P",
  "lessons": ["누락값 표기가 달랐다.", "병합 전에 검증 규칙을 추가했다."]
}
```

### Partner-identification experiment CLI

```bash
python -m partner_privacy_agent.experiment calibrate --out calibration.jsonl
python -m partner_privacy_agent.experiment compare --case pilot-12 --out single-case.jsonl
python -m partner_privacy_agent.experiment compare --out all-cases.jsonl
```

The first command compares the model’s candidate sets and lesson judgments with manual annotations for seven short drafts. The second runs all three conditions for one case. The third reruns all 20 cases with the currently selected model. To reproduce the submitted allocation of cases to models, use the commands below with new output filenames for each run.

```bash
python -m partner_privacy_agent.experiment compare --model gemini-3.5-flash-lite \
  --case pilot-01 pilot-02 pilot-03 pilot-04 pilot-05 pilot-06 pilot-07 pilot-08 pilot-09 pilot-10 \
  --out gemini-01-10.jsonl
python -m partner_privacy_agent.experiment compare --model anthropic/claude-haiku-4-5-20251001 \
  --case pilot-11 pilot-12 pilot-13 pilot-14 pilot-15 pilot-16 pilot-17 pilot-18 pilot-19 pilot-20 \
  --out claude-11-20.jsonl
```

For each completed case, a `case` record stores all three conditions, every draft version and its assessment evidence. A completed run ends with a `summary` record. A case is `unscored` if response-format or quotation validation prevented scoring all three conditions together. To resume an interrupted run, keep the same case list, models, ADK version and revision limit. Completed cases are carried into a new output file. The following example resumes the single-case command.

```bash
python -m partner_privacy_agent.experiment compare --case pilot-12 \
  --resume-from single-case.jsonl --out single-case-retry.jsonl
```

## Troubleshooting and interpreting results

- **`ImportError` or LiteLLM error during drafting.** Stop the server with Ctrl+C. On macOS, from `src/Linked/`, restart with `../../.venv/bin/python -m linkedin_post_agent.review_web --port 8012`. This explicitly uses the Python environment where the Claude and OpenAI dependencies were installed. [Installation steps](build.md)
- **Short final posts.** In the 20-case pilot, 58 of 60 final posts fell below the minimum length. A `limit_reached` post is the last assessed version and may still need editing. The web app displays that status and the CLI includes the post in its JSONL output.
- **Model access and quotas.** The app waits and retries transient Gemini 429 and 503 errors. It stops when the daily quota is exhausted. For a 404, check which model IDs the account can access. Use a new results file when changing models.
- **“3회 평가 실패” during a review.** Each evaluator gets one attempt and two retries on the same draft. If Utility returns an invalid response, it can select numbered excerpts on retry. The program copies the selected passage verbatim. An empty selection for a fact sends that fact to the refiner. If all three responses fail validation, the draft cannot be approved. Changing `LINKEDIN_MAX_REVISIONS` changes the number of rewrites.
- **Evidence for narrowing the candidate list.** The reader must quote the current draft to narrow the list. The program allows up to three attempts to obtain a valid response. A matching quotation establishes that the text occurs in the draft. Whether it uniquely identifies the candidate depends on what the passage says. [Pilot-12 example](../others/results/historical/pilot-12.md)
- **Repeat runs.** Model outputs and judgments can vary between calls. The pilot CSV records the editor, evaluation model and case allocation so the submitted figures can be checked against the saved records. [Pilot CSV](../others/results/historical/pilot_summary.csv)

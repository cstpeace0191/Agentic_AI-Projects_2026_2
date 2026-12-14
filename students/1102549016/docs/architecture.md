# Software architecture

## Overall diagram

![architecture](images/architecture.png)

```mermaid
flowchart LR
    U[User request<br/>adk web or a script] --> C
    subgraph F[Our framework: gorilla_framework]
        C[CheckedAgent<br/>answer rule] -->|runs| A[Your ADK LlmAgent<br/>instruction + model]
        A -->|tool call| S[search_k8s_apis]
        A -->|tool call| K[check_api_call]
        A -->|structured answer| C
        C -->|failed: feedback, 1 retry| A
    end
    A <-->|LLM calls| M[(Model<br/>gpt-oss-20b or Qwen3-8B<br/>vLLM in Docker)]
    S --> D[(API docs<br/>30 Kubernetes APIs)]
    K --> R[(SDK registry<br/>891 Python methods)]
    C -->|check passed| O[Final answer:<br/>one call, or NO_MATCHING_API]
```

## Main parts

- **Your agent:** a normal ADK `LlmAgent`. Our framework does not replace it. `gorilla_framework()` makes a copy of it with two tools added and extra instruction text appended, and wraps that copy in `CheckedAgent`.
- **`search_k8s_apis(query)`:** returns the 3 best-matching API cards from the catalog (TF-IDF). A card gives the operation id, a description, the Python method, the required and optional arguments, and the patch clients for a PATCH. It allows at most 5 searches per request. Every card it returns is remembered in session state for the current request.
- **`check_api_call(call)`:** the agent may call it before answering. It runs the same checks as the answer rule (below) and returns `passed` plus a list of problems.
- **`CheckedAgent` (the answer rule):** an ADK `BaseAgent`. It runs the inner agent, then checks the final structured answer:
  - **pass:** the answer goes out;
  - **fail on the first try:** it adds a user message that starts with `CHECKER: your answer failed these checks:` and runs the agent once more;
  - **fail again:** it answers `NO_MATCHING_API` (fail safe).
- **The model:** any ADK model. Local vLLM models go through LiteLLM (`models.py`). We used gpt-oss-20b and Qwen3-8B.

## The 5 checks (`checker.py`)

1. The answer is one `client.method(keyword=value, ...)` call with literal arguments.
2. The method exists in the Kubernetes Python client v35.0.0 (SDK registry: 891 methods).
3. The method is in the API catalog the agent can search.
4. A search in this request returned its card.
5. The arguments match the card: no required argument missing, no unknown keyword, the right patch client for a PATCH.

The checker never reads the reference answers. It uses only the SDK registry and the cards.

## Flow of one request (full framework)

1. The user sends a request, for example "Use a merge patch on the scale subresource of Deployment `coredns`…".
2. `CheckedAgent` starts the inner `LlmAgent`.
3. The model calls `search_k8s_apis` (one or more times) and reads the cards.
4. The model may call `check_api_call` on its draft call and fix the problems.
5. The model returns a structured answer (`status`, `call`, `operation_id`, `rationale`) through ADK's `set_model_response` tool.
6. `CheckedAgent` runs the 5 checks:
   - **pass:** final answer;
   - **fail:** feedback message and step 3 again (once);
   - **fail twice:** `NO_MATCHING_API`.

Example final answer (gpt-oss-20b, request `req_013`):

```
apps_v1_merge.patch_namespaced_deployment_scale(name="coredns", namespace="kube-system",
    body={"spec": {"replicas": 5}}, dry_run="All", field_validation="Strict")
```

## Data flow in the experiment

```mermaid
flowchart LR
    Q[data/queries.json<br/>20 requests] --> B[batch.py / runner.py]
    T[data/trick_trials.json<br/>10 trick requests] --> B
    B -->|one JSON per request and run| RU[(runs/)]
    RU --> SC[score.py]
    AN[data/answers.json<br/>reference answers] --> SC
    SC --> RE[results/results.md, results.json]
```

- `scripts/run.py` runs one version (`without`, `search`, `full`) on one set (main or trick) for one repeat. `scripts/run_all.sh` runs all of them: 3 versions × 20 requests + 2 versions × 10 trick requests, × 3 repeats = 240 records per model.
- Each record keeps the conversation, the searches, the answer, the checker verdicts, the tokens and the time. It also keeps the settings and a hash of the prompt texts, so a record made with other settings is never scored together with the others.
- `scripts/score.py` labels each answer with the AST scorer in `ast_eval.py`: CORRECT, WRONG_ARGUMENTS, WRONG_FUNCTION, INVENTED, NO_MATCH, UNREADABLE and others. It then writes the tables and the exact McNemar tests. Only the scorer reads the reference answers.

## Role of each file

| File | Role |
|---|---|
| `src/src/gorilla_adk/framework.py` | `gorilla_framework()` and `CheckedAgent` (answer rule, retry, fail safe) |
| `src/src/gorilla_adk/tools.py` | The two ADK tools; per-request memory of searched cards in session state |
| `src/src/gorilla_adk/checker.py` | `check_call()`: the 5 checks |
| `src/src/gorilla_adk/catalog.py` | Loads the data; API cards; TF-IDF search; can hide one API (trick set) |
| `src/src/gorilla_adk/rules.py` | Instruction texts and the feedback message (their hash is pinned in `settings.json`) |
| `src/src/gorilla_adk/schema.py` | The structured answer (`ApiCallAnswer`) |
| `src/src/gorilla_adk/agents.py` | The three versions compared: `without`, `search`, `full` |
| `src/src/gorilla_adk/models.py` | Model handles: local vLLM via LiteLLM, or Gemini |
| `src/src/gorilla_adk/runner.py` | Runs one request with ADK's `InMemoryRunner` and records everything |
| `src/src/gorilla_adk/batch.py` | Runs a batch, resumable, one JSON file per request |
| `src/src/gorilla_adk/score.py` | Labels, tables, exact McNemar test |
| `src/src/gorilla_adk/config.py` | Paths and the frozen settings |
| `src/src/gorilla_adk/demo_pick.py` | Picks the demo requests by fixed rules |
| `src/src/gorilla_adk/ast_eval.py` | Call parser, AST scorer, SDK registry lookup, TF-IDF search |
| `src/demo_agents/*/agent.py` | The three agents for `adk web` |
| `src/scripts/` | `run.py`, `run_all.sh`, `score.py`, `pick_demo.py`, `slide_numbers.py` |
| `src/tests/` | 70 offline tests with a fake model |
| `src/settings.json` | Frozen settings: temperature 0, top 3 cards, at most 5 searches, 1 retry, 3 repeats |

# Features

## The problem

LLMs write API calls that look right but are wrong. The Gorilla paper (NeurIPS 2024) names three kinds of mistakes:
1. **Invented API:** the function does not exist (hallucination).
2. **Wrong API:** a real function, but not the one needed.
3. **Wrong arguments:** the right function with wrong inputs.

APIs are many, they overlap, and they change. Gorilla fine-tunes a model with retrieved documents. We take Gorilla's lessons **without training**, as tools for a Google ADK agent.

## Main features

1. **One-line plug-in for Google ADK:** `gorilla_framework(agent, Catalog(apis))` adds everything to an existing `LlmAgent`.
2. **API search tool (`search_k8s_apis`):** TF-IDF search over the docs of 30 Kubernetes v1.35.2 APIs. It returns 3 cards per search, with at most 5 searches per request.
3. **API-call checker (`check_api_call`):** 5 checks before an answer goes out:
   - one well-formed call;
   - the method exists in the Kubernetes Python client (891 methods);
   - it is in the searchable docs;
   - a search returned its card;
   - the arguments and patch client match the card.

   The checker never sees the right answers.
4. **Answer rule (`CheckedAgent`):** if the final answer fails the checks, the agent gets the reasons and one retry. After that, it answers `NO_MATCHING_API` instead of guessing.
5. **Any ADK model:** tested with gpt-oss-20b and Qwen3-8B on a local GPU (vLLM). Gemini also works.
6. **Reproducible experiment:**
   - 3 versions: without tools, search only, full framework;
   - 20 requests, plus 10 trick requests;
   - 3 repeats, 240 records per model, every record saved;
   - frozen settings, exact McNemar tests.
7. **Live demo in Google ADK web:** three agents side by side (`without`, `search_only`, `with_framework`), with a trick mode that removes one API from the docs.

## Usage scenarios

**Scenario 1: a normal request.** The user asks: "Create a standalone Pod named `gorilla-audit-debug-shell` … server-side dry-run with strict field validation."
1. The agent searches the docs and finds the card for `createCoreV1NamespacedPod`.
2. It answers `core_v1.create_namespaced_pod(namespace="default", body={…}, dry_run="All", field_validation="Strict")`.
3. The answer passes the 5 checks and goes out.

**Scenario 2: the right API is not in the docs.** The list-Pods API was removed from the docs, and the user asks to list Pods with a label.
- **Search only:** the agent still answers `core_v1.list_namespaced_pod(...)` from memory. That is a guess, and wrong here.
- **Full framework:** the checker reports "exists in the Kubernetes Python client but is not in the API catalog you can search". The agent then answers `NO_MATCHING_API`, which is right.

**Scenario 3: a broken answer.** The model returns text that is not one valid call. Without the framework, this is a broken answer. With the framework, the checker rejects it and the agent retries. If the retry also fails, the answer is "no match" instead of a broken call.

## Results in short (mean of 3 runs)

- **Averages:** each number is the average of 3 runs. For example, 9.7 means 9, 10 and 10.
- **Trick test:** it applies only to versions that read the docs, because it works by removing an API from them.

| | gpt-oss-20b | Qwen3-8B |
|---|---|---|
| Correct calls /20: without → search → full | 7 → 9.7 → 9.7 | 0 → 7 → 6 |
| Broken answers /20: without → search → full | 6.3 → 3.3 → 0.3 | 19 → 8 → 0 |
| Trick "no match" /10: search → full | 6 → 9.7 | 1 → 8 |

Statistics (run 1, exact McNemar test):
- **Qwen:** both gains are significant (p = 0.016): search vs without, and full vs search on the trick set.
- **gpt-oss:** the same gains are not significant (p = 0.34 and 0.38). gpt-oss is already stronger without tools.

All tables are in `src/results/results.md`.

## Screenshots

- **Architecture:** ![architecture](images/architecture.png)
- **Slides:** `presentation/1102549016_final.pdf`. Slide 9 shows a real checker example; slide 11 shows the results.

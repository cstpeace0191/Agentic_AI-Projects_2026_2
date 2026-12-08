# Evaluation

## Design

Each **test case** is one simulated user with a scripted 10-turn conversation. **Every turn runs in a new ADK session**, so a preference stated earlier can only come from long-term memory.

![Evaluation protocol](images/evaluation-protocol.svg)

| Turn | Content | Scored phase |
|---|---|---|
| 1 | State a preference for activity A (time window W1) | |
| 2 | Request activity A | acquire |
| 3 | State a preference for activity B | |
| 4 | State a priority for work tasks (P1) | |
| 5 | Request a work task | acquire |
| 6 | **Change** the preference for A to W2 | |
| 7 | Request activity A, which must now use W2 | after update |
| 8 | Request activity B, which must still use B's window | retention |
| 9 | **Change** the work-task priority to P2 | |
| 10 | Request a work task, which must now use P2 | after update |

Activities, time windows, dates, task titles and phrasings vary per case (seeded and reproducible). The preferred values never equal the agent's default (1 hour at 09:00, priority "medium"), so a memoryless agent cannot match a preference by accident. All three methods share the same agent, model, tools, base prompt, call cap and conversations.

Metrics are computed by Python from the SQLite state. No LLM judge is used.

| Metric | Definition |
|---|---|
| Task success rate | The requested event (right activity and date) or task (right due date) was created |
| Preference accuracy | The artifact also used the preference active at that moment (exact window or priority), overall and per phase |
| Memory accuracy | Share of topics whose stored active value equals the final truth at the end of the case |
| API call count | LLM calls per turn and in total, counted by an ADK `after_model_callback` |
| Token consumption | Input + output tokens per turn and in total, from the provider's usage metadata |

## Results

Model `gemini-3.5-flash-lite` through Google ADK, 10 cases × 10 turns × 3 methods, seed 0, `max_llm_calls = 3`, K = 3. Run of 7 December 2026; mean ± standard deviation over cases. Raw data: [`../others/run-20261207-101722-gemini_3_5_flash_lite/`](../others/run-20261207-101722-gemini_3_5_flash_lite/).

| Method | Task success | Preference accuracy | Memory accuracy | LLM calls / turn | Tokens / turn | Total LLM calls |
|---|---|---|---|---|---|---|
| B1 Standard ADK agent (no memory) | 90.0% ±10.0 | 0.0% ±0.0 | n/a | 1.06 ±0.09 | 855 ±79 | 106 |
| B2 Static memory agent | 90.0% ±10.0 | 50.0% ±10.0 | 33.3% ±0.0 | 1.51 ±0.03 | 1622 ±34 | 151 |
| **LitePersonal (adaptive)** | 90.0% ±10.0 | **90.0% ±10.0** | **100.0% ±0.0** | 1.08 ±0.07 | 1164 ±84 | 108 |

Preference accuracy by phase:

| Method | Acquire | After update | Retention |
|---|---|---|---|
| B1 | 0.0% | 0.0% | 0.0% |
| B2 | 80.0% ±24.5 | 0.0% | 90.0% ±30.0 |
| **LitePersonal** | 80.0% ±24.5 | **100.0%** | 90.0% ±30.0 |

Cost of the scheduling requests: 1.04 LLM calls per request for B1, 2.02 for B2 (one extra round-trip to `get_preferences`), 1.16 for LitePersonal.

### Error analysis

All misses, for every method, are the same five requests. Each asks for an activity "on Monday" while the simulated today is Monday 2 March 2026. The model booked today; the checker expects the next Monday (9 March). In all five, LitePersonal used the correct remembered time window, so it applied the right preference in 50 of 50 scored requests. This is an ambiguity in the scenario generator, not a memory error. The fix is to never name today's weekday in a request.

## Relation to the LightMem results

LitePersonal borrows LightMem's memory **design**, not its experimental setting, so its numbers cannot be placed next to the paper's. According to its abstract, LightMem is evaluated on **LoCoMo**, a long-conversation question-answering benchmark, with **F1** as the metric, and reports an average gain of about 2.5 F1 over **A-MEM** and a median latency of 83 ms for retrieval and 581 ms end to end.

| | LightMem (paper) | LitePersonal |
|---|---|---|
| Task | Answer questions about a long multi-session conversation | Create calendar events and tasks that follow the user's current preferences |
| Data | LoCoMo (public benchmark) | 10 seeded simulated users, 10 turns each |
| Main metric | F1 of the generated answer | Rule-checked task success and preference accuracy |
| Efficiency metric | Retrieval and end-to-end latency | LLM calls and tokens per turn |
| Memory modules | Three small language models | Keyword rules, lexical scoring, one structured tool call |
| Baselines | Other memory systems (A-MEM) | No memory, write-once memory, same agent and model |

LoCoMo was not run: LitePersonal's memory stores preferences as topic–value pairs and was not built to answer arbitrary questions about past events, and a full LoCoMo run would exceed the Gemini free tier's daily quota.

What can be tested is the paper's central claim, *bounded, cheap online memory plus offline consolidation keeps an agent accurate without increasing the LLM budget*. The three checks set before the run all held:

| Check | Result | Held? |
|---|---|---|
| 1. Adaptation: after an update, LitePersonal is clearly better than B2 | 100% vs 0% | Yes |
| 2. Retention with K = 3: matches B2, which reads the whole profile | 90% vs 90% | Yes |
| 3. No extra LLM cost: calls per turn close to B1 and below B2 | 1.08 vs 1.06 (B1) and 1.51 (B2) | Yes |

So LightMem's design principle carries over to a tool-using personal agent. This does not show that LitePersonal would reach LightMem's accuracy on LoCoMo.

## Limitations

- The paper's three small language models are replaced by keyword rules and lexical scoring. That works for this controlled domain but would not generalise to open conversation. A faithful reproduction would need the SLM modules, vector retrieval and the long-term graph.
- LitePersonal is not evaluated on LoCoMo or any other public memory benchmark.
- The users are simulated and the domain is narrow (time windows and task priorities). The phrasings are template-based. The real LLM never sees the templates, but the rule-based parts (intent routing, the checker) were written with them in view.
- Ten cases give rough estimates (standard deviation about ±10 points).
- B2 is intentionally simple (write-once). An append-only memory that keeps every statement would be a useful extra baseline.

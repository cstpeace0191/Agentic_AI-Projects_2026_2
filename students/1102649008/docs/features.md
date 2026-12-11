# Features

## 1. Reimplementation of the paper's prompting method

* **Five experimental conditions** sharing one prompt wrapper; only the reasoning instruction differs:

  | Condition | Reasoning instruction | Role |
  |---|---|---|
  | `none` | Output only the `<function>` block | Baseline 1 (No Thought) |
  | `cot` | Think step by step in `<thinking>`, then answer | Baseline 2 (free-form CoT) |
  | `template` | Follow the 7-step "Detail" curriculum in `<thinking>`, then answer | Paper method |
  | `template_reval` | `template` + Revalidation Loop | Our extension |
  | `none_reval` | `none` + Revalidation Loop | Ablation for the extension (implemented, not run: API quota) |

* **Output format as in the paper**: reasoning in `<thinking>`, calls in
  `<function>[f(a=1), g(b="x")]</function>`.
* **Same model, temperature (0) and function list** for every condition; each case runs in a fresh ADK session.
* **Reported run**: 20 cases per category (140 per condition) for `none`, `cot`, `template`,
  `template_reval`, run with `execution_files/run_n20.sh`. See `docs/results.md`.

## 2. Evaluation on BFCL

* Loads BFCL JSON-Lines files and possible answers; seeded, saved subset (`data/subset_n40_seed42.json`;
  the reported run uses its first 20 ids per category, `data/subset_n20.json`) so every run uses the same cases.
* **AST checker** following the BFCL rules: function name, no extra parameters, required parameters
  present (optional ones may be omitted), values among the acceptable ones, order-insensitive parallel
  calls, "no call" for irrelevance cases.
* **Two reading modes**: strict (only the `<function>` block) and lenient (last parsable call list
  anywhere in the text), to separate format failures from reasoning failures.
* **Error taxonomy** (the paper has none): `parse_error`, `no_call_when_needed`,
  `called_when_irrelevant`, `wrong_call_count`, `wrong_function`, `missing_param`, `extra_param`,
  `wrong_value_or_type`.
* **Cost**: input, output and thinking tokens, latency, model calls per case.
* **Statistics**: exact McNemar test for each pair of conditions on the same cases.
* **Examples export**: cases where Template and CoT disagree, with both answers, for the slides.
* Resumable runs, rate limiting for the free API, backoff on 429/5xx errors.

## 3. Extension: Revalidation Loop

Step 7 of the template asks the model to re-check its own call. The extension moves that check
into code:

1. Parse the answer (strict). A format error is itself a problem to report.
2. Validate each call against the **function documentation only**: unknown function, missing
   required parameter, unknown parameter, wrong JSON type, value outside an `enum`, string that does
   not match a `pattern`.
3. If there are problems, send them back in the same session and ask for a corrected answer
   (`--max-retry`, default 1).

Reported: accuracy gain, % of cases where the validator fired, % of those fixed by the retry,
% broken by the retry (first answer right, final answer wrong), extra tokens and latency.
`python -m gst.validator_audit` runs the gold answers through the validator to count false alarms
(6 of 280, all BFCL schemas that disagree with their own answer key). The `none_reval` ablation
would show whether the gain needs the template; it is implemented but was not run (quota).
Limits: a value of the right type that is wrong, and a call made when no call was needed, pass the
validator.

## 4. Live demo agent

`agents/demo_agent` is an ADK `LlmAgent` for `adk web` with three local tools (`calculator`,
`search_faq`, `lookup_order`). `REASONING_MODE` switches between none / cot / template, and
`REVALIDATE=1` installs the validator as a `before_tool_callback`: an invalid call is not executed,
and the problems are returned to the model as the tool result (`status: rejected_by_validator`,
the list of problems and a hint to fix the arguments and call again). In `adk web` the agent is
listed as `demo_agent`.

The `lookup_order` docstring says only "the customer's order id"; the `ORD-XXXX` format
(`pattern: ORD-\d{4}`) lives only in the validator's contract (`TOOL_SPECS`). A customer who types
"order 1042" therefore usually produces `lookup_order(order_id="1042")` first; the demo shows that
first result as `rejected_by_validator`, then the corrected call with `ORD-1042`.

## 5. Screenshots

![Validator rejects the first call](images/demo-rejected.png)

The first call uses `order_id="1042"`; the validator does not run the tool and returns
`rejected_by_validator` with the problem (`ORD-\d{4}` pattern not matched).

![Model corrects the call](images/demo-fixed.png)

The model then fixes the argument by itself and calls `lookup_order(order_id="ORD-1042")`, which
returns the order status.

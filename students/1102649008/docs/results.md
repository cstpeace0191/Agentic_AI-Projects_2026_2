# Results

All numbers come from `others/results_n20/` (a copy of `src/results_n20/`, written by
`python -m gst.report --results results_n20`) and `others/validator_audit.md`.

## Setup of the reported run

| Item | Value |
|---|---|
| Model | `gemini-3.5-flash-lite` through Google ADK, temperature 0, thinking level `minimal` |
| Cases | 7 BFCL categories × 20 = **140 cases per condition** (`data/subset_n20.json`, the first 20 ids per category of the seeded subset `data/subset_n40_seed42.json`) |
| Conditions | `none` (No Thought), `cot` (CoT), `template` (Template, Detail), `template_reval` (Template + Revalidation) |
| Not run | `none_reval` (implemented; the free tier allows 500 requests per day per model) |
| Script | `execution_files/run_n20.sh` (rate limit 12 requests per minute) |
| Scoring | AST checker following BFCL rules; strict and lenient reading; exact McNemar test on paired cases |

Groups follow the paper: Non-Live = simple, multiple, parallel; Live = live_simple, live_multiple;
Relevancy = irrelevance, live_irrelevance. Average = unweighted mean of the 7 categories.
With 20 cases per category, one case is 5 points in a category column.

## 1. Accuracy, strict reading (%)

Strict reading parses only the final `<function>[...]</function>` block.

| Condition | simple | multiple | parallel | live_simple | live_multiple | irrelevance | live_irrelevance | Non-Live | Live | Relevancy | Average |
|---|---|---|---|---|---|---|---|---|---|---|---|
| No Thought | 100.0 | 95.0 | 85.0 | 85.0 | 90.0 | 90.0 | 80.0 | 93.3 | 87.5 | 85.0 | 89.3 |
| CoT | 95.0 | 95.0 | 90.0 | 80.0 | 85.0 | 90.0 | 85.0 | 93.3 | 82.5 | 87.5 | 88.6 |
| Template (Detail) | 100.0 | 95.0 | 90.0 | 85.0 | 95.0 | 90.0 | 90.0 | **95.0** | **90.0** | **90.0** | **92.1** |
| Template + Revalidation | 100.0 | 95.0 | 90.0 | 70.0 | 90.0 | 90.0 | 90.0 | 95.0 | 80.0 | 90.0 | 89.3 |

Template is the best or tied-best condition in every group. CoT does not beat No Thought on
this model (88.6 vs 89.3), which matches the paper's point that free-form reasoning alone does not
reliably help function calling.

## 2. Accuracy, lenient reading (%)

Lenient reading takes the last parsable call list anywhere in the reply, so it separates format
failures from reasoning failures.

| Condition | simple | multiple | parallel | live_simple | live_multiple | irrelevance | live_irrelevance | Non-Live | Live | Relevancy | Average |
|---|---|---|---|---|---|---|---|---|---|---|---|
| No Thought | 100.0 | 95.0 | 85.0 | 85.0 | 90.0 | 90.0 | 80.0 | 93.3 | 87.5 | 85.0 | 89.3 |
| CoT | 95.0 | 95.0 | 90.0 | 80.0 | 85.0 | 90.0 | 85.0 | 93.3 | 82.5 | 87.5 | 88.6 |
| Template (Detail) | 100.0 | 95.0 | 95.0 | 85.0 | 95.0 | 90.0 | 90.0 | 96.7 | 90.0 | 90.0 | **92.9** |
| Template + Revalidation | 100.0 | 95.0 | 90.0 | 70.0 | 90.0 | 90.0 | 90.0 | 95.0 | 80.0 | 90.0 | 89.3 |

The only strict/lenient difference is one Template case, `parallel_7` (see section 3).

## 3. Errors by type (strict, counts out of 140)

| Condition | parse_error | no_call_when_needed | called_when_irrelevant | wrong_call_count | wrong_function | missing_param | extra_param | wrong_value_or_type | total wrong |
|---|---|---|---|---|---|---|---|---|---|
| No Thought | 0 | 0 | 6 | 4 | 0 | 0 | 0 | 5 | 15 |
| CoT | 1 | 1 | 5 | 4 | 0 | 0 | 0 | 5 | 16 |
| Template (Detail) | 1 | 0 | 4 | 2 | 0 | 0 | 0 | 4 | 11 |
| Template + Revalidation | 0 | 1 | 4 | 3 | 0 | 0 | 0 | 7 | 15 |

* **Relevance** is the largest error type for every condition. Template lowers
  `called_when_irrelevant` from 6 (No Thought) to 4: Step 2 ("decide relevance") makes the model
  state explicitly whether any function fits.
* **Call count** (parallel and multiple cases) drops from 4 to 2 with Template: Step 6 ("draft")
  lists the calls one by one before the final block.
* No condition ever calls an unknown function or leaves out a required parameter or adds an unknown
  one (`wrong_function`, `missing_param`, `extra_param` are all 0). The remaining errors are
  semantic: a value of the right type that is not one of the accepted values.
* **Template's only `parse_error` is a parser artefact, not a model error.** In `parallel_7` the
  model wrote in Step 7: "They should be returned as a list inside the `<function>` tags", then
  ended with a correct block `<function>[math.factorial(number=5), math.factorial(number=10),
  math.factorial(number=15)]</function>`. The literal `<function>` inside the reasoning confused
  the strict reader; lenient reading scores the case as correct.

## 4. Cost per case (means)

| Condition | Input tokens | Output tokens | Thinking tokens | Latency (s) | Model calls / case |
|---|---|---|---|---|---|
| No Thought | 703 | 30 | 0 | 5.75 | 1.00 |
| CoT | 709 | 145 | 0 | 5.17 | 1.00 |
| Template (Detail) | 957 | 326 | 0 | 5.14 | 1.00 |
| Template + Revalidation | 971 | 348 | 0 | 5.16 | 1.01 |

* Template costs about **11× the output tokens** of No Thought (326 vs 30) and about 2.2× those of
  CoT, plus about 250 extra input tokens for the template text. The extra output is the 7-step
  reasoning, which is also what makes the decision readable (interpretability, the paper's second
  claim).
* Thinking tokens are 0 everywhere: the run used the lowest thinking level, and the model reported
  no separate thinking tokens.
* **Latency is not comparable between conditions.** About 5 seconds per case in every condition is
  mostly waiting time from the 12-requests-per-minute rate limiter (one request every 5 s), not
  model time.

## 5. Paired McNemar tests (strict)

| A | B | N | only A right | only B right | p (exact McNemar) |
|---|---|---|---|---|---|
| No Thought | CoT | 140 | 5 | 4 | 1.000 |
| No Thought | Template (Detail) | 140 | 3 | 7 | 0.344 |
| CoT | Template (Detail) | 140 | 3 | 8 | 0.227 |
| Template (Detail) | Template + Revalidation | 140 | 5 | 1 | 0.219 |

The direction favours Template (7 vs 3 cases against No Thought, 8 vs 3 against CoT), but **no
difference is statistically significant** at N = 140 (p = 0.23–0.34 for Template against the two
baselines). Only 10–11 cases disagree in each pair, which is too few for an exact test to
separate a gain of about 3 points from noise.

## 6. Extension: Revalidation Loop

| Metric (Template + Revalidation) | Value |
|---|---|
| Validator triggered | 1 / 140 (0.7%) |
| Fixed by retry (first answer wrong, final right) | 0 / 1 |
| Broken by retry (first answer right, final wrong) | 1 / 1 |
| Extra model calls | 1.01 per case |

**Template and Template + Revalidation disagree on 6 cases. Only 1 of them is caused by the
validator.**

| Case | Template | Template + Reval | Validator fired? | Cause |
|---|---|---|---|---|
| `live_simple_71-35-0` | right | wrong | **yes** | False alarm, see below |
| `parallel_71` | right | wrong (`wrong_call_count`) | no | Run-to-run variation |
| `live_simple_40-17-0` | right | wrong (`wrong_value_or_type`) | no | Run-to-run variation |
| `live_simple_108-65-0` | right | wrong (`wrong_value_or_type`) | no | Run-to-run variation |
| `live_multiple_88-38-5` | right | wrong (`no_call_when_needed`) | no | Run-to-run variation |
| `parallel_7` | wrong (`parse_error`) | right | no | Run-to-run variation |

* The 5 cases without a validator round (4 in one direction, 1 in the other) are not effects of the
  loop: when the validator does not fire, Template + Revalidation sends exactly the same prompt as
  Template. They differ only because two separate calls to the model at temperature 0 did not
  return the same text. This run-to-run noise (5 of 140 cases) is larger than the effect of the
  loop itself, so the 92.1 → 89.3 drop must not be read as "Revalidation costs 3 points".
* **`live_simple_71-35-0`**: the first answer used `metrics=["view"]`, which is the gold answer. The
  BFCL schema for `metrics` is a string enum, so the validator reported "must be one of [...], got
  ['view']". The model followed the feedback and changed the value to `metrics=["favorability"]`,
  which is wrong. This is one of the 6 false alarms found by the audit below.

### Validator audit on gold answers

`python -m gst.validator_audit` sends the gold answer of each of the 280 cases in
`data/subset_n40_seed42.json` through the validator. Every gold answer is correct, so every flag is
a false alarm:

| Category | False alarms |
|---|---|
| simple, multiple, parallel, irrelevance, live_irrelevance | 0 / 40 each |
| live_simple | 5 / 40 |
| live_multiple | 1 / 40 |
| **Total** | **6 / 280 (2.1%)** |

All 6 are BFCL schemas that disagree with their own answer key: `unit="N/A"` outside the enum
`["seconds", "milliseconds"]` (4 cases), a list `["view"]` for a string enum (1), and a boolean
`True` for a parameter typed `string` (1). Before the "`None` on an optional parameter is not
checked" rule was added to the validator, the count was 12 / 280.

**Reading of the extension.** On this model the 7-step template already prevents the errors a
schema validator can see (no `missing_param`, `extra_param` or `wrong_function` anywhere), so the
loop has almost nothing to fix. What it can catch at this point are BFCL schema inconsistencies,
where obeying the schema makes the answer wrong. The loop would be more useful with a weaker model,
with tools whose documentation hides a format constraint (as in the demo, where `ORD-XXXX` exists
only in the validator's contract), or with semantic checks beyond the schema.

## 7. Examples (from `others/results_n20/examples.md`, shortened)

Template right, CoT wrong: 8 cases. CoT right, Template wrong: 3 cases.

**`simple_101`: CoT repeats the call.** Task (paraphrased): speed of an object over 450 m in 20 s, in km/h.

* CoT: `<function>[calculate_speed(distance=450, time=20, to_unit="km/h"), calculate_speed(distance=450, time=20, to_unit="km/h")]</function>` → `wrong_call_count`
* Template: Step 5 lists `distance = 450`, `time = 20`, `to_unit = "km/h"`; Step 6 drafts one call;
  final `<function>[calculate_speed(distance=450, time=20, to_unit="km/h")]</function>` → correct.

**`live_simple_40-17-0`: CoT breaks the format.** Task (paraphrased): start air purifying on an LG
air conditioner with the strongest wind and monitoring on.

* CoT: `<thinking><function>[ThinQ_Connect(body={...})]%</function>`: no closing `</thinking>` and a
  stray `%`, so `parse_error`.
* Template: Step 4 maps "strongest wind strength" to the enum value `HIGH` and Step 5 adds
  `airCleanOperationMode="POWER_ON"`; the final call is correct.

**`parallel_7`: Template right in substance, wrong only for the strict parser** (section 3).

## 8. Limitations

* **One model** (`gemini-3.5-flash-lite`) at the lowest thinking level; the paper evaluates several
  open and closed models.
* **Small sample**: 20 cases per category (140 per condition) instead of the planned 40, because of
  the free-tier quota; one case is 5 points in a category column, and no difference is
  significant. The n = 40 run was started but not finished and is not reported.
* **`none_reval` ablation not run** (quota), so this report cannot say whether the loop helps
  more without the template.
* **Run-to-run variation** at temperature 0 (5 of 140 cases between Template and Template +
  Revalidation) is of the same size as the differences between conditions; each condition was run
  once.
* **Prompt wrapper written by us**: the paper does not publish its exact prompts; the 7 steps follow
  its "Detail" template, the surrounding instructions and output format are our own.
* **Checker written by us** following the BFCL AST rules, not the official BFCL evaluator; the
  strict reader can be confused by a literal `<function>` tag inside the reasoning (`parallel_7`).
* **Validator false alarms**: 6 / 280 gold answers are flagged because BFCL schemas disagree with
  their own answer key; in this run this caused the only validator retry, and it made a correct
  answer wrong.
* **Latency** is dominated by the rate limiter and is not a measure of model speed.
* **Not reproduced**: ToolGT dataset construction and fine-tuning, the Nexus benchmark, and the
  Java/JavaScript categories.

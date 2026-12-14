# Results

Average = unweighted mean over categories. Group columns follow the paper (Non-Live / Live / Relevancy).

## Accuracy, strict reading (%)

| Condition | simple | multiple | parallel | live_simple | live_multiple | irrelevance | live_irrelevance | Non-Live | Live | Relevancy | Average | N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| No Thought | 100.0 | 95.0 | 85.0 | 85.0 | 90.0 | 90.0 | 80.0 | 93.3 | 87.5 | 85.0 | 89.3 | 140 |
| CoT | 95.0 | 95.0 | 90.0 | 80.0 | 85.0 | 90.0 | 85.0 | 93.3 | 82.5 | 87.5 | 88.6 | 140 |
| Template (Detail) | 100.0 | 95.0 | 90.0 | 85.0 | 95.0 | 90.0 | 90.0 | 95.0 | 90.0 | 90.0 | 92.1 | 140 |
| Template + Revalidation | 100.0 | 95.0 | 90.0 | 70.0 | 90.0 | 90.0 | 90.0 | 95.0 | 80.0 | 90.0 | 89.3 | 140 |

## Accuracy, lenient reading (%)

| Condition | simple | multiple | parallel | live_simple | live_multiple | irrelevance | live_irrelevance | Non-Live | Live | Relevancy | Average | N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| No Thought | 100.0 | 95.0 | 85.0 | 85.0 | 90.0 | 90.0 | 80.0 | 93.3 | 87.5 | 85.0 | 89.3 | 140 |
| CoT | 95.0 | 95.0 | 90.0 | 80.0 | 85.0 | 90.0 | 85.0 | 93.3 | 82.5 | 87.5 | 88.6 | 140 |
| Template (Detail) | 100.0 | 95.0 | 95.0 | 85.0 | 95.0 | 90.0 | 90.0 | 96.7 | 90.0 | 90.0 | 92.9 | 140 |
| Template + Revalidation | 100.0 | 95.0 | 90.0 | 70.0 | 90.0 | 90.0 | 90.0 | 95.0 | 80.0 | 90.0 | 89.3 | 140 |

## Errors by type (strict, counts)

| Condition | parse_error | no_call_when_needed | called_when_irrelevant | wrong_call_count | wrong_function | missing_param | extra_param | wrong_value_or_type | total wrong |
|---|---|---|---|---|---|---|---|---|---|
| No Thought | 0 | 0 | 6 | 4 | 0 | 0 | 0 | 5 | 15 |
| CoT | 1 | 1 | 5 | 4 | 0 | 0 | 0 | 5 | 16 |
| Template (Detail) | 1 | 0 | 4 | 2 | 0 | 0 | 0 | 4 | 11 |
| Template + Revalidation | 0 | 1 | 4 | 3 | 0 | 0 | 0 | 7 | 15 |

## Cost per case (means) and Revalidation Loop

| Condition | Input tokens | Output tokens | Thinking tokens | Latency (s) | Model calls / case | Validator triggered % | Fixed by retry % | Broken by retry % |
|---|---|---|---|---|---|---|---|---|
| No Thought | 703 | 30 | 0 | 5.75 | 1.00 | - | - | - |
| CoT | 709 | 145 | 0 | 5.17 | 1.00 | - | - | - |
| Template (Detail) | 957 | 326 | 0 | 5.14 | 1.00 | - | - | - |
| Template + Revalidation | 971 | 348 | 0 | 5.16 | 1.01 | 0.7 | 0.0 | 100.0 |

## Paired McNemar tests (strict)

| A | B | N | only A right | only B right | p (exact McNemar) |
|---|---|---|---|---|---|
| No Thought | CoT | 140 | 5 | 4 | 1.000 |
| No Thought | Template (Detail) | 140 | 3 | 7 | 0.344 |
| CoT | Template (Detail) | 140 | 3 | 8 | 0.227 |
| Template (Detail) | Template + Revalidation | 140 | 5 | 1 | 0.219 |

# Results

## Main set (20 requests)

| Model | Version | Correct calls: mean [min, max] | Invented (mean) | Requests that flip | Median model calls | Median tokens | Median seconds |
|---|---|---|---|---|---|---|---|
| hosted_vllm/gpt-oss-20b | full | 9.67/20 [9, 10] | 0 | 6 | 4.0 | 8456.0 | 12.325 |
| hosted_vllm/gpt-oss-20b | search | 9.67/20 [9, 10] | 0 | 2 | 2.0 | 4484.5 | 9.844999999999999 |
| hosted_vllm/gpt-oss-20b | without | 7/20 [5, 8] | 1.67 | 8 | 1.0 | 1402.0 | 10.440000000000001 |
| hosted_vllm/qwen3-8b | full | 6/20 [6, 6] | 0 | 0 | 2.0 | 3379.0 | 4.91 |
| hosted_vllm/qwen3-8b | search | 7/20 [7, 7] | 0 | 0 | 2.0 | 2804.5 | 4.495 |
| hosted_vllm/qwen3-8b | without | 0/20 [0, 0] | 0 | 0 | 0.0 | 0.0 | 44.04 |

## Trick set (10 requests, correct API removed)

| Model | Version | Correct "no match": mean [min, max] | Invented (mean) | Requests that flip | Median model calls | Median tokens | Median seconds |
|---|---|---|---|---|---|---|---|
| hosted_vllm/gpt-oss-20b | full | 9.67/10 [9, 10] | 0 | 1 | 7.0 | 20437.0 | 15.295 |
| hosted_vllm/gpt-oss-20b | search | 6/10 [5, 7] | 0 | 6 | 6.0 | 15453.0 | 14.34 |
| hosted_vllm/qwen3-8b | full | 8/10 [8, 8] | 0 | 0 | 6.0 | 14872.0 | 10.149999999999999 |
| hosted_vllm/qwen3-8b | search | 1/10 [1, 1] | 0 | 0 | 2.0 | 2807.5 | 4.119999999999999 |

## Paired comparisons (run 1)

| Model | Set | A vs B | Requests | Fixed by A | Broken by A | Exact McNemar p |
|---|---|---|---|---|---|---|
| hosted_vllm/gpt-oss-20b | main | full vs without | 20 | 7 | 3 | 0.3438 |
| hosted_vllm/gpt-oss-20b | main | search vs without | 20 | 7 | 3 | 0.3438 |
| hosted_vllm/gpt-oss-20b | main | full vs search | 20 | 3 | 3 | 1.0 |
| hosted_vllm/gpt-oss-20b | trick | full vs search | 10 | 4 | 1 | 0.375 |
| hosted_vllm/qwen3-8b | main | full vs without | 20 | 6 | 0 | 0.0312 |
| hosted_vllm/qwen3-8b | main | search vs without | 20 | 7 | 0 | 0.0156 |
| hosted_vllm/qwen3-8b | main | full vs search | 20 | 1 | 2 | 1.0 |
| hosted_vllm/qwen3-8b | trick | full vs search | 10 | 7 | 0 | 0.0156 |


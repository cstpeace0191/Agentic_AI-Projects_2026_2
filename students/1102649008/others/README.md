# Others

## `results_n20/`: the reported run

Copy of `src/results_n20/`: 20 cases per category, 140 cases per condition, model
`gemini-3.5-flash-lite`, run with `execution_files/run_n20.sh`. Analysis: `docs/results.md`.

| File | Content |
|---|---|
| `none.jsonl` | One JSON record per case for No Thought: model reply, parsed calls, strict and lenient correctness and error type, tokens, latency |
| `cot.jsonl` | Same, for CoT |
| `template.jsonl` | Same, for Template (Detail) |
| `template_reval.jsonl` | Same, for Template + Revalidation; also `validator_rounds`, `validator_errors`, `first_reply` and `first_strict_correct` when the validator fired |
| `summary.md` | All tables below in one Markdown page |
| `accuracy_strict.csv` | Accuracy (%) per category and group, strict reading (only the final `<function>` block) |
| `accuracy_lenient.csv` | Same, lenient reading (last parsable call list anywhere in the reply) |
| `errors.csv` | Error counts by type (strict) |
| `cost.csv` | Mean input, output and thinking tokens, latency, model calls per case, validator triggered / fixed / broken % |
| `mcnemar.csv` | Paired exact McNemar tests between conditions |
| `examples.md` | Cases where Template and CoT disagree, with both replies |

## Other files

* `validator_audit.md`: gold answers of the 280-case subset sent through the validator
  (`python -m gst.validator_audit`); 6 / 280 false alarms.
* `RUN_LOG.md`: log of the setup, pilot and overnight runs.
* Not included: `src/results/` (the n = 40, 5-condition run, stopped by the API quota with only
  `none` complete) and `src/results_pilot/` (5 cases per category, used to check the prompts).
* Demo video: <https://drive.google.com/file/d/1GtoiKgdv-pKMS6l8rs2ynsxTTX8jRPU3/view?usp=sharing>

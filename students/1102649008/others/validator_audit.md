# Validator audit on gold answers

Command (run from `src/`): `python -m gst.validator_audit`
(subset `data/subset_n40_seed42.json`, data dir `data/bfcl`, validator with the
"None on optional parameter is skipped" rule).

Every gold answer is correct, so each flagged case is a false alarm of the validator.

## Raw output

```text
live_simple_71-35-0
    - Parameter `metrics` must be one of ['favorability', 'admired employer', 'buzz', 'community impact', 'purchasing consideration', 'trust', 'usage frequency', 'value', 'promoter', 'view'], got ['view'].
live_simple_143-95-0
    - Parameter `unit` must be one of ['seconds', 'milliseconds'], got 'N/A'.
live_simple_150-95-7
    - Parameter `unit` must be one of ['seconds', 'milliseconds'], got 'N/A'.
live_simple_151-95-8
    - Parameter `unit` must be one of ['seconds', 'milliseconds'], got 'N/A'.
live_simple_154-95-11
    - Parameter `unit` must be one of ['seconds', 'milliseconds'], got 'N/A'.
live_multiple_735-167-6
    - Parameter `in_unit_laundry` must be a string, got bool True.

  simple            0/40
  multiple          0/40
  parallel          0/40
  live_simple       5/40
  live_multiple     1/40
  irrelevance       0/40
  live_irrelevance  0/40
False alarms on gold answers: 6/280 (2.1%)
```

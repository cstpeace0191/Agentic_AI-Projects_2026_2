# BFCL subset (bundled)

The BFCL v3 cases used by this project, so that it can be run without downloading from
Hugging Face. Each file keeps the original name and JSON-Lines format of the Berkeley Function
Calling Leaderboard, filtered to the case ids listed in `../subset_n40_seed42.json`,
`../subset_n20.json` and `../subset_pilot.json` (281 cases; `possible_answer/` holds the answer
keys).

* Source: Berkeley Function Calling Leaderboard (BFCL), Gorilla project, UC Berkeley,
  <https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard>
* License: Apache-2.0. Content is unchanged; only lines (cases) were selected.

The code uses `data/bfcl/` (full files from `python -m gst.fetch_bfcl`) when it exists, and this
folder otherwise. With the bundled subset, always pass the saved subset files (the default for
`--n 40`, and `--subset-file data/subset_n20.json` for the reported run); sampling a new subset
with another seed needs the full files.

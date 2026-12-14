"""Run the gold answers of the evaluation subset through the validator.

Every gold answer is correct, so any problem reported here is a false alarm of the
Revalidation Loop (usually a BFCL schema that disagrees with its own answer key).

    python -m gst.validator_audit [--subset-file data/subset_n40_seed42.json]
"""

from __future__ import annotations

import argparse
from collections import Counter

from .checker import gold_calls
from .data import CATEGORIES, load_subset
from .parser import format_calls, parse_reply
from .validator import validate_calls


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", default="data/bfcl")
    p.add_argument("--subset-file", default="data/subset_n40_seed42.json")
    p.add_argument("--categories", nargs="+", default=CATEGORIES)
    args = p.parse_args()

    cases = load_subset(args.data_dir, args.categories, None, 42, args.subset_file)
    flagged, per_category = [], Counter()
    for case in cases:
        # Same path as the mock-gold backend: gold -> <function> text -> strict parse -> validator.
        calls, parse_error = parse_reply(f"<function>{format_calls(gold_calls(case))}</function>", "strict")
        problems = [f"parse error: {parse_error}"] if parse_error else validate_calls(calls, case.functions)
        if problems:
            flagged.append((case, problems))
            per_category[case.category] += 1

    for case, problems in flagged:
        print(f"{case.id}")
        for problem in problems:
            print(f"    - {problem}")
    print()
    for category in args.categories:
        total = sum(c.category == category for c in cases)
        print(f"  {category:<17} {per_category[category]}/{total}")
    print(f"False alarms on gold answers: {len(flagged)}/{len(cases)} "
          f"({100 * len(flagged) / len(cases):.1f}%)")


if __name__ == "__main__":
    main()

"""Exact McNemar test for paired correct/incorrect outcomes."""

from __future__ import annotations

from math import comb


def mcnemar_exact(only_a: int, only_b: int) -> float:
    """Two-sided exact p-value.

    ``only_a`` = cases only condition A got right, ``only_b`` = cases only B got right.
    Under the null hypothesis both are equally likely (binomial with p = 0.5).
    """
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    tail = sum(comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def paired_counts(a: dict[str, bool], b: dict[str, bool]) -> tuple[int, int, int]:
    """Return (n_common, only_a, only_b) over the case ids both conditions have."""
    common = sorted(set(a) & set(b))
    only_a = sum(1 for i in common if a[i] and not b[i])
    only_b = sum(1 for i in common if b[i] and not a[i])
    return len(common), only_a, only_b

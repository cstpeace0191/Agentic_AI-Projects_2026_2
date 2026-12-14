"""Incremental influence + influence-weighted pruning probabilities (paper §3)."""
import math

from ..config import KEEP_FLOOR, SOFTMAX_T


def keep_probs(infl: dict[str, float], t: float = SOFTMAX_T, floor: float = KEEP_FLOOR) -> dict:
    """p_a = softmax(I_a / t). Inclusion prob = p_a / max(p) (so the best block is always kept), floored at `floor`
    — demo-scale deviation: with only a handful of sampled topologies, exact pruning collapses the space to 1 dimension."""
    m = max(infl.values())
    z = {k: math.exp((v - m) / t) for k, v in infl.items()}
    s = sum(z.values())
    sm = {k: v / s for k, v in z.items()}
    top = max(sm.values())
    return {k: {"softmax": round(sm[k], 4), "keep": round(max(floor, sm[k] / top), 4)} for k in sm}

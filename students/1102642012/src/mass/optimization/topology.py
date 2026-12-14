"""Influence-pruned, budgeted rejection sampling of topologies (paper Algorithm 1, lines 11-17)."""
import random

from ..config import Config, DIMS, MAX_AGENTS


def sample_configs(probs: dict, n: int, rng: random.Random, budget: int = MAX_AGENTS) -> list[Config]:
    seen, out, tries = {Config().id}, [], 0
    while len(out) < n and tries < 1000:
        tries += 1
        kw = {}
        for dim, (opts, inactive) in DIMS.items():
            if rng.random() < probs[dim]["keep"]:               # prune: keep dimension with prob p
                kw[dim] = rng.choice([o for o in opts if o != inactive])
        c = Config(**kw)
        if c.id in seen or c.n_agents > budget:                  # budgeted rejection sampling
            continue
        seen.add(c.id)
        out.append(c)
    return out

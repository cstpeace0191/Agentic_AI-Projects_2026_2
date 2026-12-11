"""Prompt sets.

Benchmarks are not stored in the repository (the course forbids large data).
Download them once and point ``--prompts`` at a local file:

* DrawBench (200 prompts, Saharia et al. 2022)
* GenAI-Bench (1,600 prompts with "basic" / "advanced" skill tags, Lin et al. 2024)

Accepted formats: ``.csv`` / ``.tsv`` with a ``prompt`` column (optional ``id`` and
``category``), ``.jsonl`` with the same keys, or ``.txt`` with one prompt per line.
"""

from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PromptItem:
    id: str
    prompt: str
    category: str = ""


def load_prompts(path: str | Path) -> list[PromptItem]:
    path = Path(path)
    items: list[PromptItem] = []
    if path.suffix in {".csv", ".tsv"}:
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter="\t" if path.suffix == ".tsv" else ",")
            cols = {c.lower(): c for c in reader.fieldnames or []}
            pcol = cols.get("prompt") or cols.get("prompts") or cols.get("text")
            if pcol is None:
                raise ValueError(f"{path} needs a 'prompt' column; found {reader.fieldnames}")
            for i, row in enumerate(reader):
                items.append(PromptItem(str(row.get(cols.get("id", ""), "") or i), row[pcol].strip(),
                                        (row.get(cols.get("category", ""), "") or "").strip()))
    elif path.suffix == ".jsonl":
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if line.strip():
                d = json.loads(line)
                items.append(PromptItem(str(d.get("id", i)), d["prompt"].strip(), str(d.get("category", ""))))
    else:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if line.strip():
                items.append(PromptItem(str(i), line.strip()))
    return [it for it in items if it.prompt]


def stratified_sample(items: list[PromptItem], n: int, seed: int = 0) -> list[PromptItem]:
    """Take n prompts with equal shares per category (used for the GenAI-Bench subset)."""
    if n >= len(items):
        return list(items)
    rng = random.Random(seed)
    by_cat: dict[str, list[PromptItem]] = {}
    for it in items:
        by_cat.setdefault(it.category, []).append(it)
    per = max(1, n // len(by_cat))
    out: list[PromptItem] = []
    for cat in sorted(by_cat):
        pool = by_cat[cat][:]
        rng.shuffle(pool)
        out.extend(pool[:per])
    rest = [it for it in items if it not in out]
    rng.shuffle(rest)
    out.extend(rest[: n - len(out)])
    return out[:n]

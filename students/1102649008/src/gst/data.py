"""Load BFCL test files and possible answers, and sample a reproducible subset.

BFCL stores each category as JSON Lines (one JSON object per line) even though the
file extension is ``.json``:

    data/bfcl/BFCL_v3_simple.json
    data/bfcl/possible_answer/BFCL_v3_simple.json

Irrelevance categories have no possible-answer file: the correct behaviour is to
call no function at all.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

# Categories used in this project, grouped as in the paper (BFCL-v2, Python, AST).
CATEGORIES = [
    "simple",
    "multiple",
    "parallel",
    "live_simple",
    "live_multiple",
    "irrelevance",
    "live_irrelevance",
]
IRRELEVANCE = {"irrelevance", "live_irrelevance"}

GROUPS = {
    "simple": "Non-Live",
    "multiple": "Non-Live",
    "parallel": "Non-Live",
    "live_simple": "Live",
    "live_multiple": "Live",
    "irrelevance": "Relevancy",
    "live_irrelevance": "Relevancy",
}


@dataclass
class Case:
    id: str
    category: str
    messages: list  # [{"role": ..., "content": ...}, ...]
    functions: list  # BFCL function documents (JSON schema)
    ground_truth: list = field(default_factory=list)  # [{fname: {param: [acceptable, ...]}}]

    @property
    def is_irrelevance(self) -> bool:
        return self.category in IRRELEVANCE


def read_jsonl(path: Path) -> list:
    text = Path(path).read_text(encoding="utf-8").strip()
    if not text:
        return []
    if text.startswith("["):  # tolerate a plain JSON array as well
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def flatten_messages(question) -> list:
    """BFCL ``question`` is a list of turns, each a list of messages."""
    messages = []
    for turn in question:
        if isinstance(turn, dict):
            messages.append(turn)
        else:
            messages.extend(turn)
    return messages


def find_file(directory: Path, category: str) -> Path | None:
    """Find ``BFCL_v*_<category>.json`` (works for v3 and later file names)."""
    pattern = re.compile(rf"BFCL_v\d+_{re.escape(category)}\.json")  # "irrelevance" must not match "live_irrelevance"
    candidates = sorted(p for p in Path(directory).glob("BFCL_v*.json") if pattern.fullmatch(p.name))
    return candidates[-1] if candidates else None


_FALLBACK_NOTED = False


def _bundled_fallback(data_dir: Path, category: str) -> Path | None:
    """If ``data/bfcl`` was never downloaded, use the bundled subset in ``data/bfcl_subset``."""
    global _FALLBACK_NOTED
    bundled = data_dir.with_name("bfcl_subset")
    if data_dir.name != "bfcl" or find_file(bundled, category) is None:
        return None
    if not _FALLBACK_NOTED:
        print(f"note: {data_dir} has no BFCL files; using the bundled subset in {bundled}")
        _FALLBACK_NOTED = True
    return bundled


def load_category(data_dir: str | Path, category: str) -> list[Case]:
    data_dir = Path(data_dir)
    test_file = find_file(data_dir, category)
    if test_file is None and (bundled := _bundled_fallback(data_dir, category)) is not None:
        data_dir, test_file = bundled, find_file(bundled, category)
    if test_file is None:
        raise FileNotFoundError(
            f"No BFCL file for category '{category}' in {data_dir}. "
            "Run: python -m gst.fetch_bfcl --out data/bfcl"
        )
    answers = {}
    answer_file = find_file(data_dir / "possible_answer", category)
    if answer_file is not None:
        answers = {a["id"]: a["ground_truth"] for a in read_jsonl(answer_file)}

    cases = []
    for entry in read_jsonl(test_file):
        functions = entry["function"]
        if isinstance(functions, dict):
            functions = [functions]
        if category in IRRELEVANCE:
            ground_truth = []
        else:
            ground_truth = answers.get(entry["id"])
            if ground_truth is None:  # no answer key -> cannot be scored
                continue
        cases.append(
            Case(
                id=entry["id"],
                category=category,
                messages=flatten_messages(entry["question"]),
                functions=functions,
                ground_truth=ground_truth,
            )
        )
    return cases


def sample_cases(cases: list[Case], n: int | None, seed: int) -> list[Case]:
    """Seeded sample that keeps the original file order."""
    if n is None or n >= len(cases):
        return list(cases)
    rng = random.Random(seed)
    keep = sorted(rng.sample(range(len(cases)), n))
    return [cases[i] for i in keep]


def load_subset(
    data_dir: str | Path,
    categories: list[str],
    n: int | None,
    seed: int,
    subset_file: str | Path | None = None,
) -> list[Case]:
    """Load the evaluation subset.

    If ``subset_file`` exists, its id list is used, so every run (and every person
    re-running the project) evaluates exactly the same cases. Otherwise the subset is
    sampled with ``seed`` and written to ``subset_file``.
    """
    subset_path = Path(subset_file) if subset_file else None
    fixed_ids = None
    if subset_path and subset_path.exists():
        fixed_ids = json.loads(subset_path.read_text(encoding="utf-8"))

    selected: list[Case] = []
    for category in categories:
        cases = load_category(data_dir, category)
        if fixed_ids is not None and category in fixed_ids:
            wanted = set(fixed_ids[category])
            chosen = [c for c in cases if c.id in wanted]
        else:
            chosen = sample_cases(cases, n, seed)
        selected.extend(chosen)

    if subset_path and fixed_ids is None:
        subset_path.parent.mkdir(parents=True, exist_ok=True)
        ids = {cat: [c.id for c in selected if c.category == cat] for cat in categories}
        subset_path.write_text(json.dumps(ids, indent=2), encoding="utf-8")
    return selected

"""Load the benchmark questions exactly as the Plan-and-Solve repository builds them.

The question text must match the authors' code (utils.load_data), because the
prompt is "Q:" + question + "\nA: " + trigger and any change to the text is a
change to the experiment.
"""

import json
import random
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent / "external" / "Plan-and-Solve-Prompting"
DATASET_DIR = REPO / "dataset"

# Size of each test set in the paper (Table 1).
PAPER_SIZES = {"gsm8k": 1319, "aqua": 254, "svamp": 1000}


def load(dataset: str) -> list[dict]:
    """Return a list of {"id", "question", "answer"} in the repository's order.

    IDs follow the repository: "temp_<index>" for GSM8K and AQuA, the dataset's
    own ID for SVAMP.
    """
    name = dataset.lower()
    items = []
    if name == "gsm8k":
        rows = json.loads((DATASET_DIR / "gsm8k" / "gsm8k.json").read_text())
        for idx, row in enumerate(rows):
            items.append({"id": f"temp_{idx}", "question": row["question"],
                          "answer": float(row["answer"])})
    elif name == "aqua":
        decoder = json.JSONDecoder()
        lines = (DATASET_DIR / "AQuA" / "AQuA.json").read_text().splitlines()
        for idx, line in enumerate(l for l in lines if l.strip()):
            row = decoder.raw_decode(line)[0]
            choice = "(" + "(".join(row["options"])
            choice = choice.replace("(", " (").replace(")", ") ")
            question = row["question"].strip() + " " + "Answer Choices:" + choice
            items.append({"id": f"temp_{idx}", "question": question,
                          "answer": row["correct"]})
    elif name == "svamp":
        rows = json.loads((DATASET_DIR / "SVAMP" / "SVAMP.json").read_text())
        for row in rows:
            if row["Body"][-1] != ".":
                question = row["Body"].strip() + ". " + row["Question"].strip()
            else:
                question = row["Body"].strip() + " " + row["Question"].strip()
            items.append({"id": row["ID"], "question": question,
                          "answer": float(row["Answer"])})
    else:
        raise ValueError(f"unsupported dataset: {dataset}")
    return items


def sample(items: list[dict], size: int, seed: int) -> list[dict]:
    """A fixed random sample, kept in the original order so reruns match."""
    if size >= len(items):
        return list(items)
    chosen = set(random.Random(seed).sample(range(len(items)), size))
    return [item for idx, item in enumerate(items) if idx in chosen]

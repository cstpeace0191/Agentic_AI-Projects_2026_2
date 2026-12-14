"""Score saved images with VQAScore, the metric used by T2I-Copilot.

Needs a GPU and the t2v_metrics package (pip install t2v-metrics); run it on a free
Kaggle or Colab GPU. Adds a "vqascore" field to every record and writes
records_scored.jsonl next to the input.

    python -m t2i_copilot.score_vqascore --run runs/drawbench
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="folder with records.jsonl from run_experiments")
    ap.add_argument("--model", default="clip-flant5-xxl", help="VQAScore backbone (paper setting)")
    args = ap.parse_args(argv)

    import t2v_metrics  # heavy import, GPU

    scorer = t2v_metrics.VQAScore(model=args.model)
    run = Path(args.run)
    recs = [json.loads(l) for l in (run / "records.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [r for r in recs if "image" in r]
    for i, r in enumerate(todo, 1):
        # The scorer returns an [n_images x n_texts] matrix; one pair at a time gives a 1x1 matrix.
        r["vqascore"] = float(scorer(images=[str(run / r["image"])], texts=[r["prompt"]])[0][0])
        if i % 20 == 0 or i == len(todo):
            print(f"scored {i}/{len(todo)}", flush=True)
    with (run / "records_scored.jsonl").open("w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

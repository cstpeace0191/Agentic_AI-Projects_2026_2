"""Download what this project needs but does not ship (dataset images, model weights are fetched by transformers).

    python fetch_data.py dataset  --out data/ScreenSpot-Pro      # full ScreenSpot-Pro (~3.2 GB, 1,581 samples)
    python fetch_data.py examples                                # only the 6 demo screenshots -> demo/examples/
"""
import json, os, shutil, sys
from huggingface_hub import hf_hub_download, snapshot_download

REPO = "likaixin/ScreenSpot-Pro"  # HuggingFace dataset (images/ + annotations/)
HERE = os.path.dirname(os.path.abspath(__file__))

if len(sys.argv) < 2 or sys.argv[1] not in ("dataset", "examples"):
    sys.exit(__doc__)
if sys.argv[1] == "dataset":
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "data/ScreenSpot-Pro"
    snapshot_download(REPO, repo_type="dataset", local_dir=out, allow_patterns=["images/*", "annotations/*"])
    print("done:", out)
else:
    ex_dir = os.path.join(HERE, "demo", "examples")
    for e in json.load(open(os.path.join(ex_dir, "examples.json"))):
        p = hf_hub_download(REPO, f"images/{e['src']}", repo_type="dataset")
        shutil.copy(p, os.path.join(ex_dir, e["file"]))
        print("ok", e["file"])

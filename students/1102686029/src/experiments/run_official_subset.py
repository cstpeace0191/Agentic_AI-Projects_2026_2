"""Run the OFFICIAL Qwen2_5VLModel + official scorer on the same stratified subset as ssp_profile.py.
Only patch: GenerationConfig.from_pretrained('Qwen/Qwen2.5-VL-7B-Instruct') -> 3B (7B not cached offline)."""
import argparse, json, os, sys, random, time
from collections import defaultdict
import transformers
ap = argparse.ArgumentParser()
ap.add_argument("--repo"); ap.add_argument("--data"); ap.add_argument("--n", type=int, default=200)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--out")
a = ap.parse_args()
sys.path.insert(0, a.repo)
_orig = transformers.GenerationConfig.from_pretrained.__func__
def _patched(cls, name, *k, **kw):
    if name == "Qwen/Qwen2.5-VL-7B-Instruct":
        name = "Qwen/Qwen2.5-VL-3B-Instruct"
    return _orig(cls, name, *k, **kw)
transformers.GenerationConfig.from_pretrained = classmethod(_patched)
from models.qwen2_5vl import Qwen2_5VLModel
from eval_screenspot_pro import eval_sample_positive_gt

import glob
samples = []
for f in sorted(glob.glob(os.path.join(a.data, "annotations", "*.json"))):
    samples += json.load(open(f))
by = defaultdict(list)
for s in samples: by[s["group"]].append(s)
rng = random.Random(a.seed); per = max(1, a.n // len(by))
samples = [x for g in sorted(by) for x in rng.sample(by[g], min(per, len(by[g])))][: a.n]

m = Qwen2_5VLModel(); m.load_model("Qwen/Qwen2.5-VL-3B-Instruct")
# official max_length=2048 < native input length (crashes on transformers 4.57) -> only change
m.set_generation_config(max_length=40000)
print("gen config:", {k: m.model.generation_config.to_dict().get(k) for k in ["max_length", "max_new_tokens", "do_sample", "repetition_penalty"]}, flush=True)
fo = open(a.out, "w"); c = 0
for i, s in enumerate(samples):
    t = time.time()
    r = m.ground_only_positive(s["instruction"], os.path.join(a.data, "images", s["img_filename"]))
    res = eval_sample_positive_gt(s, r)
    ok = res == "correct"; c += ok
    fo.write(json.dumps({"id": s["id"], "group": s["group"], "point": r["point"], "raw": r["raw_response"], "res": res, "t": time.time() - t}) + "\n"); fo.flush()
    print(f"OFFICIAL [{i+1}/{len(samples)}] {s['group']} {res}", flush=True)
print(f"ACC {c}/{len(samples)} = {c/len(samples):.3f}")

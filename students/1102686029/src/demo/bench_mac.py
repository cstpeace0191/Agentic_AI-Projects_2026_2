"""Headless check of the demo pipeline on this Mac: 6 examples x (downscale, zoom-3) at a given cap.

    .venv/bin/python bench_mac.py --cap 1280
"""
import argparse, json, os, time
from PIL import Image
from grounder import Grounder

ROOT = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(); ap.add_argument("--cap", type=int, default=1280); ap.add_argument("--n", type=int, default=6)
a = ap.parse_args()
t = time.time(); G = Grounder(os.path.join(ROOT, "models", "Qwen2.5-VL-3B-Instruct")); print(f"load {time.time()-t:.1f}s on {G.device}")
EX = json.load(open(os.path.join(ROOT, "examples", "examples.json")))[: a.n]

def ok(p, gt, size):
    return p is not None and gt[0] <= p[0] * size[0] <= gt[2] and gt[1] <= p[1] * size[1] <= gt[3]

img0 = Image.open(os.path.join(ROOT, "examples", EX[0]["file"])).convert("RGB")
G.ground(img0, EX[0]["instruction"], a.cap)  # warmup
rows = []
for e in EX:
    img = Image.open(os.path.join(ROOT, "examples", e["file"])).convert("RGB")
    d = G.ground(img, e["instruction"], a.cap)
    z = G.zoom_search(img, e["instruction"], a.cap, depth=3)
    rec = {"id": e["id"], "down_ok": ok(d["point"], e["bbox"], img.size), "zoom_ok": ok(z[-1]["point_full"], e["bbox"], img.size),
           "down": {k: d[k] for k in ["img_tokens", "t_vision", "t_prefill", "t_decode", "t_total"]},
           "zoom": [{k: s[k] for k in ["img_tokens", "t_vision", "t_prefill", "t_decode", "t_total"]} for s in z]}
    rows.append(rec)
    print(f"{e['id']:<28} down {'O' if rec['down_ok'] else 'X'} {d['t_total']:.2f}s (tok {d['img_tokens']}, vis {d['t_vision']:.2f}, pre {d['t_prefill']:.2f}, dec {d['t_decode']:.2f}) | "
          f"zoom {'O' if rec['zoom_ok'] else 'X'} {sum(s['t_total'] for s in z):.2f}s ({len(z)} calls)", flush=True)
os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
json.dump(rows, open(os.path.join(ROOT, "results", f"bench_mac_cap{a.cap}.json"), "w"), indent=1)
n = len(rows)
print(f"downscale {sum(r['down_ok'] for r in rows)}/{n}  mean {sum(r['down']['t_total'] for r in rows)/n:.2f}s | "
      f"zoom {sum(r['zoom_ok'] for r in rows)}/{n}  mean {sum(sum(s['t_total'] for s in r['zoom']) for r in rows)/n:.2f}s")

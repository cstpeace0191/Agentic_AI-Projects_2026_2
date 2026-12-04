"""E3: crop (zoom-in search) vs downscale under a per-call token budget, with per-step timing.

Strategies (grounder-only, no planner), depth D, per-call cap = --cap tokens:
  * quad   : official IterativeFocusing logic (models/methods/iterative_focusing.py) -
             crop to the quadrant that contains the predicted point.
  * center : crop a half-size window centered on the predicted point (clamped to image).
Step 1 is shared (= plain downscale at --cap). Every step's point/correct/time/tokens is logged,
so accuracy vs cumulative latency can be read for depth 1..D.
"""
import argparse, glob, json, os, random, sys, time
from collections import defaultdict
import torch
from PIL import Image
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
from transformers.models.qwen2_vl.image_processing_qwen2_vl_fast import smart_resize

Image.MAX_IMAGE_PIXELS = None
GUIDE = '<tool_call>\n{"name": "computer_use", "arguments": {"action": "left_click", "coordinate": ['


def sync():
    if torch.cuda.is_available(): torch.cuda.synchronize()
    elif torch.backends.mps.is_available(): torch.mps.synchronize()


def parse_point(resp):
    try:
        c = json.loads(resp.split("<tool_call>\n")[1].split("\n</tool_call>")[0])["arguments"]["coordinate"]
        if len(c) == 2: return c
        if len(c) == 4: return [(c[0] + c[2]) / 2, (c[1] + c[3]) / 2]
    except Exception:
        pass
    return None


class Grounder:
    def __init__(self, repo, model, cap, device, attn):
        sys.path.insert(0, repo)
        from models.qwen2_5vl import get_qwen2_5vl_prompt_msg
        self.prompt = get_qwen2_5vl_prompt_msg
        dtype = torch.bfloat16 if device != "cpu" else torch.float32
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(model, torch_dtype=dtype, attn_implementation=attn).to(device).eval()
        self.proc = AutoProcessor.from_pretrained(model)
        ip = self.proc.image_processor
        self.factor, self.min_px, self.max_px, self.device = ip.patch_size * ip.merge_size, ip.min_pixels, cap * 784, device

    def __call__(self, img, instruction):
        """returns normalized point in img (or None), seconds, image tokens"""
        h, w = smart_resize(img.height, img.width, factor=self.factor, min_pixels=self.min_px, max_pixels=self.max_px)
        rimg = img.resize((w, h))
        text = self.proc.apply_chat_template(self.prompt(img, instruction, w, h), tokenize=False, add_generation_prompt=True) + GUIDE
        inp = self.proc(text=[text], images=[rimg], return_tensors="pt").to(self.device)
        n_img = int((inp.input_ids == self.model.config.image_token_id).sum())
        sync(); t0 = time.perf_counter(); e0 = time.time()
        with torch.inference_mode():
            out = self.model.generate(**inp, max_new_tokens=64, do_sample=False)
        sync(); dt = time.perf_counter() - t0; e1 = time.time()
        self.last_epoch = (e0, e1)  # wall-clock window, for joining with the host power log
        resp = GUIDE + self.proc.decode(out[0, inp.input_ids.shape[1]:], skip_special_tokens=False)
        resp = resp[: resp.rfind("}") + 1]
        p = parse_point(resp)
        return ([p[0] / w, p[1] / h] if p else None), dt, n_img


def next_view(strategy, view, p):
    """view=(x1,y1,x2,y2) normalized in full image; p=normalized point inside view. returns new view."""
    x1, y1, x2, y2 = view
    vw, vh = x2 - x1, y2 - y1
    if strategy == "quad":
        qx = 0.0 if p[0] < 0.5 else 0.5
        qy = 0.0 if p[1] < 0.5 else 0.5
        return (x1 + qx * vw, y1 + qy * vh, x1 + (qx + 0.5) * vw, y1 + (qy + 0.5) * vh)
    # center: half-size window around predicted point, clamped
    cx, cy = x1 + p[0] * vw, y1 + p[1] * vh
    nw, nh = vw / 2, vh / 2
    nx1 = min(max(cx - nw / 2, x1), x2 - nw)
    ny1 = min(max(cy - nh / 2, y1), y2 - nh)
    return (nx1, ny1, nx1 + nw, ny1 + nh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True); ap.add_argument("--data", required=True)
    ap.add_argument("--model", default="Qwen/Qwen2.5-VL-3B-Instruct")
    ap.add_argument("--cap", type=int, default=1280, help="image-token cap per call")
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--strategies", default="quad,center")
    ap.add_argument("--n", type=int, default=200); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--attn", default="flash_attention_2"); ap.add_argument("--device", default="cuda")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    samples = []
    for f in sorted(glob.glob(os.path.join(a.data, "annotations", "*.json"))):
        samples += json.load(open(f))
    by = defaultdict(list)
    for s in samples: by[s["group"]].append(s)
    rng = random.Random(a.seed); per = max(1, a.n // len(by))
    samples = [x for g in sorted(by) for x in rng.sample(by[g], min(per, len(by[g])))][: a.n]

    G = Grounder(a.repo, a.model, a.cap, a.device, a.attn)
    G(Image.open(os.path.join(a.data, "images", samples[0]["img_filename"])).convert("RGB"), samples[0]["instruction"])  # warmup
    strategies = a.strategies.split(",")
    fo = open(a.out, "w")
    acc = defaultdict(int)
    for i, s in enumerate(samples):
        img = Image.open(os.path.join(a.data, "images", s["img_filename"])).convert("RGB")
        W, H = img.size
        bx1, by1, bx2, by2 = s["bbox"]; IW, IH = s["img_size"]
        inside = lambda q: q is not None and bx1 / IW <= q[0] <= bx2 / IW and by1 / IH <= q[1] <= by2 / IH
        # step 1 shared
        p, dt, nt = G(img, s["instruction"])
        first = {"view": [0, 0, 1, 1], "point": p, "correct": inside(p), "t": dt, "tok": nt, "epoch": G.last_epoch}
        rec = {"id": s["id"], "group": s["group"], "ui_type": s["ui_type"], "img_size": [W, H], "cap": a.cap, "steps": {}}
        for st in strategies:
            steps = [first]
            view, pv = (0, 0, 1, 1), p
            for d in range(1, a.depth):
                if pv is None: break
                local = [pv[0] - view[0], pv[1] - view[1]]
                local = [local[0] / (view[2] - view[0]), local[1] / (view[3] - view[1])]
                view = next_view(st, view, local)
                crop = img.crop((int(view[0] * W), int(view[1] * H), int(view[2] * W), int(view[3] * H)))
                q, dt, nt = G(crop, s["instruction"])
                pv = [view[0] + q[0] * (view[2] - view[0]), view[1] + q[1] * (view[3] - view[1])] if q else None
                steps.append({"view": list(view), "point": pv, "correct": inside(pv), "t": dt, "tok": nt, "epoch": G.last_epoch,
                              "gt_in_view": view[0] <= (bx1 + bx2) / 2 / IW <= view[2] and view[1] <= (by1 + by2) / 2 / IH <= view[3]})
            rec["steps"][st] = steps
            for d in range(a.depth):
                acc[(st, d)] += steps[min(d, len(steps) - 1)]["correct"]
        fo.write(json.dumps(rec) + "\n"); fo.flush()
        print(f"[{i+1}/{len(samples)}] {s['group']:<10} " + " ".join(
            f"{st}:" + "".join("O" if x["correct"] else "X" for x in rec["steps"][st]) for st in strategies), flush=True)
    for st in strategies:
        print(f"ACC {st} cap={a.cap} " + " ".join(f"d{d+1}={acc[(st, d)]}/{len(samples)}" for d in range(a.depth)))


if __name__ == "__main__":
    main()

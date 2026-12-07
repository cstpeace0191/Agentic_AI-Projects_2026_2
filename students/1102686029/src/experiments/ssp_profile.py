"""ScreenSpot-Pro grounding with Qwen2.5-VL + per-phase timing.

Reuses the official prompt (models/qwen2_5vl.py) and adds:
  * --max_pixels  : cap on the resized image (None = native resolution, as in the official script)
  * phase timing  : vision encoder / prefill (incl. vision) / decode, measured with CUDA sync
  * per-sample JSONL log for later analysis (accuracy vs tokens vs latency)
"""
import argparse, glob, json, os, random, sys, time
from collections import defaultdict

import torch
from PIL import Image
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
from transformers.generation.streamers import BaseStreamer
from transformers.models.qwen2_vl.image_processing_qwen2_vl_fast import smart_resize

Image.MAX_IMAGE_PIXELS = None


def sync():
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    elif torch.backends.mps.is_available():
        torch.mps.synchronize()


class TimingStreamer(BaseStreamer):
    """generate() calls put() once with the prompt, then once per new token."""
    def __init__(self):
        self.calls = []

    def put(self, value):
        self.calls.append(time.perf_counter())

    def end(self):
        pass


def load_samples(ann_dir, n, seed):
    samples = []
    for f in sorted(glob.glob(os.path.join(ann_dir, "*.json"))):
        samples += json.load(open(f))
    if n and n < len(samples):
        # stratified by group so every domain is represented
        by_group = defaultdict(list)
        for s in samples:
            by_group[s["group"]].append(s)
        rng = random.Random(seed)
        picked = []
        groups = sorted(by_group)
        per = max(1, n // len(groups))
        for g in groups:
            picked += rng.sample(by_group[g], min(per, len(by_group[g])))
        samples = picked[:n]
    return samples


def parse_point(response):
    try:
        action = json.loads(response.split("<tool_call>\n")[1].split("\n</tool_call>")[0])
        c = action["arguments"]["coordinate"]
        if len(c) == 2:
            return c
        if len(c) == 4:
            return [(c[0] + c[2]) / 2, (c[1] + c[3]) / 2]
    except Exception:
        pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="path to ScreenSpot-Pro-GUI-Grounding")
    ap.add_argument("--data", required=True, help="path containing images/ and annotations/")
    ap.add_argument("--model", default="Qwen/Qwen2.5-VL-3B-Instruct")
    ap.add_argument("--max_pixels", type=int, default=0, help="0 = native resolution")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--attn", default="flash_attention_2")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--warmup", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only_existing", action="store_true", help="skip samples whose image is not downloaded yet")
    args = ap.parse_args()

    sys.path.insert(0, args.repo)
    from models.qwen2_5vl import get_qwen2_5vl_prompt_msg  # official prompt

    dtype = torch.bfloat16 if args.device != "cpu" else torch.float32
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        args.model, torch_dtype=dtype, attn_implementation=args.attn
    ).to(args.device).eval()
    processor = AutoProcessor.from_pretrained(args.model)
    ip = processor.image_processor
    factor = ip.patch_size * ip.merge_size
    max_pixels = args.max_pixels or 99999999

    vis = {"t": 0.0}
    visual = model.model.visual if hasattr(model, "model") and hasattr(model.model, "visual") else model.visual

    def pre_hook(mod, inp):
        sync(); vis["s"] = time.perf_counter()

    def post_hook(mod, inp, out):
        sync(); vis["t"] += time.perf_counter() - vis["s"]

    visual.register_forward_pre_hook(pre_hook)
    visual.register_forward_hook(post_hook)

    samples = load_samples(os.path.join(args.data, "annotations"), 0, args.seed)
    if args.only_existing:
        samples = [s for s in samples if os.path.exists(os.path.join(args.data, "images", s["img_filename"]))]
    if args.n and args.n < len(samples):
        by_group = defaultdict(list)
        for s in samples:
            by_group[s["group"]].append(s)
        rng = random.Random(args.seed)
        per = max(1, args.n // len(by_group))
        samples = [x for g in sorted(by_group) for x in rng.sample(by_group[g], min(per, len(by_group[g])))][: args.n]
    guide = '<tool_call>\n{"name": "computer_use", "arguments": {"action": "left_click", "coordinate": ['
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    fout = open(args.out, "w")
    correct = 0

    for i, s in enumerate([samples[0]] * args.warmup + samples):
        is_warm = i < args.warmup
        img = Image.open(os.path.join(args.data, "images", s["img_filename"])).convert("RGB")
        h, w = smart_resize(img.height, img.width, factor=factor, min_pixels=ip.min_pixels, max_pixels=max_pixels)
        rimg = img.resize((w, h))
        msgs = get_qwen2_5vl_prompt_msg(img, s["instruction"], w, h)
        text = processor.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True) + guide
        inputs = processor(text=[text], images=[rimg], return_tensors="pt").to(args.device)
        n_in = inputs.input_ids.shape[1]
        n_img = int((inputs.input_ids == model.config.image_token_id).sum())

        vis["t"] = 0.0
        st = TimingStreamer()
        sync(); t0 = time.perf_counter()
        with torch.inference_mode():
            out = model.generate(**inputs, max_new_tokens=64, do_sample=False, streamer=st)
        sync(); t1 = time.perf_counter()

        gen = out[0, n_in:]
        resp = guide + processor.decode(gen, skip_special_tokens=False)
        cut = resp.rfind("}")
        resp = resp[: cut + 1] if cut != -1 else resp
        pt = parse_point(resp)

        ok = False
        if pt is not None:
            px, py = pt[0] / w, pt[1] / h
            x1, y1, x2, y2 = s["bbox"]
            W, H = s["img_size"]
            ok = x1 / W <= px <= x2 / W and y1 / H <= py <= y2 / H
        # first token is produced at streamer call #2 (call #1 is the prompt)
        t_first = st.calls[1] if len(st.calls) > 1 else t1
        rec = {
            "id": s["id"], "group": s["group"], "ui_type": s["ui_type"], "application": s["application"],
            "img_size": s["img_size"], "resized": [w, h], "max_pixels": args.max_pixels,
            "n_input_tokens": n_in, "n_image_tokens": n_img, "n_output_tokens": int(gen.shape[0]),
            "t_vision": vis["t"], "t_prefill": t_first - t0, "t_decode": t1 - t_first, "t_total": t1 - t0,
            "peak_mem_gb": (torch.cuda.max_memory_allocated() / 2**30) if args.device == "cuda" else None,
            "point": pt, "correct": ok, "response": resp,
        }
        if is_warm:
            continue
        correct += ok
        fout.write(json.dumps(rec) + "\n"); fout.flush()
        print(f"[{i - args.warmup + 1}/{len(samples)}] {s['group']:<10} {s['ui_type']:<4} img_tok={n_img:>6} "
              f"vis={rec['t_vision']:.2f}s prefill={rec['t_prefill']:.2f}s decode={rec['t_decode']:.2f}s "
              f"out_tok={rec['n_output_tokens']} {'O' if ok else 'X'}", flush=True)

    print(f"ACC {correct}/{len(samples)} = {correct / max(1, len(samples)):.3f}")


if __name__ == "__main__":
    main()

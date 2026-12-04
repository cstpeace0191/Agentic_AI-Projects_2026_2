"""ScreenSpot-Pro live demo (MacBook / mps): downscale vs zoom-in search, with per-phase latency.

    .venv/bin/python app.py            # opens http://127.0.0.1:7860
"""
import json, os, subprocess, sys, tempfile
import gradio as gr
from PIL import Image, ImageDraw, ImageFont
from grounder import Grounder

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("SSP_MODEL", os.path.join(ROOT, "models", "Qwen2.5-VL-3B-Instruct"))
EX = json.load(open(os.path.join(ROOT, "examples", "examples.json")))
EX_BY_LABEL = {f"{e['group']} · {e['application']} · \"{e['instruction']}\"": e for e in EX}
CAPS = {"1,280 tokens": 1280, "2,048 tokens": 2048, "4,096 tokens": 4096}

print("loading model ...", MODEL)
G = Grounder(MODEL)
print("device:", G.device, flush=True)
# warm up GPU kernels so the first live click on stage is not slower than the rest
_w = Image.open(os.path.join(ROOT, "examples", EX[0]["file"])).convert("RGB")
for _c in CAPS.values():
    G.ground(_w, EX[0]["instruction"], _c)
print("warmup done", flush=True)

RED, GREEN, MAGENTA = (228, 87, 86), (84, 162, 75), (255, 0, 255)
STEP_COL = [(245, 133, 24), (76, 120, 168), (84, 162, 75)]


def _font(sz):
    for f in ["/System/Library/Fonts/AppleSDGothicNeo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default(sz)


def draw(img, gt, down, zoom):
    im = img.copy().convert("RGB"); d = ImageDraw.Draw(im); W, H = im.size
    lw = max(3, W // 600); r = max(14, W // 120); f = _font(max(18, W // 90))
    if zoom:
        for i, s in enumerate(zoom[1:], 1):
            v = s["view"]
            d.rectangle([v[0] * W, v[1] * H, v[2] * W, v[3] * H], outline=STEP_COL[i % 3], width=lw)
            d.text((v[0] * W + 8, v[1] * H + 6), f"zoom step {i + 1}", fill=STEP_COL[i % 3], font=f)
    if gt:
        d.rectangle(gt, outline=MAGENTA, width=lw)
    def mark(p, col, label, cross):
        if not p: return
        x, y = p[0] * W, p[1] * H
        if cross:
            d.line([x - r, y - r, x + r, y + r], fill=col, width=lw + 2); d.line([x - r, y + r, x + r, y - r], fill=col, width=lw + 2)
        else:
            d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=lw + 2)
        d.text((x + r + 4, y - r), label, fill=col, font=f)
    if down: mark(down["point"], RED, "downscale", True)
    if zoom: mark(zoom[-1]["point_full"], GREEN, "zoom search", False)
    return im


def inset(img, gt, p):
    """close-up around the final prediction (and GT) so a 4K screenshot is readable on a projector"""
    if not p: return None
    W, H = img.size
    xs, ys = [p[0] * W], [p[1] * H]
    if gt: xs += [gt[0], gt[2]]; ys += [gt[1], gt[3]]
    pad = max(200, W // 12)
    box = (max(0, min(xs) - pad), max(0, min(ys) - pad), min(W, max(xs) + pad), min(H, max(ys) + pad))
    return img.crop(tuple(int(v) for v in box))


def correct(p, gt, size):
    if not (p and gt): return None
    W, H = size
    return gt[0] <= p[0] * W <= gt[2] and gt[1] <= p[1] * H <= gt[3]


def row(name, s, ok):
    mark = "" if ok is None else (" ✅" if ok else " ❌")
    return (f"| {name}{mark} | {s['img_tokens']:,} | {s['t_vision']:.2f} | {s['t_prefill']:.2f} | "
            f"{s['t_decode']:.2f} | **{s['t_total']:.2f}** |")


def table(down, zoom, gt, size):
    L = ["| Call | Image tokens | Vision encoder (s) | LLM prefill (s) | Decode (s) | Total (s) |", "|---|---|---|---|---|---|"]
    if down:
        L.append(row("Downscale (one shot)", down, correct(down["point"], gt, size)))
    if zoom:
        for i, s in enumerate(zoom):
            last = i == len(zoom) - 1
            L.append(row(f"Zoom search, step {i + 1}", s, correct(s["point_full"], gt, size) if last else None))
        tot = sum(s["t_total"] for s in zoom)
        L.append(f"| **Zoom search, total** | {sum(s['img_tokens'] for s in zoom):,} | {sum(s['t_vision'] for s in zoom):.2f} | "
                 f"{sum(s['t_prefill'] for s in zoom):.2f} | {sum(s['t_decode'] for s in zoom):.2f} | **{tot:.2f}** |")
    L.append(f"\nDevice: `{G.device}` · magenta box = ground truth, red X = downscale, green circle = zoom search")
    return "\n".join(L)


def load_example(label):
    e = EX_BY_LABEL[label]
    return Image.open(os.path.join(ROOT, "examples", e["file"])), e["instruction"], json.dumps(e["bbox"])


def capture_screen():
    path = os.path.join(tempfile.gettempdir(), "ssp_live_screen.png")
    subprocess.run(["screencapture", "-x", path], check=True)
    return Image.open(path), "", ""


def run(img, instruction, cap_label, mode, gt_json, progress=gr.Progress()):
    if img is None or not instruction.strip():
        raise gr.Error("Please provide a screenshot and an instruction.")
    img = img.convert("RGB"); cap = CAPS[cap_label]
    gt = json.loads(gt_json) if gt_json and gt_json.strip() else None
    down = zoom = None
    if mode in ("Downscale only", "Compare both"):
        progress(0.1, desc="Downscale: one-shot grounding")
        down = G.ground(img, instruction, cap)
        down["point_full"] = down["point"]
    if mode in ("Zoom search only", "Compare both"):
        progress(0.4, desc="Zoom search (3 steps)")
        zoom = G.zoom_search(img, instruction, cap, depth=3)
    final = (zoom[-1]["point_full"] if zoom else down["point"])
    return draw(img, gt, down, zoom), inset(draw(img, gt, down, zoom), gt, final), table(down, zoom, gt, img.size)


with gr.Blocks(title="ScreenSpot-Pro on-device demo") as demo:
    gr.Markdown("## ScreenSpot-Pro On-Device Demo: Qwen2.5-VL-3B, Downscale vs Zoom-In Search\n"
                "To find a tiny UI element on a high-resolution screen, compare **downscaling the whole screen once** with **cropping around the guess and narrowing in 3 steps**: accuracy and per-phase latency.")
    with gr.Row():
        with gr.Column(scale=1):
            ex = gr.Dropdown(list(EX_BY_LABEL), label="ScreenSpot-Pro example", value=None)
            # screencapture only exists on macOS (when the app runs on Thor, paste a Mac screenshot instead: ⌘⇧⌃4 → ⌘V)
            cap_btn = gr.Button("📸 Capture my screen", visible=sys.platform == "darwin")
            instr = gr.Textbox(label="Instruction", placeholder="e.g. open the Window menu")
            cap = gr.Radio(list(CAPS), value="1,280 tokens", label="Image-token cap per call")
            mode = gr.Radio(["Compare both", "Downscale only", "Zoom search only"], value="Compare both", label="Method")
            gt = gr.Textbox(label="Ground-truth box [x1,y1,x2,y2] (filled from the example)", lines=1)
            go = gr.Button("Run", variant="primary")
        with gr.Column(scale=2):
            inp = gr.Image(type="pil", label="Screenshot (upload or paste)", height=360,
                           sources=["upload", "clipboard"])
    with gr.Row():
        out = gr.Image(label="Result (full screen)", height=420)
        close = gr.Image(label="Close-up", height=420)
    tbl = gr.Markdown()
    ex.change(load_example, ex, [inp, instr, gt])
    cap_btn.click(capture_screen, None, [inp, instr, gt])
    go.click(run, [inp, instr, cap, mode, gt], [out, close, tbl])

if __name__ == "__main__":
    demo.queue().launch(server_name=os.environ.get("SSP_HOST", "127.0.0.1"), server_port=int(os.environ.get("SSP_PORT", 7860)))

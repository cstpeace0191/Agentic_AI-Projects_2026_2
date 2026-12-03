"""On-device grounding server for the ADK agent (runs on Jetson AGX Thor).

The ADK agent (on the laptop) plans; this server does the pixel-level work with
Qwen2.5-VL-3B on the Jetson GPU: load a screenshot, preview it, run zoom-in
grounding inside a region, and report the GPU share it runs with.

    SSP_MODEL=Qwen/Qwen2.5-VL-3B-Instruct SSP_DATA=/data/ScreenSpot-Pro \
    uvicorn ground_server:app --host 127.0.0.1 --port 7861
"""
import base64, glob, io, json, os, time, uuid
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from PIL import Image, ImageDraw
from grounder import Grounder

DATA = os.environ.get("SSP_DATA", "/data/ScreenSpot-Pro")
SM_SHARE = int(os.environ.get("SM_SHARE", "100"))            # % of SMs this process may use (MPS)
CO_RUNNER = os.environ.get("CO_RUNNER", "none")               # e.g. "batch LLM (best-effort)"

ANN = {}
for f in glob.glob(os.path.join(DATA, "annotations", "*.json")):
    for a in json.load(open(f)):
        ANN[a["id"]] = a
print(f"{len(ANN)} annotations", flush=True)

G = Grounder(os.environ.get("SSP_MODEL", "Qwen/Qwen2.5-VL-3B-Instruct"))
_w = Image.new("RGB", (1920, 1080), "white")
G.ground(_w, "click the close button", 1280)                  # warm up kernels
print("warmup done", flush=True)

IMAGES = {}                                                    # image_id -> (PIL image, meta)
app = FastAPI(title="on-device grounding server")


def _get(image_id):
    if image_id not in IMAGES:
        raise HTTPException(404, f"unknown image_id {image_id}")
    return IMAGES[image_id]


def _crop(img, region):
    W, H = img.size
    x1, y1, x2, y2 = [min(max(v, 0.0), 1.0) for v in region]
    if x2 - x1 < 0.02 or y2 - y1 < 0.02:
        raise HTTPException(400, "region too small")
    return img.crop((int(x1 * W), int(y1 * H), int(x2 * W), int(y2 * H))), (x1, y1, x2, y2)


def _jpeg(img, max_side):
    s = max_side / max(img.size)
    if s < 1:
        img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    b = io.BytesIO(); img.convert("RGB").save(b, "JPEG", quality=88)
    return base64.b64encode(b.getvalue()).decode()


class LoadReq(BaseModel):
    sample_id: str | None = None
    image_b64: str | None = None
    instruction: str | None = None


@app.get("/health")
def health():
    return {"ok": True, "device": G.device, "samples": len(ANN)}


@app.post("/load")
def load(r: LoadReq):
    if r.sample_id:
        a = ANN.get(r.sample_id)
        if not a:
            raise HTTPException(404, f"unknown sample {r.sample_id}")
        img = Image.open(os.path.join(DATA, "images", a["img_filename"])).convert("RGB")
        meta = {"instruction": a["instruction"], "application": a["application"], "group": a["group"],
                "platform": a["platform"], "bbox": a["bbox"], "sample_id": a["id"]}
    elif r.image_b64:
        img = Image.open(io.BytesIO(base64.b64decode(r.image_b64))).convert("RGB")
        meta = {"instruction": r.instruction, "bbox": None}
    else:
        raise HTTPException(400, "sample_id or image_b64 required")
    iid = uuid.uuid4().hex[:8]
    IMAGES[iid] = (img, meta)
    out = {"image_id": iid, "width": img.width, "height": img.height}
    out.update({k: v for k, v in meta.items() if k != "bbox"})
    return out


@app.get("/preview/{image_id}")
def preview(image_id: str, x1: float = 0, y1: float = 0, x2: float = 1, y2: float = 1, max_side: int = 1600,
            mark_x: float | None = None, mark_y: float | None = None):
    """JPEG of a region (normalized coords), optionally with a red marker at a full-image point."""
    img, _ = _get(image_id)
    if mark_x is not None:
        img = img.copy(); d = ImageDraw.Draw(img); W, H = img.size
        x, y, r = mark_x * W, mark_y * H, max(10, W // 200)
        d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 0, 0), width=max(3, W // 800))
        d.line([x - 2 * r, y, x + 2 * r, y], fill=(255, 0, 0), width=2); d.line([x, y - 2 * r, x, y + 2 * r], fill=(255, 0, 0), width=2)
    crop, reg = _crop(img, (x1, y1, x2, y2))
    return {"jpeg_b64": _jpeg(crop, max_side), "region": reg, "crop_px": list(crop.size)}


class GroundReq(BaseModel):
    image_id: str
    instruction: str
    region: list[float] = [0, 0, 1, 1]
    cap_tokens: int = 1280
    depth: int = 3


@app.post("/ground")
def ground(r: GroundReq):
    """Zoom-in search (center strategy, E3) inside `region`; returns the point in full-image coords."""
    img, _ = _get(r.image_id)
    crop, (x1, y1, x2, y2) = _crop(img, r.region)
    t0 = time.perf_counter()
    if r.depth <= 1:
        s = G.ground(crop, r.instruction, r.cap_tokens); s["view"] = [0, 0, 1, 1]
        s["point_full"] = s["point"]; steps = [s]
    else:
        steps = G.zoom_search(crop, r.instruction, r.cap_tokens, depth=r.depth)
    dt = time.perf_counter() - t0
    p = steps[-1]["point_full"]
    pt = [x1 + p[0] * (x2 - x1), y1 + p[1] * (y2 - y1)] if p else None
    return {"point": pt, "on_device_s": round(dt, 3), "steps": len(steps),
            "img_tokens": sum(s["img_tokens"] for s in steps),
            "t_vision": round(sum(s["t_vision"] for s in steps), 3),
            "t_prefill": round(sum(s["t_prefill"] for s in steps), 3),
            "t_decode": round(sum(s["t_decode"] for s in steps), 3)}


@app.get("/resources")
def resources():
    return {"sm_share_percent": SM_SHARE, "co_runner": CO_RUNNER, "device": "Jetson AGX Thor (" + G.device + ")"}


@app.get("/score/{image_id}")
def score(image_id: str, x: float, y: float):
    """Evaluation only (not exposed to the agent): is the normalized point inside the GT box?"""
    img, meta = _get(image_id)
    b = meta.get("bbox")
    if not b:
        return {"correct": None}
    W, H = img.size
    return {"correct": b[0] <= x * W <= b[2] and b[1] <= y * H <= b[3]}


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("SSP_HOST", "127.0.0.1"), port=int(os.environ.get("SSP_PORT", "7861")))

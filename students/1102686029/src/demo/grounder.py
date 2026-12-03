"""Qwen2.5-VL GUI grounder with per-phase timing (vision / LLM prefill / decode) and zoom-in search.

Same prompt and scoring as the ScreenSpot-Pro official Qwen2.5-VL wrapper
(third_party/qwen2_5vl_official.py), verified identical on 198 samples on Jetson Thor.
"""
import json, os, sys, time
import torch
from PIL import Image
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
from transformers.generation.streamers import BaseStreamer
from transformers.models.qwen2_vl.image_processing_qwen2_vl_fast import smart_resize

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "third_party"))
from qwen2_5vl_official import get_qwen2_5vl_prompt_msg  # official ScreenSpot-Pro prompt

Image.MAX_IMAGE_PIXELS = None
GUIDE = '<tool_call>\n{"name": "computer_use", "arguments": {"action": "left_click", "coordinate": ['
_DUMMY = Image.new("RGB", (1, 1))  # prompt msg only needs an image placeholder; avoids base64-encoding a 4K PNG


def pick_device():
    if torch.cuda.is_available(): return "cuda"
    if torch.backends.mps.is_available(): return "mps"
    return "cpu"


def sync(device):
    if device == "cuda": torch.cuda.synchronize()
    elif device == "mps": torch.mps.synchronize()


class _Streamer(BaseStreamer):
    def __init__(self): self.t = []
    def put(self, v): self.t.append(time.perf_counter())
    def end(self): pass


def parse_point(resp):
    try:
        c = json.loads(resp.split("<tool_call>\n")[1].split("\n</tool_call>")[0])["arguments"]["coordinate"]
        if len(c) == 2: return c
        if len(c) == 4: return [(c[0] + c[2]) / 2, (c[1] + c[3]) / 2]
    except Exception:
        pass
    return None


class Grounder:
    def __init__(self, model_path, device=None):
        self.device = device or pick_device()
        dtype = torch.float32 if self.device == "cpu" else torch.bfloat16
        attn = "flash_attention_2" if self.device == "cuda" else "sdpa"
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            model_path, torch_dtype=dtype, attn_implementation=attn).to(self.device).eval()
        self.proc = AutoProcessor.from_pretrained(model_path)
        ip = self.proc.image_processor
        self.factor, self.min_px = ip.patch_size * ip.merge_size, ip.min_pixels
        visual = self.model.model.visual
        self._vis = 0.0
        visual.register_forward_pre_hook(lambda m, i: self._vis_start())
        visual.register_forward_hook(lambda m, i, o: self._vis_end())

    def _vis_start(self):
        sync(self.device); self._vs = time.perf_counter()

    def _vis_end(self):
        sync(self.device); self._vis += time.perf_counter() - self._vs

    def ground(self, img, instruction, cap_tokens):
        """One call. Returns dict(point=normalized [x,y] in img or None, timings, tokens, resized)."""
        h, w = smart_resize(img.height, img.width, factor=self.factor, min_pixels=self.min_px,
                            max_pixels=(cap_tokens * 784) if cap_tokens else 99999999)
        rimg = img.resize((w, h))
        text = self.proc.apply_chat_template(get_qwen2_5vl_prompt_msg(_DUMMY, instruction, w, h),
                                             tokenize=False, add_generation_prompt=True) + GUIDE
        inp = self.proc(text=[text], images=[rimg], return_tensors="pt").to(self.device)
        n_img = int((inp.input_ids == self.model.config.image_token_id).sum())
        self._vis = 0.0
        st = _Streamer()
        sync(self.device); t0 = time.perf_counter()
        with torch.inference_mode():
            out = self.model.generate(**inp, max_new_tokens=64, do_sample=False, streamer=st)
        sync(self.device); t1 = time.perf_counter()
        t_first = st.t[1] if len(st.t) > 1 else t1
        resp = GUIDE + self.proc.decode(out[0, inp.input_ids.shape[1]:], skip_special_tokens=False)
        resp = resp[: resp.rfind("}") + 1]
        p = parse_point(resp)
        return {"point": [p[0] / w, p[1] / h] if p else None, "resized": [w, h], "img_tokens": n_img,
                "t_vision": self._vis, "t_prefill": t_first - t0 - self._vis, "t_decode": t1 - t_first,
                "t_total": t1 - t0, "response": resp}

    def zoom_search(self, img, instruction, cap_tokens, depth=3, on_step=None):
        """'center' zoom-in search (best strategy in our E3 on Thor): crop a half-size window
        around the last predicted point, depth times. Returns list of steps with full-image coords."""
        W, H = img.size
        view = (0.0, 0.0, 1.0, 1.0)
        steps = []
        for d in range(depth):
            crop = img if d == 0 else img.crop((int(view[0] * W), int(view[1] * H), int(view[2] * W), int(view[3] * H)))
            r = self.ground(crop, instruction, cap_tokens)
            q = r["point"]
            r["view"] = list(view)
            r["point_full"] = [view[0] + q[0] * (view[2] - view[0]), view[1] + q[1] * (view[3] - view[1])] if q else None
            steps.append(r)
            if on_step: on_step(steps)
            if q is None or d == depth - 1:
                break
            cx, cy = r["point_full"]
            vw, vh = (view[2] - view[0]) / 2, (view[3] - view[1]) / 2
            nx = min(max(cx - vw / 2, view[0]), view[2] - vw)
            ny = min(max(cy - vh / 2, view[1]), view[3] - vh)
            view = (nx, ny, nx + vw, ny + vh)
        return steps

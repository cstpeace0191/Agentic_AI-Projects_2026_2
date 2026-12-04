"""SLO- and resource-aware GUI grounding agent (Google ADK).

The LLM agent (Gemini) plans and decides; the pixel-level grounding runs on-device
(Qwen2.5-VL-3B on Jetson AGX Thor, see thor/ground_server.py). This mirrors the
paper's ScreenSeekeR split (planner LLM + grounding model) and adds the idea from
my research: pick the grounding configuration from the latency target (SLO) and
the GPU share the on-device model currently has (P1).

Run:  adk web            (from the project/agent folder)  or  python run_agent.py <sample_id>
"""
import base64, json, os, time
import requests
from google import genai
from google.genai import types
from google.adk.agents import LlmAgent
from google.adk.models import Gemini
from google.adk.tools import ToolContext

HERE = os.path.dirname(os.path.abspath(__file__))
for line in open(os.path.join(HERE, "..", ".env")) if os.path.exists(os.path.join(HERE, "..", ".env")) else []:
    k, _, v = line.strip().partition("=")
    if k and v and k not in os.environ:
        os.environ[k] = v

MODEL = os.environ.get("AGENT_MODEL", "gemini-3.5-flash-lite")
SERVER = os.environ.get("GROUND_SERVER", "http://127.0.0.1:7861")
_client = genai.Client()

# Measured on Thor (E3/E4): accuracy on 198 samples at 100% SMs, latency per sample.
PROFILES = [
    {"method": "downscale", "cap_tokens": 1280, "depth": 1, "accuracy": 5.6, "latency_s": 0.96},
    {"method": "downscale", "cap_tokens": 2048, "depth": 1, "accuracy": 11.6, "latency_s": 1.32},
    {"method": "downscale", "cap_tokens": 4096, "depth": 1, "accuracy": 16.2, "latency_s": 2.29},
    {"method": "zoom", "cap_tokens": 1280, "depth": 2, "accuracy": 16.2, "latency_s": 1.91},
    {"method": "zoom", "cap_tokens": 1280, "depth": 3, "accuracy": 20.2, "latency_s": 2.57},
    {"method": "zoom", "cap_tokens": 2048, "depth": 2, "accuracy": 19.7, "latency_s": 2.43},
    {"method": "zoom", "cap_tokens": 2048, "depth": 3, "accuracy": 21.7, "latency_s": 3.09},
]
# Measured slowdown under an MPS SM limit (E4-B): zoom search degrades more gracefully.
SLOWDOWN = {"zoom": {100: 1.0, 50: 1.31, 25: 2.42}, "downscale": {100: 1.0, 50: 1.50, 25: 3.29}}


def _slowdown(method, share):
    known = sorted(SLOWDOWN[method])
    for s in known:                       # use the nearest measured share at or below the current one
        if share <= s:
            return SLOWDOWN[method][s]
    return 1.0


def _gemini_json(parts, retries=6):
    for i in range(retries):
        try:
            r = _client.models.generate_content(
                model=MODEL, contents=parts,
                config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"))
            out = json.loads(r.text)
            if isinstance(out, list):                        # the model sometimes wraps the object in a list
                out = next((o for o in out if isinstance(o, dict)), {"regions": out} if out else {})
            return out
        except Exception as e:
            if i == retries - 1:
                raise
            time.sleep(4 * (i + 1) if ("429" in str(e) or "503" in str(e)) else 1)


def _img_part(b64):
    return types.Part.from_bytes(data=base64.b64decode(b64), mime_type="image/jpeg")


# ----------------------------------------------------------------------------- tools
def load_screen(sample_id: str, tool_context: ToolContext) -> dict:
    """Load a ScreenSpot-Pro screenshot on the Jetson grounding server.

    Args:
        sample_id: ScreenSpot-Pro sample id, e.g. "powerpoint_windows_21".
    Returns: image size, application and the instruction stored with the sample.
    """
    r = requests.post(f"{SERVER}/load", json={"sample_id": sample_id}, timeout=60).json()
    tool_context.state["image_id"] = r["image_id"]
    tool_context.state["on_device_s"] = 0.0
    tool_context.state["regions"] = []
    return r


def check_resources(tool_context: ToolContext) -> dict:
    """Report the GPU share (percent of SMs) the on-device grounding model may use right now,
    the co-running workload, and how much on-device time this request has used so far."""
    r = requests.get(f"{SERVER}/resources", timeout=10).json()
    r["on_device_time_used_s"] = round(tool_context.state.get("on_device_s", 0.0), 2)
    return r


def select_config(slo_seconds: float, sm_share_percent: int, tool_context: ToolContext, attempts: int = 1) -> dict:
    """Choose the grounding configuration (method, image-token cap, zoom depth) from measured
    Thor profiles: the most accurate one whose expected on-device latency, at the current SM share,
    fits in slo_seconds / attempts.

    Args:
        slo_seconds: on-device latency budget for the whole request.
        sm_share_percent: percent of GPU SMs available (from check_resources).
        attempts: how many grounding attempts the budget should allow (1 or 2).
    """
    budget = slo_seconds / max(1, attempts)
    tool_context.state["slo_s"] = slo_seconds
    tool_context.state["sm_share"] = sm_share_percent
    cands = []
    for p in PROFILES:
        lat = p["latency_s"] * _slowdown(p["method"], sm_share_percent)
        cands.append(dict(p, expected_latency_s=round(lat, 2)))
    ok = [c for c in cands if c["expected_latency_s"] <= budget]
    if ok:
        best = max(ok, key=lambda c: (c["accuracy"], -c["expected_latency_s"]))
        return {"chosen": best, "budget_per_attempt_s": round(budget, 2), "meets_slo": True}
    best = min(cands, key=lambda c: c["expected_latency_s"])
    return {"chosen": best, "budget_per_attempt_s": round(budget, 2), "meets_slo": False,
            "note": "No configuration fits the budget at this SM share; using the fastest one."}


def propose_regions(instruction: str, tool_context: ToolContext) -> dict:
    """Look at the whole screenshot (vision planner) and propose up to 3 screen regions that most
    likely contain the target element, ranked. Returns regions as normalized [x1, y1, x2, y2]."""
    iid = tool_context.state["image_id"]
    pv = requests.get(f"{SERVER}/preview/{iid}", params={"max_side": 1600}, timeout=60).json()
    prompt = ("You are the planner of a GUI agent. The image is a full high-resolution screenshot. "
              f'Instruction: "{instruction}". Propose up to 3 rectangular regions that most likely contain '
              "the UI element to click, ranked by likelihood. Each region should be generous (about 1/6 to 1/3 "
              "of the screen width and height) so that the element is surely inside. "
              'Return JSON: {"regions": [{"box_2d": [ymin, xmin, ymax, xmax], "reason": "..."}]} where box_2d '
              "is normalized to 0-1000.")
    out = _gemini_json([_img_part(pv["jpeg_b64"]), prompt])
    regs = []
    for r in out.get("regions", [])[:3]:
        raw = r.get("box_2d") or r.get("box") if isinstance(r, dict) else r
        while isinstance(raw, list) and raw and isinstance(raw[0], list):   # flatten [[...]]
            raw = raw[0]
        if not isinstance(raw, list) or len(raw) != 4:
            continue
        b = [float(v) for v in raw]
        if max(b) > 1.5:                                        # Gemini's native 0-1000 scale
            b = [v / 1000 for v in b]
        y1, x1, y2, x2 = b
        x1, x2, y1, y2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        w, h = max(x2 - x1, 0.25), max(y2 - y1, 0.25)          # keep enough context for the grounder
        x1, y1 = min(max(cx - w / 2, 0), 1 - w), min(max(cy - h / 2, 0), 1 - h)
        regs.append({"index": len(regs), "box": [round(x1, 3), round(y1, 3), round(x1 + w, 3), round(y1 + h, 3)],
                     "reason": r.get("reason", "") if isinstance(r, dict) else ""})
    tool_context.state["regions"] = regs
    return {"regions": regs}


def ground_on_device(instruction: str, cap_tokens: int, depth: int, tool_context: ToolContext,
                     region_index: int = -1) -> dict:
    """Run pixel-level grounding on the Jetson (Qwen2.5-VL-3B, zoom-in search) inside a proposed
    region, or on the full screen when region_index is -1.

    Args:
        instruction: what to click.
        cap_tokens: image-token cap per call (1280, 2048 or 4096), from select_config.
        depth: zoom depth (1 = single downscaled call, 2-3 = zoom-in search), from select_config.
        region_index: index from propose_regions, or -1 for the full screen.
    Returns: predicted click point (normalized, full image) and the on-device time breakdown.
    """
    regs = tool_context.state.get("regions", [])
    box = regs[region_index]["box"] if 0 <= region_index < len(regs) else [0, 0, 1, 1]
    r = requests.post(f"{SERVER}/ground", json={"image_id": tool_context.state["image_id"], "instruction": instruction,
                                                "region": box, "cap_tokens": cap_tokens, "depth": depth}, timeout=120).json()
    tool_context.state["on_device_s"] = tool_context.state.get("on_device_s", 0.0) + r["on_device_s"]
    tool_context.state["last_point"] = r["point"]
    r["region"] = box
    r["on_device_time_used_s"] = round(tool_context.state["on_device_s"], 2)
    return r


def verify_click(instruction: str, x: float, y: float, tool_context: ToolContext) -> dict:
    """Check a predicted click: crop the screen around (x, y) with a red marker and ask the vision
    model whether the marker is on the element the instruction refers to.

    Args:
        x, y: normalized click point in the full image.
    """
    iid = tool_context.state["image_id"]
    hw, hh = 0.06, 0.06                                       # tight close-up so near-misses are visible
    x1, y1 = min(max(x - hw, 0), 1 - 2 * hw), min(max(y - hh, 0), 1 - 2 * hh)
    pv = requests.get(f"{SERVER}/preview/{iid}", params={"x1": x1, "y1": y1, "x2": x1 + 2 * hw, "y2": y1 + 2 * hh,
                                                        "max_side": 1024, "mark_x": x, "mark_y": y}, timeout=60).json()
    prompt = (f'This is a close-up of a screenshot. The red circle marks a predicted click for the instruction "{instruction}". '
              "Is the center of the red circle on the UI element that the instruction refers to? Be strict: "
              "the center must be inside the element's clickable area, not next to it. If it is not, and the correct "
              "element is visible in this close-up, give its center as point_2d = [y, x] normalized to 0-1000 "
              "within this close-up image. "
              'Return JSON: {"on_target": true/false, "confidence": 0-1, "reason": "...", "point_2d": [y, x] or null}')
    out = _gemini_json([_img_part(pv["jpeg_b64"]), prompt])
    p2 = out.pop("point_2d", None)
    if not out.get("on_target") and p2 and len(p2) == 2:
        cy, cx = float(p2[0]) / 1000, float(p2[1]) / 1000
        out["suggested_point"] = [round(x1 + cx * 2 * hw, 4), round(y1 + cy * 2 * hh, 4)]
    return out


def submit_click(x: float, y: float, tool_context: ToolContext) -> dict:
    """Submit the final click point (normalized, full image). Call exactly once at the end."""
    tool_context.state["final_point"] = [x, y]
    return {"submitted": [x, y], "on_device_time_used_s": round(tool_context.state.get("on_device_s", 0.0), 2)}


INSTRUCTION = """You are an on-device GUI grounding agent. A user gives a ScreenSpot-Pro sample id, an
instruction, and a latency target (SLO, seconds of on-device GPU time). Find where to click.

Follow this plan, calling one tool at a time:
1. load_screen(sample_id). Use the instruction from the user (or the one stored with the sample).
2. check_resources() to learn the current GPU (SM) share.
3. select_config(slo_seconds, sm_share_percent, attempts) to pick cap_tokens and depth; use attempts=2 if the
   SLO is at least 4 seconds (so a retry fits), otherwise attempts=1.
4. propose_regions(instruction) to get candidate regions.
5. ground_on_device(instruction, cap_tokens, depth, region_index=0).
6. verify_click(instruction, x, y) on the returned point.
7. If verify says on_target is false but gives a suggested_point, verify that suggested point once
   (this costs no GPU time); if it is on target, submit it.
   Otherwise, if the remaining budget (SLO minus on_device_time_used_s) still
   covers the chosen configuration's expected latency, try the next region (region_index=1), or the full
   screen (-1) if there is no other region, then verify again. Never exceed 3 grounding attempts.
8. submit_click(x, y) with the best point: a verified one if any, otherwise the first one.
Finally answer in 2-3 short sentences: the click point, which region and configuration you used and why
(SLO and SM share), and the on-device time used."""

def slo_guardrail(tool, args, tool_context):
    """before_tool_callback: block an on-device grounding call that would overrun the SLO.
    Remaining budget = SLO - on-device time already used; expected cost comes from the measured profile."""
    if tool.name != "ground_on_device" or "slo_s" not in tool_context.state:
        return None
    method = "downscale" if int(args.get("depth", 1)) <= 1 else "zoom"
    prof = [p for p in PROFILES if p["method"] == method and p["cap_tokens"] == int(args.get("cap_tokens", 1280))
            and p["depth"] == max(1, int(args.get("depth", 1)))]
    if not prof:
        return None
    exp = prof[0]["latency_s"] * _slowdown(method, tool_context.state.get("sm_share", 100))
    if args.get("region_index", -1) >= 0:
        exp *= 0.7                                             # a region crop needs fewer image tokens (measured ~0.7x)
    used = tool_context.state.get("on_device_s", 0.0)
    remaining = tool_context.state["slo_s"] - used
    if used > 0 and exp > remaining:
        return {"blocked_by_slo_guardrail": True, "remaining_budget_s": round(remaining, 2),
                "expected_cost_s": round(exp, 2),
                "advice": "Not enough on-device budget left. Submit the best point you already have."}
    return None


root_agent = LlmAgent(
    name="gui_grounding_agent",
    model=Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=6, initial_delay=3)),
    description="SLO- and resource-aware GUI grounding agent with an on-device Qwen2.5-VL grounder.",
    instruction=INSTRUCTION,
    tools=[load_screen, check_resources, select_config, propose_regions, ground_on_device, verify_click, submit_click],
    generate_content_config=types.GenerateContentConfig(temperature=0),
    before_tool_callback=slo_guardrail,
)

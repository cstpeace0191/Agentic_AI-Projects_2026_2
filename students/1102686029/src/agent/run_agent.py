"""Run the ADK grounding agent on one or more ScreenSpot-Pro samples and log every step.

    python run_agent.py powerpoint_windows_21 --slo 3
    python run_agent.py --ids-file ids.txt --slo 3 --out results/agent_slo3.jsonl
"""
import argparse, asyncio, json, os, sys, time
import requests
from google.adk.runners import InMemoryRunner
from google.genai import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_agent.agent import root_agent, SERVER


async def run_one(runner, sid, slo, verbose=True):
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id="eval")
    msg = f"Sample {sid}. Use the instruction stored with the sample. SLO: {slo} seconds of on-device time."
    t0 = time.time(); calls = []; final_text = ""
    async for ev in runner.run_async(user_id="eval", session_id=session.id,
                                     new_message=types.Content(role="user", parts=[types.Part(text=msg)])):
        for p in (ev.content.parts if ev.content else []) or []:
            if p.function_call:
                calls.append(p.function_call.name)
                if verbose: print(f"  -> {p.function_call.name}({json.dumps(dict(p.function_call.args or {}))[:160]})")
            elif p.function_response and verbose:
                print(f"  <- {json.dumps(p.function_response.response, default=str)[:220]}")
            elif p.text and ev.author == root_agent.name:
                final_text = p.text
    s = await runner.session_service.get_session(app_name=runner.app_name, user_id="eval", session_id=session.id)
    st = s.state
    pt = st.get("final_point")
    correct = None
    if pt and st.get("image_id"):
        correct = requests.get(f"{SERVER}/score/{st['image_id']}", params={"x": pt[0], "y": pt[1]}).json()["correct"]
    rec = {"id": sid, "slo": slo, "point": pt, "correct": correct, "on_device_s": round(st.get("on_device_s", 0), 3),
           "wall_s": round(time.time() - t0, 2), "n_ground": calls.count("ground_on_device"),
           "n_verify": calls.count("verify_click"), "calls": calls, "answer": final_text.strip()}
    if verbose: print(json.dumps({k: rec[k] for k in ("id", "correct", "on_device_s", "wall_s", "n_ground")}), "\n ", final_text.strip()[:400])
    return rec


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--ids-file")
    ap.add_argument("--slo", type=float, default=3.0)
    ap.add_argument("--out")
    a = ap.parse_args()
    ids = a.ids + ([l.strip() for l in open(a.ids_file) if l.strip()] if a.ids_file else [])
    runner = InMemoryRunner(agent=root_agent, app_name="gui_agent")
    done = set()
    if a.out and os.path.exists(a.out):
        done = {json.loads(l)["id"] for l in open(a.out)}
    for sid in ids:
        if sid in done: continue
        print(f"== {sid}")
        try:
            rec = await run_one(runner, sid, a.slo)
        except Exception as e:
            print("   ERROR", str(e)[:200]); continue
        if a.out:
            with open(a.out, "a") as f: f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    asyncio.run(main())

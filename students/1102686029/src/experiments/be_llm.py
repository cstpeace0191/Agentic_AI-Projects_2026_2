"""Best-effort (BE) GPU load for E5: batched text-LLM generation in a loop until SIGTERM.
Logs one line per iteration: epoch_start, epoch_end, generated_tokens. Writes <log>.ready after warmup."""
import argparse, signal, time
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="Qwen/Qwen2.5-3B-Instruct")
ap.add_argument("--batch", type=int, default=8); ap.add_argument("--new", type=int, default=128)
ap.add_argument("--log", required=True)
a = ap.parse_args()
run = [True]; signal.signal(signal.SIGTERM, lambda *x: run.__setitem__(0, False))
tok = AutoTokenizer.from_pretrained(a.model); tok.padding_side = "left"
m = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16).cuda().eval()
prompts = [tok.apply_chat_template([{"role": "user", "content": f"Write a detailed story about robot #{i} exploring a city."}],
                                   tokenize=False, add_generation_prompt=True) for i in range(a.batch)]
inp = tok(prompts, return_tensors="pt", padding=True).to("cuda")
gen = lambda: m.generate(**inp, max_new_tokens=a.new, min_new_tokens=a.new, do_sample=False)
with torch.inference_mode():
    gen(); torch.cuda.synchronize()
    open(a.log + ".ready", "w").close()
    with open(a.log, "w") as f:
        while run[0]:
            t0 = time.time(); out = gen(); torch.cuda.synchronize(); t1 = time.time()
            f.write(f"{t0:.3f},{t1:.3f},{a.batch * a.new}\n"); f.flush()

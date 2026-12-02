"""Check whether the free key can use the Gemini Batch API. Two requests.

Usage: .venv/bin/python batch_probe.py create | status <job-name>
"""
import json, sys
from google import genai

from pas import keys

client = genai.Client(api_key=keys.first_key())
cfg = {"temperature": 0, "max_output_tokens": 512, "thinking_config": {"thinking_level": "minimal"}}
if sys.argv[1] == "create":
    reqs = [{"contents": [{"role": "user", "parts": [{"text": f"Q:{q}\nA: Let's think step by step."}]}], "config": cfg}
            for q in ["Tom has 3 apples and buys 4 more. How many apples does he have?",
                      "A box holds 6 eggs. How many eggs are in 5 boxes?"]]
    job = client.batches.create(model="gemini-3.5-flash-lite", src=reqs, config={"display_name": "pas-batch-probe"})
    print(job.name, job.state)
else:
    job = client.batches.get(name=sys.argv[2])
    print(job.state, job.create_time, job.update_time)
    if job.dest and job.dest.inlined_responses:
        for r in job.dest.inlined_responses:
            print(repr(r.response.text[:200]) if r.response else r.error)

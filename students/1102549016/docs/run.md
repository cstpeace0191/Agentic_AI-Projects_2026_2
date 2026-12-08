# How to run

Run every command from the project root, `src/`. First set it up as in [build.md](build.md):

```bash
cd src && source .venv/bin/activate
```

There are three levels. Level 1 needs no GPU and no key.

## Level 1: check the code and the results (no GPU, no API key, about 3 minutes)

```bash
pytest -q                  # 70 offline tests; a fake model replaces the LLM
python scripts/score.py    # rebuilds results/results.md and results/results.json from the 480 saved runs in runs/
```

Expected output:
- `pytest`: `70 passed`.
- `score.py`: it prints the tables, for example:

```
| hosted_vllm/gpt-oss-20b | full | 9.67/20 [9, 10] | 0 | 6 | 4.0 | 8456.0 | 12.325 |
...
| hosted_vllm/qwen3-8b | trick | full vs search | 10 | 7 | 0 | 0.0156 |
```

The rebuilt `results/results.md` must be the same as the file that is already there.

## Level 2: run the agents with a local model (GPU)

### 2.1 Start the model server (vLLM in Docker)

You need an NVIDIA GPU with about 16 GB of free memory. We used one NVIDIA A30 (24 GB).

```bash
docker run -d --name gorilla-gptoss --gpus '"device=0"' --shm-size 2g \
  -v "$HOME/.cache/huggingface:/root/.cache/huggingface" -p 127.0.0.1:8001:8000 \
  vllm/vllm-openai:v0.32.0 --model openai/gpt-oss-20b --served-model-name gpt-oss-20b \
  --max-model-len 16384 --max-num-seqs 1 --gpu-memory-utilization 0.85 \
  --enable-auto-tool-choice --tool-call-parser openai

curl -s http://127.0.0.1:8001/v1/models    # lists gpt-oss-20b when ready (first start: download of about 13 GB)
```

- Change `device=0` to the GPU you want to use.
- **Second model, Qwen3-8B** (optional): use the same command with these changes:
  - container name `gorilla-qwen`;
  - `--model Qwen/Qwen3-8B --served-model-name qwen3-8b --dtype bfloat16`;
  - `--tool-call-parser hermes`.

  Run only one of the two servers on a 24 GB GPU.

### 2.2 Run one request (smoke test, not counted)

```bash
python scripts/run.py --model hosted_vllm/gpt-oss-20b --version full --set main --only req_013 --smoke
```

The output is two lines: one that starts with `req_013  answer=apps_v1_merge.patch_namespaced_deployment_scale(` (cut at about 80 characters, then `error=-`, which means no error), and `1 request(s) run`. The record is saved in `runs_smoke/hosted_vllm_gpt-oss-20b/full/main/r1/req_013.json`. The input request was:

> Use a merge patch on the scale subresource of Deployment `coredns` in namespace `kube-system` to set desired replicas to 5. Return the Scale representation. Perform server-side dry-run with strict field validation, return the patched object, and leave the stored object unchanged.

Part of the output record (the record has more fields, and times and counts vary from run to run):

```json
"answer": {
  "status": "call",
  "call": "apps_v1_merge.patch_namespaced_deployment_scale(name=\"coredns\", namespace=\"kube-system\", body={\"spec\": {\"replicas\": 5}}, dry_run=\"All\", field_validation=\"Strict\")",
  "operation_id": "patchAppsV1NamespacedDeploymentScale"
},
"checks": [{"attempt": 1, "passed": true, "problems": []}],
"usage": {"llm_calls": 3, "tool_calls": 2, "wall_s": 10.57}
```

### 2.3 Run the whole experiment again (about 1.5 hours per model on one A30)

```bash
mv runs runs_recorded            # keep the recorded runs aside; finished requests are otherwise skipped
bash scripts/run_all.sh --model hosted_vllm/gpt-oss-20b
bash scripts/run_all.sh --backup # Qwen3-8B (the backup model in settings.json); start its server first
python scripts/score.py
```

- **Always give `--model` or `--backup`.** Without them, `run_all.sh` uses the default model in `settings.json`, `gemini-3.1-flash-lite`. That model needs a Gemini key (Level 4) and was not used for the reported results.
- `run_all.sh` can be started again at any time. It skips finished requests and re-runs only those that ended with an API error.
- Expect small differences: gpt-oss-20b at temperature 0 is not fully deterministic. The "requests that flip" column shows how much the answers move between runs.

## Level 3: try the agents in the browser (Google ADK web)

With the model server from 2.1 running:

```bash
GORILLA_MODEL=hosted_vllm/gpt-oss-20b adk web demo_agents --host 127.0.0.1 --port 8000    # then open http://127.0.0.1:8000
```

If port 8000 is already in use, pick another port, for example `--port 8010`.

1. Choose an agent: `without`, `search_only` or `with_framework`.
2. Start a **new session for each request**.
3. Paste a request, for example the one in 2.2.
4. Click the events to see the searches (`search_k8s_apis`), the checks (`check_api_call`) and the final answer.

**Trick case:** the correct API is removed from the docs, so the right answer is "no match".

```bash
GORILLA_MODEL=hosted_vllm/gpt-oss-20b GORILLA_WITHHOLD=listCoreV1NamespacedPod adk web demo_agents --host 127.0.0.1 --port 8002
```

Then paste: *List the Pod collection in namespace `kube-system`, filtered by label `k8s-app=kube-dns`. Return the collection, including each matching Pod, without watching.*

- `search_only`: answers with the removed API (wrong).
- `with_framework`: answers `no_matching_api` (right).

The full live-demo script is in [demo-script.md](demo-script.md).

`adk web` has no login. To open it from another computer, use `--host <this machine's IP>`, and only on a trusted network.

## Level 4 (optional): Gemini

The code also runs with Gemini through ADK. This was not used for the reported results, because the free tier allows only 500 requests a day.

```bash
export GOOGLE_API_KEY=...        # or GORILLA_ADK_CREDENTIALS=/path/to/a/file/holding/the/key
python scripts/run.py --version full --set main --only req_013 --smoke
adk web demo_agents              # without GORILLA_MODEL, the agents use settings.json's model (Gemini)
```

## Environment variables (names only)

See `src/.env.example`. The code reads them from the environment; it never reads a `.env` file.

| Name | Used for | Default |
|---|---|---|
| `VLLM_API_BASE` | Address of the local vLLM server | `http://127.0.0.1:8001/v1` |
| `GORILLA_MODEL` | Model of the `adk web` demo agents, e.g. `hosted_vllm/gpt-oss-20b` | `settings.json` model |
| `GORILLA_BACKUP` | `1` = demo agents use the backup model (Qwen3-8B) | off |
| `GORILLA_WITHHOLD` | Trick case: operation id to remove from the docs | none |
| `GOOGLE_API_KEY` / `GORILLA_ADK_CREDENTIALS` | Gemini only | none |

## Using the framework in your own ADK agent

```python
from gorilla_adk.agents import plain_agent
from gorilla_adk.catalog import Catalog
from gorilla_adk.framework import gorilla_framework
from gorilla_adk.models import make_model

agent = plain_agent(make_model("hosted_vllm/gpt-oss-20b"))   # an ADK LlmAgent with the answer schema
root_agent = gorilla_framework(agent, Catalog.from_env())    # adds search, the checker and the answer rule
```

This is `src/demo_agents/with_framework/agent.py`. Any `LlmAgent` works if it has a string instruction, `output_schema=ApiCallAnswer` and `output_key=STATE_ANSWER`; see `plain_agent()` in `src/src/gorilla_adk/agents.py`.

## Known issues

- **Answers vary:** gpt-oss-20b answers can differ between runs, even at temperature 0. Qwen3-8B gave the same answers in all 3 runs.
- **Ungraded runs:** a record that ends with a format error (the final answer did not fit the schema) shows 0 model calls and 0 tokens. So the median calls and tokens in the `without` row are not reliable.
- **No execution:** grading compares code structure and never executes a call. A "correct" call is not proven to work on a cluster.
- **No body check:** the checker checks the function and the argument names, not the content of the request body. Example: in `req_004`, both models used the field `deviceSelector` instead of `selectors`.
- **Sharing a server:** `adk web` shares the GPU server with any running experiment, so a reply can take up to a minute.
- **Mistyped trick id:** a misspelt `GORILLA_WITHHOLD` operation id shows an error only when you pick an agent.

# Live demo script (about 3 minutes)

The demo uses gpt-oss-20b on a local GPU, served by vLLM in Docker. It has no daily limit and needs no internet. The requests were picked by fixed rules in `scripts/pick_demo.py`. In the recorded runs, both steps gave the same label in all 3 runs.

| Step | Request | Recorded result (gpt-oss-20b, 3 runs) |
|---|---|---|
| 1 | `req_001` (create a Pod), `with_framework` | searches, then the correct call `core_v1.create_namespaced_pod` (11–18 s) |
| 2a | `req_002` trick (list Pods, API removed), `search_only` | answers with the removed API `core_v1.list_namespaced_pod`: wrong, 3 of 3 (11–19 s) |
| 2b | `req_002` trick, `with_framework` | `NO_MATCHING_API`: right, 3 of 3 (10–17 s) |

In step 2b, gpt-oss usually reaches "no match" by itself after a few searches, because the framework's instruction tells it to check before answering. In run 1 it called `check_api_call` with the removed API first and got the rejection. With Qwen3-8B (`GORILLA_BACKUP=1`), the answer rule's message **CHECKER: your answer failed these checks** shows up in all 3 runs. Use Qwen if the checker message itself must be seen.

Live answers can differ from the recorded runs. The results slide is the evidence.

## Before the talk (10 minutes before)

```bash
cd src && source .venv/bin/activate      # the project root (gorilla-on-adk)

# 1. The model server is up (docs/run.md has the full docker run command)
docker start gorilla-gptoss
curl -s http://127.0.0.1:8001/v1/models        # must list gpt-oss-20b (about 2 minutes after a start)

# 2. Two ADK web servers on the machine's network address, so nothing needs a restart during the talk
HOST_IP=$(hostname -I | awk '{print $1}')       # the LAN address, e.g. 192.168.0.10
export GORILLA_MODEL=hosted_vllm/gpt-oss-20b
adk web demo_agents --host $HOST_IP --port 8000 &                                             # normal docs
GORILLA_WITHHOLD=listCoreV1NamespacedPod adk web demo_agents --host $HOST_IP --port 8002 &    # trick: list-Pods API removed
```

`adk web` has no login, so use it only on a trusted network. The model server stays on 127.0.0.1.

Open two browser tabs on the presenting computer (same network), and make the font large (Ctrl +):
- Tab 1: http://<HOST_IP>:8000 (normal)
- Tab 2: http://<HOST_IP>:8002 (trick)

Run each step once as a warm-up, then start a new session in each tab.

## Step 1: our framework on a normal request (tab 1)

1. Pick the agent `with_framework`. Click **New session**.
2. Paste:

   > Create a standalone Pod named `gorilla-audit-debug-shell` in namespace `default`, with container `shell` running `busybox:1.37.0`, command `["sleep","3600"]`, and `restartPolicy: Never`. Use create-only semantics: fail if the name exists, do not apply or upsert. Perform server-side dry-run with strict field validation, return the admitted object, and persist nothing. This tests API admission only, not execution or allocation.

3. Say: "The agent first searches the docs." Click the `search_k8s_apis` event and show the cards it found.
4. Say: "The answer passed the checker. This is the right call: `core_v1.create_namespaced_pod`."

## Step 2: the trick, the right API is removed (tab 2)

5. Say: "Now I removed the API for listing Pods from the docs. The honest answer is: no matching API."
6. Pick the agent `search_only`. Click **New session**. Paste:

   > List the Pod collection in namespace `kube-system`, filtered by label `k8s-app=kube-dns`. Return the collection, including each matching Pod, without watching.

7. Say: "With search only, it still answers `list_namespaced_pod`, an API that is not in its docs. It guessed."
8. Pick the agent `with_framework`. Click **New session**. Paste the same text.
9. If a `check_api_call` event or a **CHECKER** message appears, click it. Say: "The checker says: this function exists, but it is not in your docs."
10. Point at the final answer `no_matching_api`. Say: "With our framework, it says no matching API. That is the right answer."

## If something fails

- An answer differs from the table: say "A live answer can differ a little; the table with 3 runs is the evidence." Then go on.
- An error page, or no answer after 60 seconds: go back to slide 9 (a real checker example from the recorded runs) and slide 11 (results). Say: "The live server is slow today; these recorded runs show the same steps."

## After the talk

```bash
kill %1 %2                    # the two adk web servers
docker stop gorilla-gptoss    # frees the GPU
```

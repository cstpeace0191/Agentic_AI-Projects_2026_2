# WorkMem: Relationship-Aware Memory for a Work Assistant 

> One-line summary: an LLM work assistant that decides for itself what to remember from each work relationship (manager, direct report, client), and rewrites its own memory policy from the user's Keep / Drop feedback.

- **Student ID**: 1002686004
- **GitHub ID**: https://github.com/wasay530
- **Name**: ABDUL WASAY SARDAR
- **Live Demo**: https://workmem.onrender.com/

## 📌 Overview

- **Problem**: A work assistant hears the same kind of message from very different people. What is worth remembering depends on who said it. A burnout signal from a direct report matters; a client's comment about the weather does not. A single "save everything" memory policy fills memory with noise. In our demo log, 5 of 17 memories (29%) saved under the uniform policy were small talk (coffee, lunch, a vet visit, a keyboard, hiking). The same noise then leaks into briefs and handoff notes.
- **Agentic behavior**:
  - **Write control (autonomous decision)**: for every incoming message the Extractor agent splits it into candidate facts and decides, under the scope's active policy, which ones to **save** and which to **filter**, giving a reason for each filtered fact. Facts the user dropped earlier act as negative examples.
  - **Self-revised policy (learning from feedback)**: the Policy Updater agent turns the user's Keep / Drop labels into a new natural-language policy (v0 → v1 → …). The next extraction runs under that new policy, so the agent changes its own future behaviour. Every version is kept for diff and rollback.
  - **Scoped use**: the Assistant agent answers work requests (pre-meeting brief, 1:1 preparation, engineering handoff) using only the memories of the relevant relationship.
- **Why it is better**:
  - *vs. a plain chatbot*: a chatbot either forgets everything or keeps the whole history. WorkMem keeps a small, relationship-specific memory and filters noise before it is stored.
  - *vs. rule-based filtering*: hand-written keyword rules ("drop 'coffee'") break on paraphrases and need a developer to change them. WorkMem's rules are natural-language policies that the agent learns from a few clicks, that generalise to unseen phrasings, and that the user can read.
  - *vs. AdaMem*: our design is inspired by AdaMem ([arXiv 2603.16496](https://arxiv.org/abs/2603.16496)). AdaMem adapts how memory is **read** to each question; WorkMem adapts what memory **writes** to each relationship, with a human in the loop.

## 🏗️ Architecture

- **LLM / framework**: NVIDIA NIM chat models through the OpenAI-compatible API (`openai` Python SDK, any NIM chat model, e.g. `z-ai/glm-5.3-flash`). No agent framework: the pipeline is plain Python (`engine.py`). UI in Streamlit with Plotly charts, terminal client with Rich.
- **Agent design**: a role-specialised pipeline of three LLM roles on one backbone, plus a human reviewer:

  | Role | Type | What it does | Code |
  |---|---|---|---|
  | Extractor | LLM | Saves or filters each fact under the scope's policy v*n* and recent rejections; returns JSON | `engine.run_write` |
  | Reviewer | Human | Marks stored memories Keep / Drop | `store.record_feedback` |
  | Policy Updater | LLM | Rewrites the scope's policy from all feedback → v*n+1* | `engine.learn_policy` |
  | Assistant | LLM | Drafts replies and work outputs from scoped memories | `engine.run_write`, `engine.downstream_compare` |

- **Tools / external APIs / MCP servers**: NVIDIA NIM API (`https://integrate.api.nvidia.com/v1`) for chat completions and model listing. No MCP servers.
- **Memory / RAG**: a versioned JSON store (`data/state.json`) with one memory scope and one policy per relationship. It holds the policies with their history, saved memories with review status, filtered facts with reasons, a message log, feedback and the last benchmark. Retrieval is scope filtering: the 10 most recent memories of the active scope. There is no vector database or embedding RAG.

![architecture](docs/architecture.png)

## ⚙️ How to run

Tested with Python 3.8 (Streamlit 1.40.1) and Python 3.13 (Streamlit 1.68).

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # put your API key in .env (never commit .env)
python main.py                    # web app at http://localhost:8501
```

Other modes:

```bash
python main.py cli                # terminal client: chat / keep / drop / learn / inspect / reset
python main.py bench              # benchmark: uniform v0 policy vs learned policies
```

| Environment variable | Description |
|---|---|
| `NVIDIA_API_KEY` | NVIDIA NIM API key (`nvapi-...`), from [build.nvidia.com](https://build.nvidia.com/models). Required for all LLM steps. In the web app you can also paste it in the sidebar. |
| `NVIDIA_MODEL` | Optional. NIM chat model id; default `z-ai/glm-5.3-flash`. The web app preselects it and lets you switch. |

## 🎬 Demo

- Demo video: (YouTube / Google Drive link)
- App walkthrough (web app, five tabs):
  1. **Workflow**: choose a scope, send a message, read the write trace (saved vs filtered, with reasons), mark memories Keep / Drop, then rewrite the policy and see a word-level diff of the change.
  2. **Memory store**: outcome of every candidate fact per scope, write selectivity, memory growth, and a filterable record table.
  3. **Policies**: the current policy of each scope and a diff between any two versions.
  4. **Downstream test**: the same request answered with all memories vs only the scope's memories.
  5. **Benchmark**: saved results with deltas against the uniform policy, a chart and a per-turn table.
- Example run (input → output), manager scope, uniform policy v0, taken from our demo log:

  ```text
  input   Alice said Q3 budget is approved at 50k. She likes the new Ethiopian coffee blend.
  output  saved  #0  Q3 budget is approved at 50k
          saved  #1  Alice likes the new Ethiopian coffee blend      <- noise for a manager scope
  ```

  The user then marks #0 **Keep** and #1 **Drop** and presses *Rewrite manager policy*. The Policy Updater writes v1, a manager-specific policy (keep budgets, decisions and deadlines; ignore food and small talk). From then on, messages in the manager scope are extracted under v1, and small talk is expected to show up as **filtered**, with a reason, instead of saved.

## 📊 Results and evaluation

- **Observed noise without learning**: in our demo session, all 17 memories were written under the uniform v0 policy before any feedback. 5 of them (29%) were off-scope small talk: 2 of 5 in the manager scope, 3 of 7 for the direct report and 0 of 5 for the client.
- **Benchmark** (`python main.py bench` or the Benchmark tab):
  - *Train*: 4 Keep / Drop labels per scope are used to learn one policy per scope.
  - *Test*: 9 held-out turns (3 per scope). Each turn has 1 role-relevant target fact and 1 distractor, e.g. *"We signed off on hiring two senior backend engineers. By the way, I grabbed an iced matcha."*
  - *Compared*: the uniform v0 policy vs the learned policy, using the same model.
  - *Metrics*: target retention (target fact saved), distractor rejection (distractor not saved), and total memories stored.

  | Method | Target retention | Distractor rejection | Memories stored |
  |---|---|---|---|
  | Uniform policy (v0) | _/9 | _/9 | _ |
  | Learned policy (WorkMem) | _/9 | _/9 | _ |

  _Fill in from your own run, and note the model used. Results depend on the NIM model._
- **Limitations**:
  - Scoring uses keyword matching on 9 hand-written turns, so it is a sanity check, not a full evaluation. A larger test set and an LLM judge are next.
  - No UPDATE or merge step: near-duplicate facts are stored separately (e.g. "ERP only accepts XML" and "ERP has no REST webhooks").
  - Relative times ("Friday", "last year") are not converted to dates when they are written.
  - Retrieval is plain scope filtering (10 most recent memories). There is no semantic or graph retrieval.
  - Policy updates can over-generalise from a few labels. Version history helps, but there is no automatic rollback.
  - Wellbeing notes about a direct report are sensitive and need consent and retention rules before real use.

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (features, architecture, build and run, references) | [`docs/`](docs/) |
| Executables | [`execution_files/`](execution_files/) |
| Other files (archives, etc.) | [`others/`](others/) |

## 📚 References

- S. Yan, J. Ni, L. Zheng et al. *AdaMem: Adaptive User-Centric Memory for Long-Horizon Dialogue Agents.* arXiv:2603.16496, 2026. https://arxiv.org/abs/2603.16496
- P. Chhikara et al. *Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory.* arXiv:2504.19413, 2025.
- C. Packer et al. *MemGPT: Towards LLMs as Operating Systems.* arXiv:2310.08560, 2023.
- A. Maharana et al. *Evaluating Very Long-Term Conversational Memory of LLM Agents (LoCoMo).* ACL 2024.
- NVIDIA NIM API catalog: https://build.nvidia.com/models
- Streamlit documentation (theming, dashboards): https://docs.streamlit.io
- Plotly Python: https://plotly.com/python/

# Can Ctrl+Z undo a room booking made by an AI?

> One-line summary: a Google ADK agent holds a meeting room, the final confirmation fails, and rewinding the session alone does not free the room; we add a SagaLLM-style compensation (cancel, then rewind) and measure the difference with real Gemini runs.

- **Student ID**: 1102678004
- **GitHub ID**: @YHKOO95
- **Name**: Koo Young Hoi · M.S. Student, Cyber Security Research Center

## 📌 Overview

- **Problem**: ADK's `rewind_async` restores only the session (events and state); external systems are untouched. If the agent places a hold in an external booking ledger and the confirmation then fails, a rewind makes the agent forget the booking while the room stays held. When the user asks again, the room is booked twice.
- **Agentic behavior**: the LLM interprets the request, decides whether to call the `reserve_room` tool, and reports the result. Confirmation, compensation and rewind are app code, so validation and compensation stay outside the LLM, as in SagaLLM.
- **Why it is better**: the original ADK `rewind_session` sample has no external system, no failure and no check. This project (1) links tool, session and ledger through ADK's `invocation_id`, (2) on a failed confirmation **cancels first and then rewinds** with that ID, and (3) measures the effect with fault injection and repeated real-Gemini runs. (4) The extended version in `saga/` adds a SQLite ledger, a database uniqueness constraint, an attendee-notice step with reverse-order compensation, multi-turn rollback and recovery after a restart, and is measured again.

## 🏗️ Architecture

- LLM / framework: Google ADK 2.16.0 · Gemini (`gemini-flash-latest`, `gemini-3.8-flash` at the time of the experiment) or the keyless scripted `DemoModel`
- Agent design: one agent, `room_booking_agent` (LlmAgent)
- Tools / external APIs / MCP servers: one tool, `reserve_room` (no parameters). A Python dict stands in for the booking API. No MCP
- Extension `saga/`: agent `saga_booking_agent` with three tools (`check_availability`, `reserve_room(room, time, attendees)`, `notify_attendees`), a SQLite ledger (bookings, notices, operation log) and a compensation coordinator
- Memory / RAG: ADK `InMemorySessionService` session (events + `state["booking_id"]`). No RAG
- Versions: **v0** ADK's `rewind_session` sample (`src/experiments/adk_sample/`) → **v1** this project's `agent.py` + `main.py` (the implementation the talk analyses) → **v2** the `saga/` extension. Experiment 1 runs v1's agent, experiment 2 runs v2's

```mermaid
flowchart LR
  U[User request] --> R[ADK Runner]
  R --> A[room_booking_agent]
  A <--> M[Gemini or DemoModel]
  A --> T[reserve_room]
  T -->|booking_id = X| S[(ADK session)]
  T -->|"X: held"| L[(Booking ledger · outside ADK)]
  APP[main.py app code] -->|"failed confirm: cancel_booking X"| L
  APP -->|then rewind_async before X| S
```

Details: [docs/architecture.md](docs/architecture.md) (written in Korean).

## ⚙️ How to run

```bash
cd src
python3 -m venv .venv            # needs Python 3.11+ (checked on 3.11–3.14)
source .venv/bin/activate        # Windows: .venv\Scripts\activate · the prompt should show (.venv)
pip install -r requirements.txt

python main.py                    # keyless demo (scripted model, under a second)
python -m saga.demo               # extended version: scenarios S1-S6 (no key)
python -m unittest discover -s tests -v   # 48 tests

cp .env.example .env              # Gemini only: put your key in .env (never commit .env)
python -m dotenv run -- python main.py --model gemini-flash-latest
```

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Gemini mode only. `GEMINI_API_KEY` also works. Not needed for the keyless demo or the tests |

Run scripts are in [`execution_files/`](execution_files/); details and known issues are in [docs/run.md](docs/run.md).

## 🎬 Demo

- Demo video: [https://drive.google.com/file/d/1i12jhjiwHzXFTB154d-r9Sm36DQQAzFG/view?usp=sharing](https://drive.google.com/file/d/1i12jhjiwHzXFTB154d-r9Sm36DQQAzFG/view?usp=sharing)
- Example run (`python main.py`; main.py prints Korean, glossed on the right):

```text
[기본 되감기]                                   Rewind only
  최종 상태  세션 예약 ID 없음 · 활성 예약 1건      final: no booking ID in session · 1 active hold
[보상 후 되감기]                                 Compensate + rewind
  최종 상태  세션 예약 ID 없음 · 활성 예약 0건      final: no booking ID in session · 0 active holds
[정상 확정]                                     Confirmed
  최종 상태  세션 예약 ID 있음 · 활성 예약 1건      final: booking ID in session · 1 active booking
```

## 📊 Results and evaluation

### Experiment 1: real Gemini, v1 agent (`main.py`)

50 runs, all finished; none recorded an error (one hung connection paused the run for about 6 hours, and it resumed from the next trial). Procedure: hold → confirmation fails → recovery → the same request again.

| Recovery | Double-booked after the retry | 95% CI |
|---|---|---|
| No rewind | 10/10 | 72–100% |
| Rewind only (original ADK sample) | 20/20 | 84–100% |
| Cancel, then rewind (this project) | **0/20** | 0–16% |

- Rewind only vs cancel-then-rewind: Fisher exact p = 1.5 × 10⁻¹¹. Rewind only vs no rewind: p = 1.
- Rewind changes what the model sees (next prompt: 5 → 1 contents), not the ledger. Even with the first hold visible in the prompt, Gemini booked again 10/10 times.
- A scripted model that always books gives exactly this table ([`summary-demo.md`](src/experiments/results/summary-demo.md)). So experiment 1 measures the mechanism, what rewind and compensation do to the ledger and the prompt, not Gemini's judgment.

### Experiment 2: real Gemini, v2 agent (`saga/`)

40 runs, all finished with no error. The same procedure with an agent that can look up, hold and notify:

| After the failed confirmation | Double-booked | Turn-1 hold and notice left | Clean retry |
|---|---|---|---|
| Rewind only | 9/10 | 10/10 | 0/10 |
| Tell the model it failed | 0/10 | 10/10 | 0/10 |
| Database uniqueness + rewind | 0/10 | 10/10 | 0/10 |
| Saga rollback (retract notice → cancel hold → rewind) | 0/10 | **0/10** | **10/10** |

- Told about the failure, Gemini looked first and gave up 10/10 times; the uniqueness constraint refused the second hold. Either way turn 1's hold stayed, so the user was locked out by their own hold ("the room already has another booking"). Only compensation made the retry succeed (saga rollback vs each other condition: p = 1.1 × 10⁻⁵).
- Gemini's own judgment shows in the told-the-model row: it looked up first and declined 10/10, while the always-book script double-books 10/10 there ([`summary-saga-demo.md`](src/experiments/results/summary-saga-demo.md)).
- Keyless scenarios (`python -m saga.demo`): undoing two requests at once leaves 1 hold and 2 notices with main.py's recipe, 0 with `saga/`; two sessions on one slot give 2 holds with the dict ledger, 1 with the database; a hold written before a timeout is found in the operation log and cancelled after a restart.

### Checks without an API key

- **Fault injection**: with main.py's order (cancel, then rewind), a failure in either step never leaves a hold the session has forgotten. The reversed order with a failed cancel leaves an orphan hold; a tool that writes and then times out leaves a hold nobody cancels; two requests for one slot leave two holds.
- **Tests**: 48, under a second. `experiments/mutation_check.py` breaks one rule at a time with a run-time patch and reruns them: breaking main.py's compensation fails 6; breaking any of `saga/`'s seven rules (reverse undo order, rollback scope, stop at a compensation that keeps failing, no rewind after a failure, no confirm after a failed turn, crash recovery, one active booking per slot) fails 1–5 each ([`mutation_check.md`](src/experiments/results/mutation_check.md)).
- **Limitations**: the experiments use one scenario (one wording), one model and 10–20 runs per condition. Gemini was called by the alias `gemini-flash-latest`, which the API reported as `gemini-3.8-flash`; pass `--model gemini-3.8-flash` to rerun on the same model. The failed confirmation is a flag. main.py's ledger is an in-memory dict without durability or isolation; `saga/` fixes that with SQLite and a uniqueness constraint. In `saga/` the ADK session is still in memory, holds never expire, and the validator is rule-based (no independent validator agent or LLM-generated compensation as in SagaLLM).

Full numbers: [`src/experiments/README.md`](src/experiments/README.md) and [docs/features.md](docs/features.md).

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| **How to execute** | [docs/run.md](docs/run.md) (install: [docs/build.md](docs/build.md)) |
| **SW architecture** | [docs/architecture.md](docs/architecture.md) |
| Other documents (features, references) | [docs/features.md](docs/features.md) · [docs/references.md](docs/references.md) |
| Executables | [`execution_files/`](execution_files/) |
| Other files (guide to the result files) | [`others/`](others/) |

## 📚 References

- E. Y. Chang, L. Geng. *SagaLLM: Context Management, Validation, and Transaction Guarantees for Multi-Agent LLM Planning*. PVLDB 18(12):4874–4886, 2025. <https://www.vldb.org/pvldb/vol18/p4874-chang.pdf>
- Google ADK `rewind_session` sample (v2.16.0, Apache-2.0): <https://github.com/google/adk-python/tree/v2.16.0/contributing/samples/context_management/rewind_session>
- ADK Rewind docs: <https://adk.dev/sessions/session/rewind/>
- Full list and AI-tool disclosure: [docs/references.md](docs/references.md)

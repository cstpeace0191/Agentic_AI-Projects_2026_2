# Talk to Your Factory: Safety-Aware Industrial Multi-Agent Assistant

A Google Agent Development Kit (ADK) project that lets an operator ask natural-language questions about simulated engine data, remaining useful life (RUL), temperature anomalies, and maintenance planning. It uses separate data and maintenance agents coordinated by a root agent, with SQLite-backed memory and a human-approval workflow for simulated engine shutdown.

## Student Information

- **Student ID:** 1102646006
- **GitHub:** [bismahbintesabeeh-bit](https://github.com/bismahbintesabeeh-bit)
- **Course project:** Agentic AI
- **Framework:** Google Agent Development Kit (ADK)
- **LLM:** `gemini-3.5-flash-lite`

## 1. Project Overview

Industrial operators may need to consult sensor readings, review an engine's condition, plan maintenance, and ensure that potentially disruptive actions are controlled. This project demonstrates how a multi-agent assistant can organize these tasks through natural-language interaction.

The system is a **software simulation and course prototype**. It does not connect to or control a physical engine.

### Main objectives

- Retrieve the latest available sensor record for a selected engine.
- Retrieve its RUL value from the supplied FD001 RUL data file.
- Check selected temperature sensors for statistical anomalies.
- Suggest a maintenance action and provide planning estimates.
- Store operational events, decisions, action records, and verification records in SQLite.
- Require a separate approval step before a simulated engine shutdown can execute.

## 2. Multi-Agent Architecture

The root agent interprets the request and delegates work to specialist agents.

| Agent | Responsibility | Main tools |
|---|---|---|
| `root_agent` | Coordinates the conversation and specialist agents; handles protected shutdown and approval operations | `safe_stop_engine`, `show_pending_approvals`, `approve_shutdown`, `reject_shutdown` |
| `data_agent` | Retrieves engine data, RUL and history; requests temperature analysis | `get_engine_data_json`, `predict_engine_rul`, `get_engine_history_context`, `check_engine_temperature` |
| `maintenance_agent` | Recommends a maintenance action and prepares cost, staffing and scheduling information | `suggest_maintenance_action`, `estimate_maintenance_cost`, `assign_maintenance_staff`, `schedule_maintenance_task` |

All three agents use the `gemini-3.5-flash-lite` model in the current implementation.

### Request flow

```mermaid
flowchart TD
    U[Operator natural-language request] --> R[Root agent]
    R --> D[Data agent]
    R --> M[Maintenance agent]
    D --> DT[Engine data and RUL tools]
    D --> TT[Temperature analysis]
    M --> MT[Maintenance planning tools]
    DT --> DB[(SQLite memory)]
    TT --> DB
    MT --> DB
    R --> S{Shutdown requested?}
    S -- No --> A[Compose response]
    S -- Yes --> P[Create approval request]
    P --> H[Human reviews request]
    H -->|Approve| X[Protected simulated shutdown]
    H -->|Reject| N[Record rejection]
    X --> V[Verify tool result and record status]
    N --> A
    V --> A
```

The diagram is a conceptual view of the implemented responsibilities. The root agent delegates to the specialist agents according to the request and its instructions.

### Extended architecture diagram

The following diagram is taken from the project's presentation and shows the extended system architecture.

![Extended Talk to Your Factory architecture](docs/images/extended_architecture_1.png)

## 3. Tools and Capabilities

### Engine data

`get_engine_data_json(engine_id)` reads `data/test_FD001.txt` and returns the latest available cycle record for the selected engine. If the engine ID is not present, it returns an error.

### Remaining Useful Life (RUL)

`predict_engine_rul(engine_id)` looks up the engine's RUL value in `data/RUL_FD001.txt`. Despite the function name, this implementation **retrieves a supplied dataset value**; it does not train or run a new machine-learning RUL prediction model.

### Temperature anomaly check

`check_engine_temperature(engine_id)` retrieves the latest engine sensor record and passes it to the safety monitor. The temperature monitor checks selected temperature channels using z-scores and a configured threshold of 3.0.

- An anomaly leads to an inspection-oriented recommendation.
- An anomaly does **not** automatically stop the engine.
- Missing or invalid readings can produce an `UNKNOWN` result.
- The reference statistics are provisional and are not validated industrial alarm limits.

### Maintenance planning

The maintenance tools use the RUL value to select a suggested action:

| RUL condition | Suggested action | Priority |
|---|---|---|
| RUL ≤ 20 cycles | STOP | critical |
| 20 < RUL ≤ 60 cycles | REPAIR | high |
| RUL > 60 cycles | MONITOR | low |

The tools also calculate an estimated cost and labor time, assign staff from fixed priority-based pools, and produce a recommended scheduling window.

These are rule-based planning estimates for the prototype, not live work orders or confirmed resource bookings.

### Simulated engine shutdown

`stop_engine(engine_id)` returns a simulated shutdown message. It does not send a command to physical equipment.

The protected wrapper `safe_stop_engine(engine_id, approval_request_id)`:

1. Creates an approval request when no request ID is supplied.
2. Checks that the request belongs to the same engine and is a `stop_engine` action.
3. Requires the approval status to be `approved`.
4. Prevents reuse of an already executed approval request.
5. Calls the simulated shutdown function.
6. verifies the tool result and updates the SQLite action record.

Approving a request with `approve_shutdown` records approval only. It does **not** execute the shutdown; a separate protected execution call is required.

## 4. Safety, Approval and Verification

The safety layer distinguishes read-only operations from higher-risk actions.

- A missing engine ID requires clarification.
- Read-only data retrieval can be allowed.
- Shutdown is treated as a protected action requiring approval.
- Unknown or disallowed actions can be blocked.
- Temperature anomalies trigger inspection guidance, not automatic shutdown.

The approval manager stores requests and their status in SQLite. The verification component checks the software tool result, approval state, and expected engine identity, then records a verification status.

**Important limitation:** verification is based on the tool's returned result. There is no physical sensor feedback confirming that a real engine has stopped. The approval mechanism is a prototype workflow, not industrial-grade identity verification or authorization.

## 5. Persistent Memory

The project uses SQLite at:

`factory_agent/memory/industrial_memory.db`

The database contains records for:

- `engine_events`
- `agent_decisions`
- `action_records`
- `maintenance_history`
- `verification_records`

The memory layer can provide relevant prior context to the agents. Current sensor readings and safety rules take priority over historical information.

## 6. Technology Stack

| Component | Technology |
|---|---|
| Agent orchestration | Google ADK |
| Language model | Gemini `gemini-3.5-flash-lite` |
| Programming language | Python |
| Tabular dataset loading | pandas |
| Persistent storage | SQLite |
| Engine dataset | NASA C-MAPSS FD001 files |
| Development environment | Visual Studio Code / terminal |

## 7. Project Structure

```text
1102646006/
├── README.md
├── docs/
│   ├── architecture.md
│   ├── build.md
│   ├── features.md
│   ├── references.md
│   └── run.md
└── src/
    ├── .env.example
    ├── requirements.txt
    └── factory_agent/
        ├── agent.py
        ├── prompts.py
        ├── data/
        │   ├── RUL_FD001.txt
        │   └── test_FD001.txt
        ├── memory/
        │   ├── industrial_memory.db
        │   └── memory_manager.py
        ├── safety/
        │   ├── approval_manager.py
        │   ├── safety_monitor.py
        │   ├── safety_rules.py
        │   └── temperature_monitor.py
        ├── tools/
        │   ├── check_temperature.py
        │   ├── get_data.py
        │   ├── maintanance.py
        │   ├── manage_approvals.py
        │   ├── predict_rul.py
        │   ├── safe_stop_engine.py
        │   └── stop_engine.py
        └── verification/
            └── decision_verifier.py
```

The tree lists the main files inspected for this documentation. Other support files may exist in the repository.

## 8. Setup and Run

The commands below assume Windows PowerShell and that the terminal is opened in the `students\1102646006` project folder.

```powershell
cd .\src
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create or edit the `.env` file in `src` using `.env.example` as the template. Set the Google API configuration required by your account:

```env
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=YOUR_GOOGLE_API_KEY
```

Do not commit your real API key. Keep `.env` private.

Start the ADK web interface from the `src` directory:

```powershell
adk web
```

Then open this address in a browser on the **same computer**:

`http://127.0.0.1:8000/dev-ui`

**What does this address mean?** `127.0.0.1` means “this computer” (localhost). `8000` is the local port used by the ADK development server, and `/dev-ui` is its browser-based development interface. It is not a public GitHub URL or a website hosted on the internet. It works while `adk web` is running in your terminal; stop the server with `Ctrl+C`.

For more detail, see [docs/run.md](docs/run.md).

## 9. Example Requests

Try requests such as:

- “Show me the latest sensor data for engine 5.”
- “What is the remaining useful life of engine 5?”
- “Check the temperature condition of engine 5.”
- “Suggest a maintenance plan for engine 5.”
- “Estimate the maintenance cost and assign staff.”
- “Request a shutdown for engine 5.”
- “Show pending shutdown approvals.”
- “Approve shutdown request 9.”
- “Execute the approved shutdown request for engine 5 using approval request 9.”

Use an approval request ID that is actually returned by the running application. The example ID above is illustrative only.

## 10. Implementation Results

The following screenshots are taken from the final three project-result slides in the presentation. They provide visual evidence for the persistent-memory, approval/safety, and temperature-anomaly demonstrations.

### Result 1 — Persistent industrial memory

![Persistent memory result: database and stored records](docs/images/result_memory_1.png)

![Persistent memory result: retrieved industrial history](docs/images/result_memory_2.png)

![Persistent memory result: memory demonstration](docs/images/result_memory_3.png)

### Result 2 — Safety control and human-in-the-loop approval

![Safety approval result](docs/images/result_safety_1.png)

![Shutdown approval and execution result](docs/images/result_safety_2.png)

### Result 3 — Temperature anomaly detection

![Temperature anomaly detection result](docs/images/result_temperature_1.png)

![Temperature anomaly detection result](docs/images/result_temperature_2.png)

![Temperature anomaly detection result](docs/images/result_temperature_3.png)


## Project Demonstration

Watch the complete project demonstration video:

[Talk to Your Factory – Project Demo](https://youtu.be/y9WGps_YCHI)
## 11. Evaluation and Demonstration

The project demonstrates agent delegation, tool use, retrieval of dataset-backed engine information, rule-based maintenance planning, persistent records, an approval gate, and software-level verification.

It does not currently provide a formal benchmark of answer accuracy, agent-routing accuracy, or industrial safety performance. Any presentation results should be reported separately with the exact test setup and observations.

## 12. Limitations and Future Work

- The project is a software simulation, not a connection to physical industrial equipment.
- RUL is retrieved from the provided FD001 RUL file; no new RUL model is trained in this project.
- Temperature thresholds and reference statistics are provisional and require domain validation before any real deployment.
- Maintenance costs, labor hours, staff pools, and scheduling are fixed rule-based estimates.
- Verification checks software tool outputs, not physical machine state.
- The approval flow is not a complete industrial authentication or authorization system.
- The maintenance scheduling function's docstring says five cycles per day, but the current implementation sets `cycles_per_day = 20`. Confirm the intended assumption before relying on the scheduling calculation.
- Future work could include validated sensor thresholds, real equipment feedback, stronger user authentication, auditable role-based approvals, and systematic evaluation.

## 13. References

See [docs/references.md](docs/references.md) for the reference list, including the original project, Google ADK documentation, Gemini documentation, NASA C-MAPSS material, and supporting technical references.

## ?? Deliverables

| Item | Location |
|---|---|
| Source Code | [`src/`](src/) |
| Presentation Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (Features, Architecture, Build, Run, References) | [`docs/`](docs/) |
| Execution and Setup Files | [`execution_files/`](execution_files/) |
| Other Supporting Files | [`others/`](others/) |

All project source code, datasets, documentation, presentation materials, and execution instructions are included in this submission.






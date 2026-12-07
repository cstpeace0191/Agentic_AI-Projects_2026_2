# System Architecture

## Overview

The application is organized around a root agent and two specialist agents. The root agent interprets the operator's request and coordinates data retrieval, temperature analysis, maintenance planning, and protected shutdown operations.

## Agents

| Agent | Role | Tools |
|---|---|---|
| `root_agent` | Orchestration and protected shutdown workflow | `safe_stop_engine`, `show_pending_approvals`, `approve_shutdown`, `reject_shutdown` |
| `data_agent` | Engine data, RUL, history, temperature | `get_engine_data_json`, `predict_engine_rul`, `get_engine_history_context`, `check_engine_temperature` |
| `maintenance_agent` | Action recommendation and maintenance planning | `suggest_maintenance_action`, `estimate_maintenance_cost`, `assign_maintenance_staff`, `schedule_maintenance_task` |

The configured model in the inspected agent setup is `gemini-3.5-flash-lite`.

## Main workflow

```mermaid
flowchart TD
    Q[User request] --> ROOT[Root agent]
    ROOT --> DATA[Data agent]
    ROOT --> MAINT[Maintenance agent]
    DATA --> DATA_TOOLS[Data and temperature tools]
    MAINT --> MAINT_TOOLS[Maintenance tools]
    DATA_TOOLS --> MEM[(SQLite memory)]
    MAINT_TOOLS --> MEM
    ROOT --> SHUT{Shutdown request?}
    SHUT -->|No| RESP[Response to user]
    SHUT -->|Yes| REQ[Create approval request]
    REQ --> REVIEW[Human approval or rejection]
    REVIEW -->|Approve| EXEC[Protected simulated execution]
    REVIEW -->|Reject| STORE[Record rejection]
    EXEC --> VERIFY[Verify tool result]
    VERIFY --> MEM
    STORE --> MEM
    VERIFY --> RESP
    STORE --> RESP
```

## Data flow

1. `get_engine_data_json` reads the latest cycle for an engine from `data/test_FD001.txt`.
2. `predict_engine_rul` retrieves the corresponding RUL entry from `data/RUL_FD001.txt`.
3. `check_engine_temperature` passes the latest sensor record to the temperature safety evaluator.
4. Maintenance tools convert RUL and priority into a suggested action, cost/labor estimate, staff assignment, and scheduling window.
5. The memory manager stores and retrieves records from `industrial_memory.db`.

## Safety and shutdown flow

The shutdown tool is intentionally separated into approval and execution:

1. A request without an approval ID creates a pending `stop_engine` action record.
2. `approve_shutdown` or `reject_shutdown` resolves a pending request; approval alone does not execute the action.
3. `safe_stop_engine` checks the approval record, engine ID, action name, and execution state.
4. If approved and not previously executed, it calls `stop_engine`.
5. `verify_decision` checks the tool result and stores a verification record.
6. The action record is updated as executed.

`stop_engine` is a simulation function that returns a text result. It does not control a physical engine.

## Memory schema

SQLite database: `factory_agent/memory/industrial_memory.db`

Tables identified in the implementation:

- `engine_events`
- `agent_decisions`
- `action_records`
- `maintenance_history`
- `verification_records`

The memory system uses historical records as context. Current sensor information and safety rules take precedence.

## Temperature monitoring

The temperature monitor evaluates selected channels with z-scores and a threshold of 3.0. An anomaly generates inspection guidance. It is not a validated industrial alarm limit and does not automatically stop the engine.

## Verification boundary

Verification checks software-level evidence, including approval status, engine identity passed to the tool, and the tool's returned result. It does not receive independent physical equipment feedback.

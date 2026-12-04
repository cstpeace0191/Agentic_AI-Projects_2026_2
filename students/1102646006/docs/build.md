# Build and Implementation Notes

## Environment

The project is implemented in Python and uses:

- Google Agent Development Kit (`google-adk`)
- Gemini `gemini-3.5-flash-lite`
- `pandas` for reading the engine datasets
- SQLite for persistent records

The inspected `requirements.txt` includes `google-adk` and `pandas`. Install the project's requirements rather than assuming additional package versions.

## Source layout

- `factory_agent/agent.py`: agent definitions and tool/sub-agent wiring.
- `factory_agent/prompts.py`: agent instructions and workflow guidance.
- `factory_agent/tools/`: data retrieval, temperature checks, maintenance planning, approval management, and simulated shutdown.
- `factory_agent/safety/`: approval manager, safety monitor, safety rules, and temperature monitoring.
- `factory_agent/memory/`: SQLite connection and memory operations.
- `factory_agent/verification/`: software-level decision verification.
- `factory_agent/data/`: FD001 test and RUL text files.

## Dataset handling

`get_data.py` loads `data/test_FD001.txt` with pandas and indexes the records by engine and cycle. `get_engine_data_json(engine_id)` selects the latest available cycle for the requested engine.

`predict_rul.py` loads `data/RUL_FD001.txt`, indexes rows starting at engine ID 1, and returns the selected RUL value. This is dataset lookup, not model inference.

## Agent configuration

The inspected `agent.py` configures the root, data, and maintenance agents with `gemini-3.5-flash-lite`. The root agent has the two specialist agents as sub-agents and has its own protected-action and approval tools.

## Safety implementation

- Read-only tools and shutdown are treated differently.
- Missing engine IDs require clarification.
- Shutdown requests are recorded and require approval.
- Approval and execution are separate operations.
- Reuse of an already executed approval request is blocked.
- Temperature anomalies trigger inspection guidance, not automatic shutdown.

## Maintenance rule implementation

The maintenance recommendation thresholds are:

- RUL ≤ 20: STOP / critical
- RUL ≤ 60: REPAIR / high
- Otherwise: MONITOR / low

Cost, labor hours, and staff pools are fixed mappings in `maintanance.py`.

**Implementation note:** the scheduling function currently sets `cycles_per_day = 20`, while its docstring says five cycles per day. The code's current calculation therefore uses 20. Resolve the mismatch in code and documentation together if the assumption is changed.

## Database

The SQLite database is located at `factory_agent/memory/industrial_memory.db`. The memory manager defines tables for engine events, agent decisions, action records, maintenance history, and verification records.

## Configuration and secrets

The `.env.example` file is the configuration template. Supply your own Google API key locally. Do not commit `.env` or any secret credentials.

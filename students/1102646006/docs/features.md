# Features and Example Scenarios

## 1. Engine sensor data

The user can request the latest available sensor record for an engine. The tool reads the FD001 test data and selects the final cycle present for that engine.

Example:
> Show the latest sensor data for engine 5.

## 2. Remaining Useful Life

The RUL tool returns the engine's value from `RUL_FD001.txt`.

Example:
> What is the remaining useful life of engine 5?

This is a lookup from the supplied dataset. It is not a newly trained RUL prediction model.

## 3. Temperature anomaly analysis

The temperature tool evaluates selected temperature readings with a z-score threshold of 3.0.

Example:
> Check the temperature condition of engine 5.

An anomaly leads to inspection guidance. It does not directly trigger a shutdown. Missing or invalid readings can result in an `UNKNOWN` decision.

## 4. Maintenance recommendation

The rule-based action mapping is:

| RUL | Action | Priority |
|---|---|---|
| ≤ 20 | STOP | critical |
| 21–60 | REPAIR | high |
| > 60 | MONITOR | low |

Example:
> Suggest a maintenance plan for engine 5.

## 5. Cost and labor estimate

The maintenance tool uses fixed base costs and priority multipliers. It also returns predefined labor hours.

| Action | Base cost (USD) | Labor hours |
|---|---:|---:|
| STOP | 10,000 | 8 |
| REPAIR | 5,000 | 4 |
| MONITOR | 0 | 0 |

Priority multipliers in the implementation are 1.5 for critical, 1.2 for high, and 1.0 for low. These are prototype estimates, not actual vendor quotations.

## 6. Staff assignment

The implementation selects staff from fixed pools:

- critical: `tech_lead`, `senior_mechanic`
- high: `mechanic`, `junior_mechanic`
- low: `junior_mechanic`

This is a rule-based assignment, not a live workforce scheduling integration.

## 7. Maintenance scheduling

The scheduling function derives a time window from RUL and priority. The implementation uses 20 cycles per day. Its docstring contains a conflicting statement of five cycles per day; this should be resolved before treating the output as operational guidance.

## 8. Shutdown approval workflow

Example sequence:

1. Ask for a shutdown request for an engine.
2. The system creates a pending approval request and returns its ID.
3. Ask to show pending shutdown approvals.
4. Approve or reject the specific pending request.
5. If approved, call the protected execution step using the same engine ID and approval request ID.
6. The system records the simulated result and software-level verification.

Approval does not itself execute the simulated shutdown. The execution step is separate.

## 9. Persistent records

SQLite stores engine events, agent decisions, action records, maintenance history, and verification records. Historical context can support later interactions, while live sensor data and safety rules take precedence.

\# Features and Functionalities



\## 1. Project Overview



Talk to Your Factory is an Agentic AI-based industrial automation simulation that allows users to interact with industrial equipment through natural language.



The system is built using Google Agent Development Kit (ADK), Gemini, and a multi-agent architecture. It processes user requests and coordinates specialized agents to retrieve equipment information, support maintenance planning, and perform simulated operational actions.



This project extends the original implementation with four additional capabilities: persistent industrial memory, temperature anomaly monitoring, human-in-the-loop safety, and action execution verification.



\## 2. Original System Features



\### 2.1 Natural Language Interaction



Users can communicate with the system using ordinary language instead of manually interacting with separate tools.



\### 2.2 Engine Status Retrieval



The system retrieves engine information from the available industrial dataset.



\### 2.3 Remaining Useful Life (RUL)



The system accesses RUL information from the provided CMAPSS dataset to support equipment condition assessment and maintenance planning.



\### 2.4 Maintenance Planning



The Maintenance Agent can:

\- Recommend maintenance actions.

\- Estimate maintenance costs.

\- Assign maintenance staff.

\- Schedule maintenance tasks.



\### 2.5 Simulated Engine Shutdown



The system supports simulated engine shutdown operations. The extended implementation adds an approval workflow before the shutdown tool is executed.



\## 3. Implemented Extensions



\### 3.1 Persistent Industrial Memory



A SQLite database was integrated to preserve operational information between interactions.



The database contains the following tables:



| Table | Purpose |

|---|---|

| `engine\_events` | Stores equipment-related events |

| `agent\_decisions` | Stores decisions made by agents |

| `action\_records` | Records requested and executed actions |

| `maintenance\_history` | Stores maintenance-related records |

| `verification\_records` | Stores action verification results |



The memory component retrieves relevant historical records and provides them as context to the agents.



\### 3.2 Temperature Anomaly Monitoring



A statistical temperature monitoring component was implemented using Z-score analysis.



\*\*Main functionality:\*\*

\- Checks LPC, HPC, and LPT temperature readings.

\- Compares readings with reference statistics.

\- Identifies unusual temperature values.

\- Flags readings that exceed the configured threshold.



The configured anomaly threshold is:



`Z-score > 3.0` or `Z-score < -3.0`



An anomaly is flagged when the absolute Z-score exceeds 3.0.



\### 3.3 Human-in-the-Loop Safety



A safety monitoring and approval mechanism was introduced to control sensitive operations.



\*\*Main functionality:\*\*

\- Evaluates shutdown requests.

\- Checks whether approval is required.

\- Requests human approval before simulated shutdown.

\- Prevents execution when approval is rejected.

\- Requests clarification when required information is missing.



The safety monitor can return the following outcomes:



| Outcome | Meaning |

|---|---|

| `ALLOW` | The requested operation is allowed |

| `BLOCK` | The operation is blocked |

| `APPROVAL\_REQUIRED` | Human approval is required |

| `CLARIFICATION\_REQUIRED` | Additional information is needed |



\### 3.4 Action Execution Verification



A verification component was added to evaluate the results reported by tools after an action is attempted.



It records one of the following statuses:



| Status | Meaning |

|---|---|

| `COMPLETED` | The tool reported successful execution |

| `PARTIALLY\_COMPLETED` | The operation was only partially completed |

| `FAILED` | The operation failed |

| `AWAITING\_APPROVAL` | The operation is waiting for approval |



Verification results are stored in the SQLite database for future reference.



\## 4. Example Functional Scenarios



\### Scenario 1: Equipment Condition Analysis



The user requests the condition of an engine. The Data Agent retrieves engine information and RUL data, while the system uses the result to support maintenance decisions.



\### Scenario 2: Temperature Anomaly



The temperature monitoring component checks engine readings. A synthetic HPC reading of 1608.20 °R produces a Z-score of 4.018 and is flagged as an anomaly.



\### Scenario 3: Shutdown Approval



A shutdown request is evaluated by the safety monitor. The system requires approval before passing the request to the simulated shutdown tool. A rejected request is not executed.



\### Scenario 4: Action Verification



After a tool reports successful execution, the verification component records the result as `COMPLETED`.



\### Scenario 5: Historical Memory Retrieval



The system retrieves previous engine events and action records from SQLite to provide additional operational context to the agents.



\## 5. Scope and Limitations



\- The system is a software-based industrial simulation.

\- Shutdown operations do not control physical engines.

\- The anomaly scenario includes a synthetic temperature reading.

\- RUL values are retrieved from the provided dataset; no new RUL prediction model is trained in this implementation.

\- Verification evaluates software tool results rather than physical equipment feedback.

\- The current evaluation focuses on functional scenarios rather than large-scale industrial deployment.






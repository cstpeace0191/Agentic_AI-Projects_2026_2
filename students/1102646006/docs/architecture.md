\# System Architecture



\## 1. Architecture Overview



Talk to Your Factory uses a modular multi-agent architecture built with Google Agent Development Kit (ADK) and Gemini.



The system receives natural language requests through the Root Agent, which coordinates specialized agents and tools to retrieve industrial information, support maintenance planning, and handle operational actions.



The extended architecture introduces four additional components:



1\. Persistent industrial memory using SQLite.

2\. Statistical temperature anomaly monitoring.

3\. Safety monitoring and human approval.

4\. Action execution verification.



\## 2. High-Level Architecture



```mermaid

flowchart TD

&#x20;   U\[User] --> R\[Root Agent]



&#x20;   R --> D\[Data Agent]

&#x20;   R --> M\[Maintenance Agent]



&#x20;   D --> DT\[Engine Data Tools]

&#x20;   D --> RT\[RUL Retrieval]

&#x20;   D --> HT\[Historical Context]

&#x20;   D --> TM\[Temperature Monitor]



&#x20;   M --> MT\[Maintenance Tools]

&#x20;   MT --> COST\[Cost Estimation]

&#x20;   MT --> STAFF\[Staff Assignment]

&#x20;   MT --> SCHED\[Task Scheduling]



&#x20;   R --> S\[Safety Monitor]

&#x20;   S --> A\[Human Approval]

&#x20;   A --> ST\[Simulated Shutdown Tool]



&#x20;   R --> V\[Action Verification]



&#x20;   MEM\[(SQLite Industrial Memory)] <--> D

&#x20;   MEM <--> R

&#x20;   MEM <--> V



&#x20;   V --> MEM

```



\*The diagram represents the main logical components and their interactions.\*



\## 3. Main Agents



\### 3.1 Root Agent



The Root Agent acts as the main coordinator.



Responsibilities:

\- Understand user requests.

\- Coordinate specialized agents.

\- Select appropriate tools.

\- Handle safety-related requests.

\- Coordinate approval and verification workflows.



\### 3.2 Data Agent



The Data Agent handles equipment-related information.



Its tools include:

\- `get\_engine\_data\_json`

\- `predict\_engine\_rul`

\- `get\_engine\_history\_context`

\- `check\_engine\_temperature`



Responsibilities:

\- Retrieve engine data.

\- Retrieve RUL information.

\- Access historical industrial context.

\- Check temperature conditions.



\### 3.3 Maintenance Agent



The Maintenance Agent handles maintenance-related operations.



Its tools include:

\- `suggest\_maintenance\_action`

\- `estimate\_maintenance\_cost`

\- `assign\_maintenance\_staff`

\- `schedule\_maintenance\_task`



Responsibilities:

\- Recommend maintenance actions.

\- Estimate costs.

\- Assign maintenance personnel.

\- Schedule maintenance tasks.



\## 4. Supporting Components



\### 4.1 Industrial Memory



The memory component uses SQLite for persistent structured storage.



Database location:



`factory\_agent/memory/industrial\_memory.db`



It contains:

\- `engine\_events`

\- `agent\_decisions`

\- `action\_records`

\- `maintenance\_history`

\- `verification\_records`



The memory manager retrieves relevant stored information and makes it available as operational context.



\### 4.2 Temperature Monitoring



The temperature monitoring component uses statistical Z-score analysis to identify unusual sensor readings.



The calculation is:



\\\[

Z = \\frac{x-\\mu}{\\sigma}

\\]



Where:

\- \\(x\\) = observed temperature

\- \\(\\mu\\) = reference mean

\- \\(\\sigma\\) = reference standard deviation



The configured threshold is 3.0. A reading is flagged when:



\\\[

|Z| > 3.0

\\]



\### 4.3 Safety Monitoring and Approval



The safety component evaluates sensitive operations before execution.



For shutdown requests, the workflow checks whether approval is required. The simulated shutdown tool is called only after approval.



Possible safety outcomes include:

\- `ALLOW`

\- `BLOCK`

\- `APPROVAL\_REQUIRED`

\- `CLARIFICATION\_REQUIRED`



\### 4.4 Action Verification



The verification component checks the software-level result reported by an action tool.



It records:

\- `COMPLETED`

\- `PARTIALLY\_COMPLETED`

\- `FAILED`

\- `AWAITING\_APPROVAL`



The results are stored in SQLite.



\## 5. Main Operational Workflows



\### Workflow A: Equipment Information



1\. User submits an equipment-related request.

2\. Root Agent coordinates the Data Agent.

3\. Data Agent retrieves relevant equipment information.

4\. Historical context can be retrieved from SQLite.

5\. The result is returned to the user.



\### Workflow B: Temperature Anomaly Monitoring



1\. Temperature readings are retrieved.

2\. The monitoring component calculates Z-scores.

3\. Readings exceeding the configured threshold are flagged.

4\. The result is provided as operational information.



\### Workflow C: Shutdown with Human Approval



1\. User requests an engine shutdown.

2\. Safety monitor evaluates the request.

3\. The system requests human approval when required.

4\. A rejected request is not executed.

5\. An approved request is passed to the simulated shutdown tool.

6\. The action result is recorded and verified.



\### Workflow D: Action Verification



1\. An action tool reports its execution result.

2\. The verification component evaluates the reported result.

3\. A verification status is generated.

4\. The status is stored in SQLite.



\## 6. Technology Stack



| Component | Technology |

|---|---|

| Programming language | Python |

| Agent framework | Google ADK |

| Language model | Gemini |

| Persistent storage | SQLite |

| Statistical monitoring | Z-score analysis |

| Industrial dataset | NASA CMAPSS |

| Development environment | Visual Studio Code |



\## 7. Architecture Limitations



\- The system operates as an industrial simulation, not a physical control system.

\- Shutdown approval is a software workflow and is not a complete industrial authentication mechanism.

\- Verification checks tool-reported results rather than physical equipment feedback.

\- Temperature reference statistics require proper calibration before real-world deployment.






\# Build and Development Guide



\## 1. Project Overview



Talk to Your Factory is developed using Python, Google Agent Development Kit (ADK), and Gemini.



The project extends an existing multi-agent industrial automation simulation with persistent memory, temperature anomaly monitoring, human approval, and action verification.



\## 2. Development Environment



| Component | Technology |

|---|---|

| Programming language | Python |

| Agent framework | Google ADK |

| Language model | Gemini |

| Database | SQLite |

| Dataset | NASA CMAPSS |

| Code editor | Visual Studio Code |

| Operating system used | Windows |



\## 3. Project Structure



```text

src/

│

├── requirements.txt

├── .env.example

│

└── factory\_agent/

&#x20;   ├── \_\_init\_\_.py

&#x20;   ├── agent.py

&#x20;   ├── prompts.py

&#x20;   │

&#x20;   ├── data/

&#x20;   │   ├── RUL\_FD001.txt

&#x20;   │   └── test\_FD001.txt

&#x20;   │

&#x20;   ├── memory/

&#x20;   │   ├── industrial\_memory.db

&#x20;   │   └── memory\_manager.py

&#x20;   │

&#x20;   ├── safety/

&#x20;   │   ├── approval\_manager.py

&#x20;   │   ├── safety\_monitor.py

&#x20;   │   ├── safety\_rules.py

&#x20;   │   └── temperature\_monitor.py

&#x20;   │

&#x20;   ├── tools/

&#x20;   │   ├── check\_temperature.py

&#x20;   │   ├── get\_data.py

&#x20;   │   ├── maintanance.py

&#x20;   │   ├── manage\_approvals.py

&#x20;   │   ├── predict\_rul.py

&#x20;   │   ├── safe\_stop\_engine.py

&#x20;   │   └── stop\_engine.py

&#x20;   │

&#x20;   └── verification/

&#x20;       └── decision\_verifier.py

```



\## 4. Main Development Components



\### 4.1 Multi-Agent System



Google ADK is used to define and coordinate the Root Agent, Data Agent, and Maintenance Agent.



Each agent has specialized responsibilities and access to relevant tools.



\### 4.2 Persistent Industrial Memory



SQLite provides structured storage for industrial events, decisions, actions, maintenance records, and verification results.



The memory manager handles database operations and retrieves stored information for agent context.



\### 4.3 Temperature Anomaly Monitoring



The temperature monitor applies Z-score analysis to engine temperature readings.



A threshold of 3.0 is configured to flag unusual readings.



\### 4.4 Safety and Approval



The safety monitor evaluates sensitive operations. The approval manager handles approval-related operations before a simulated shutdown can proceed.



\### 4.5 Decision Verification



The decision verifier records the result reported by an action tool and stores the corresponding verification status.



\## 5. Dependencies



The Python dependencies are maintained in:



`src/requirements.txt`



Install them using:



```bash

pip install -r requirements.txt

```



The project also requires a valid Gemini API key configured through the environment file.



\## 6. Dataset



The project uses the NASA CMAPSS aircraft engine degradation dataset.



The submitted source folder includes:

\- `test\_FD001.txt`

\- `RUL\_FD001.txt`



These files provide the engine operating data and corresponding RUL labels used by the application.



\## 7. Database



The SQLite database is located at:



`factory\_agent/memory/industrial\_memory.db`



It stores operational information used by the persistent memory component.



SQLite is included with Python, so a separate database server is not required.



\## 8. Development Notes



\- The project is organized into separate agent, tool, memory, safety, and verification modules.

\- API credentials must be stored in `.env`.

\- The `.env` file must not be committed to the repository.

\- Virtual environments and temporary Python files should be excluded from Git.

\- The database contains application records and is used for the submitted demonstration.






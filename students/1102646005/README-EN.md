# Multi-Agent Ball Mixing Optimization Digital Twin

> One-line summary: An agentic AI system that optimizes ball mixing in a digital twin through specialized agent roles, simulation feedback, experiment memory, safety validation, and human guidance.

- **Student ID**: 1102646005
- **GitHub ID**: @wajeehariaz5
- **Name**: Wajeeha Riaz

## Overview

- **Problem**: Achieving a well-mixed distribution of light, normal, and heavy balls requires more than applying a fixed or random shaking strategy. The system needs to observe the current arrangement, select suitable actions, evaluate simulation results, and improve decisions using previous experiments.

- **Agentic behavior**:
  - **Instruction understanding**: Interprets natural-language requests and extracts simulation settings.
  - **Memory retrieval**: Recalls previous experiments and lessons stored in SQLite.
  - **Observation**: Examines the current simulation state and mixing metrics.
  - **Planning and decision-making**: Selects suitable shaking actions based on observations and available experiment information.
  - **Tool execution**: Uses Python simulation functions to apply shaking actions and observe the resulting distribution.
  - **Safety validation**: Checks candidate states and simulation constraints before evaluation.
  - **Evaluation**: Compares candidate results using the optimization objective and accepts improvements.
  - **Human-in-the-loop feedback**: Allows users to guide optimization with instructions such as "Use 2 shakes" or "Avoid 3 shakes".
  - **Summarization**: Presents optimization outcomes, score changes, and experiment information.

- **Why it is better**:
  - **Compared with random shaking**: Decisions use simulation observations and planning.
  - **Compared with a fixed strategy**: Candidate actions are evaluated using simulation feedback.
  - **Compared with a stateless optimizer**: Persistent experiment memory makes previous lessons available for future runs.
  - **Compared with a fully autonomous optimizer**: Human feedback allows users to influence decisions.

## Architecture

- **LLM / framework**: Google Gemini with Google Agent Development Kit (ADK) integration. Python implements the simulation and optimization logic.
- **Agent design**: Multi-agent, role-specialized workflow.

| Agent / Component | Responsibility |
|---|---|
| Instruction Agent | Understands natural-language instructions and extracts simulation settings |
| Memory | Retrieves previous experiments and stores new experience |
| Observation | Examines simulation states and mixing metrics |
| Planning | Selects the next shaking action |
| Safety | Validates candidate states and simulation constraints |
| Evaluation | Determines whether a candidate improves the objective |
| Human Feedback | Guides or modifies optimization decisions |
| Summarization Agent | Summarizes optimization results |

- **Simulation environment**: A 10 × 10 container with three ball categories:
  - Light balls: ID 1
  - Normal balls: ID 2
  - Heavy balls: ID 3

  These numbers identify ball categories; they are not physical weights in kilograms.

- **Available actions**: The optimizer normally considers 1, 2, and 3 shakes. The manual simulation interface supports up to 4 shakes.
- **Tools / external APIs / MCP servers**:
  - Google Gemini API for LLM integration.
  - Google ADK for agent development.
  - Python simulation functions for executing shaking actions.
  - Flask and Flask-SocketIO for the web interface and real-time communication.
- **Memory / RAG**: SQLite stores experiment history, candidate outcomes, and lessons that can support future planning.
- **Evaluation objective**:

  `Objective = 0.7 × Mixing Score + 0.3 × Spatial Uniformity`

  Spatial uniformity measures how evenly balls are distributed across different container regions.

![System Architecture](docs/images/architecture.png)

## Agentic AI Workflow

The system follows a closed-loop Agentic AI workflow. It observes the Digital Twin, retrieves past lessons from SQLite, plans actions using Gemini, applies safety checks, executes shakes, and evaluates the results. Each experiment is stored in memory to support the next iteration. The process continues until no useful actions remain, and the best accepted result is returned to the user.

![Agentic AI Workflow](docs/images/agentic_workflow.png)

### Application Screenshot

The screenshot shows the main interface of the Multi-Agent Ball Mixing Optimization Digital Twin, where users provide natural-language instructions and monitor the simulation and optimization process.

![Application Screenshot](docs/images/project.png)

*Main interface of the Multi-Agent Ball Mixing Optimization Digital Twin.*

## How to run

### 1. Clone the repository

```bash
git clone https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2.git
cd Agentic_AI-Projects_2026_2
```

### 2. Enter the source directory

```bash
cd students/1102646005/src
```

### 3. Create and activate a virtual environment

```bash
python -m venv .venv
```

Linux / macOS / WSL:

```bash
source .venv/bin/activate
```

Windows:

```bash
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Copy `.env.example` to `.env` and add your own API key.

```bash
cp .env.example .env
```

Configure the required values in `.env`:

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
FLASK_SECRET_KEY=your_secret_key
ADK_SESSION_DB=data/adk_sessions.db
EXA_API_KEY=
```

Never upload your real `.env` file or API keys to GitHub.

### 6. Start the application

```bash
python app.py
```

Open the application locally:

`http://127.0.0.1:5000`

## Environment Variables

| Environment variable | Description |
|---|---|
| `LLM_PROVIDER` | Selects the configured LLM provider |
| `GOOGLE_API_KEY` | Google Gemini API key |
| `GEMINI_MODEL` | Gemini model used by the application |
| `FLASK_SECRET_KEY` | Secret key for Flask sessions |
| `ADK_SESSION_DB` | SQLite database path for ADK sessions |
| `EXA_API_KEY` | Optional Exa API key if the functionality is used |

## Demo

- **Demo video (Google Drive)**: [Watch Demo Video](https://drive.google.com/file/d/1p_ODf5Wf06mlAaJ029-Oo4QGa-OPKwr-/view?usp=drivesdk)
- **Application screenshot**: [View Screenshot](docs/images/project.png)
- **Source code**: [GitHub Repository](https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2)

### Example run (input → output)

**Input:**

`Optimize the mixing of 2 light, 3 normal, and 5 heavy rows.`

**Output:**

The system interprets the requested settings, initializes the digital twin, retrieves relevant experiment memory, observes the ball distribution, plans shaking actions, validates candidate states, and evaluates improvements using the combined objective.

### Application Walkthrough

1. **User Instruction**: Enter a natural-language request describing the desired ball arrangement.
2. **Instruction Understanding**: Extract the required simulation parameters.
3. **Simulation**: Initialize the digital twin with the requested ball arrangement.
4. **Memory Retrieval**: Recall previous experiment lessons and similar runs.
5. **Observation and Planning**: Examine the current state and select a shaking action.
6. **Safety and Evaluation**: Validate and evaluate candidate states before accepting improvements.
7. **Human Feedback**: Guide subsequent optimization decisions.
8. **Summarization**: Display the optimization results and experiment information.

## Results and evaluation

The system evaluates mixing quality using the following measurements:

| Metric | Purpose |
|---|---|
| Mixing Score | Measures the quality of ball mixing |
| Spatial Uniformity | Measures how evenly balls are distributed across container regions |
| Objective Score | Combines mixing score and spatial uniformity |
| Accepted Rounds | Counts candidate improvements accepted by Evaluation |
| Rejected Rounds | Counts candidate results rejected by Evaluation |
| Evaluations | Counts simulation evaluations performed during optimization |

### Experimental Results

Replace the placeholders with actual measurements from completed experiments.

| Metric | Initial Result | Final Result |
|---|---:|---:|
| Mixing Score | Add actual value | Add actual value |
| Spatial Uniformity | Add actual value | Add actual value |
| Objective Score | Add actual value | Add actual value |

- **Memory evaluation**: Previous experiment lessons and similar runs can inform planning decisions.
- **Safety evaluation**: Candidate simulation states are checked against validation constraints.
- **Human feedback evaluation**: User instructions can influence subsequent optimization decisions.
- **Overall evaluation**: The objective is to improve the combined score while maintaining simulation constraints and ball counts.

### Limitations

- Results depend on the initial ball arrangement and simulation conditions.
- Gemini API availability and quota can affect LLM-based functionality.
- SQLite data may not persist across hosting restarts or redeployments unless persistent storage is configured.
- This project demonstrates a simulation-based digital twin; it is not connected to a physical industrial mixing machine.
- Available actions and optimization strategies are limited to the implemented simulation logic.

## Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (features, architecture, build, run, references) | [`docs/`](docs/) |
| Executables | [`execution_files/`](execution_files/) |
| Other files (archives, etc.) | [`others/`](others/) |
| Application screenshots | [`docs/images/`](docs/images/) |

## References

1. Xia, Y., Dittler, D., Jazdi, N., Chen, H., and Weyrich, M. (2024). *LLM Experiments with Simulation: Large Language Model Multi-Agent System for Simulation Model Parametrization in Digital Twins.*

   - [Research Paper (arXiv)](https://arxiv.org/abs/2405.18092)
   - [Original Research Implementation](https://github.com/YuchenXia/LLMDrivenSimulation)
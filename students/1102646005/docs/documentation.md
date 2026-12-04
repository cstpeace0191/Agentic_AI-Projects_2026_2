# Multi-Agent Ball Mixing Optimization Digital Twin

This project demonstrates an agentic AI system that optimizes ball mixing in a digital twin environment.

It combines specialized agent roles, simulation feedback, experiment memory, safety validation, and human guidance to improve optimization decisions.

## The Flow

| Step | What happens | Main component |
|---|---|---|
| 1. Instruction | The user submits a natural-language instruction. | Flask interface / Instruction Agent |
| 2. Memory | Previous experiment records and lessons are retrieved. | Memory |
| 3. Observation | The current ball arrangement and simulation metrics are examined. | Observation |
| 4. Planning | The next shaking action is selected. | Planning |
| 5. Safety | The candidate state is checked against simulation constraints. | Safety |
| 6. Simulation | The selected action is applied to the digital twin. | ContainerBallSimulation |
| 7. Evaluation | The candidate result is checked against the optimization objective. | Evaluation |
| 8. Learning | Experiment outcomes and lessons are stored for future runs. | Memory / SQLite |
| 9. Human Feedback | The user can guide subsequent optimization decisions. | Human Feedback |
| 10. Results | Optimization outcomes are presented to the user. | Summarization |

## Run

Enter the project source directory:

```bash
cd students/1102646005/src
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it.

Linux / macOS / WSL:

```bash
source .venv/bin/activate
```

Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` as a reference. Configure your own Google API key and the required environment variables.

Start the application:

```bash
python app.py
```

Open the application at:

```text
http://127.0.0.1:5000
```

## App Layout

- **Chat Interface:** Accepts natural-language instructions from the user.
- **Simulation Visualization:** Displays the ball arrangement inside the container.
- **Agent Workflow:** Shows the progress of the agent workflow, including memory, observation, planning, safety, and evaluation.
- **Optimization Results:** Displays mixing score, spatial uniformity, objective score, and evaluation results.
- **Memory:** Uses previous experiment records and lessons to support future decisions.
- **Human Feedback:** Allows users to influence subsequent optimization actions.

## Main Source Files

| File | Responsibility |
|---|---|
| `app.py` | Flask application and web interface |
| `agents.py` | Multi-agent workflow and coordination |
| `simulation.py` | Ball-mixing simulation and visualization |
| `services.py` | Language-model service integration |
| `adk_system.py` | Google ADK integration |
| `memory.py` | Experiment memory and SQLite storage |
| `requirements.txt` | Python dependencies |
| `.env.example` | Example environment configuration |

## Simulation Environment

The digital twin uses a 10 × 10 container with three ball categories:

| Ball Category | ID |
|---|---:|
| Light | 1 |
| Normal | 2 |
| Heavy | 3 |

These IDs identify ball categories; they do not represent physical weights in kilograms.

The optimizer normally considers 1, 2, and 3 shakes. The manual simulation interface supports up to 4 shakes.

## Evaluation Objective

The system combines mixing quality and spatial uniformity:

```text
Objective = 0.7 × Mixing Score + 0.3 × Spatial Uniformity
```

Spatial uniformity measures how evenly balls are distributed across different container regions.

## Technology Stack

- Python
- Google Gemini API
- Google Agent Development Kit (ADK)
- Flask
- Flask-SocketIO
- SQLite

## Limitations

- Results depend on the initial simulation arrangement and simulation conditions.
- LLM functionality depends on Gemini API availability and quota.
- SQLite persistence on a hosting platform depends on its storage configuration.
- The project is a simulation-based demonstration and is not connected to physical industrial mixing equipment.

## Research Reference

Xia et al. (2024). *LLM Experiments with Simulation: Large Language Model Multi-Agent System for Simulation Model Parametrization in Digital Twins.*

https://arxiv.org/abs/2405.18092

Research implementation:

https://github.com/YuchenXia/LLMDrivenSimulation
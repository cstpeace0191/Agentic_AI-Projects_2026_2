## Multi-Agent Ball Mixing Optimization Digital Twin

## 1. Overview

The project is a multi-agent ball-mixing optimization system that combines a digital twin simulation, agent-based decision-making, persistent memory, and human feedback.

The system uses specialized components to analyze the ball distribution, select shaking actions, validate candidate states, evaluate results, and improve future decisions using previous experiment information.

## 2. Architecture Diagram

![System Architecture](images/architecture.png)
*Architecture of the Multi-Agent Ball Mixing Optimization Digital Twin.*

## 3. Main Components

### User Interface

The Flask web application provides a chatbot interface and displays the simulation and agent workflow.

### Simulation Layer

The `ContainerBallSimulation` component represents the ball-mixing environment and provides the simulation state and visualization.

### Multi-Agent Layer

The `agents.py` module coordinates specialized agents responsible for observation, planning, action selection, safety validation, evaluation, and summarization.

### LLM and ADK Integration

The `services.py` module provides language-model services. The `adk_system.py` module integrates Google ADK and Gemini for agent-assisted decision-making.

### Memory Layer

The `memory.py` module manages persistent experiment records and learned lessons using SQLite.

## 4. Workflow

1. The user submits a natural-language instruction through the web interface.
2. The observation component examines the current simulation state.
3. The planning and decision-making components select a candidate action.
4. The safety component validates the candidate.
5. The simulation executes the selected action.
6. The evaluation component checks the result against the optimization objective.
7. The memory component stores experiment outcomes and lessons.
8. The summarization component communicates the results to the user.
9. Human feedback can influence subsequent decisions.

## 5. Main Source Files

| File | Responsibility |
|---|---|
| `app.py` | Flask and Socket.IO application interface |
| `agents.py` | Multi-agent workflow and coordination |
| `simulation.py` | Ball-mixing simulation and visualization |
| `services.py` | Language-model service integration |
| `adk_system.py` | Google ADK integration |
| `memory.py` | Persistent experiment memory and SQLite storage |

## 6. Technology Stack

- Python
- Google Gemini
- Google Agent Development Kit (ADK)
- Flask
- Flask-SocketIO
- SQLite
# Multi-Agent Ball Mixing Optimization Digital Twin

> An Agentic AI system that uses multiple agents, simulation tools, persistent memory, and human feedback to optimize ball mixing in a digital twin environment.

- **Student ID**: 1102646005
- **GitHub ID**: @wajeehariaz5
- **Name**: Wajeeha Riaz

## 📌 Overview

- **Problem**: Optimizing the mixing of different types of materials in a simulation environment requires repeated experimentation, evaluation of results, and selection of effective actions. Manual trial-and-error can be inefficient and does not retain knowledge from previous experiments.

- **Agentic behavior**: The system interprets natural-language instructions, observes the digital twin, plans simulation actions, executes candidate shaking operations, evaluates the resulting mixing quality, and repeats the process when further improvement is possible. It also retrieves lessons from previous experiments and accepts human feedback to influence its decisions.

- **Why it is better**: Unlike a plain chatbot, the system is connected to an executable simulation environment. It can take actions, observe their effects, evaluate outcomes, learn from previous experiments through persistent memory, and reject unsafe or ineffective actions rather than simply generating recommendations.

## 🏗️ Architecture

- **LLM / framework**: Google Gemini with Google Agent Development Kit (ADK), with a local fallback mechanism.
- **Agent design**: Multi-agent architecture:
  - **Instruction Agent**: Interprets user instructions and feedback.
  - **Memory Agent**: Retrieves relevant previous experiments and stored lessons.
  - **Observation Agent**: Analyzes the current simulation state and mixing metrics.
  - **Planning Agent**: Selects candidate shaking actions based on the current state and available experience.
  - **Safety Agent**: Validates simulation states, action constraints, and data integrity.
  - **Evaluation Agent**: Compares candidate results with the current accepted state.
  - **Summarization Agent**: Presents experiment results and progress to the user.
- **Tools / external APIs / MCP servers**: Python-based digital twin simulation, NumPy, Flask, Flask-SocketIO, and Google Gemini through Google ADK. No MCP server is required.
- **Memory / RAG**: SQLite-based persistent experiment memory stores previous runs and lessons that can be retrieved to support future planning.

See [System Architecture](docs/architecture.md) for the architecture and agent workflow.

## ⚙️ How to run

```bash
cd src

python -m venv .venv

source .venv/bin/activate
# Windows: .venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Add your Google API key to .env

python app.py
```

Open the local address shown in the terminal, normally:

`http://127.0.0.1:5000`

### Environment variables

| Environment variable | Description |
|---|---|
| `LLM_PROVIDER` | Selects the LLM provider |
| `GOOGLE_API_KEY` | Google Gemini API key |
| `GEMINI_MODEL` | Gemini model name |
| `FLASK_SECRET_KEY` | Flask application secret key |
| `ADK_SESSION_DB` | SQLite database path for ADK sessions |
| `EXA_API_KEY` | Optional Exa API key; not required for the main workflow |

**Security:** Store actual API keys and secret values only in `.env`. Never commit `.env` to GitHub. Use `.env.example` as the configuration template.

## 🎬 Demo

- **Demo video**: Not available.
- **Example run (input → output)**:

  - **Input**: Optimize the mixing of 2 light, 4 normal, and 4 heavy balls.
  - **Process**: The agents observe the initial arrangement, retrieve relevant experiment lessons, plan shaking actions, execute them in the digital twin, validate the resulting state, and evaluate whether the mixing objective improves.
  - **Output**: The interface displays the updated ball arrangement, mixing metrics, accepted or rejected actions, and experiment summary.

## 📊 Results and evaluation

The system was evaluated through simulation experiments covering:

- **Mixing optimization**: Evaluated neighbor diversity and spatial uniformity using a combined objective:

  `Objective = 0.7 × Mixing Score + 0.3 × Spatial Uniformity`

- **Safety validation**: Tested invalid simulation values, incorrect matrix dimensions, invalid ball counts, and other invalid states. Unsafe candidate states were rejected.
- **Evaluation**: Compared candidate simulation outcomes with the current accepted state. Candidates that did not improve the objective were rejected.
- **Persistent memory**: Tested retrieval of previous experiments and lessons to support planning decisions in subsequent runs.
- **Human-in-the-loop control**: Tested operator feedback to influence or override the agent's preferred action, while retaining safety and evaluation
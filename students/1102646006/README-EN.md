V# Project Title

> One-line summary: describe in one sentence what this agent does.

- **Student ID**: 1102646006
- **GitHub ID**: @your-github-id
- **Name**: (optional)

## 📌 Overview

- **Problem**: What problem does it solve?
- **Agentic behavior**: Which parts does the agent plan, decide or use tools for on its own?
- **Why it is better**: How does it improve on a plain chatbot or a rule-based approach?

## 🏗️ Architecture

- LLM / framework: (e.g. Claude API, LangGraph, Google ADK, OpenAI Agents SDK ...)
- Agent design: (single / multi-agent, the role of each agent)
- Tools / external APIs / MCP servers:
- Memory / RAG:

![architecture](docs/architecture.png)

## ⚙️ How to run

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # put your API key in .env (never commit .env)
python main.py
```

| Environment variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | example |

## 🎬 Demo

- Demo video: (YouTube / Google Drive link)
- Example run (input → output):

## 📊 Results and evaluation

- How you evaluated it, the results, and limitations

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation (features, architecture, build and run, references) | [`docs/`](docs/) |
| Executables | [`execution_files/`](execution_files/) |
| Other files (archives, etc.) | [`others/`](others/) |

## 📚 References

-

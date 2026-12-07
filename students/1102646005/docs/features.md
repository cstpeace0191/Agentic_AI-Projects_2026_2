# Project Features

## 1. Multi-Agent Workflow
The system uses multiple specialized agents to coordinate the ball-mixing optimization process.

## 2. Natural Language Instructions
Users can provide mixing instructions through a chatbot interface.

## 3. Digital Twin Simulation
The application simulates a container holding light, normal, and heavy balls and visualizes their distribution.

## 4. Observation and Planning
Agents observe the current simulation state, evaluate mixing conditions, and select actions.

## 5. Gemini and Google ADK Integration
The system integrates Google Gemini and Google Agent Development Kit (ADK) to support agent-based decision-making.

## 6. Persistent Memory
The system stores previous experiments and learned lessons in an SQLite database to support future optimization decisions.

## 7. Safety and Evaluation
Candidate actions are validated before acceptance. The evaluation process checks whether an action improves the optimization objective.

## 8. Human Feedback
Users can provide feedback during optimization to influence subsequent agent decisions.

## 9. Performance Metrics
The system evaluates mixing quality using mixing score, coefficient of variation, spatial uniformity, and a combined objective score.

# Multi-Agent Ball Mixing Optimization Digital Twin

## Project Overview

This project implements a multi-agent system for ball-mixing optimization in a digital twin simulation environment. It builds upon research on LLM-based multi-agent systems for simulation model parametrization in digital twins.

The application combines a Flask web interface, Google Gemini, Google ADK, simulation-based optimization, persistent experiment memory, safety validation, evaluation, and human feedback.

## Main Features

- Multi-agent workflow for observation, planning, decision-making, and summarization.
- Natural language interaction through a chatbot interface.
- Digital twin simulation of light, normal, and heavy balls.
- Google Gemini and Google ADK integration.
- Persistent experiment memory using SQLite.
- Safety validation and evaluation of candidate actions.
- Human feedback during optimization.
- Mixing quality and spatial uniformity metrics.

## Technologies

Python, Flask, Flask-SocketIO, Google Gemini, Google ADK, NumPy, Matplotlib, and SQLite.

## Project Structure

- `src/` - Application source code and simulation.
- `docs/` - Project documentation.
- `presentation/` - Final presentation files.

## Documentation

- [Features](docs/features.md)
- [System Architecture](docs/architecture.md)
- [Build and Environment Setup](docs/build.md)
- [Running the Project](docs/run.md)
- [References](docs/references.md)

## Setup

See [Running the Project](docs/run.md) for installation, configuration, and execution instructions.

## Research Reference

Xia et al. (2024), *LLM Experiments with Simulation: Large Language Model Multi-Agent System for Simulation Model Parametrization in Digital Twins.*

https://arxiv.org/abs/2405.18092

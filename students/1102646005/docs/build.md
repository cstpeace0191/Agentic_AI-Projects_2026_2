# Build and Environment Setup

## 1. Development Environment
The project is developed using Python and Flask, with a web-based interface powered by Flask-SocketIO.

## 2. Dependencies
Project dependencies are listed in src/requirements.txt.

Main technologies include:
- Python
- Flask
- Flask-SocketIO
- NumPy
- Matplotlib
- Google Gemini API
- Google Agent Development Kit (ADK)
- SQLite
- Python dotenv

## 3. Environment Configuration
The src/.env.example file provides the environment variable template.

Required configuration:
- GOOGLE_API_KEY: Google Gemini API key.
- GEMINI_MODEL: Gemini model identifier.
- FLASK_SECRET_KEY: Flask application secret key.
- ADK_SESSION_DB: ADK session database path.

An optional EXA_API_KEY can be configured for search functionality.

## 4. Installation
Install the dependencies from the src directory:

    pip install -r requirements.txt

## 5. Database
The experiment memory database is stored at src/data/mixing_memory.db.
The ADK session database is generated automatically when required.

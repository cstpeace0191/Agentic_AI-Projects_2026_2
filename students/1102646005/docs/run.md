# Running the Project

## Requirements
- Python 3.10 or newer
- pip
- Google Gemini API key

## Setup
Open a terminal in the src directory:

    cd src
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Environment Configuration
Copy the example environment file:

    cp .env.example .env

Add your Google Gemini API key to the .env file.
Never upload the actual .env file to GitHub.

## Start the Application

    python app.py

Open this address in your browser:

http://127.0.0.1:5000

## Persistent Data
Experiment memory is stored in data/mixing_memory.db.
The ADK session database is generated automatically when required.

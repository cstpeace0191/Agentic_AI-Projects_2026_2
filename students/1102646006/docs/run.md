# Run the Project

These instructions assume Windows PowerShell and that the project is located at:

`students\1102646006`

## 1. Open the project source folder

From the class repository root:

```powershell
cd .\students\1102646006\src
```

## 2. Create and activate a virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the appropriate execution-policy setting for your machine or activate the environment from a supported terminal. Do not use a virtual environment from a different project folder by mistake.

## 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Configure the API key

Use `.env.example` as a template and create a local `.env` file in `src`. Configure:

```env
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=YOUR_GOOGLE_API_KEY
```

Replace the placeholder with your own key. Never commit the real key to GitHub.

## 5. Start ADK Web

Run this command while the terminal's current directory is `src`:

```powershell
adk web
```

Open the local development UI:

`http://127.0.0.1:8000/dev-ui`

## 6. Try example prompts

- `Show me the latest sensor data for engine 5.`
- `What is the remaining useful life of engine 5?`
- `Check the temperature condition of engine 5.`
- `Suggest a maintenance plan for engine 5.`
- `Show pending shutdown approvals.`

For shutdown testing, first create a request and use the actual approval request ID returned by the application. Approval and simulated execution are separate steps.

## Troubleshooting

- **Missing API key:** check that `.env` is in the expected `src` directory and contains a valid key.
- **Command not found (`adk`):** confirm the virtual environment is active and `pip install -r requirements.txt` completed.
- **Dataset file not found:** confirm both `data/test_FD001.txt` and `data/RUL_FD001.txt` are inside `factory_agent/data/`.
- **Wrong Python environment:** check that the activated `.venv` belongs to this project's `src` directory.
- **Port already in use:** stop the existing process using port 8000 or choose an available port using the options supported by your installed ADK version.

## Stop the local server

Use `Ctrl+C` in the PowerShell window running `adk web`.

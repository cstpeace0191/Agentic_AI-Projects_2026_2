\# Run Instructions



\## 1. Prerequisites



Before running the application, make sure the following are available:



\- Python 3.10 or later, compatible with the installed Google ADK version

\- Google ADK

\- A valid Gemini API key

\- Visual Studio Code or another terminal environment



\## 2. Open the Project



Open the submitted `src` directory in Visual Studio Code or navigate to it using PowerShell:



```powershell

cd src

```



\## 3. Create a Virtual Environment



```powershell

python -m venv .venv

```



Activate it on Windows:



```powershell

.venv\\Scripts\\Activate.ps1

```



If PowerShell blocks activation, use Command Prompt or run the application using the virtual environment's Python executable directly.



\## 4. Install Dependencies



```powershell

pip install -r requirements.txt

```



\## 5. Configure the Gemini API Key



Copy `.env.example` to `.env`:



```powershell

Copy-Item .env.example .env

```



Open `.env` and configure the required variables:



```env

GOOGLE\_GENAI\_USE\_VERTEXAI=FALSE

GOOGLE\_API\_KEY=your-api-key-here

```



Replace the placeholder with a valid Gemini API key.



\*\*Important:\*\* Keep `.env` private. Never upload it to GitHub.



\## 6. Start the Application



From the `src` directory, run:



```powershell

adk web

```



The Google ADK development server should start locally.



Open the following address in your browser:



```text

http://127.0.0.1:8000/dev-ui

```



\## 7. Example User Requests



\### Equipment Information



```text

Show me the current condition and remaining useful life of engine 5.

```



\### Maintenance Planning



```text

Create a maintenance plan for the engines based on their RUL values.

```



\### Temperature Monitoring



```text

Check the temperature condition of engine 5.

```



\### Shutdown Request



```text

Request shutdown of engine 5.

```



The system applies its safety workflow and requests approval when required.



\### Historical Information



```text

Show the previous operational events and action records for engine 5.

```



\## 8. Expected Application Behavior



Depending on the request, the system can:



\- Retrieve engine information and RUL values.

\- Recommend maintenance actions.

\- Check temperature readings for anomalies.

\- Retrieve previously stored industrial events.

\- Require human approval for sensitive shutdown operations.

\- Record and verify software tool execution results.



\## 9. Troubleshooting



\### ADK Command Not Found



Make sure the virtual environment is activated and Google ADK is installed:



```powershell

pip install -r requirements.txt

```



\### Gemini API Authentication Error



Check that the API key in `.env` is valid and that the environment variable names are correct.



\### Missing Dependencies



Run:



```powershell

pip install -r requirements.txt

```



\### Local Server Not Opening



Check the terminal output for startup errors and confirm that the ADK server is running.



\## 10. Safety Notice



This project is an industrial automation simulation. Engine shutdown operations are simulated and do not control physical equipment. Approval and verification mechanisms operate at the software level.






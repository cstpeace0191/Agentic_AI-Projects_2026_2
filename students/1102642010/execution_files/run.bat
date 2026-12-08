@echo off
rem LitePersonal launcher for Windows 10/11 (needs Python 3.10+ on PATH).
rem First run: creates src\.venv, installs the dependencies and copies .env.example to .env.
rem With no API key in src\.env it runs on the offline mock model; add GOOGLE_API_KEY for Gemini.
rem   run.bat                      start the web app at http://localhost:8000
rem   run.bat evaluate --cases 2   any other command: evaluate, report, check, chat, serve
setlocal
cd /d "%~dp0..\src" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Creating src\.venv and installing dependencies...
  python -m venv .venv || exit /b 1
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
)
if not exist ".env" copy ".env.example" ".env" >nul
".venv\Scripts\python.exe" main.py %*

@echo off
cd /d "%~dp0..\src"
python --version
if exist ".venv\Scripts\adk.exe" (echo ADK installed.) else (echo ADK not installed.)
if exist ".env" (echo .env found.) else (echo .env missing.)
pause

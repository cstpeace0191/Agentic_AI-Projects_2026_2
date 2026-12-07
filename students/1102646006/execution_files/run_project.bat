@echo off
cd /d "%~dp0..\src"
if not exist ".venv\Scripts\adk.exe" (
 echo Run setup.bat first.
 pause
 exit /b 1
)
if not exist ".env" (
 echo Copy .env.example to .env and add your Google API key.
 pause
 exit /b 1
)
call .venv\Scripts\activate.bat
adk web
pause

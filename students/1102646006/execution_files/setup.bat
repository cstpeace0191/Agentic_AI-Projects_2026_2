@echo off
cd /d "%~dp0..\src"
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo Setup complete.
pause

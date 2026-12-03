@echo off
chcp 65001 >nul
title A B C compare (short training check)
cd /d "%~dp0..\src"
call "%~dp0setup.bat" || (pause & exit /b 1)
call "%~dp0key.bat"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
if not exist playbooks_quick.db (echo Run train_quick.bat first. & pause & exit /b 1)
set PLAYBOOK_DB=playbooks_quick.db
set PORT=8766
"%VENV%\Scripts\python.exe" -W ignore app.py %*
if not defined NO_PAUSE pause

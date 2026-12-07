@echo off
chcp 65001 >nul
title Train playbooks
cd /d "%~dp0..\src"
call "%~dp0setup.bat" || (pause & exit /b 1)
call "%~dp0key.bat"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
"%VENV%\Scripts\python.exe" -W ignore train.py %*
if not defined NO_PAUSE pause

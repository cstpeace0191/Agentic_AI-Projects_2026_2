@echo off
rem If there is no API key yet, makes src\.env and opens it in Notepad.
if not "%GOOGLE_API_KEY%"=="" exit /b 0
if exist .env exit /b 0
if defined NO_PAUSE exit /b 0
copy .env.example .env >nul
echo.
echo No API key yet. Notepad opens src\.env now.
echo   1. Paste your Gemini API key right after GOOGLE_API_KEY=
echo   2. Save and close Notepad.
echo   3. Come back here and press any key.
echo.
start "" notepad .env
pause >nul
exit /b 0

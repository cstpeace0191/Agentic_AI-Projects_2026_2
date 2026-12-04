@echo off
rem Installs the packages the first time. Needs Python 3.12 or newer.
rem They go to a short folder because long paths make the installation fail on Windows.
set "VENV=%LOCALAPPDATA%\ace1002686001"
cd /d "%~dp0..\src"
if exist "%VENV%\ready.txt" exit /b 0
echo First run: installing packages. This takes a few minutes.
if exist "%VENV%" rmdir /s /q "%VENV%"
py -3 -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && (py -3 -m venv "%VENV%" & goto install)
python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && (python -m venv "%VENV%" & goto install)
where uv >nul 2>nul && (uv venv --seed --python 3.12 "%VENV%" & goto install)
echo Python 3.12 or newer was not found. Install it from https://www.python.org/downloads/
exit /b 1
:install
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || (echo Installation failed. & exit /b 1)
echo ok> "%VENV%\ready.txt"
exit /b 0

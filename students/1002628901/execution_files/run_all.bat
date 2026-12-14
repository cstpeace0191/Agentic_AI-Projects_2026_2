@echo off
rem Reproduce every check and experiment of this project (Windows 10/11).
rem Usage:  run_all.bat [work folder]        default work folder: %USERPROFILE%\romancer_work
rem Needs:  Git for Windows, Python 3.12 or newer (python.org, "Add python.exe to PATH"), internet access.
setlocal enabledelayedexpansion
set "HERE=%~dp0"
pushd "%HERE%..\src" || goto :fail
set "SRC=%CD%"
popd
set "WORK=%~1"
if "%WORK%"=="" set "WORK=%USERPROFILE%\romancer_work"
set COMMIT=8c939e2
if not exist "%WORK%" mkdir "%WORK%"
cd /d "%WORK%" || goto :fail

echo [1/5] Get RAND ROMANCER at commit %COMMIT% (original copy)
if not exist original git clone -q -c core.autocrlf=false https://github.com/RANDCorporation/ROMANCER.git original || goto :fail
git -C original checkout -q %COMMIT% || goto :fail

echo [2/5] Make the fixed copy and apply romancer_fixes.patch
if exist fixed rmdir /s /q fixed
git clone -q -c core.autocrlf=false original fixed || goto :fail
git -C fixed checkout -q %COMMIT% || goto :fail
rem apply_fixes.py makes the same edits as romancer_fixes.patch and does not mind Windows line endings
python "%SRC%\apply_fixes.py" fixed || goto :fail

echo [3/5] Python environment
if not exist venv python -m venv venv || goto :fail
set "VPY=%WORK%\venv\Scripts\python.exe"
"%VPY%" -m pip install -q --upgrade pip
"%VPY%" -m pip install -q -r "%SRC%\requirements.txt" || goto :fail

if not exist results mkdir results
echo [4/5] Defect checks (original vs fixed)
"%VPY%" "%SRC%\defect_checks.py" original > results\checks_original.txt 2>&1
"%VPY%" "%SRC%\defect_checks.py" fixed > results\checks_fixed.txt 2>&1 || goto :fail
type results\checks_original.txt
type results\checks_fixed.txt

echo [5/5] Experiments (one simulated day each)
for %%S in (standard misperceive_blue stress_bias) do (
  for %%V in (original fixed) do (
    echo   %%V / %%S
    "%VPY%" "%SRC%\exp_runner.py" %%V %%S results\%%V_%%S.json > nul || goto :fail
  )
  for %%T in (0.25 0.3) do (
    echo   fixed / %%S / Blue theta %%T
    "%VPY%" "%SRC%\exp_runner.py" fixed %%S results\fixed_%%S_theta%%T.json blue_response_threshhold=%%T > nul || goto :fail
  )
)
"%VPY%" "%SRC%\summarize.py" results
echo Done. Results: %WORK%\results  (summary.md, *.json, *_log.txt, *_plots\)
pause
exit /b 0

:fail
echo.
echo Something went wrong. See the message above. More help: docs\run.md
pause
exit /b 1

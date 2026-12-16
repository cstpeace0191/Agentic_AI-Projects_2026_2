# Windows PowerShell version of run_all.sh. Run from the student folder:
#   powershell -ExecutionPolicy Bypass -File execution_files\run_all.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\src")

python -m pytest -q
if (-not (Test-Path data\bfcl\BFCL_v3_simple.json) -and -not (Test-Path data\bfcl_subset\BFCL_v3_simple.json)) { python -m gst.fetch_bfcl --out data/bfcl }
python -m gst.run_eval --backend mock-gold --n 40 --rpm 0 --out results_mock
python -m gst.report --results results_mock | Out-Null
python -m gst.run_eval --backend adk --n 5 --subset-file data/subset_pilot.json --out results_pilot
python -m gst.report --results results_pilot
$ok = Read-Host "Pilot OK? Run the full experiment (about 1400 model calls)? [y/N]"
if ($ok -ne "y") { exit 0 }
python -m gst.run_eval --backend adk --n 40 --out results
python -m gst.report --results results

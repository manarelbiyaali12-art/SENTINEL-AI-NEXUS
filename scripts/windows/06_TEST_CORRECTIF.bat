@echo off
setlocal
cd /d "%~dp0..\.."
set "PY=.venv_sentinel\Scripts\python.exe"
if not exist "%PY%" (
  echo Lancer d'abord 01_LANCER.bat pour installer les dependances.
  pause
  exit /b 1
)
"%PY%" -X utf8 -m pytest tests/test_v7_functionality.py -q
pause

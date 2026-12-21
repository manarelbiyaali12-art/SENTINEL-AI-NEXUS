@echo off
cd /d "%~dp0..\.."
if not exist ".venv_sentinel\Scripts\python.exe" (echo Lancez 01_LANCER.bat une premiere fois & pause & exit /b 1)
".venv_sentinel\Scripts\python.exe" -m scripts.launch --banking --https
if errorlevel 1 pause

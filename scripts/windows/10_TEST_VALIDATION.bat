@echo off
setlocal
cd /d "%~dp0..\.."
if not exist ".venv_sentinel\Scripts\python.exe" (
 echo Lancer d'abord 01_LANCER.bat
 pause
 exit /b 1
)
".venv_sentinel\Scripts\python.exe" -X utf8 -m unittest ml.training.smoke_v7 ml.training.smoke_v8 scripts.test_docker_migration -v
if errorlevel 1 (
 echo Tests en echec
 pause
 exit /b 1
)
echo Tests locaux termines. Le test Docker/PostgreSQL reel exige le lancement 07.
pause

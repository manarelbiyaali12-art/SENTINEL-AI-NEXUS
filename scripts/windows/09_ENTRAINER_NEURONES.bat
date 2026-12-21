@echo off
setlocal
cd /d "%~dp0..\.."
if not exist "ml\datasets\creditcard.csv" (
 echo Placer le CSV ULB original dans ml\datasets\creditcard.csv
 pause
 exit /b 1
)
if not exist ".venv_sentinel\Scripts\python.exe" (
 echo Lancer 01_LANCER.bat une fois pour installer les dependances.
 pause
 exit /b 1
)
if exist "models\neural_v8.json" (
 set "CANDIDATE=models\neural_candidate_%RANDOM%_%RANDOM%.json"
 goto candidate
)
".venv_sentinel\Scripts\python.exe" -X utf8 -m ml.training.train_neural_v8
if errorlevel 1 (
 echo Echec : aucun modele officiel modifie.
 pause
 exit /b 1
)
echo Entrainement termine. Relancer le serveur ou reconstruire Docker avec 07_DOCKER_LANCER.bat.
pause

exit /b 0
:candidate
".venv_sentinel\Scripts\python.exe" -X utf8 -m ml.training.train_neural_v8 --out "%CANDIDATE%"
if errorlevel 1 (
 echo Echec de l entrainement.
 pause
 exit /b 1
)
echo Candidat enregistre dans %CANDIDATE%. Les modeles actifs sont conserves.
pause

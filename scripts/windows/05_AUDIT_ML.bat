@echo off
setlocal
cd /d "%~dp0..\.."
set "PY=.venv_sentinel\Scripts\python.exe"
if not exist "%PY%" (
  echo Lancer d'abord 01_LANCER.bat pour installer les dependances.
  pause
  exit /b 1
)
"%PY%" -X utf8 -m ml.training.audit_scores_v7 || goto fail
"%PY%" -X utf8 -m ml.training.smoke_v7 || goto fail
if not exist "ml\datasets\creditcard.csv" (
  echo Audit des scores termine. Pour le reentrainement complet, placer creditcard.csv dans ml\datasets.
  pause
  exit /b 0
)
"%PY%" -X utf8 -m ml.training.audit_drift_v7 || goto fail
echo Audit termine. Consulter reports\audit_drift_v7.json.
pause
exit /b 0
:fail
echo Echec. Consulter les erreurs affichees.
pause
exit /b 1

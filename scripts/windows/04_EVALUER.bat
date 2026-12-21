@echo off
setlocal
cd /d "%~dp0..\.."
set "SENTINEL_ENV=banking"
set "DATABASE_URL=sqlite:///sentinel_banking.db"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PY=.venv_sentinel\Scripts\python.exe"
if not exist ".venv_sentinel\ready" (
  python -c "import sys,platform;sys.exit(0 if sys.version_info[:2]==(3,13) and platform.machine().upper()=='AMD64' else 1)" || goto version
  python -m venv .venv_sentinel || goto fail
  if exist "packages" (
    "%PY%" -m pip install --no-compile --no-index --find-links packages --require-hashes -r windows.lock || goto fail
  ) else (
    "%PY%" -m pip install --no-compile --require-hashes -r windows.lock || goto fail
  )
  "%PY%" -m pip check || goto fail
  echo OK > ".venv_sentinel\ready"
)
set "SOURCE=%~1"
if not defined SOURCE set "SOURCE=%USERPROFILE%\Downloads\PROJETAI\archive.zip"
if not exist "%SOURCE%" (
  echo Glissez le fichier archive.zip ou creditcard.csv sur 04_EVALUER.bat.
  pause
  exit /b 1
)
"%PY%" -X utf8 evaluation.py "%SOURCE%"
if errorlevel 1 goto fail
pause
exit /b 0
:version
echo Python 3.13 Windows x64 requis.
:fail
echo Echec. Consultez le message ci-dessus.
pause
exit /b 1

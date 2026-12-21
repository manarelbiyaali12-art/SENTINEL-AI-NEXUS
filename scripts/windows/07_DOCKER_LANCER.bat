@echo off
setlocal
cd /d "%~dp0..\.."
set "PY=.venv_sentinel\Scripts\python.exe"
if not exist "%PY%" (
  echo Lancer et arreter 01_LANCER.bat une fois avant cette migration.
  pause
  exit /b 1
)
docker info >nul 2>&1 || goto docker_error
docker compose version >nul 2>&1 || goto docker_error
"%PY%" -X utf8 -m scripts.docker_prepare || goto fail
set "DC=docker compose -p sentinel-nexus-v9 --env-file .env.sentinel-docker -f compose.local.yml"
%DC% up -d --wait --wait-timeout 180 db || goto fail
%DC% build sentinel || goto fail
%DC% stop sentinel || goto fail
%DC% run --rm --no-deps migration || goto fail
%DC% up -d --wait --wait-timeout 240 sentinel pgadmin || goto fail
%DC% ps
echo.
echo Sentinel : http://127.0.0.1:8002/login
echo pgAdmin  : http://127.0.0.1:5052
echo Email pgAdmin : admin@sentinel.example.com
echo Mot de passe pgAdmin : consulter PGADMIN_PASSWORD dans .env.sentinel-docker en prive.
echo Utiliser le compte Sentinel et le MFA existants.
start "" "http://127.0.0.1:8002/login"
pause
exit /b 0
:docker_error
echo Docker Desktop doit etre demarre avec les conteneurs Linux.
:fail
echo Echec. Ne pas supprimer la base SQLite, la cle MFA ou les volumes.
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0..\.."
docker compose -p sentinel-nexus-v9 --env-file .env.sentinel-docker -f compose.local.yml stop
echo Volumes PostgreSQL et pgAdmin conserves. StageFlow non modifie.
pause

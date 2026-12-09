@echo off
chcp 65001 >nul
title Atlas des ecoles
echo.
echo  Atlas des ecoles - lancement
echo  ----------------------------
docker info >nul 2>&1
if errorlevel 1 (
  echo  Docker ne repond pas. Ouvre Docker Desktop, attends qu'il soit pret, puis relance ce fichier.
  pause
  exit /b 1
)
docker image inspect ecoles-api:1.2 >nul 2>&1
if errorlevel 1 (
  echo  Chargement de l'image (une seule fois, 1 a 2 minutes)...
  docker load -i "%~dp0atlas-ecoles-1.2.tar.gz"
)
docker rm -f atlas-ecoles >nul 2>&1
rem Cle d'API generee au hasard : elle reste sur cette machine
set CLE=%RANDOM%%RANDOM%%RANDOM%%RANDOM%
docker run -d --name atlas-ecoles -p 8002:8000 -e API_KEY=%CLE% ecoles-api:1.2 >nul
if errorlevel 1 (
  echo  Le lancement a echoue. Le port 8002 est peut-etre deja utilise.
  pause
  exit /b 1
)
echo  Demarrage de l'application...
timeout /t 8 /nobreak >nul
start http://localhost:8002
echo.
echo  Application ouverte : http://localhost:8002
echo  Pour l'arreter : docker rm -f atlas-ecoles
echo.
pause

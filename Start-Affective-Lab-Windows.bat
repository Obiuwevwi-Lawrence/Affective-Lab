@echo off
rem Double-click this file to set up and start Affective Lab.
title Affective Lab
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js is not installed.
  echo Please install the LTS version from nodejs.org, then double-click this file again.
  start "" "https://nodejs.org/en/download"
  echo.
  pause
  exit /b 1
)
node "scripts\launch.js" %*
echo.
pause

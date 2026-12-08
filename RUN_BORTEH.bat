@echo off
setlocal
cd /d "%~dp0"
title Borteh_001 Desktop Suite
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or later was not found.
  echo Install Python from https://www.python.org/downloads/windows/ and enable the Python Launcher.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo [1/3] Creating the local environment...
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
echo [2/3] Checking desktop dependencies...
.venv\Scripts\python.exe -c "import webview" >nul 2>nul
if errorlevel 1 (
  echo Installing pywebview for first-time use. Internet is required for this step.
  set PIP_NO_CACHE_DIR=1
  set PIP_DISABLE_PIP_VERSION_CHECK=1
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
echo [3/3] Starting Borteh_001 in its own desktop window...
.venv\Scripts\python.exe main.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Borteh_001 could not start. Review the error above.
pause
exit /b 1

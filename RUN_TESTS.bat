@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or later and the Python Launcher are required.
  pause
  exit /b 1
)
py -3 -m unittest discover -s tests -v
if errorlevel 1 (
  echo Tests failed.
  pause
  exit /b 1
)
echo.
echo All automated tests passed.
pause

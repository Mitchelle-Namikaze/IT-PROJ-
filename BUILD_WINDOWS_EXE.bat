@echo off
setlocal
cd /d "%~dp0"
title Build Borteh_001 Desktop 4.0.0
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or later and the Python Launcher are required.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto failed
set PIP_DISABLE_PIP_VERSION_CHECK=1
.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt pyinstaller
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onedir --name Borteh_001 --icon "assets\borteh.ico" --add-data "frontend;frontend" --add-data "assets;assets" --add-data "imports;imports" --collect-all webview --collect-all bottle --collect-all proxy_tools --collect-all clr_loader --hidden-import pythonnet --hidden-import webview.platforms.winforms --hidden-import webview.platforms.edgechromium main.py
if errorlevel 1 goto failed
echo.
echo BUILD COMPLETE.
echo Executable: dist\Borteh_001\Borteh_001.exe
echo Share the entire dist\Borteh_001 folder.
pause
exit /b 0
:failed
echo.
echo Build failed. Review the error above.
pause
exit /b 1

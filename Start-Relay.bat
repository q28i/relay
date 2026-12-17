@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ===================================================
echo   Relay - One-Click Source Setup ^& Launcher
echo ===================================================

set "PY_CMD="
for /f "delims=" %%P in ('where python 2^>nul') do (
    echo "%%P" | findstr /i "WindowsApps" >nul
    if errorlevel 1 (
        "%%P" -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1
        if not errorlevel 1 (
            set "PY_CMD=%%P"
            goto :found_python
        )
    )
)

:found_python
if "%PY_CMD%"=="" (
    echo [ERROR] Python 3.10+ was not found on PATH (Microsoft Store aliases are ignored).
    echo Please install Python 3.11+ from https://www.python.org/downloads/windows/ and check "Add Python to PATH".
    pause
    exit /b 1
)

echo Using Python: %PY_CMD%

if not exist ".venv\Scripts\python.exe" (
    echo Creating local virtual environment in .venv...
    "%PY_CMD%" -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv.
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies from requirements.txt.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -m pip check
if errorlevel 1 (
    echo [WARNING] pip check reported dependency warnings.
)

".venv\Scripts\python.exe" -c "import whatsapp_engine; from backend.app import app; print('[OK] Import smoke test passed')"
if errorlevel 1 (
    echo [ERROR] Import smoke test failed.
    pause
    exit /b 1
)

echo Launching Relay...
".venv\Scripts\python.exe" relay_launcher.py

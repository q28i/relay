@echo off
setlocal
echo ===================================================
echo   Relay - One-Click Windows Source Setup
echo ===================================================
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH. Install Python 3.11+.
    exit /b 1
)
if not exist ".venv" (
    echo Creating virtual environment in .venv...
    python -m venv .venv
    if errorlevel 1 exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    exit /b 1
)
pip check
python -c "import whatsapp_engine; from backend.app import app; print('[OK] Import smoke test passed')"
if errorlevel 1 (
    echo [ERROR] Import smoke test failed.
    exit /b 1
)
echo [SUCCESS] Setup complete. Run run_relay.bat to start Relay.

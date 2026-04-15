@echo off
echo.
echo  ========================================
echo   Email Digest Bot - Windows Setup
echo  ========================================
echo.

cd /d "%~dp0"

if not exist venv (
    echo [1/3] Creating Python virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create venv. Make sure Python is installed and in PATH.
        echo         Download Python: https://www.python.org/downloads/
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created
) else (
    echo [1/3] Reusing existing virtual environment
)

echo.
echo [2/3] Installing dependencies...
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies. Check your internet connection.
    pause
    exit /b 1
)
echo [OK] Dependencies installed

echo.
echo [3/3] Creating config file...
if not exist config.json (
    copy config_example.json config.json >nul
    echo [OK] config.json created from template. Please edit it with your info.
) else (
    echo [SKIP] config.json already exists
)

echo.
echo  ========================================
echo   Setup Complete!
echo  ========================================
echo.
echo  Next steps:
echo  1. Download Gmail OAuth2 credentials.json into this folder
echo  2. Edit config.json with your email credentials and notification email
echo  3. Run run.bat for an interactive digest
echo.
pause

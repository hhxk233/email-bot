@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist data mkdir data

if not exist venv\Scripts\python.exe (
    echo [%date% %time%] Missing virtual environment. Run install.bat first. >> data\scheduled_log.txt
    exit /b 1
)

set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PATH=%APPDATA%\npm;%PATH%

echo [%date% %time%] Starting scheduled run... >> data\scheduled_log.txt
venv\Scripts\python.exe main.py --auto %* >> data\scheduled_log.txt 2>&1
set EXIT_CODE=%errorlevel%
echo [%date% %time%] Finished (exit code: %EXIT_CODE%). >> data\scheduled_log.txt
exit /b %EXIT_CODE%

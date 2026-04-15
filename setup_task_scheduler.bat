@echo off
REM ============================================================
REM  Setup Windows Task Scheduler for Email Digest Bot
REM  Creates TWO daily tasks + ONE test task (runs in 1 minute)
REM  Run this file as Administrator!
REM ============================================================

echo.
echo  Email Digest Bot - Task Scheduler Setup
echo  ========================================
echo.

set SCRIPT_DIR=%~dp0

REM Delete old tasks if they exist
schtasks /delete /tn "EmailDigestBot" /f >nul 2>&1
schtasks /delete /tn "EmailDigestBot_Morning" /f >nul 2>&1
schtasks /delete /tn "EmailDigestBot_Evening" /f >nul 2>&1
schtasks /delete /tn "EmailDigestBot_Test" /f >nul 2>&1

echo [1/3] Creating morning task (09:00)...
schtasks /create /tn "EmailDigestBot_Morning" /tr "cmd /c \"%SCRIPT_DIR%run_scheduled.bat\"" /sc daily /st 09:00 /rl HIGHEST /f
if %errorlevel% neq 0 goto :error

echo [2/3] Creating evening task (21:00)...
schtasks /create /tn "EmailDigestBot_Evening" /tr "cmd /c \"%SCRIPT_DIR%run_scheduled.bat\"" /sc daily /st 21:00 /rl HIGHEST /f
if %errorlevel% neq 0 goto :error

REM Calculate a time ~1.5 minutes from now for testing
echo [3/3] Creating test task (runs in ~1.5 minutes)...
for /f "tokens=1-2 delims=:" %%a in ("%time: =0%") do (
    set /a "H=%%a"
    set /a "M=%%b + 2"
)
if %M% geq 60 (
    set /a "M=M-60"
    set /a "H=H+1"
)
if %H% geq 24 set /a "H=H-24"
if %H% lss 10 set H=0%H%
if %M% lss 10 set M=0%M%
set TEST_TIME=%H%:%M%

schtasks /create /tn "EmailDigestBot_Test" /tr "cmd /c \"%SCRIPT_DIR%run_scheduled.bat\"" /sc once /st %TEST_TIME% /rl HIGHEST /f
if %errorlevel% neq 0 goto :error

echo.
echo ========================================
echo  [SUCCESS] All tasks created!
echo ========================================
echo.
echo   Morning:  Daily at 09:00
echo   Evening:  Daily at 21:00
echo   Test:     One-time at %TEST_TIME% (in ~1.5 minutes)
echo.
echo   After the test runs, check the log:
echo   %SCRIPT_DIR%data\scheduled_log.txt
echo.
echo   Useful commands (run in admin CMD):
echo     schtasks /query /tn "EmailDigestBot_Morning" /v
echo     schtasks /run /tn "EmailDigestBot_Morning"
echo     schtasks /delete /tn "EmailDigestBot_Test" /f
echo.
goto :done

:error
echo.
echo [ERROR] Failed to create tasks.
echo Please right-click this file and select "Run as Administrator".
echo.

:done
pause

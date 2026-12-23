@echo off
setlocal
cd /d "%~dp0"

set "LAUNCH=%cmdcmdline:"=%"
set "PAUSE_AT_END="
if not "%LAUNCH:stop-windows.bat=%"=="%LAUNCH%" set "PAUSE_AT_END=1"

set "PORT=8145"
if exist ".env" for /f "usebackq eol=# tokens=1* delims==" %%a in (".env") do (
    if "%%a"=="PORT" set "PORT=%%b"
)

echo [RoboScope] Stopping RoboScope on port %PORT%...

:: The listening socket is the one with the remote port 0, whatever the Windows language.
:: /T also ends its child processes (test runs, the keyword server on port 9090).
set "FOUND="
for /f "tokens=5" %%p in ('netstat -ano -p TCP ^| findstr /r /c:":%PORT%  *[^ ]*:0 "') do (
    set "FOUND=1"
    call :stop %%p
)
if not defined FOUND echo     Nothing is running on port %PORT%.
if defined PAUSE_AT_END pause
exit /b 0

:stop
:: Never end a foreign program that happens to use the port.
tasklist /fi "PID eq %1" /fi "IMAGENAME eq python.exe" 2>nul | findstr /i "python.exe" >nul
if errorlevel 1 (
    echo     Port %PORT% belongs to another program, PID %1: left alone.
    exit /b
)
taskkill /PID %1 /T /F >nul 2>&1
echo     Stopped, PID %1.
exit /b

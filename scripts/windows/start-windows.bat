@echo off
setlocal
cd /d "%~dp0"

:: One click: installs RoboScope when needed, starts it and, on a double-click, opens the
:: browser. Closing the window or Ctrl+C stops it.
set "LAUNCH=%cmdcmdline:"=%"
set "CLICKED="
if not "%LAUNCH:start-windows.bat=%"=="%LAUNCH%" set "CLICKED=1"

:: Not installed yet, or a new release was extracted over this folder, or it was moved?
if not exist ".venv\Scripts\python.exe" goto install
fc /b "requirements.txt" ".venv\roboscope-installed.txt" >nul 2>&1
if errorlevel 1 goto install
".venv\Scripts\python.exe" -c "import uvicorn" >nul 2>&1
if not errorlevel 1 goto installed
:install
call "%~dp0install-windows.bat"
if errorlevel 1 goto failed
:installed

:: --- Configuration ------------------------------------------------------------------
set "HOST=0.0.0.0"
set "PORT=8145"
if exist ".env" for /f "usebackq eol=# tokens=1* delims==" %%a in (".env") do (
    if "%%a"=="HOST" set "HOST=%%b"
    if "%%a"=="PORT" set "PORT=%%b"
    if "%%a"=="LOG_FORMAT" set "LOG_FORMAT=%%b"
    if "%%a"=="OPEN_BROWSER" set "OPEN_BROWSER=%%b"
    if "%%a"=="UV_PATH" set "UV_PATH=%%b"
)
:: Readable logs for people; LOG_FORMAT=json in .env for log shippers.
if not defined LOG_FORMAT set "LOG_FORMAT=text"
if defined CLICKED if not defined OPEN_BROWSER set "OPEN_BROWSER=1"

:: The app creates the test environments with the uv and the Python of this folder.
set "UV_PYTHON_INSTALL_DIR=%~dp0python"
set "UV_PYTHON_INSTALL_REGISTRY=0"
set "UV_PYTHON_INSTALL_BIN=0"
if not defined UV_PATH if exist "%~dp0uv-bin\uv-windows.exe" set "UV_PATH=%~dp0uv-bin\uv-windows.exe"

:: Is the port taken? A listening socket has the remote port 0; the word netstat prints
:: for it depends on the Windows language ("LISTENING", "ABH..."), so do not use it.
netstat -ano -p TCP | findstr /r /c:":%PORT%  *[^ ]*:0 " >nul
if not errorlevel 1 (
    echo [RoboScope] ERROR: port %PORT% is already in use.
    echo   - RoboScope may be running already: http://localhost:%PORT%
    echo   - To stop it: stop-windows.bat
    echo   - To use another port: PORT=9000 in the file .env
    goto failed
)

echo.
echo [RoboScope] Starting... stop it with Ctrl+C or by closing this window.
echo     URL:   http://localhost:%PORT%
echo     API:   http://localhost:%PORT%/api/v1/docs
echo     Login: admin@roboscope.local / admin123
echo.
".venv\Scripts\python.exe" -m uvicorn src.main:app --host %HOST% --port %PORT% --no-use-colors
if errorlevel 1 goto failed
exit /b 0

:failed
if defined CLICKED pause
exit /b 1

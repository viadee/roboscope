@echo off
setlocal
cd /d "%~dp0"

:: Installs RoboScope into this folder only: no admin rights, no Python needed, nothing
:: added to PATH or the registry. start-windows.bat calls this by itself when needed.
:: Safe to run again: it updates an existing installation.

:: Double-clicked? Then keep the window open at the end.
set "LAUNCH=%cmdcmdline:"=%"
set "PAUSE_AT_END="
if not "%LAUNCH:install-windows.bat=%"=="%LAUNCH%" set "PAUSE_AT_END=1"

echo [RoboScope] Installing into this folder...

:: The offline package brings every wheel, its own uv and its own Python.
set "OFFLINE="
if exist "wheels\fastapi-*.whl" set "OFFLINE=1"

:: Python lives in this folder too, not in the user profile or the registry.
set "UV_PYTHON_INSTALL_DIR=%~dp0python"
set "UV_PYTHON_INSTALL_REGISTRY=0"
set "UV_PYTHON_INSTALL_BIN=0"

:: --- uv ---------------------------------------------------------------------------
set "UV=%~dp0uv-bin\uv-windows.exe"
if exist "%UV%" goto have_uv
if defined OFFLINE (
    echo [RoboScope] ERROR: uv-bin\uv-windows.exe is missing. Extract the whole ZIP again.
    goto failed
)
for %%u in (uv.exe) do if not "%%~$PATH:u"=="" set "UV=%%~$PATH:u"
if exist "%UV%" goto have_uv
echo [RoboScope] Downloading uv...
set "UV_UNMANAGED_INSTALL=%~dp0uv-bin"
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; irm https://astral.sh/uv/install.ps1 | iex"
if exist "uv-bin\uv.exe" move /y "uv-bin\uv.exe" "uv-bin\uv-windows.exe" >nul
if not exist "%UV%" (
    echo [RoboScope] ERROR: uv could not be downloaded. Check the internet connection or
    echo             proxy, or use the offline package roboscope_offline_windows.zip.
    goto failed
)
:have_uv

:: --- Python environment -------------------------------------------------------------
:: Keep a working one (it may hold extra packages); replace one that is broken, was moved
:: or has a Python the packages do not fit.
set "FITS=(3, 11) <= sys.version_info[:2] < (3, 15)"
if defined OFFLINE set "FITS=sys.version_info[:2] == (3, 12)"
if not exist ".venv\Scripts\python.exe" goto make_venv
".venv\Scripts\python.exe" -c "import sys; sys.exit(not (%FITS%))" >nul 2>&1
if not errorlevel 1 goto have_venv
:make_venv
echo [RoboScope] Creating the Python environment...
if defined OFFLINE (
    "%UV%" venv .venv --clear --python 3.12 --managed-python --no-python-downloads
    if errorlevel 1 goto failed
    goto have_venv
)
"%UV%" venv .venv --clear --python 3.12
if not errorlevel 1 goto have_venv
echo [RoboScope] Python 3.12 could not be downloaded, looking for an installed one...
"%UV%" venv .venv --clear --python ">=3.11,<3.15" --no-python-downloads
if errorlevel 1 goto failed
:have_venv

:: --- Packages -----------------------------------------------------------------------
:: Online, the in-repo wheels (heal library and CLI) still come from wheels\: without
:: --find-links the install fails, one of them is not on PyPI.
echo [RoboScope] Installing packages...
if defined OFFLINE (
    "%UV%" pip install --python ".venv\Scripts\python.exe" --no-index --find-links wheels -r requirements.txt
) else (
    "%UV%" pip install --python ".venv\Scripts\python.exe" --find-links wheels -r requirements.txt
)
if errorlevel 1 goto failed

:: --- Configuration ------------------------------------------------------------------
:: A new installation is reachable from this computer only, so Windows asks for no
:: firewall permission. For a team server set HOST=0.0.0.0 in .env.
if exist ".env" goto have_env
findstr /v /b "HOST=" ".env.example" >".env"
>>".env" echo HOST=127.0.0.1
:have_env

:: start-windows.bat compares this copy to notice a new release.
copy /y "requirements.txt" ".venv\roboscope-installed.txt" >nul
if errorlevel 1 goto failed

echo.
echo [RoboScope] Installed. Start it with start-windows.bat
if defined PAUSE_AT_END pause
exit /b 0

:failed
echo.
echo [RoboScope] ERROR: the installation failed, see the messages above.
if defined PAUSE_AT_END pause
exit /b 1

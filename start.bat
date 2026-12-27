@echo off
REM X-Recon - Windows start file. Created by Muhammad Izaz Haider
title X-Recon
cd /d "%~dp0"

python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] X-Recon needs Python 3.11 or newer. Get it from https://python.org
    pause
    exit /b 1
)

if not exist "venv\Scripts\python.exe" (
    echo [*] Creating a virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] The virtual environment could not be created
        pause
        exit /b 1
    )
)

echo [*] Checking the packages...
venv\Scripts\python.exe -m pip install -q --disable-pip-version-check --require-hashes -r requirements.txt
if errorlevel 1 (
    echo [ERROR] The packages could not be installed. Check your connection and try again
    pause
    exit /b 1
)

venv\Scripts\python.exe main.py %*
pause

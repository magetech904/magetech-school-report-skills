@echo off
REM Double-click this file to start Magetech School Reports on Windows.
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Install it from https://www.python.org/downloads/ and tick "Add Python to PATH", then double-click this file again.
  pause
  exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
echo Getting ready (the first time can take a minute)...
python -m pip install -q -e ".[web]"
magetech-report web
pause

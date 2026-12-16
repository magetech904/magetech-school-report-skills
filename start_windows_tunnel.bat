@echo off
REM Put Magetech School Reports online for free with a Cloudflare quick tunnel.
REM The public link is https://<random>.trycloudflare.com and it changes every time you start this.
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Install it from https://www.python.org/downloads/ and tick "Add Python to PATH", then double-click this file again.
  pause
  exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
if not exist cloudflared.exe (
  echo Downloading the free Cloudflare tunnel client...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile 'cloudflared.exe'"
  if errorlevel 1 (
    echo Could not download the Cloudflare tunnel client. Check the internet connection, then try again.
    pause
    exit /b 1
  )
)
echo Getting ready - the first time can take a minute...
python -m pip install -q -e ".[web]"
if errorlevel 1 (
  echo Could not prepare the app. Check the internet connection, then try again.
  pause
  exit /b 1
)
echo.
echo   1. A second window opens running the school report app on this computer.
echo   2. On THIS computer open http://127.0.0.1:8765 and create your access password
echo      BEFORE you share the public link.
echo   3. The public link appears below, like https://something.trycloudflare.com
echo      Keep both windows open. The link is free, needs no account, and changes each restart.
echo.
start "Magetech School Reports" cmd /k "magetech-report web --port 8765 --strict-port"
timeout /t 8 /nobreak >nul
cloudflared.exe tunnel --url http://127.0.0.1:8765
pause

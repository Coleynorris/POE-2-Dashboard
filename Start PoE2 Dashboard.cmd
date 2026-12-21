@echo off
rem Starts the PoE2 build dashboard on this PC and opens it in your browser.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo The dashboard is not set up yet. Run setup.ps1 first ^(see README.md^).
  pause
  exit /b 1
)
set PORT=8642
for /f "tokens=1,* delims==" %%a in ('findstr /b /i "PORT=" .env 2^>nul') do set PORT=%%b
powershell -NoProfile -Command "if (-not (Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue)) { Start-Process -WindowStyle Hidden -FilePath '%~dp0.venv\Scripts\pythonw.exe' -ArgumentList 'server.py' -WorkingDirectory '%~dp0' ; Start-Sleep -Seconds 3 }"
start "" "http://127.0.0.1:%PORT%"

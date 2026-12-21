@echo off
rem Stops the dashboard server (only the process listening on its own port).
cd /d "%~dp0"
set PORT=8642
for /f "tokens=1,* delims==" %%a in ('findstr /b /i "PORT=" .env 2^>nul') do set PORT=%%b
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue; if ($c) { Stop-Process -Id $c.OwningProcess -Force; 'Dashboard stopped.' } else { 'Dashboard was not running.' }"
pause

@echo off
rem One-time setup of the PoE2 Build Dashboard (see README.md). Safe to run again.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" %*
pause

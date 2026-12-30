@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "install\install.ps1"
echo.
if not defined CSAE_NOPAUSE pause

@echo off
cd /d "%~dp0"
if not exist "data\snapshot.json" goto missing
if not exist "runtime\python.exe" goto missing
"runtime\python.exe" "install\launch.py"
if errorlevel 1 pause
exit /b
:missing
powershell -NoProfile -ExecutionPolicy Bypass -File "install\missing.ps1"
pause

@echo off
setlocal
cd /d "%~dp0"
"%~dp0runtime\python.exe" "%~dp0launcher.py" start
if errorlevel 1 pause

@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo ========================================
echo   Pi Ming Service - Local Review Server
echo ========================================
echo.
echo Starting... browser will open automatically.
echo Keep this window OPEN. Close it to stop.
echo.
start "" http://127.0.0.1:8000/
"C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe" service\server.py
pause

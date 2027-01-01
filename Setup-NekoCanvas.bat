@echo off
setlocal
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Start-NekoCanvas.ps1" --setup
if errorlevel 1 pause

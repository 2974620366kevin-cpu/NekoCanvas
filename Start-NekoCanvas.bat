@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Start-NekoCanvas.ps1"
if errorlevel 1 pause

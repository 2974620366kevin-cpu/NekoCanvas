@echo off
setlocal
cd /d "%~dp0"
"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /win32icon:docs\neko.ico /out:NekoCanvas.exe /reference:System.Windows.Forms.dll Launcher.cs
if errorlevel 1 exit /b 1
start /wait "" NekoCanvas.exe --check
exit /b %errorlevel%

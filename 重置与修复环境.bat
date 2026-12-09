@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo 正在重置并重新配置 MutMap Studio 本地独立环境...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\bootstrap.ps1" -Reset -SetupOnly
echo.
pause

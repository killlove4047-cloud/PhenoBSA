@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\bootstrap.ps1"
if errorlevel 1 (
    echo.
    echo [提示] 程序异常退出。如需重置环境，可尝试双击“重置与修复环境.bat”。
    pause
)

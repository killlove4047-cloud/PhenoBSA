@echo off
chcp 65001 >nul
setlocal
title PhenoBSA 1.3.4 (Debug Log Mode)
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PYTHONNOUSERSITE=1
set MPLBACKEND=Agg
set PYTHONHOME=
set PYTHONPATH=%~dp0;%~dp0vendor\MutMap-master

if exist "%~dp0runtime\python.exe" (
    echo [PhenoBSA] Using bundled Portable Python runtime...
    "%~dp0runtime\python.exe" -s -m app.main %*
    goto :done
)

if exist "%~dp0.venv\Scripts\python.exe" (
    echo [PhenoBSA] Using Lite local virtual environment ^(.venv^)...
    "%~dp0.venv\Scripts\python.exe" -m app.main %*
    goto :done
)

if exist "%~dp0scripts\bootstrap.ps1" (
    echo [PhenoBSA] Lite .venv not initialized yet. Launching bootstrap.ps1...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\bootstrap.ps1"
    goto :done
)

where py >nul 2>&1
if %ERRORLEVEL%==0 (
    echo [PhenoBSA] Using system Python launcher ^(py -3^)...
    py -3 -m app.main %*
    goto :done
)

where python >nul 2>&1
if %ERRORLEVEL%==0 (
    echo [PhenoBSA] Using system Python ^(python^)...
    python -m app.main %*
    goto :done
)

echo.
echo [ERROR] No Python runtime found.
echo         - Portable edition: verify runtime\python.exe is intact.
echo         - Lite edition: ensure scripts\bootstrap.ps1 or Python 3.10-3.12 is available.
echo [错误] 未检测到可用的 Python 运行环境，请确认完整解压或安装 Python 3.10-3.12。

:done
echo.
pause

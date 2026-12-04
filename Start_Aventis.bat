@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 start_local.py %*
goto finished
:use_python
python start_local.py %*
:finished
if errorlevel 1 (
    echo Setup or startup failed. Read the message above.
    pause
    exit /b 1
)

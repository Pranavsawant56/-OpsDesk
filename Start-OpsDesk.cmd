@echo off
setlocal
cd /d "%~dp0"
set "PATH=%ProgramFiles%\nodejs;%PATH%"
echo Starting OpsDesk...>startup.log
if exist "backend\.venv\Scripts\python.exe" (
  "backend\.venv\Scripts\python.exe" -V >nul 2>&1 && goto existing
)
if exist "%LocalAppData%\Python\pythoncore-3.14-64\python.exe" goto core
py -3 -V >nul 2>&1 && goto launcher
python -V >nul 2>&1 && goto standard
echo Python 3.11 or newer is required.>>startup.log
goto failed
:core
"%LocalAppData%\Python\pythoncore-3.14-64\python.exe" -m venv backend\.venv >>startup.log 2>&1
goto created
:launcher
py -3 -m venv backend\.venv >>startup.log 2>&1
goto created
:standard
python -m venv backend\.venv >>startup.log 2>&1
:created
if errorlevel 1 goto failed
:existing
"backend\.venv\Scripts\python.exe" -u backend\start_local.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Startup failed. See startup.log in your OpsDesk folder.
powershell.exe -NoProfile -Command "Get-Content -LiteralPath .\startup.log -Tail 12"
pause
exit /b 1

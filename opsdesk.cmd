@echo off
setlocal
cd /d "%~dp0"
set "PATH=%ProgramFiles%\nodejs;%PATH%"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Windows environment missing. Complete first-time setup before using opsdesk.cmd.
  exit /b 1
)
"backend\.venv\Scripts\python.exe" -u backend\manage_local.py %*
exit /b %errorlevel%

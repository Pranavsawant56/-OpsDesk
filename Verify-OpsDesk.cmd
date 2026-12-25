@echo off
setlocal
cd /d "%~dp0backend"
echo Verification running. See verification.log in the project root for progress.
py -3 -u clean_verify.py > "%~dp0verification.log" 2>&1
set "RESULT=%ERRORLEVEL%"
type "%~dp0verification.log"
if not "%RESULT%"=="0" (
 echo Verification failed. See verification.log.
 pause
 exit /b 1
)
echo Tests passed.
pause

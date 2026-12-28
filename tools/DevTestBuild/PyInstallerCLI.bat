@echo off
setlocal
call "%~dp0BuildCommon.bat" CLI
set "RESULT=%errorlevel%"
pause
endlocal & exit /b %RESULT%

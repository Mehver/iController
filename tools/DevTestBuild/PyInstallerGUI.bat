@echo off
setlocal
call "%~dp0BuildCommon.bat" GUI
set "RESULT=%errorlevel%"
pause
endlocal & exit /b %RESULT%

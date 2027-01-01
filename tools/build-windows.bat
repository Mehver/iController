@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "INTERACTIVE="
set "VARIANT="
if "%~1"=="" if "%~2"=="" goto menu
if /i "%~1"=="gui" set "VARIANT=GUI"
if /i "%~1"=="cli" set "VARIANT=CLI"
if not defined VARIANT goto usage
if not "%~2"=="" goto usage
goto build
:menu
set "INTERACTIVE=1"
choice /c GCQ /n /m "Build [G]UI, [C]LI, or [Q]uit: "
if errorlevel 255 goto menu_failed
if errorlevel 3 exit /b 0
if errorlevel 2 set "VARIANT=CLI"
if not defined VARIANT if errorlevel 1 set "VARIANT=GUI"
if not defined VARIANT exit /b 0
:build
set "RESULT=1"
pushd "%~dp0.." || goto root_failed
set "ROOT=%CD%"
rem Use a fresh directory; never remove an existing environment or output.
set "OUT=%ROOT%\local-build-%RANDOM%-%RANDOM%"
if exist "%OUT%" goto fail
mkdir "%OUT%" || goto fail
echo Build output: "%OUT%"
echo Run this script from a source copy on a Windows local disk.
python --version || goto fail
set "PYTHONDONTWRITEBYTECODE=1"
python -m venv "%OUT%\venv" || goto fail
"%OUT%\venv\Scripts\python.exe" -m pip install --no-compile -r "%ROOT%\app\build_desktop\requirements\iController%VARIANT%.txt" || goto fail
if "%VARIANT%"=="GUI" (
    "%OUT%\venv\Scripts\python.exe" -c "from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork" || goto fail
)
echo Building frontend in Docker...
rem Bootstrap the project's pinned pnpm with npm's network retries, without Corepack.
docker run --rm -e NODE_DISABLE_COMPILE_CACHE=1 -v "%ROOT%:/docker" -w /docker/app/frontend node:22-bullseye sh -c "pnpm_package=$(node -p 'require(process.argv[1]).packageManager' ./package.json) && npm install --global --no-audit --no-fund --fetch-retries=3 $pnpm_package && pnpm install --frozen-lockfile && pnpm run build" || goto fail
if not exist "%ROOT%\app\frontend\build\index.html" (
    echo Frontend build did not produce app/frontend/build/index.html.
    goto fail
)
pushd "%ROOT%\app\build_desktop" || goto fail
"%OUT%\venv\Scripts\python.exe" -m PyInstaller --clean --noconfirm --workpath "%OUT%\work" --distpath "%OUT%\dist" "spec\iController%VARIANT%.spec"
set "BUILD_RESULT=%errorlevel%"
popd
if not "%BUILD_RESULT%"=="0" goto fail
echo Build complete: "%OUT%\dist"
set "RESULT=0"
goto finish_build
:fail
echo Build failed. Partial output retained: "%OUT%"
:finish_build
popd
goto finish
:root_failed
echo Build failed: could not open the repository directory.
goto finish
:menu_failed
echo Could not open the build menu. Run the script with gui or cli from a terminal.
set "RESULT=1"
:finish
if defined INTERACTIVE pause
exit /b %RESULT%
:usage
echo Usage: %~nx0 gui ^| cli
exit /b 2

@echo off
setlocal
if /i not "%~1"=="GUI" if /i not "%~1"=="CLI" exit /b 1
pushd "%~dp0..\.." || exit /b 1
set "ROOT=%CD%"
rem Use a fresh directory; never remove an existing environment or output.
set "OUT=%ROOT%\local-build-%RANDOM%-%RANDOM%"
if exist "%OUT%" goto fail
mkdir "%OUT%" || goto fail
echo Build output: "%OUT%"
echo Run this script from a source copy on a Windows local disk.
python --version || goto fail
python -m venv "%OUT%\venv" || goto fail
"%OUT%\venv\Scripts\python.exe" -m pip install -r "%ROOT%\app\backend\requirements\iController%~1.txt" || goto fail
if /i "%~1"=="GUI" "%OUT%\venv\Scripts\python.exe" -c "from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork" || goto fail
docker run --rm -e COREPACK_ENABLE_DOWNLOAD_PROMPT=0 -v "%ROOT%:/docker" -w /docker/app/frontend node:22-bullseye sh -c "corepack enable && corepack prepare pnpm@11.17.0 --activate && pnpm install --frozen-lockfile && pnpm run build" || goto fail
pushd "%ROOT%\app\backend" || goto fail
"%OUT%\venv\Scripts\python.exe" -m PyInstaller --clean --noconfirm --workpath "%OUT%\work" --distpath "%OUT%\dist" "pyinstaller\iController%~1.spec"
set "RESULT=%errorlevel%"
popd
if not "%RESULT%"=="0" goto fail
echo Build complete: "%OUT%\dist"
popd
exit /b 0
:fail
echo Build failed. Partial output retained: "%OUT%"
popd
exit /b 1

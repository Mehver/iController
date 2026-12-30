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
set "PYTHONDONTWRITEBYTECODE=1"
python -m venv "%OUT%\venv" || goto fail
"%OUT%\venv\Scripts\python.exe" -m pip install --no-compile -r "%ROOT%\app\build_desktop\requirements\iController%~1.txt" || goto fail
if /i "%~1"=="GUI" "%OUT%\venv\Scripts\python.exe" -c "from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork" || goto fail
docker run --rm -e COREPACK_ENABLE_DOWNLOAD_PROMPT=0 -e NODE_DISABLE_COMPILE_CACHE=1 -v "%ROOT%:/docker" -w /docker/app/frontend node:22-bullseye sh -c "retry() { n=0; while ! $*; do n=$((n+1)); if [ $n -ge 3 ]; then return 1; fi; echo Frontend network step failed, retrying; sleep $n; done; }; corepack enable && retry corepack prepare pnpm@11.17.0 --activate && retry pnpm install --frozen-lockfile && pnpm run build" || goto fail
pushd "%ROOT%\app\build_desktop" || goto fail
"%OUT%\venv\Scripts\python.exe" -m PyInstaller --clean --noconfirm --workpath "%OUT%\work" --distpath "%OUT%\dist" "spec\iController%~1.spec"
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

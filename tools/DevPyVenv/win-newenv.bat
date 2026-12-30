@echo off
setlocal
pushd "%~dp0..\..\app\build_desktop" || exit /b 1
if exist venv (echo venv already exists; refusing to replace it. & popd & exit /b 1)
python -m venv venv || goto fail
venv\Scripts\python.exe -m pip install -r requirements\iControllerGUI.txt || goto fail
venv\Scripts\python.exe -c "from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork" || goto fail
popd
exit /b 0
:fail
echo Environment setup failed; partial venv retained.
popd
exit /b 1

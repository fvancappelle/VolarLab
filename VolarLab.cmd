@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -c "import cv2,flask,numpy,scipy,pandas,sklearn" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
if not exist Hands mkdir Hands
if not exist private\rl7\results\crease_measurements.csv ".venv\Scripts\python.exe" r7demo.py || goto fail
if not exist private\rl6\v6.sqlite ".venv\Scripts\python.exe" rl6demo.py || goto fail
".venv\Scripts\python.exe" app.py --open
if errorlevel 1 goto fail
exit /b
:fail
echo Check Python 3.12 and port 8765.
pause

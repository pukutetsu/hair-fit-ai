@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto failed
)
if not exist ".venv\hair-fit-setup.ok" (
  ".venv\Scripts\python.exe" -m pip install torch --index-url https://download.pytorch.org/whl/cpu || goto failed
  ".venv\Scripts\python.exe" -m pip install -r local\requirements.txt || goto failed
  ".venv\Scripts\python.exe" local\download_models.py || goto failed
  type nul > ".venv\hair-fit-setup.ok"
)
".venv\Scripts\python.exe" local\start.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup or start failed. Check the message above.
echo Python 3.12 for 64-bit Windows is required.
pause
exit /b 1

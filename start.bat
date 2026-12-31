@echo off
rem Creates a virtual environment on the first start, installs the packages and opens the app.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv || python -m venv .venv
if not exist .venv\ready (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
  echo ok> .venv\ready
)
.venv\Scripts\python.exe run.py %*
goto end
:fail
echo Installation failed. See the messages above.
:end
pause

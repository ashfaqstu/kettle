@echo off
cd /d "%~dp0"
if not exist .venv (
  echo First run: creating .venv and installing requirements...
  python -m venv .venv || goto :err
  .venv\Scripts\python -m pip install -q -r requirements.txt || goto :err
)
.venv\Scripts\python -m kettle demo
goto :eof
:err
echo Setup failed. You need Python 3.11 or newer on PATH.
pause

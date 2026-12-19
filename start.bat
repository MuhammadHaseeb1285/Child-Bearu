@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv || goto :error
.venv\Scripts\python -m pip install -q -r requirements.txt || goto :error
.venv\Scripts\python app.py || goto :error
exit /b 0
:error
echo Something went wrong. Read the message above.
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv || goto :error
".venv\Scripts\python.exe" -m pip install -e . || goto :error
".venv\Scripts\python.exe" -m tbp_generator.main
exit /b %errorlevel%
:error
echo Setup failed.
pause
exit /b 1

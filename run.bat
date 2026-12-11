@echo off
rem Windows helper: double-click, or run.bat [options] (same options as run.py)
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 run.py %*
) else (
  python run.py %*
)
if errorlevel 1 (
  echo.
  echo LUNA-OPS did not start. Python 3.10+ is required: https://www.python.org/downloads/
  pause
)

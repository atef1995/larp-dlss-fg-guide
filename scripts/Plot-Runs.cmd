@echo off
rem Double-click after a session: saves that run's log and draws its charts.
setlocal
set "HERE=%~dp0"
set "PY="
where python >nul 2>&1 && set "PY=python"
if not defined PY where py >nul 2>&1 && set "PY=py -3"
if not defined PY (
  echo Python was not found on this PC. Install it from python.org, or run the
  echo charts from a machine that has it.
  pause
  exit /b 1
)
echo Reading %HERE%logs\play.log ...
%PY% "%HERE%tools\plot-runs.py"
echo.
echo Charts: %HERE%runs\index.html
start "" "%HERE%runs\index.html"
pause

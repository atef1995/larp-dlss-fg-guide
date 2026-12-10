@echo off
rem Double-click this to undo the DLSS frame generation setup.
setlocal
set "HERE=%~dp0"
set "TARGET=%~1"

rem Work out a sensible default: this folder if it holds bin\larp.exe, otherwise one folder up.
set "DEFAULT="
if exist "%HERE%bin\larp.exe" set "DEFAULT=%HERE%"
if not defined DEFAULT if exist "%HERE%..\bin\larp.exe" set "DEFAULT=%HERE%.."

if "%TARGET%"=="" (
  echo Where is your Larp folder?
  if defined DEFAULT (
    echo Press Enter to use: %DEFAULT%
    set /p "TARGET=Larp folder: "
  ) else (
    echo That is the folder with bin\larp.exe in it, not the bin folder itself.
    set /p "TARGET=Larp folder: "
  )
)
if "%TARGET%"=="" set "TARGET=%DEFAULT%"
if "%TARGET%"=="" (
  echo No folder given. Nothing done.
  pause
  exit /b 1
)

echo.
set "LARPFG_ROOT=%TARGET%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%HERE%revert-dlss-fg.ps1"

echo.
echo Done. Press any key to close.
pause >nul

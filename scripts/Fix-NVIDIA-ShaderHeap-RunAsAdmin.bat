@echo off
rem Sets the NVIDIA driver shader heap for larp.exe, which is the fix for 0x887A0005 device removed.
rem Double-click it and accept the administrator prompt.
setlocal enabledelayedexpansion
set "HERE=%~dp0"

set "ROOT="
if exist "%HERE%bin\larp.exe" set "ROOT=%HERE%"
if not defined ROOT if exist "%HERE%..\bin\larp.exe" set "ROOT=%HERE%.."

if not defined ROOT (
  echo Could not find bin\larp.exe here or one folder up.
  set /p "ROOT=Larp folder: "
)
if not exist "%ROOT%\bin\larp.exe" (
  echo No bin\larp.exe in "%ROOT%". Nothing done.
  pause
  exit /b 1
)

net session >nul 2>&1
if errorlevel 1 (
  echo Asking Windows for administrator rights...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

echo   1^) 1024 MiB  -  8 to 10 GB of VRAM  ^(most cards of that size^)
echo   2^) 2048 MiB  -  12 GB and up
set /p "CHOICE=Choose 1 or 2 [1]: "
if "%CHOICE%"=="2" (set "MB=2048") else (set "MB=1024")

echo.
echo Setting the shader heap to %MB% MiB...
"%ROOT%\bin\larp.exe" nv-profile --mb %MB%

echo.
echo Now in effect:
"%ROOT%\bin\larp.exe" nv-profile

echo.
pause

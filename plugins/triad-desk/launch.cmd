@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "TEMP=%~dp0.tmp"
set "TMP=%~dp0.tmp"
set "TRIAD_LAUNCHER=1"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "TRIAD_PY=python"
set "TRIAD_SCRIPT=%~dp0scripts\launcher.py"
if /i not "%~d0"=="D:" goto wrong_drive
where python >nul 2>&1 || goto missing_python
if not exist "%TRIAD_SCRIPT%" goto missing_launcher
if /i "%~1"=="--check" goto check
if /i "%~1"=="--open" goto open
if not "%~1"=="" goto usage
pushd "%~dp0" || exit /b 2
"%TRIAD_PY%" -B "%TRIAD_SCRIPT%"
set "TRIAD_EXIT=%ERRORLEVEL%"
popd
exit /b %TRIAD_EXIT%
:open
if "%~2"=="" goto cwd
"%TRIAD_PY%" -B "%TRIAD_SCRIPT%" --open "%~2"
exit /b %ERRORLEVEL%
:cwd
"%TRIAD_PY%" -B "%TRIAD_SCRIPT%" --open
exit /b %ERRORLEVEL%
:check
if "%~2"=="" goto check_runtime
"%TRIAD_PY%" -B "%TRIAD_SCRIPT%" --check "%~2"
exit /b %ERRORLEVEL%
:check_runtime
"%TRIAD_PY%" -B "%TRIAD_SCRIPT%" --check
exit /b %ERRORLEVEL%
:wrong_drive
echo Run Triad Desk from drive D. 1>&2
exit /b 2
:missing_python
echo Python 3.13+ not found at "%TRIAD_PY%". 1>&2
exit /b 2
:missing_launcher
echo Missing "%TRIAD_SCRIPT%". 1>&2
exit /b 2
:usage
echo Usage: launch.cmd [--open ^| --check] [D:\project] 1>&2
exit /b 2

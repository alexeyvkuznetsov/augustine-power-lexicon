@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "ENV_PY=.venv\Scripts\python.exe"
if exist "%ENV_PY%" goto run
py -3.12 -V >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv .venv
if errorlevel 1 goto fail
goto run
:fallback
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.12 for Windows, then run this file again.
    goto fail
)
python -m venv .venv
if errorlevel 1 goto fail
:run
"%ENV_PY%" -X utf8 run.py --setup --check
if errorlevel 1 goto fail
popd
pause
exit /b 0
:fail
echo Run failed. See the message above.
popd
pause
exit /b 1

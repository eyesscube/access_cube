@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH="
set "ACCESS_CUBE_LANG_DIR=%CD%\lang"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3.12 -m venv .venv
    )
    if errorlevel 1 goto failed
)
.venv\Scripts\python.exe package_release.py --check-deps >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
    if errorlevel 1 goto failed
)
if /i "%~1"=="--smoke-test" (
    .venv\Scripts\python.exe access_cube.py --smoke-test
    if errorlevel 1 exit /b 1
    exit /b 0
)
start "" ".venv\Scripts\pythonw.exe" access_cube.py
exit /b %errorlevel%
:failed
echo Could not prepare the development environment. Check Python 3.12 x64 and pip.
pause
exit /b 1

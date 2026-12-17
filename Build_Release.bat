@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH="
set "PYTHONOPTIMIZE="
set "ACCESS_CUBE_LANG_DIR="
set "PYTHONUTF8=1"
set "BASE=python"
where py >nul 2>&1 && set "BASE=py -3.12"
%BASE% -c "import sys; sys.exit(sys.version_info[:2] != (3,12) or sys.maxsize < 2**32)" >nul 2>&1
if errorlevel 1 (
    echo Install 64-bit Python 3.12 for Windows and try again.
    goto failed
)
if exist ".deps\wx" if exist ".buildtools\win32ctypes" (
    set "PYTHONPATH=%CD%\.deps;%CD%\.buildtools"
)
%BASE% package_release.py --check-deps >nul 2>&1
if not errorlevel 1 goto ready
set "PYTHONPATH="
if not exist ".venv\Scripts\python.exe" (
    %BASE% -m venv .venv
    if errorlevel 1 goto failed
)
set "BASE=.venv\Scripts\python.exe"
%BASE% package_release.py --check-deps >nul 2>&1
if not errorlevel 1 (
    %BASE% -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
    if errorlevel 1 goto failed
)
:ready
%BASE% -u package_release.py
if errorlevel 1 goto failed
echo Release complete. Open the releases folder.
if /i not "%~1"=="--no-pause" pause
exit /b 0
:failed
echo Build failed. Check the errors above.
if /i not "%~1"=="--no-pause" pause
exit /b 1

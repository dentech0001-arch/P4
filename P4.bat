@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Menyiapkan Python untuk P4...
    py -3 -m venv .venv || python -m venv .venv || goto failure
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys; sys.exit(sys.version_info < (3,10))"
if errorlevel 1 goto failure
"%PY%" -c "import lxml.html, playwright.sync_api, openpyxl" >nul 2>&1
if errorlevel 1 (
    "%PY%" -m pip install -e . || goto failure
)
"%PY%" -c "from pathlib import Path; from playwright.sync_api import sync_playwright; p=sync_playwright().start(); ok=Path(p.chromium.executable_path).is_file(); p.stop(); raise SystemExit(not ok)" >nul 2>&1
if errorlevel 1 (
    "%PY%" -m playwright install chromium || echo Unduhan gagal. P4 akan mencoba Chrome atau Edge.
)
set "PYTHONPATH=%CD%\src"
set "PYTHONUTF8=1"
"%PY%" -m tokoreview gui
if errorlevel 1 goto failure
exit /b 0
:failure
echo Instal Python 3.10+ dan periksa pesan di atas. Panduan ada di README.md.
pause
exit /b 1

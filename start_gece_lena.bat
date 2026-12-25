@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=python"
set "PYTHONW_EXE=pythonw"

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
)
if exist ".venv\Scripts\pythonw.exe" (
    set "PYTHONW_EXE=.venv\Scripts\pythonw.exe"
)

if /I "%~1"=="--console" (
    echo [Gece Lena] Konsol modunda baslatiliyor...
    "%PYTHON_EXE%" -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
    goto :eof
)

echo [Gece Lena] Masaustu paneli ve sistem tepsisi baslatiliyor...
if exist "%PYTHONW_EXE%" (
    start "" "%PYTHONW_EXE%" -m windows_app.tray
) else (
    start "" "%PYTHON_EXE%" -m windows_app.tray
)
endlocal

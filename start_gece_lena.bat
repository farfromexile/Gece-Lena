@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    set "PYTHON_EXE=python"
)

set "PYTHONW_EXE=.venv\Scripts\pythonw.exe"
if not exist "%PYTHONW_EXE%" (
    set "PYTHONW_EXE=%PYTHON_EXE%"
)

set "FLUTTER_EXE=flutter_app\build\windows\x64\runner\Release\gece_lena.exe"

if /I "%~1"=="--console" (
    echo [Gece Lena] FastAPI sunucusu konsol modunda baslatiliyor...
    "%PYTHON_EXE%" -m uvicorn backend.main:app --host 0.0.0.0 --port 8765
    goto :eof
)

echo [Gece Lena] FastAPI arka plan sunucusu baslatiliyor (0.0.0.0:8765)...
start "Gece Lena API" /MIN "%PYTHONW_EXE%" -m uvicorn backend.main:app --host 0.0.0.0 --port 8765

if /I "%~1"=="--backend-only" (
    echo [Gece Lena] Yalnizca arka plan sunucusu baslatildi.
    goto :eof
)

if exist "%FLUTTER_EXE%" (
    echo [Gece Lena] Native Flutter masaustu uygulamasi baslatiliyor...
    timeout /t 2 /nobreak >nul
    start "" "%FLUTTER_EXE%"
) else (
    echo [Gece Lena] UYARI: Native Flutter uygulamasi bulunamadi: %FLUTTER_EXE%
    echo [Gece Lena] Derlemek icin: cd flutter_app ^&^& flutter build windows --release
)

endlocal

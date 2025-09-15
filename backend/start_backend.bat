@echo off
setlocal ENABLEDELAYEDEXPANSION

REM ================== AYARLAR ==================
set "PYV=3.10"
set "BACKDIR=%~dp0backend"
set "BACKPORT=8000"

REM Konsolda TR karakterleri düzgün görünsün
chcp 65001 >nul

echo [1/5] Python %PYV% kontrol ediliyor...
py -%PYV% --version >nul 2>&1 || (
  echo [HATA] Python %PYV% bulunamadı. (py -%PYV% --version calismadi)
  pause & exit /b
)
for /f "tokens=2 delims= " %%v in ('py -%PYV% --version') do set PYVER=%%v
echo [✓] Python %PYVER%

echo [2/5] Dosyalar kontrol ediliyor...
if not exist "%BACKDIR%\start_backend.py" (
  echo [HATA] %BACKDIR%\start_backend.py bulunamadı.
  pause & exit /b
)
if not exist "%BACKDIR%\main.py" (
  echo [UYARI] %BACKDIR%\main.py bulunamadı gibi. Yine de denenecek.
)

echo [3/5] Port kontrol (%BACKPORT%)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":%BACKPORT% " ^| findstr LISTENING') do set PIDBACK=%%a
if defined PIDBACK (
  echo [!] Uyarı: %BACKPORT% portunda bir işlem dinliyor (PID !PIDBACK!).
  echo     Farklı bir uvicorn calisiyor olabilir. Devam ediliyor...
)

echo [4/5] Backend baslatiliyor...
pushd "%BACKDIR%"
REM Not: Windows'ta dogru asyncio policy kodda ayarli olmali (WindowsSelectorEventLoopPolicy)
py -%PYV% start_backend.py
popd

echo [5/5] Backend kapandi veya durdu.
pause

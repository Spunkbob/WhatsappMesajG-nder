@echo off
REM keep console open: relaunch self with /K in a new window
if /I not "%~1"=="__persist" (
  start "Launcher" cmd /K "%~f0" __persist
  goto :eof
)

setlocal ENABLEEXTENSIONS ENABLEDELAYEDEXPANSION

REM ===== Settings (edit if needed) =====
set "PYV=3.10"
set "ROOT=%~dp0"
set "BACKDIR=%ROOT%backend"
set "BACKPORT=8000"
set "FRONTPORT=5173"

REM choose frontend folder: prefer .\frontend\, else serve root if index.html exists
if exist "%ROOT%frontend\" (
  set "FRONTDIR=%ROOT%frontend"
) else if exist "%ROOT%index.html" (
  set "FRONTDIR=%ROOT%"
) else (
  set "FRONTDIR="
)

echo.
echo ===== Launcher =====
echo ROOT     = %ROOT%
echo BACKDIR  = %BACKDIR%
echo FRONTDIR = %FRONTDIR%
echo BACKPORT = %BACKPORT%
echo FRONTPORT= %FRONTPORT%
echo =====================
echo.

REM --- 1) Find Python ---
set "PYCMD="
where py >nul 2>&1 && set "PYCMD=py -%PYV%"
if not defined PYCMD (
  where python >nul 2>&1 && set "PYCMD=python"
)
if not defined PYCMD (
  echo ERROR: Python not found. Install Python %PYV%.
  goto :end
)
%PYCMD% --version || (echo ERROR: Python %PYV% not working. & goto :end)
echo OK: using %PYCMD%
echo.

REM --- 2) Deps (optional but recommended) ---
if exist "%ROOT%requirements.txt" (
  %PYCMD% -m pip install --upgrade pip --disable-pip-version-check
  %PYCMD% -m pip install -r "%ROOT%requirements.txt"
) else (
  echo WARN: requirements.txt not found. Skipping pip install.
)
echo.

REM --- 3) Ensure Playwright browser (chromium) ---
%PYCMD% -m playwright install chromium
echo.

REM --- 4) Start backend window ---
if exist "%BACKDIR%\main.py" (
  echo Starting backend in "%BACKDIR%" ...
  start "Backend (port %BACKPORT%)" /D "%BACKDIR%" cmd /K %PYCMD% -m uvicorn main:app --host 127.0.0.1 --port %BACKPORT% --log-level debug
) else (
  echo ERROR: %BACKDIR%\main.py not found.
)
echo.

REM --- 5) Start frontend window ---
if defined FRONTDIR (
  if exist "%FRONTDIR%" (
    echo Starting frontend on http://localhost:%FRONTPORT% serving "%FRONTDIR%" ...
    start "Frontend (port %FRONTPORT%)" /D "%FRONTDIR%" cmd /K %PYCMD% -m http.server %FRONTPORT%
  ) else (
    echo WARN: FRONTDIR does not exist. Skipping frontend.
  )
) else (
  echo WARN: No frontend folder or index.html found. Skipping frontend.
)
echo.

REM --- 6) Open browser ---
start "" http://localhost:%FRONTPORT%

echo.
echo Done. This window will stay open. Check the two other windows titled:
echo   - Backend (port %BACKPORT%)
echo   - Frontend (port %FRONTPORT%)
echo.

:end
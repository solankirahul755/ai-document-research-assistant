@echo off
setlocal
cd /d "%~dp0"

rem ============================================================
rem  DocuMind one-click launcher (Windows)
rem  Starts the FastAPI server, which also serves the built UI.
rem ============================================================

set "PY=.venv\Scripts\python.exe"

rem If something is already listening on port 8000, just open it.
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
  echo DocuMind is already running. Opening http://127.0.0.1:8000 ...
  explorer "http://127.0.0.1:8000/"
  goto :eof
)

if not exist "%PY%" (
  echo [1/3] Creating the Python virtual environment...
  python -m venv .venv
  if errorlevel 1 goto :fail
  "%PY%" -m pip install --upgrade pip >nul 2>&1
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto :fail
)

if not exist ".env" (
  echo [2/3] Creating .env from .env.example
  copy /y ".env.example" ".env" >nul
  echo       Add your GEMINI_API_KEY to .env for AI answers.
)

if not exist "frontend\dist\index.html" (
  echo [3/3] Building the frontend...
  pushd frontend
  call npm install
  if errorlevel 1 (popd & goto :fail)
  call npm run build
  if errorlevel 1 (popd & goto :fail)
  popd
)

echo.
echo  DocuMind is starting at http://127.0.0.1:8000
echo  Keep this window open. Press CTRL+C to stop.
echo.

start "" /min cmd /c "timeout /t 4 >nul & explorer http://127.0.0.1:8000/"

"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
goto :eof

:fail
echo.
echo Setup failed. Read the message above, then run start.bat again.
pause

@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8010/api/state' -TimeoutSec 2).StatusCode -eq 200) { exit 0 } } catch {} exit 1"
if not errorlevel 1 (
 start "" "http://127.0.0.1:8010"
 exit /b 0
)
if not exist .venv\Scripts\python.exe uv venv --python 3.12
if not exist .venv\Scripts\python.exe goto fail
.venv\Scripts\python.exe -c "import fastapi,uvicorn" 2>nul || uv pip install -r requirements.txt
if errorlevel 1 goto fail
if not exist dist\index.html (
  call npm ci --no-audit --no-fund
  if errorlevel 1 goto fail
  call npm run build
  if errorlevel 1 goto fail
)
.venv\Scripts\python.exe server.py --open
if not errorlevel 1 exit /b
:fail
pause

@echo off
REM One-click start: detection API + 3D website + live console on http://localhost:8000
cd /d "%~dp0"
if not exist "website\out\index.html" (
  echo Building the website once...
  cd website && call npm install && call npm run build && cd ..
)
python server.py
pause

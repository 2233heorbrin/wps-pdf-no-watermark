@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PYW="
for %%V in (3.14 3.13 3.12 3.11 3.10) do (
  py -%%V -c "import sys" >nul 2>nul
  if not errorlevel 1 if not defined PYW (
    for /f "delims=" %%P in ('py -%%V -c "import sys;print(sys.executable.replace('python.exe','pythonw.exe'))"') do set "PYW=%%P"
  )
)
if not defined PYW set "PYW=pythonw"

echo Stopping previous watcher instances...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' OR Name='python.exe'\" | Where-Object { $_.CommandLine -like '*watch_and_strip.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
timeout /t 1 /nobreak >nul

echo Starting WPS PDF auto-stripper in background...
start "" /B "%PYW%" -X utf8 "%~dp0watch_and_strip.py"
timeout /t 2 /nobreak >nul
echo Log: %%LOCALAPPDATA%%\wps-pdf-no-watermark\watcher.log
pause

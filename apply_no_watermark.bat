@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY="
for %%V in (3.14 3.13 3.12 3.11 3.10) do (
  py -%%V -c "import sys" >nul 2>nul
  if not errorlevel 1 if not defined PY set "PY=py -%%V"
)
if not defined PY set "PY=python"

echo Closing WPS processes...
taskkill /F /IM wpspdf.exe 2>nul
taskkill /F /IM wps.exe 2>nul
taskkill /F /IM wpscloudsvr.exe 2>nul
timeout /t 2 /nobreak >nul

echo Applying kufepdfcommon.dll patch...
%PY% -X utf8 "%~dp0patch_wps_pdf_no_watermark.py"
echo.
pause

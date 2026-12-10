@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Сборка GrandSummary.exe
if exist "%~dp0venv\Scripts\python.exe" (
  "%~dp0venv\Scripts\python.exe" compile.py
) else if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" compile.py
) else (
  python compile.py
  if errorlevel 1 py -3 compile.py
)
if errorlevel 1 (
    echo.
    echo Сборка не удалась.
    pause
    exit /b 1
)
echo.
pause

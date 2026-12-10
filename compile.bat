@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Сборка GrandSummary.exe
py -3 compile.py
if errorlevel 1 (
    echo.
    echo Сборка не удалась.
    pause
    exit /b 1
)
echo.
pause

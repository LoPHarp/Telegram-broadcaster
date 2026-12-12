@echo off
chcp 65001 >nul
rem Сборка Rassylka.exe и установщика на Windows 10/11.
rem Нужно: Python 3.11+ (python.org, галочка «Add to PATH») и Inno Setup 6 (jrsoftware.org).
rem Запускать из папки проекта:  installer\build_windows.bat
setlocal
cd /d "%~dp0\.."

if not exist .venv (
    python -m venv .venv || goto :error
)
call .venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip >nul
pip install -r requirements.txt pyinstaller || goto :error

python -m pytest -q || echo Тесты не прошли — сборка продолжается, но лучше разобраться.

pyinstaller --noconfirm rassylka.spec || goto :error

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
    echo Inno Setup 6 не найден: папка dist\Rassylka готова, установщик не собран.
    goto :eof
)
%ISCC% installer\rassylka.iss || goto :error
echo.
echo Готово: dist\Rassylka-Setup-*.exe
goto :eof

:error
echo Сборка остановилась с ошибкой.
exit /b 1

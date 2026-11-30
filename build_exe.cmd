@echo off
setlocal
cd /d "%~dp0"

echo Проверка PyInstaller...
py -3 -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Устанавливаю PyInstaller...
    py -3 -m pip install --upgrade pyinstaller
    if errorlevel 1 (
        echo Ошибка установки PyInstaller.
        pause
        exit /b 1
    )
)

echo Сборка SpotifyIpSearch.exe...
py -3 -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --console ^
    --name SpotifyIpSearch ^
    --distpath . ^
    find_spotify_ip.py

if errorlevel 1 (
    echo Ошибка сборки!
    pause
    exit /b 1
)

if exist "build" rmdir /s /q "build"
if exist "SpotifyIpSearch.spec" del /q "SpotifyIpSearch.spec"

echo.
echo Готово: %~dp0SpotifyIpSearch.exe
pause

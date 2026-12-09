@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>&1
cd /d "%~dp0"

set "exe=%~dp0SpotifyIpSearch.exe"
set "script=%~dp0find_spotify_ip.py"
set "runner="

if exist "%exe%" (
    set "runner="%exe%""
    goto runner_ready
)

if not exist "%script%" (
    echo Поместите лаунчер в одну папку с SpotifyIpSearch.exe или find_spotify_ip.py.
    pause
    exit /b 2
)

where py >nul 2>&1
if not errorlevel 1 (
    set "runner=py -3 -u "%script%""
    goto runner_ready
)

where python >nul 2>&1
if not errorlevel 1 (
    set "runner=python -u "%script%""
    goto runner_ready
)

echo Python не найден.
echo Скачайте готовый SpotifyIpSearch.exe из раздела Releases на GitHub — для него Python не требуется.
pause
exit /b 2

:runner_ready
if not "%~1"=="" (
    %runner% %*
    exit /b %errorlevel%
)

:menu
cls
echo ==================================================
echo   Spotify IP Search  ^|  Меню управления
echo ==================================================
echo   1. Найти лучший IP и применить (hosts + кэш + Zapret)
echo   2. Проверить доступные IP без записи (preview)
echo   3. Проверить конкретный IP вручную
echo   4. Обновить list-general.txt в Zapret
echo   5. Указать папку Zapret вручную
echo   6. Очистить веб-кэш Spotify и кэш DNS
echo   7. Показать текущие записи Spotify в hosts
echo   8. Удалить записи Spotify из hosts (откат)
echo   0. Выход
echo ==================================================
set "choice="
set /p "choice=Выберите действие [0-8]: "

if "%choice%"=="0" exit /b 0
if "%choice%"=="1" goto act_apply
if "%choice%"=="2" goto act_preview
if "%choice%"=="3" goto act_check_ip
if "%choice%"=="4" goto act_zapret
if "%choice%"=="5" goto act_zapret_dir
if "%choice%"=="6" goto act_cache
if "%choice%"=="7" goto act_show_hosts
if "%choice%"=="8" goto act_restore
echo Неверный выбор.
pause
goto menu

:act_apply
echo.
%runner% --apply --no-pause
echo.
pause
goto menu

:act_preview
echo.
%runner% --preview --verbose --no-pause
echo.
pause
goto menu

:act_check_ip
echo.
set "target_ip="
set /p "target_ip=Введите IPv4 для проверки: "
if "%target_ip%"=="" goto menu
echo.
%runner% --check-ip "%target_ip%" --preview --verbose --no-pause
echo.
pause
goto menu

:act_zapret
echo.
%runner% --zapret-only --verbose --no-pause
echo.
pause
goto menu

:act_zapret_dir
echo.
set "zdir="
set /p "zdir=Введите путь к папке zapret (где есть lists\list-general.txt): "
if "%zdir%"=="" goto menu
echo.
%runner% --zapret-only --zapret-dir "%zdir%" --verbose --no-pause
echo.
pause
goto menu

:act_cache
echo.
%runner% --clear-cache --no-pause
echo.
pause
goto menu

:act_show_hosts
echo.
%runner% --show-hosts --no-pause
echo.
pause
goto menu

:act_restore
echo.
%runner% --restore --no-pause
echo.
pause
goto menu

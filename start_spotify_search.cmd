@echo off
setlocal
chcp 65001 >nul 2>&1
set "exe=%~dp0SpotifyIpSearch.exe"
set "script=%~dp0find_spotify_ip.py"

if exist "%exe%" (
    "%exe%" %*
    set "result=%errorlevel%"
    goto finish
)

if not exist "%script%" (
    echo Поместите лаунчер в одну папку с SpotifyIpSearch.exe или find_spotify_ip.py.
    set "result=2"
    goto finish
)

where py >nul 2>&1
if errorlevel 1 (
    where python >nul 2>&1
    if errorlevel 1 (
        echo Python не найден.
        echo Скачайте готовый SpotifyIpSearch.exe из раздела Releases на GitHub — для него Python не требуется.
        set "result=2"
        goto finish
    )
    python -u "%script%" %*
) else (
    py -3 -u "%script%" %*
)
set "result=%errorlevel%"

:finish
echo.
if "%~1"=="" pause
exit /b %result%

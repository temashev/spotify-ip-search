# Spotify IP Search

Утилита для Windows x64, которая находит рабочие IPv4-адреса для доменов Spotify (веб-плеер, десктопный клиент и аудио-CDN), проверяет их доступность по HTTPS и прописывает лучший адрес в системный файл `hosts`.

## Быстрый старт

1. Отключите VPN в режиме TUN (если используется) и закройте Spotify.
2. Запустите `SpotifyIpSearch.exe` двойным щелчком (или запустите [`start_spotify_search.cmd`](start_spotify_search.cmd) для работы через Python).
3. Программа найдёт подходящий IP, проверит доступ к веб-плееру, авторизации, API, `apresolve` и аудио-CDN, после чего запросит права администратора (UAC) для обновления `hosts`, очистит веб-кэш Spotify и сбросит кэш DNS.
4. Перезапустите Spotify.

## Запуск из командной строки

Поддерживаются как `SpotifyIpSearch.exe`, так и прямой запуск скрипта через Python 3.9+ (`py -3 find_spotify_ip.py`):

* **Только проверка (без изменения `hosts`)**:
  ```powershell
  .\SpotifyIpSearch.exe --preview --verbose
  ```
* **Удалить все записи Spotify из `hosts` и сбросить кэш DNS**:
  ```powershell
  .\SpotifyIpSearch.exe --restore
  ```
* **Проверить конкретный IP на всех доменах**:
  ```powershell
  .\SpotifyIpSearch.exe --check-ip 217.60.179.6 --preview --verbose
  ```
* **Исключить проблемный IP из поиска**:
  ```powershell
  .\SpotifyIpSearch.exe --exclude 1.2.3.4
  ```
* **Прочие флаги**:
  * `--apply` — применить результат в `hosts` (используется по умолчанию при запуске без параметров)
  * `--dns-only` — искать только через системный DNS и DoH/DoT, не скачивая списки и обсуждения с GitHub
  * `--ignore-tunnel` — выполнять проверки через текущий сетевой маршрут без попытки обхода TUN
  * `--timeout N` — таймаут HTTPS-проверки в секундах (от `2` до `15`, по умолчанию `5`)
  * `--no-pause` — не ждать нажатия `Enter` перед закрытием окна
  * `--verbose` — подробный лог по каждому источнику и домену

## Сборка `.exe` из Python

Для работы [`find_spotify_ip.py`](find_spotify_ip.py) не требуются сторонние библиотеки (используются только стандартная библиотека Python, системные `curl.exe` и `powershell.exe`).

Чтобы пересобрать автономный `SpotifyIpSearch.exe` после редактирования скрипта, запустите [`build_exe.cmd`](build_exe.cmd) — скрипт при необходимости установит PyInstaller и соберёт единый исполняемый файл в корне папки.

## Статус Spotify в Discord

Если музыка играет, но текущий трек не отображается в Discord, попробуйте указать в настройках IPv4-адаптера Windows DNS **`1.1.1.1`** и **`1.0.0.1`**, перезапустите Spotify и Discord и включите интеграцию в **Настройки пользователя → Интеграции → Spotify**.

---

Форк проекта [inihan36-tech/spotify-ip-search](https://github.com/inihan36-tech/spotify-ip-search).

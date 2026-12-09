# Spotify IP Search

Утилита для Windows x64, которая находит рабочие IPv4-адреса для доменов Spotify (веб-плеер, десктопный клиент и аудио-CDN), проверяет их доступность по HTTPS и прописывает лучший адрес в системный файл `hosts`.

## Быстрый старт

1. Отключите VPN в режиме TUN (если используется) и закройте Spotify.
2. Скачайте готовый `SpotifyIpSearch.exe` из [Releases](https://github.com/temashev/spotify-ip-search/releases/latest) (устанавливать Python **не нужно**):
   * двойной щелчок по `SpotifyIpSearch.exe` сразу запускает поиск, обновление `hosts`, очистку кэша и обновление `list-general.txt` (если найден `zapret`);
   * для работы через интерактивное меню (как в `zapret`) запустите [`start_spotify_search.cmd`](start_spotify_search.cmd) или `SpotifyIpSearch.exe --menu`.
3. Подтвердите запрос прав администратора (UAC) для обновления `hosts`, после чего перезапустите Spotify (и `zapret`, если его список обновился).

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
  * `--menu` — интерактивное меню выбора действий
  * `--apply` — применить результат в `hosts` (используется по умолчанию при запуске без параметров)
  * `--zapret-only` — обновить только `list-general.txt` в папке `zapret`
  * `--update-zapret` — принудительно обновить `list-general.txt` (с выбором папки, если не найдена)
  * `--zapret-dir PATH` — указать путь к папке `zapret` или файлу `list-general.txt` (сохраняется)
  * `--no-zapret` — пропустить обновление `list-general.txt`
  * `--clear-cache` — очистить только веб-кэш Spotify и сбросить DNS
  * `--show-hosts` — показать текущие записи Spotify в `hosts`
  * `--dns-only` — искать только через системный DNS и DoH/DoT, не скачивая списки и обсуждения с GitHub
  * `--ignore-tunnel` — выполнять проверки через текущий сетевой маршрут без попытки обхода TUN
  * `--no-remote-config` — использовать только локальный `sources.json` (если есть рядом) или встроенные списки
  * `--no-speed-test` — пропустить замер скорости загрузки на лучших IP
  * `--timeout N` — таймаут HTTPS-проверки в секундах (от `2` до `15`, по умолчанию `5`)
  * `--no-pause` — не ждать нажатия `Enter` перед закрытием окна
  * `--verbose` — подробный лог по каждому источнику и домену

## Конфигурация источников (`sources.json`)

Список SmartDNS, DoH-серверов, IP-кандидатов и открытых списков вынесен в [`sources.json`](sources.json). При запуске программа автоматически подтягивает актуальный `sources.json` с GitHub (если доступен), а при отсутствии сети использует локальный `sources.json` рядом с `.exe` или встроенный резервный список.

## Сборка `.exe` из Python

Для работы [`find_spotify_ip.py`](find_spotify_ip.py) не требуются сторонние библиотеки (используются только стандартная библиотека Python, системные `curl.exe` и `powershell.exe`).

Чтобы пересобрать автономный `SpotifyIpSearch.exe` после редактирования скрипта, запустите [`build_exe.cmd`](build_exe.cmd) — скрипт при необходимости установит PyInstaller и соберёт единый исполняемый файл в корне папки.

## Статус Spotify в Discord

Если музыка играет, но текущий трек не отображается в Discord, попробуйте указать в настройках IPv4-адаптера Windows DNS **`1.1.1.1`** и **`1.0.0.1`**, перезапустите Spotify и Discord и включите интеграцию в **Настройки пользователя → Интеграции → Spotify**.

---

Форк проекта [inihan36-tech/spotify-ip-search](https://github.com/inihan36-tech/spotify-ip-search).

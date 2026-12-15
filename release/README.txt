Fetchy 1.1.3 — установка на Linux
=================================

В архиве:
  fetchy-1.1.3.sh  — единый установщик со встроенной программой Fetchy
  README.txt       — эта инструкция

Поддерживаются Arch Linux, Debian/Ubuntu/Linux Mint, Fedora, openSUSE и Alpine.
Требуется Python 3.12+. Для загрузок нужны yt-dlp, ffmpeg и, для YouTube,
JavaScript-рантайм (рекомендуется Deno 2.3+). Установщик проверяет зависимости,
предлагает установить недостающие системные пакеты, ставит yt-dlp через pipx и
автоматически устанавливает Deno, если подходящего JavaScript-рантайма нет.
Python-зависимости Fetchy скачиваются при установке, поэтому нужен интернет.


Быстрая установка
-----------------

1. Распакуйте архив:

       unzip fetchy-1.1.3-linux.zip

2. Сделайте установщик исполняемым и запустите меню:

       chmod +x fetchy-1.1.3.sh
       ./fetchy-1.1.3.sh

3. Выберите «Install». После завершения откройте новый терминал и запустите:

       fetchy


Установка одной командой
------------------------

       ./fetchy-1.1.3.sh install --yes

Флаг --yes разрешает установку недостающих системных пакетов без вопроса.


Другие команды
--------------

       ./fetchy-1.1.3.sh update
       ./fetchy-1.1.3.sh status
       ./fetchy-1.1.3.sh uninstall
       ./fetchy-1.1.3.sh uninstall --purge
       ./fetchy-1.1.3.sh --dry-run install --yes

--dry-run показывает действия без изменений в системе.
--purge при удалении также очищает настройки, историю и кэш.
Скачанные медиафайлы удалитель никогда не трогает.

При запуске Fetchy сам проверяет обновления Fetchy и yt-dlp и показывает результат
на главном экране; свежий yt-dlp подтягивается автоматически. Обновить саму Fetchy
можно на экране «О программе» кнопкой «Обновить Fetchy» (после подтверждения и с
перезапуском) или командой update выше. Лицензия: GPL-3.0-only.


YouTube и JavaScript
--------------------

Для YouTube нужен yt-dlp 2025.11.12+ и один из рантаймов:

  - Deno 2.3+ (рекомендуется)
  - Node 22+
  - QuickJS
  - Bun

Fetchy сам добавляет yt-dlp флаг --remote-components ejs:github, чтобы подтянуть
EJS-скрипты для решения JS-задач YouTube. Для этого нужен доступ к GitHub.
Если Deno не установлен, установщик попробует поставить его пакетом дистрибутива
или скачает официальный бинарник в ~/.local/bin/deno. Вручную, например, на Arch Linux:

       sudo pacman -S deno


Что и куда устанавливается
--------------------------

  Программа:  ~/.local/share/fetchy/venv
  Запуск:     ~/.local/bin/fetchy
  Настройки:  ~/.config/fetchy/config.toml
  История:    ~/.local/share/fetchy/history.sqlite3
  Кэш/логи:   ~/.cache/fetchy

Установщик добавляет ~/.local/bin в PATH для sh, bash, zsh и fish.


Если установка пишет «No module named pip»
------------------------------------------

В Python-окружении нет pip. На Debian, Ubuntu и Linux Mint установите поддержку
виртуального окружения:

       sudo apt update
       sudo apt install python3-venv python3-pip

Установщик сам определяет такую ситуацию и ставит versioned-пакет
(python3.12-venv или python3.13-venv) под вашу версию Python. Чтобы исправить
вручную, удалите окружение и запустите установку снова:

       rm -rf ~/.local/share/fetchy/venv
       ./fetchy-1.1.3.sh install

Нужен Python 3.12+. В Linux Mint 21 стоит Python 3.10 — используйте Mint 22.
Проверить версию: python3 --version


Если команда fetchy не найдена
------------------------------

Откройте новый терминал или выполните в текущем:

       export PATH="$HOME/.local/bin:$PATH"

Затем снова запустите:

       fetchy


SHA-256 установщика
-------------------

427ae49fca569536d439b27fe399481eec7d75038990ca7d24b1cf2cfbece58e

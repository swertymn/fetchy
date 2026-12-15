"""Lightweight English/Russian interface translation."""

from __future__ import annotations

import os
from collections.abc import Mapping

SUPPORTED_LANGUAGES = ("en", "ru")

_RU: dict[str, str] = {
    "Dashboard": "Панель",
    "Downloads": "Загрузки",
    "History": "История",
    "Settings": "Настройки",
    "About": "О программе",
    "Debug": "Отладка",
    "Quit": "Выход",
    "Back": "Назад",
    "Cancel": "Отмена",
    "Retry": "Повторить",
    "Delete": "Удалить",
    "Open": "Открыть",
    "Clear history": "Очистить историю",
    "Cancel all": "Отменить все",
    "Cancel all downloads": "Отменить все загрузки",
    "Inspect a YouTube link": "Проверить ссылку YouTube",
    "Paste": "Вставить",
    "Inspect": "Проверить",
    "Tab to the URL field, paste a link, then press Enter.": (
        "Перейдите к полю URL по Tab, вставьте ссылку и нажмите Enter."
    ),
    "Inspecting URL...": "Проверяем ссылку...",
    "Reading clipboard...": "Читаем буфер обмена...",
    "Pasted from clipboard. Press Enter to inspect.": (
        "Вставлено из буфера. Нажмите Enter для проверки."
    ),
    "Media details": "Информация о видео",
    "Download": "Загрузка",
    "Mode": "Режим",
    "Video": "Видео",
    "Audio": "Аудио",
    "Quality": "Качество",
    "Container": "Контейнер",
    "Audio format": "Аудиоформат",
    "Save to": "Сохранить в",
    "Filename template": "Шаблон имени файла",
    "Extras": "Дополнительно",
    "Embed metadata": "Встроить метаданные",
    "Embed thumbnail": "Встроить обложку",
    "Download subtitles": "Скачать субтитры",
    "Subtitles": "Субтитры",
    "Off": "Выкл",
    "Subtitle languages, e.g. en,de": "Языки субтитров, например en,de",
    "{code} (auto)": "{code} (авто)",
    "{name} ({code}, auto)": "{name} ({code}, авто)",
    "No subtitles available for this video.": "У этого видео нет доступных субтитров.",
    "Use Settings default ({languages})": "По умолчанию из настроек ({languages})",
    "Auto captions from Settings ({languages})": "Автосубтитры из настроек ({languages})",
    "Subtitle availability is checked for each playlist item when downloading.": (
        "Доступность субтитров проверяется для каждого видео плейлиста при загрузке."
    ),
    "Available fields": "Доступные поля",
    "Select a field to add it to the template.": ("Выберите поле, чтобы добавить его в шаблон."),
    "Audio language": "Язык аудио",
    "Preview: {name}": "Предпросмотр: {name}",
    "Enter a filename template.": "Введите шаблон имени файла.",
    "Video title": "Название видео",
    "Channel / author": "Канал / автор",
    "Upload date": "Дата публикации",
    "Video ID": "ID видео",
    "Resolution": "Разрешение",
    "File extension": "Расширение файла",
    "Start download": "Начать загрузку",
    "Start playlist download": "Начать загрузку плейлиста",
    "Playlist entries could not be loaded. Inspect the playlist again or use a direct video link.": (
        "Не удалось загрузить элементы плейлиста. Проверьте плейлист ещё раз или "
        "используйте прямую ссылку на видео."
    ),
    "Inspect the playlist again or use a direct video link.": (
        "Проверьте плейлист ещё раз или используйте прямую ссылку на видео."
    ),
    "Best available": "Лучшее доступное",
    "2160p (4K)": "2160p (4K)",
    "1440p": "1440p",
    "1080p": "1080p",
    "720p": "720p",
    "480p": "480p",
    "Lowest available": "Самое низкое",
    "MP4 (preferred)": "MP4 (предпочтительно)",
    "MKV": "MKV",
    "Automatic": "Автоматически",
    "Best available (no re-encode)": "Лучшее доступное (без перекодирования)",
    "MP3": "MP3",
    "M4A": "M4A",
    "Opus": "Opus",
    "FLAC": "FLAC",
    "WAV": "WAV",
    "Uploader": "Автор",
    "Type": "Тип",
    "Duration": "Длительность",
    "Uploaded": "Опубликовано",
    "Link": "Ссылка",
    "Thumbnail": "Обложка",
    "Unknown": "Неизвестно",
    "Untitled": "Без названия",
    "Playlist": "Плейлист",
    "Search playlist": "Поиск по плейлисту",
    "Select all": "Выбрать все",
    "Clear selection": "Сбросить выбор",
    "Download selected": "Скачать выбранные",
    "Selected {count} of {total} items.": "Выбрано {count} из {total}.",
    "Select at least one playlist item.": "Выберите хотя бы один элемент плейлиста.",
    "Use the playlist list above to choose videos.": ("Отметьте видео в списке плейлиста выше."),
    "No downloads yet": "Загрузок пока нет",
    "Nothing is downloading right now.": "Сейчас ничего не загружается.",
    "Downloads you start will appear here with progress, speed, and status.": (
        "Начатые загрузки появятся здесь с прогрессом, скоростью и статусом."
    ),
    "Title": "Название",
    "State": "Статус",
    "Progress": "Прогресс",
    "Speed": "Скорость",
    "Queued": "В очереди",
    "Downloading": "Загружается",
    "Completed": "Завершено",
    "Failed": "Ошибка",
    "Cancelled": "Отменено",
    "Waiting for progress...": "Ожидаем прогресс...",
    "Waiting for a free download slot.": "Ожидает свободный слот загрузки.",
    "The output path could not be determined.": "Не удалось определить путь к файлу.",
    "Downloaded {size}": "Скачано {size}",
    "of {size}": "из {size}",
    "Speed {speed}": "Скорость {speed}",
    "ETA {eta}": "Осталось {eta}",
    "Downloading: {title}": "Загружается: {title}",
    "Saved to: {path}": "Сохранено в: {path}",
    "Quality: {quality} / {container}": "Качество: {quality} / {container}",
    "Audio: {format}": "Аудио: {format}",
    "Duration: {duration}": "Длительность: {duration}",
    "Size: {size}": "Размер: {size}",
    "Cancelled.": "Отменено.",
    " (estimated)": " (оценка)",
    "Table": "Таблица",
    "Cancel all?": "Отменить все?",
    "This stops {count} active or queued download(s). Partial files, if any, are kept.": (
        "Будет остановлено задач: {count}. Частичные файлы сохраняются."
    ),
    "Deleting a task removes it from this list and history; files are kept.": (
        "Удаление задачи убирает её из списка и истории; файлы сохраняются."
    ),
    "Quitting Fetchy cancels active and queued downloads. Deleting a task removes it from this list and history; files are kept.": (
        "При выходе активные и ожидающие загрузки отменяются. Удаление задачи "
        "убирает её из списка и истории; файлы сохраняются."
    ),
    "Cancel all downloads?": "Отменить все загрузки?",
    "No history yet": "Истории пока нет",
    "Completed, failed, and cancelled downloads will be listed here.": (
        "Здесь появятся завершённые, неудачные и отменённые загрузки."
    ),
    "History is stored locally on this machine.": "История хранится локально.",
    "Loading history...": "Загружаем историю...",
    "Clearing history removes records only. Media files are never deleted.": (
        "Очистка истории удаляет только записи. Медиафайлы не удаляются."
    ),
    "Clearing history?": "Очистить историю?",
    "Clear history?": "Очистить историю?",
    "This removes saved history records only. Downloaded and partial media files are never deleted.": (
        "Будут удалены только записи истории. Скачанные и частичные файлы сохраняются."
    ),
    "Cleared {count} history records. Media files were not deleted.": (
        "Удалено записей: {count}. Медиафайлы не тронуты."
    ),
    "1 saved record.": "Сохранена 1 запись.",
    "{count} saved records.": "Сохранённых записей: {count}.",
    "Output: {path}": "Файл: {path}",
    "The download was cancelled.": "Загрузка отменена.",
    "Could not load history. See the Debug tab for details.": (
        "Не удалось загрузить историю. Подробности во вкладке Отладка."
    ),
    "The output file and its folder are no longer available.": (
        "Файл и его папка больше недоступны."
    ),
    "Could not open the path with the system file manager.": (
        "Не удалось открыть путь системным файловым менеджером."
    ),
    "{count} saved record(s).": "Сохранённых записей: {count}.",
    "No log entries yet.": "Записей в логе пока нет.",
    "Terminal too small\n\nResize to at least {width} x {height}.": (
        "Терминал слишком мал.\n\nУвеличьте окно минимум до {width} x {height}."
    ),
    "Showing {count} recent entries (updates every second).": (
        "Показаны последние записи: {count} (обновление раз в секунду)."
    ),
    "Log file": "Файл лога",
    "Log file: {path}": "Файл лога: {path}",
    "About Fetchy": "О Fetchy",
    "Version": "Версия",
    "Python": "Python",
    "Created by": "Создатель",
    "Diagnostics": "Диагностика",
    "Locations": "Расположение",
    "Config": "Конфиг",
    "Data": "Данные",
    "History DB": "База истории",
    "Cache": "Кэш",
    "available": "доступно",
    "not found": "не найдено",
    "Checking yt-dlp, ffmpeg, and JavaScript runtime...": (
        "Проверяем yt-dlp, ffmpeg и JavaScript-рантайм..."
    ),
    "Configuration warning: {problem}": "Предупреждение конфигурации: {problem}",
    "Checking for updates...": "Проверяем обновления...",
    "Fetchy maintenance": "Обслуживание Fetchy",
    "Update Fetchy": "Обновить Fetchy",
    "Update Fetchy?": "Обновить Fetchy?",
    "Fetchy will download the latest release installer from GitHub and update the installed application. Restart Fetchy after the update.": (
        "Fetchy скачает установщик последнего релиза с GitHub и обновит установленную "
        "программу. После обновления перезапустите Fetchy."
    ),
    "Fetchy is up to date ({version}).": "Fetchy актуален ({version}).",
    "Could not check for Fetchy updates: {error}": (
        "Не удалось проверить обновления Fetchy: {error}"
    ),
    "Updating Fetchy...": "Обновляем Fetchy...",
    "Fetchy was updated. Restart Fetchy to use the new version.": (
        "Fetchy обновлён. Перезапустите Fetchy, чтобы использовать новую версию."
    ),
    "Fetchy {version} was installed. Restart Fetchy to use it.": (
        "Установлена версия Fetchy {version}. Перезапустите Fetchy, чтобы её использовать."
    ),
    "Fetchy could not be updated: {summary}": ("Не удалось обновить Fetchy: {summary}"),
    "Updating yt-dlp {current} → {latest}...": ("Обновляем yt-dlp {current} → {latest}..."),
    "yt-dlp updated: {old} → {new}.": "yt-dlp обновлён: {old} → {new}.",
    "yt-dlp update failed: {summary}": "Не удалось обновить yt-dlp: {summary}",
    "yt-dlp update check failed.": "Не удалось проверить обновления yt-dlp.",
    "Fetchy update available: {current} → {latest} — open About (5).": (
        "Доступно обновление Fetchy: {current} → {latest} — откройте «О программе» (5)."
    ),
    "Fetchy update check failed.": "Не удалось проверить обновления Fetchy.",
    "Update check failed.": "Не удалось проверить обновления.",
    "yt-dlp maintenance": "Обслуживание yt-dlp",
    "Check for updates": "Проверить обновления",
    "Update yt-dlp": "Обновить yt-dlp",
    "Update yt-dlp?": "Обновить yt-dlp?",
    "Fetchy will update yt-dlp using pipx when pipx manages it, otherwise with yt-dlp's own update command. This modifies the external tool.": (
        "Fetchy обновит yt-dlp через pipx, если он установлен через pipx, иначе "
        "собственной командой обновления yt-dlp. Это изменит внешний инструмент."
    ),
    "Current version: {version}": "Текущая версия: {version}",
    "Update available: {current} → {latest}": ("Доступно обновление: {current} → {latest}"),
    "yt-dlp is up to date ({version}).": "yt-dlp актуален ({version}).",
    "Checking for yt-dlp updates...": "Проверяем обновления yt-dlp...",
    "Updating yt-dlp...": "Обновляем yt-dlp...",
    "yt-dlp is not available; updates cannot be checked.": (
        "yt-dlp недоступен; проверка обновлений невозможна."
    ),
    "Could not check for updates: {error}": "Не удалось проверить обновления: {error}",
    "{summary} Current version: {version}": "{summary} Текущая версия: {version}",
    "Interface": "Интерфейс",
    "Language": "Язык",
    "Theme": "Тема",
    "Auto (system)": "Авто (система)",
    "English": "English",
    "Russian": "Русский",
    "Fetchy Dark": "Fetchy тёмная",
    "Fetchy Light": "Fetchy светлая",
    "Nord": "Nord",
    "Dracula": "Dracula",
    "Gruvbox Dark": "Gruvbox тёмная",
    "Solarized Dark": "Solarized тёмная",
    "Solarized Light": "Solarized светлая",
    "Catppuccin Mocha": "Catppuccin Mocha",
    "Tokyo Night": "Tokyo Night",
    "Monokai": "Monokai",
    "Maximum concurrent downloads": "Максимум одновременных загрузок",
    "Existing files": "Существующие файлы",
    "Skip existing files": "Пропускать существующие файлы",
    "Overwrite existing files": "Перезаписывать существующие файлы",
    "File naming": "Имя файла",
    "Build the filename from fields or edit the template manually.": (
        "Соберите имя из полей или отредактируйте шаблон вручную."
    ),
    "Cookies": "Cookies",
    "Cookies file": "Файл cookies",
    "Cookies from browser": "Cookies из браузера",
    "No browser cookies": "Не использовать cookies браузера",
    "External tools": "Внешние программы",
    "Fetchy uses your installed yt-dlp and ffmpeg. Leave a path empty to detect the executable automatically.": (
        "Fetchy использует установленные yt-dlp и ffmpeg. Оставьте путь пустым, "
        "чтобы находить программу автоматически."
    ),
    "yt-dlp executable": "Программа yt-dlp",
    "ffmpeg executable": "Программа ffmpeg",
    "Auto-detect": "Определить автоматически",
    "Formats": "Форматы",
    "{count} formats ({video} video, {audio} audio)": (
        "Форматов: {count} (видео — {video}, аудио — {audio})"
    ),
    "No format details reported": "Данные о форматах не получены",
    "Save settings": "Сохранить настройки",
    "The cookies file does not exist.": "Файл cookies не найден.",
    "Choose an existing cookies file or disable cookies.": (
        "Выберите существующий файл cookies или отключите cookies."
    ),
    "Settings saved. Theme applies now; language changes after restart.": (
        "Настройки сохранены. Тема применяется сразу, язык — после перезапуска."
    ),
    "Could not save settings.": "Не удалось сохранить настройки.",
    "Clearing history never deletes media files.": (
        "Очистка истории никогда не удаляет медиафайлы."
    ),
    "Delete task": "Удалить задачу",
    "Confirm": "Подтвердить",
    "FFmpeg": "FFmpeg",
    "FFmpeg tools": "Инструменты FFmpeg",
    "Create a new file from a local video or audio file. The source is never modified.": (
        "Создайте новый файл из локального видео или аудио. Исходный файл не изменяется."
    ),
    "Copies the streams into the selected container without re-encoding. Incompatible codecs are rejected.": (
        "Копирует потоки в выбранный контейнер без перекодирования. "
        "Несовместимые кодеки отклоняются."
    ),
    "Re-encodes the video. The final size depends on the source and the selected quality.": (
        "Перекодирует видео. Итоговый размер зависит от источника и выбранного качества."
    ),
    "Creates an audio-only file from the selected track.": (
        "Создаёт аудиофайл из выбранной дорожки."
    ),
    "Output preview": "Предпросмотр вывода",
    "Output format": "Формат вывода",
    "Format: {format}": "Формат: {format}",
    "Streams: {streams}": "Потоки: {streams}",
    "Copied from the source": "Копируются из источника",
    "H.264 + copied audio": "H.264 + исходное аудио",
    "FLAC (lossless)": "FLAC (без потерь)",
    "PCM (uncompressed)": "PCM (без сжатия)",
    "Compression: {quality} (CRF {crf})": "Сжатие: {quality} (CRF {crf})",
    "Choose an input file to see the output path.": (
        "Выберите исходный файл, чтобы увидеть путь вывода."
    ),
    "Choose an output format.": "Выберите формат вывода.",
    "Choose an output folder.": "Выберите папку вывода.",
    "Source size: {size}": "Размер источника: {size}",
    "Streams are copied; the output size is close to the source.": (
        "Потоки копируются; размер вывода близок к исходному."
    ),
    "The final size depends on the source and the selected quality.": (
        "Итоговый размер зависит от источника и выбранного качества."
    ),
    "The final size depends on the codec and bitrate.": (
        "Итоговый размер зависит от кодека и битрейта."
    ),
    "The input file does not exist.": "Исходный файл не найден.",
    "Existing output will be replaced.": "Существующий файл будет заменён.",
    "Existing output will not be overwritten.": "Существующий файл не будет перезаписан.",
    "MPEG-TS": "MPEG-TS",
    "WebM": "WebM",
    "MOV": "MOV",
    "AVI": "AVI",
    "AAC": "AAC",
    "OGG": "OGG",
    "Input file": "Исходный файл",
    "Input files": "Исходные файлы",
    "Add files...": "Добавить файлы...",
    "Remove selected": "Удалить выбранные",
    "Clear": "Очистить",
    "No input files selected.": "Исходные файлы не выбраны.",
    "{count} files selected · {size}": "Выбрано файлов: {count} · {size}",
    "Per source file": "По имени исходного файла",
    "Choose input files to see the output path.": (
        "Выберите исходные файлы, чтобы увидеть путь вывода."
    ),
    "Files: {count}": "Файлов: {count}",
    "Output folder: {path}": "Папка вывода: {path}",
    "Output pattern: <source name>.{ext}": "Шаблон вывода: <имя источника>.{ext}",
    "Quality: {quality} (q:v {value})": "Качество: {quality} (q:v {value})",
    "{count} existing outputs will be replaced.": ("Существующих файлов будет заменено: {count}."),
    "{count} existing outputs will not be overwritten.": (
        "Существующих файлов не будет перезаписано: {count}."
    ),
    "Choose at least one input file.": "Выберите хотя бы один исходный файл.",
    "Use Add files... to choose media files.": (
        "Нажмите «Добавить файлы...», чтобы выбрать медиафайлы."
    ),
    "Queued {count} file(s).": "В очередь добавлено файлов: {count}.",
    "Two selected files would write the same output file.": (
        "Два выбранных файла будут записаны в один и тот же файл."
    ),
    "Some selected files would write the same output file.": (
        "Некоторые выбранные файлы будут записаны в один и тот же файл."
    ),
    "Remove one of the files or choose a different operation.": (
        "Удалите один из файлов или выберите другую операцию."
    ),
    "Encoding": "Кодирование",
    "Copy streams (no re-encode)": "Копировать потоки (без перекодирования)",
    "Re-encode for compatibility": "Перекодировать для совместимости",
    "Changes the container. Copying is fast and lossless; re-encoding converts the codecs for compatibility.": (
        "Меняет контейнер. Копирование быстрое и без потерь; перекодирование "
        "преобразует кодеки для совместимости."
    ),
    "Extracts or converts the first audio track to a standalone audio file.": (
        "Извлекает или конвертирует первую аудиодорожку в отдельный аудиофайл."
    ),
    "Audio converter": "Аудиоконвертер",
    "H.264 + AAC": "H.264 + AAC",
    "MPEG-4 + MP3": "MPEG-4 + MP3",
    "VP9 + Opus": "VP9 + Opus",
    "Choose files": "Выбор файлов",
    "Go": "Перейти",
    "Up": "Вверх",
    "Folders": "Папки",
    "Open a subfolder": "Открыть подпапку",
    "Extension filter (empty = all files)": ("Фильтр расширений (пусто = все файлы)"),
    "Include subfolders": "Включая подпапки",
    "Add selected": "Добавить выбранные",
    "Add all matching": "Добавить все подходящие",
    "This folder does not exist.": "Эта папка не существует.",
    "{count} files found.": "Найдено файлов: {count}.",
    "Showing the first {count} files.": "Показаны первые {count} файлов.",
    "No files match the current filter.": "Нет файлов, подходящих под фильтр.",
    "Select at least one file.": "Выберите хотя бы один файл.",
    "Operation": "Операция",
    "Compression quality": "Качество сжатия",
    "Output folder": "Папка вывода",
    "Output name (without extension)": "Имя файла (без расширения)",
    "Same as the source name": "Как у исходного файла",
    "Overwrite existing output file": "Перезаписывать существующий файл",
    "Start job": "Запустить задачу",
    "Cancel job": "Отменить задачу",
    "Retry job": "Повторить задачу",
    "Clear finished": "Очистить завершённые",
    "Jobs": "Задачи",
    "No ffmpeg jobs yet": "Задач FFmpeg пока нет",
    "Jobs you start will appear here with progress and status.": (
        "Запущенные задачи появятся здесь с прогрессом и статусом."
    ),
    "The source file is never modified.": "Исходный файл никогда не изменяется.",
    "Queued: {source}": "В очереди: {source}",
    "File": "Файл",
    "Running": "Выполняется",
    "Convert container": "Сменить контейнер",
    "Compress video": "Сжать видео",
    "Extract audio": "Извлечь аудио",
    "High quality": "Высокое качество",
    "Balanced": "Сбалансированно",
    "Small file": "Маленький файл",
    "The ffmpeg operation failed.": "Операция ffmpeg не удалась.",
    "Source: {path}": "Источник: {path}",
    "{processed} of {total}": "{processed} из {total}",
    "{speed}x": "{speed}x",
    "Trim (optional)": "Обрезка (необязательно)",
    "Start, e.g. 00:30": "Начало, например 00:30",
    "End, e.g. 01:45": "Конец, например 01:45",
    "Use mm:ss or hh:mm:ss. Leave a field empty for the start or end.": (
        "Используйте мм:сс или чч:мм:сс. Оставьте поле пустым для начала или конца."
    ),
    "Use mm:ss or hh:mm:ss. Copy mode cuts at the nearest keyframe.": (
        "Используйте мм:сс или чч:мм:сс. В режиме копирования резка идёт по "
        "ближайшему ключевому кадру."
    ),
    "The trim start must be before the trim end.": ("Начало обрезки должно быть раньше конца."),
    "Trim: {start} to {end} ({duration})": ("Обрезка: {start} – {end} ({duration})"),
    "Trim: from {start}": "Обрезка: с {start}",
    "Trim: to {end}": "Обрезка: до {end}",
    "Trim times are invalid.": "Времена обрезки указаны неверно.",
    "Original": "Исходное",
    "Resolution: {resolution}": "Разрешение: {resolution}",
    "Audio quality": "Качество аудио",
    "Audio quality: {quality}": "Качество аудио: {quality}",
    "Enter the trim start as mm:ss or hh:mm:ss.": (
        "Введите начало обрезки в формате мм:сс или чч:мм:сс."
    ),
    "Enter the trim end as mm:ss or hh:mm:ss.": (
        "Введите конец обрезки в формате мм:сс или чч:мм:сс."
    ),
    "Copy path": "Копировать путь",
    "Copy URL": "Копировать URL",
    "Path copied to the clipboard.": "Путь скопирован в буфер обмена.",
    "URL copied to the clipboard.": "URL скопирован в буфер обмена.",
    "Move up": "Выше",
    "Move down": "Ниже",
    "Queue": "Очередь",
    "Search history": "Поиск по истории",
    "All records": "Все записи",
    "No history yet.": "Истории пока нет.",
    "Showing {visible} of {total} records.": "Показано {visible} из {total} записей.",
    "{total} records · {completed} completed · {failed} failed · {cancelled} cancelled · {size} total": (
        "Всего: {total} · завершено: {completed} · ошибок: {failed} · "
        "отменено: {cancelled} · размер: {size}"
    ),
    "Export CSV": "Экспорт CSV",
    "Could not export history: {error}": "Не удалось экспортировать историю: {error}",
    "Exported {count} records to {path}.": "Экспортировано записей: {count} в {path}.",
    "Metadata": "Метаданные",
    "Default subtitle languages": "Языки субтитров по умолчанию",
    "Reset settings to defaults?": "Сбросить настройки?",
    "This resets preferences only. History and downloaded media are not removed.": (
        "Сбрасываются только настройки. История и скачанные файлы не удаляются."
    ),
    "Reset to defaults": "Сбросить настройки",
    "Keyboard shortcuts": "Горячие клавиши",
    "Close": "Закрыть",
}


def detect_language(environment: Mapping[str, str] | None = None) -> str:
    env = os.environ if environment is None else environment
    locale = env.get("LC_ALL") or env.get("LC_MESSAGES") or env.get("LANG") or ""
    return "ru" if locale.lower().startswith("ru") else "en"


class Translator:
    """Translates interface text, falling back to English."""

    def __init__(
        self, language: str = "auto", environment: Mapping[str, str] | None = None
    ) -> None:
        if language == "auto":
            self.language = detect_language(environment)
        elif language in SUPPORTED_LANGUAGES:
            self.language = language
        else:
            self.language = "en"

    def t(self, text: str, **values: object) -> str:
        translated = _RU.get(text, text) if self.language == "ru" else text
        return translated.format(**values) if values else translated

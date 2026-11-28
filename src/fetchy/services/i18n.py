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
    "Subtitle languages, e.g. en,de": "Языки субтитров, например en,de",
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
    "yt-dlp maintenance": "Обслуживание yt-dlp",
    "Check for updates": "Проверить обновления",
    "Update yt-dlp": "Обновить yt-dlp",
    "Update yt-dlp?": "Обновить yt-dlp?",
    "Fetchy will run the yt-dlp update command. This modifies the external tool.": (
        "Fetchy выполнит команду обновления yt-dlp. Это изменит внешний инструмент."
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

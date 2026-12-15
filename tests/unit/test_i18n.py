"""Tests for language detection and translation."""

from __future__ import annotations

from fetchy.services.i18n import Translator, detect_language


def test_russian_locale_is_detected() -> None:
    assert detect_language({"LANG": "ru_RU.UTF-8"}) == "ru"
    assert detect_language({"LC_ALL": "ru_RU.UTF-8", "LANG": "en_US.UTF-8"}) == "ru"


def test_other_locales_fall_back_to_english() -> None:
    assert detect_language({"LANG": "en_US.UTF-8"}) == "en"
    assert detect_language({}) == "en"


def test_auto_language_and_fallback() -> None:
    assert Translator("auto", {"LANG": "ru_RU.UTF-8"}).language == "ru"
    assert Translator("en").t("Downloads") == "Downloads"
    assert Translator("ru").t("Downloads") == "Загрузки"
    assert Translator("ru").t("Unknown phrase") == "Unknown phrase"


def test_formatted_translation() -> None:
    translator = Translator("ru")

    assert translator.t("{count} saved records.", count=3) == "Сохранённых записей: 3."


def test_language_menu_labels_are_translated() -> None:
    translator = Translator("ru")

    assert translator.t("Subtitles") == "Субтитры"
    assert translator.t("Off") == "Выкл"
    assert translator.t("English (en, auto)") == "English (en, auto)"
    assert translator.t("{name} ({code}, auto)", name="English", code="en") == (
        "English (en, авто)"
    )
    assert translator.t("No subtitles available for this video.") == (
        "У этого видео нет доступных субтитров."  # noqa: RUF001
    )


def test_playlist_controls_are_translated() -> None:
    translator = Translator("ru")

    assert translator.t("Search playlist") == "Поиск по плейлисту"
    assert translator.t("Select all") == "Выбрать все"
    assert translator.t("Clear selection") == "Сбросить выбор"
    assert translator.t("Download selected") == "Скачать выбранные"
    assert translator.t("Selected {count} of {total} items.", count=2, total=5) == (
        "Выбрано 2 из 5."
    )


def test_ffmpeg_screen_text_is_translated() -> None:
    translator = Translator("ru")

    assert translator.t("FFmpeg tools") == "Инструменты FFmpeg"
    assert translator.t("Convert container") == "Сменить контейнер"
    assert translator.t("Compress video") == "Сжать видео"
    assert translator.t("Extract audio") == "Извлечь аудио"
    assert translator.t("Trim (optional)") == "Обрезка (необязательно)"
    assert translator.t("Input files") == "Исходные файлы"
    assert translator.t("Audio converter") == "Аудиоконвертер"
    assert translator.t("Re-encode for compatibility") == ("Перекодировать для совместимости")
    assert translator.t("Resolution: {resolution}", resolution="720p") == "Разрешение: 720p"
    assert translator.t("Audio quality: {quality}", quality="High quality") == (
        "Качество аудио: High quality"
    )

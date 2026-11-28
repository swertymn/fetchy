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


def test_playlist_controls_are_translated() -> None:
    translator = Translator("ru")

    assert translator.t("Search playlist") == "Поиск по плейлисту"
    assert translator.t("Select all") == "Выбрать все"
    assert translator.t("Clear selection") == "Сбросить выбор"
    assert translator.t("Download selected") == "Скачать выбранные"
    assert translator.t("Selected {count} of {total} items.", count=2, total=5) == (
        "Выбрано 2 из 5."
    )

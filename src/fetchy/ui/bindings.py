"""Helpers for localizing Textual key-binding descriptions."""

from __future__ import annotations

from dataclasses import replace

from textual.binding import BindingsMap

from fetchy.services.i18n import Translator


def localize_bindings(bindings: BindingsMap, translator: Translator) -> BindingsMap:
    """Return a bindings map with translated descriptions."""
    return BindingsMap(
        [replace(binding, description=translator.t(binding.description)) for _, binding in bindings]
    )

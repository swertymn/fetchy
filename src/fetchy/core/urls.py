"""Validation for user-supplied HTTP(S) URLs."""

from __future__ import annotations

from urllib.parse import urlsplit

from fetchy.domain.errors import InvalidUrlError

SUPPORTED_SCHEMES = frozenset({"http", "https"})


def validate_url(raw: str) -> str:
    """Return a trimmed URL or raise a safe, user-facing error."""
    value = raw.strip()
    if not value:
        raise InvalidUrlError(
            "Enter a URL to inspect.",
            suggestion="Paste a YouTube video or playlist link.",
        )

    if any(character.isspace() or ord(character) < 0x20 for character in value):
        raise InvalidUrlError(
            "This URL contains spaces or control characters.",
            suggestion="Paste the link without extra whitespace.",
        )

    try:
        parts = urlsplit(value)
    except ValueError as exc:
        raise InvalidUrlError(
            "This URL could not be parsed.",
            suggestion="Check the link and try again.",
            detail=str(exc),
        ) from exc

    if parts.scheme.lower() not in SUPPORTED_SCHEMES:
        raise InvalidUrlError(
            "Only http:// and https:// links are supported.",
            suggestion="Paste the full link starting with https://.",
        )

    if not parts.hostname:
        raise InvalidUrlError(
            "This URL has no website address.",
            suggestion="Paste the full YouTube link, including the domain.",
        )

    try:
        _ = parts.port
    except ValueError as exc:
        raise InvalidUrlError(
            "This URL has an invalid port.",
            suggestion="Check the link and try again.",
            detail=str(exc),
        ) from exc

    if parts.username is not None or parts.password is not None:
        raise InvalidUrlError(
            "Links with embedded usernames or passwords are not supported.",
            suggestion="Use a plain video or playlist link.",
        )

    return value

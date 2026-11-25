"""Tests for HTTP(S) URL validation."""

from __future__ import annotations

import pytest

from fetchy.core.urls import validate_url
from fetchy.domain.errors import InvalidUrlError


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=abc123",
        "http://example.com/video",
        "https://youtu.be/abc123",
    ],
)
def test_valid_http_urls_are_accepted(url: str) -> None:
    assert validate_url(url) == url


def test_url_is_trimmed() -> None:
    assert (
        validate_url("  https://www.youtube.com/watch?v=abc123  ")
        == "https://www.youtube.com/watch?v=abc123"
    )


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "youtube.com/watch?v=abc123",
        "ftp://example.com/video",
        "file:///tmp/video.mp4",
        "https:///path-without-host",
        "https://user:secret@example.com/video",
        "https://exa mple.com/video",
        "https://example.com:notaport/video",
        "https://example.com:99999/video",
    ],
)
def test_invalid_urls_are_rejected(url: str) -> None:
    with pytest.raises(InvalidUrlError) as error:
        validate_url(url)

    assert error.value.summary
    assert error.value.suggestion

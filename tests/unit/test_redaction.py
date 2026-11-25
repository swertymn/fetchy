"""Tests for log secret redaction."""

from __future__ import annotations

from fetchy.services.redaction import redact_secrets


def test_sensitive_query_values_are_redacted() -> None:
    text = "get https://cdn.example/video?expire=123&sig=abcdef&id=ok"

    redacted = redact_secrets(text)

    assert "abcdef" not in redacted
    assert "123" not in redacted
    assert "id=ok" in redacted
    assert "sig=[REDACTED]" in redacted


def test_url_credentials_are_redacted() -> None:
    redacted = redact_secrets("https://user:secret@example.com/video")

    assert "secret" not in redacted
    assert "[REDACTED]" in redacted


def test_auth_headers_are_redacted() -> None:
    text = "Cookie: session=abc\nAuthorization: Bearer xyz\nnormal line"

    redacted = redact_secrets(text)

    assert "session=abc" not in redacted
    assert "Bearer xyz" not in redacted
    assert "normal line" in redacted
    assert redacted.count("[REDACTED]") == 2


def test_ordinary_messages_are_unchanged() -> None:
    text = "download finished: /tmp/video.mp4?not-a-secret=1"

    assert redact_secrets(text) == text

"""Redaction of common secrets before diagnostic messages are stored."""

from __future__ import annotations

import re

_SENSITIVE_QUERY = re.compile(
    r"(?i)([?&](?:token|sig|signature|expire|expires|auth|key|password|secret|hdnts|lsig)=)([^&\s]+)"
)
_AUTH_HEADERS = re.compile(
    r"(?im)^([^\n]*(?:authorization|cookie|set-cookie|proxy-authorization)\s*:\s*).*$"
)
_URL_USERINFO = re.compile(r"(?i)(\bhttps?://)[^/\s:@]+:[^/\s@]+@")


def redact_secrets(text: str) -> str:
    """Remove likely credentials and signed-URL values from a log message."""
    text = _URL_USERINFO.sub(r"\1[REDACTED]@", text)
    text = _SENSITIVE_QUERY.sub(r"\1[REDACTED]", text)
    return _AUTH_HEADERS.sub(r"\1[REDACTED]", text)

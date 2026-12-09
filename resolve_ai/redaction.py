"""Deterministic local minimization of common identifiers in incident text."""

from __future__ import annotations

import re

EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"\b(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}\b")
SERIAL = re.compile(r"\b(?:IMEI|S/N|SN|serial(?: number)?)\s*[:#]?\s*[A-Z0-9-]{6,}\b", re.I)
LONG_NUMBER = re.compile(r"\b\d{10,}\b")


def minimize_identifiers(text: str) -> str:
    """Replace common identifiers; this is not certified de-identification."""
    text = EMAIL.sub("[REDACTED]", text)
    text = PHONE.sub("[REDACTED]", text)
    text = SERIAL.sub("[REDACTED]", text)
    return LONG_NUMBER.sub("[REDACTED]", text)

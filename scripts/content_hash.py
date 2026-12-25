"""Check pinned SHA-256 values without depending on line endings.

Windows writes CRLF, git stores LF and may convert on checkout. A pin made from
one form must still accept the same text in the other form, and nothing else.
"""

from __future__ import annotations

import hashlib


def matches_pin(data: bytes, expected: str | None) -> bool:
    """True when data is the pinned content; text may differ only in CRLF/LF."""
    forms = [data]
    if b"\0" not in data:
        lf = data.replace(b"\r\n", b"\n")
        forms += [lf, lf.replace(b"\n", b"\r\n")]
    return any(hashlib.sha256(form).hexdigest() == expected for form in forms)

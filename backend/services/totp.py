"""Time-based one-time passwords (RFC 6238), standard library only.

The admin's second factor. Any authenticator app reads the otpauth URI
(or the secret typed in by hand): HMAC-SHA1, six digits, a new code every
30 seconds. A code is accepted for the current 30-second step and one step
either side (clock drift of a phone), and never for a step at or before the
last one accepted (`after_step`), so a code seen over a shoulder cannot be
used again within its window.

The other algorithms and lengths exist for the RFC's own test vectors
(tests/test_admin_mfa.py); the app uses the defaults.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from typing import Optional
from urllib.parse import quote, urlencode

STEP_S = 30
DIGITS = 6
WINDOW = 1          # steps either side of now
SECRET_BYTES = 20   # 160 bits, the RFC's recommendation for SHA1

_ALGOS = {"sha1": hashlib.sha1, "sha256": hashlib.sha256, "sha512": hashlib.sha512}


def new_secret() -> str:
    """A fresh shared secret, base32 without padding (what apps expect)."""
    return base64.b32encode(secrets.token_bytes(SECRET_BYTES)).decode("ascii").rstrip("=")


def _key(secret_b32: str) -> bytes:
    s = "".join(secret_b32.split()).upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(key: bytes, counter: int, digits: int = DIGITS, algo: str = "sha1") -> str:
    """RFC 4226: the code for one counter value."""
    mac = hmac.new(key, struct.pack(">Q", int(counter)), _ALGOS[algo]).digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** digits)).zfill(digits)


def step_at(t: float, step_s: int = STEP_S) -> int:
    return int(t // step_s)


def code_at(secret_b32: str, t: float, digits: int = DIGITS, algo: str = "sha1",
            step_s: int = STEP_S) -> str:
    return hotp(_key(secret_b32), step_at(t, step_s), digits, algo)


def code_for_key(key: bytes, t: float, digits: int = DIGITS, algo: str = "sha1",
                 step_s: int = STEP_S) -> str:
    """For a raw key (the RFC vectors are ASCII keys, not base32)."""
    return hotp(key, step_at(t, step_s), digits, algo)


def clean_code(code: str) -> str:
    """Digits only: apps show "123 456", people type "123-456"."""
    return "".join(ch for ch in str(code or "") if ch.isdigit())


def match_step(secret_b32: str, code: str, *, now: Optional[float] = None,
               after_step: Optional[int] = None, window: int = WINDOW) -> Optional[int]:
    """The time step the code belongs to, or None.

    None as well for a step at or before `after_step` (the last one
    accepted): that code was used already. Compared in constant time."""
    code = clean_code(code)
    if len(code) != DIGITS:
        return None
    try:
        key = _key(secret_b32)
    except (ValueError, TypeError):
        return None
    now_step = step_at(time.time() if now is None else now)
    found = None
    for s in range(now_step - window, now_step + window + 1):
        if hmac.compare_digest(hotp(key, s), code):
            found = s
    if found is None or (after_step is not None and found <= int(after_step)):
        return None
    return found


def otpauth_uri(secret_b32: str, account: str, issuer: str = "ServiceMarket") -> str:
    """The URI an authenticator app reads from the QR code."""
    label = quote(f"{issuer}:{account}", safe="@:")
    query = urlencode({"secret": secret_b32, "issuer": issuer, "algorithm": "SHA1",
                       "digits": DIGITS, "period": STEP_S})
    return f"otpauth://totp/{label}?{query}"


def qr_svg_data_uri(uri: str) -> Optional[str]:
    """The URI as a QR code (segno is already a dependency for the payment
    QR on invoices). None when it cannot be drawn: the secret is shown for
    typing in by hand either way."""
    try:
        import segno
        return segno.make(uri, error="m").svg_data_uri(scale=5, border=2)
    except Exception:  # noqa: BLE001 — the code is optional, the secret is not
        return None

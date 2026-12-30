"""Bounces and complaints from Resend (POST /api/webhook/resend).

Resend reports what became of a message by webhook (email.delivered,
email.bounced, email.complained, ...), signed the Svix way: the headers
svix-id, svix-timestamp and svix-signature, where the signature is
base64(HMAC-SHA256(key, f"{id}.{timestamp}.{raw body}")) with `key` the
base64 part of the endpoint's signing secret ("whsec_..."). The header can
carry several space-separated "v1,<signature>" entries (during a secret
rotation); one match is enough.

Set RESEND_WEBHOOK_SECRET to the signing secret Resend shows for the
endpoint. Without it the endpoint refuses everything: an unsigned call must
never be able to mark a delivery as bounced.

SMTP has no such channel: a bounce comes back as a mail to the envelope
sender's mailbox and is not read by the app. With SMTP the delivery log
records what the server answered at send time (sent, refused, unclear) and
nothing later (DEPLOY.md, "Documents sent by the platform").
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from typing import Mapping, Optional

# Svix's own tolerance for the timestamp: an old, replayed call is refused.
TOLERANCE_SECONDS = 5 * 60


def secret() -> Optional[str]:
    return (os.environ.get("RESEND_WEBHOOK_SECRET") or "").strip() or None


def _key(raw_secret: str) -> Optional[bytes]:
    s = raw_secret.strip()
    if s.startswith("whsec_"):
        s = s[len("whsec_"):]
    try:
        return base64.b64decode(s, validate=True)
    except (ValueError, TypeError):
        return None


def sign(raw_secret: str, msg_id: str, timestamp: str, body: bytes) -> str:
    """The "v1,<base64>" signature (also used by the tests)."""
    key = _key(raw_secret) or b""
    mac = hmac.new(key, f"{msg_id}.{timestamp}.".encode() + body, hashlib.sha256).digest()
    return "v1," + base64.b64encode(mac).decode()


def verify(raw_secret: Optional[str], headers: Mapping[str, str], body: bytes,
           now: Optional[float] = None) -> bool:
    """Whether the call carries a valid, fresh signature."""
    if not raw_secret or not _key(raw_secret):
        return False
    msg_id = headers.get("svix-id") or ""
    ts = headers.get("svix-timestamp") or ""
    sigs = headers.get("svix-signature") or ""
    if not msg_id or not ts or not sigs:
        return False
    try:
        t = int(ts)
    except ValueError:
        return False
    if abs((now if now is not None else time.time()) - t) > TOLERANCE_SECONDS:
        return False
    want = sign(raw_secret, msg_id, ts, body).split(",", 1)[1]
    for part in sigs.split():
        version, _, value = part.partition(",")
        if version == "v1" and hmac.compare_digest(value, want):
            return True
    return False


def detail_of(event: dict) -> Optional[str]:
    """A short reason for the log, without any address: the bounce type and
    subtype Resend reports (its free-text message can quote the address)."""
    data = event.get("data") or {}
    bounce = data.get("bounce") if isinstance(data, dict) else None
    if isinstance(bounce, dict):
        parts = [str(bounce.get(k) or "")[:40] for k in ("type", "subType")]
        parts = [p for p in parts if p]
        if parts:
            return "bounce: " + "/".join(parts)
    if event.get("type") == "email.complained":
        return "complaint"
    if event.get("type") == "email.delivery_delayed":
        return "delayed"
    return None

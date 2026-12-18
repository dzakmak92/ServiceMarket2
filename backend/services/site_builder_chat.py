"""Build a demo website in a Claude Code chat instead of a Managed Agent.

The owner sets up a Claude Code scheduled task (claude.ai/code) whose prompt
is site_builder_chat_prompt.md, adds an API trigger to it and puts the
trigger's fire URL and token into CLAUDE_ROUTINE_URL / CLAUDE_ROUTINE_TOKEN.
"Build website" then fires the task with the build and prospect IDs: a new
chat opens in the owner's Claude Code, runs on their subscription, and saves
the finished page itself through the Supabase connector. This side only
starts it, remembers the chat's link and reports what the chat wrote.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

BETA = "experimental-cc-routine-2026-04-01"
URL_RE = re.compile(r"^https://api\.anthropic\.com/v1/claude_code/routines/[A-Za-z0-9_-]+/fire$")
# A chat that has written nothing after this long is reported as stuck. It can
# still finish later: it sets the row to done itself.
STALE_AFTER = timedelta(hours=6)


def _env(name: str) -> str:
    """Read a setting; also accepts the common misspelling CLOUDE_… (as entered in Vercel)."""
    return (os.environ.get(name) or os.environ.get(name.replace("CLAUDE_", "CLOUDE_", 1)) or "").strip()


def missing_config() -> list[str]:
    out = []
    url = _env("CLAUDE_ROUTINE_URL")
    if not url:
        out.append("CLAUDE_ROUTINE_URL")
    elif not URL_RE.match(url):
        out.append("CLAUDE_ROUTINE_URL (must be https://api.anthropic.com/v1/claude_code/routines/<id>/fire)")
    if not _env("CLAUDE_ROUTINE_TOKEN"):
        out.append("CLAUDE_ROUTINE_TOKEN")
    return out


def configured() -> bool:
    return not missing_config()


def chat_title(name, town, ref_code) -> str:
    """'Firma · Stadt · 43/WI/00001' – the name the chat gets in Claude Code."""
    def clean(v, limit):
        v = re.sub(r"\s+", " ", str(v or "")).strip()
        v = re.sub(r"[<>`\[\]{}]", "", v)
        return v[:limit].rstrip()
    parts = [clean(name, 70), clean(town, 40), clean(ref_code, 16)]
    return " · ".join(x for x in parts if x) or "ServiceMarket Demo-Website"


async def fire(build_id: str, prospect_id: str, *, title: str = "", http=None) -> dict:
    """Start the chat. Returns {"session_id", "session_url"}; raises on failure."""
    import httpx

    payload = {"build_id": build_id, "prospect_id": prospect_id}
    if title:
        payload["title"] = title
    body = {"text": json.dumps(payload, ensure_ascii=False)}
    headers = {
        "Authorization": f"Bearer {_env("CLAUDE_ROUTINE_TOKEN")}",
        "anthropic-beta": BETA,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    own = http is None
    http = http or httpx.AsyncClient(timeout=httpx.Timeout(20, connect=5))
    try:
        r = await http.post(_env("CLAUDE_ROUTINE_URL"), json=body, headers=headers)
    finally:
        if own:
            await http.aclose()
    if r.status_code >= 400:
        raise RuntimeError(describe_http(r.status_code, r.text))
    data = r.json()
    sid = data.get("claude_code_session_id")
    url = data.get("claude_code_session_url")
    if not sid or not isinstance(url, str) or not url.startswith("https://claude.ai/"):
        raise RuntimeError("Claude Code hat keinen Chat-Link zurückgegeben")
    return {"session_id": sid, "session_url": url}


def describe_http(code: int, text: str) -> str:
    if code in (401, 403):
        return "Claude Code hat den Token abgelehnt – API-Trigger neu erstellen und CLAUDE_ROUTINE_TOKEN ersetzen"
    if code == 404:
        return "Geplante Aufgabe nicht gefunden – CLAUDE_ROUTINE_URL prüfen"
    if code == 429:
        return "Zu viele Starts oder Abo-Nutzung aufgebraucht – später erneut versuchen"
    return f"Claude Code antwortete mit HTTP {code}"


def is_stale(job: dict, now: Optional[datetime] = None) -> bool:
    started = job.get("started_at")
    if not isinstance(started, datetime):
        return False
    now = now or datetime.now(timezone.utc)
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return now - started > STALE_AFTER

"""Own error tracking: errors grouped by fingerprint in error_events (104).

No external service. The backend records unhandled exceptions and 5xx
answers (api/index.py, around every request); the frontend reports render
crashes, uncaught errors and unhandled rejections to POST /api/client-errors
(routes/error_routes.py). The admin reads and mutes or resolves them in the
"Fehler" section; the nightly error_digest mails what is new or reopened to
ERROR_ALERT_EMAIL and deletes what was not seen for 90 days.

Three rules hold everywhere in here:

* **Scrubbed before stored, by pattern.** Messages and frames lose query
  strings (first, whole), e-mail addresses, phone numbers, IP addresses,
  IBANs, tokens (JWTs, bearer values, long random strings, credentials in a
  DSN), the values of secret-named keys (`client_secret=…`,
  `{'password': '…'}`) and, in "invalid input" messages, every quoted
  value; every field is capped in length. Pattern matching cannot catch a
  name in free text: the table is admin-only personal data. The user is
  recorded by role, never by id.
* **The recorder never raises** and never waits long: a broken database
  must not turn a 500 into a hang. Every write runs under RECORD_TIMEOUT_S;
  after a failed write the recorder rests for BREAKER_S and only counts.
* **Throttled per fingerprint, in process.** One write per fingerprint per
  WRITE_EVERY_S; what happens in between is counted and added to the next
  write. A throttled occurrence still reopens a group resolved meanwhile
  (at most every REOPEN_CHECK_S). Counts held by an instance that is frozen
  before its next write are lost: the count is a lower bound.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import traceback
from time import monotonic
from typing import Any, Iterable, Optional

log = logging.getLogger(__name__)

RECORD_TIMEOUT_S = 2.0
WRITE_EVERY_S = 60.0
BREAKER_S = 30.0
THROTTLE_MAX_KEYS = 1000
RETENTION_DAYS = 90
MAX_FRONTEND_GROUPS = 1000

MAX_MESSAGE = 500
MAX_TYPE = 120
MAX_ROUTE = 200
MAX_FRAME = 200
MAX_FRAMES = 5
MAX_RELEASE = 40
SOURCES = ("backend", "frontend")


# ── scrubbing ──────────────────────────────────────────────────────────

_DSN = re.compile(r"://[^@\s/]+@")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
_BEARER = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}")
# A key that names a secret, anywhere in an identifier (new_password,
# client_secret, PURGE_SECRET, refresh_token, RESEND_API_KEY, Passwort),
# bare or quoted, then `=` or `:`, then the value, bare or quoted: the whole
# value goes.
_SECRET_KEY = (r"[A-Za-z0-9_\-]*(?:password|passwd|passwort|kennwort|pwd|secret|token|"
               r"api[_\-]?key|apikey|access[_\-]?key|private[_\-]?key|authorization|session|"
               r"cookie|signature|credential)[A-Za-z0-9_\-]*")
_SECRET_PAIR = re.compile(
    r"(?i)(?P<q>[\"']?)(?P<key>" + _SECRET_KEY + r")(?P=q)(?P<sep>\s*[:=]\s*)"
    r"(?:\"[^\"]*\"?|'[^']*'?|[^\s\"'&,;)}\]]+)")
# A query string: from `?` after a path or host character up to whitespace
# or a quote. Removed before anything else, so nothing that a later rule
# put in (`<redacted>`, `<token>`) can end it early.
_URL_QUERY = re.compile(r"(?<=[\w/.\-%])\?[^\s\"'`<>]+")
_FRAGMENT = re.compile(r"(?<=[\w/.])#[^\s\"'<>)\]}]+")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_IBAN = re.compile(r"(?i)\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}\b")
# A database's "invalid input" errors (asyncpg DataError, Postgres 22P02)
# echo the value that did not fit, which may be a name or an address: in
# such a message every quoted value goes.
_INVALID_INPUT = re.compile(r"(?i)invalid input|invalid uuid|invalid literal|could not convert|"
                            r"is out of range|value too long")
_QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"\b(?:[0-9A-Fa-f]{1,4}:){4,7}[0-9A-Fa-f]{1,4}\b")
# A phone number: 7 to 15 digits with the usual separators, optionally +
# or 00 in front. Not next to a letter, digit, `-` or `_` (UUID parts, hex,
# identifiers), and not an ISO date.
_PHONE = re.compile(r"(?<![\w\-])(?:\+|00)?\d(?:[ ()/.\-]{0,2}\d){6,14}(?![\w\-])")
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Long random-looking strings: reset links' tokens, API keys, hashes.
_LONG_TOKEN = re.compile(r"\b(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{32,}\b")
_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_DATETIME = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?")
_ABS_PATH = re.compile(r"(?:[A-Za-z]:)?(?:/[\w.\-]+)+/(?=(?:backend|api|site-packages)/)")
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _phone(m: re.Match) -> str:
    s = m.group(0)
    return s if _ISO_DATE.match(s) else "<phone>"


def scrub(text: Any, limit: int = MAX_MESSAGE) -> str:
    """The text without personal data or secrets, at most `limit` chars."""
    if text is None:
        return ""
    s = str(text)[: limit * 4]
    s = _CTRL.sub(" ", s)
    s = _URL_QUERY.sub("?<query>", s)
    s = _DSN.sub("://***@", s)
    s = _JWT.sub("<token>", s)
    s = _BEARER.sub(lambda m: f"{m.group(1)} <token>", s)
    s = _SECRET_PAIR.sub(lambda m: f"{m['q']}{m['key']}{m['q']}{m['sep']}<redacted>", s)
    if _INVALID_INPUT.search(s):
        s = _QUOTED.sub("<value>", s)
    s = _FRAGMENT.sub("#<fragment>", s)
    s = _EMAIL.sub("<email>", s)
    s = _IBAN.sub("<iban>", s)
    s = _IPV6.sub("<ip>", s)
    s = _IPV4.sub("<ip>", s)
    # UUIDs and timestamps are not personal data, and they keep a message
    # readable; held out of the token and phone patterns, then put back.
    ids: list[str] = []

    def hold(m: re.Match) -> str:
        ids.append(m.group(0))
        return f"\x00{len(ids) - 1}\x00"
    s = _UUID.sub(hold, s)
    s = _DATETIME.sub(hold, s)
    s = _LONG_TOKEN.sub("<token>", s)
    s = _PHONE.sub(_phone, s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: ids[int(m.group(1))], s)
    s = _ABS_PATH.sub("", s)
    s = " ".join(s.split()) if "\n" not in s else s.strip()
    return s[:limit]


# ── routes and frames ──────────────────────────────────────────────────

_SEG_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_SEG_NUM = re.compile(r"^\d+$")
_SEG_TOKEN = re.compile(r"^[A-Za-z0-9_\-]{16,}$")


def normalise_route(path: Any) -> str:
    """A path as a template: no query or fragment, ids as {id}, numbers as
    {n}, long tokens as {token}, anything with personal data as {x}."""
    p = str(path or "").split("?", 1)[0].split("#", 1)[0]
    if "://" in p:
        p = "/" + p.split("://", 1)[1].partition("/")[2]
    out = []
    for seg in p.split("/")[:20]:
        if not seg or seg.startswith("{"):
            out.append(seg)
        elif _SEG_UUID.match(seg):
            out.append("{id}")
        elif _SEG_NUM.match(seg):
            out.append("{n}")
        elif _SEG_TOKEN.match(seg) and any(c.isdigit() for c in seg):
            out.append("{token}")
        elif scrub(seg, 120) != seg:
            out.append("{x}")
        else:
            out.append(seg[:60])
    route = "/".join(out) or "/"
    return route if route.startswith("/") else "/" + route


def _short_path(filename: str) -> str:
    """A source path without the machine's directories: backend/…, api/…,
    or the package path after site-packages."""
    f = filename.replace("\\", "/")
    for marker in ("/site-packages/", "/backend/", "/api/"):
        if marker in f:
            tail = f.rsplit(marker, 1)[1]
            return tail if marker == "/site-packages/" else marker.strip("/") + "/" + tail
    return f.rsplit("/", 1)[-1]


def _ours(filename: str) -> bool:
    f = filename.replace("\\", "/")
    return ("/backend/" in f or "/api/" in f) and "/site-packages/" not in f


def backend_frames(exc: BaseException) -> tuple[list[str], Optional[str]]:
    """The innermost MAX_FRAMES frames as "file:line in func", and the top
    frame for the fingerprint: the innermost frame in our own code, as
    "file in func" (no line number, so an edit above it does not split
    the group)."""
    try:
        tb = traceback.extract_tb(exc.__traceback__)
    except Exception:  # noqa: BLE001
        return [], None
    frames = [scrub(f"{_short_path(fr.filename)}:{fr.lineno} in {fr.name}", MAX_FRAME)
              for fr in tb[-MAX_FRAMES:]]
    top = None
    for fr in reversed(tb):
        if _ours(fr.filename):
            top = f"{_short_path(fr.filename)} in {fr.name}"
            break
    if top is None and tb:
        top = f"{_short_path(tb[-1].filename)} in {tb[-1].name}"
    return frames, (scrub(top, MAX_FRAME) if top else None)


# Chrome: "    at fn (https://host/static/js/main.1a2b3c.js:2:345)" or
# "    at https://host/…"; Firefox/Safari: "fn@https://host/…:2:345".
_JS_CHROME = re.compile(r"^\s*at\s+(?:(?P<fn>[^\s(]+(?: \[as [^\]]+\])?)\s+\()?(?P<loc>[^()\s]+?)\)?\s*$")
_JS_GECKO = re.compile(r"^\s*(?P<fn>[^@\s]*)@(?P<loc>\S+)\s*$")
_JS_HASH = re.compile(r"\.[0-9a-f]{4,}(?=\.(?:chunk\.)?js\b)")


def _js_location(loc: str) -> str:
    loc = re.sub(r"[?#][^:]*", "", loc)
    if "://" in loc:
        loc = loc.split("://", 1)[1].partition("/")[2]
    return loc.lstrip("/")


def frontend_frames(stack: Any) -> tuple[list[str], Optional[str]]:
    """Frames from a JavaScript stack: "fn (file:line:col)" without origin or
    query; the top frame for the fingerprint without the build hash and the
    position, so it is the same function wherever the bundle puts it."""
    frames: list[str] = []
    top = None
    for raw in str(stack or "").splitlines()[:60]:
        m = _JS_CHROME.match(raw) or _JS_GECKO.match(raw)
        if not m:
            continue
        fn = (m.group("fn") or "").strip() or "<anonymous>"
        loc = _js_location(m.group("loc"))
        if not loc or loc.startswith("<"):
            continue
        frames.append(scrub(f"{fn} ({loc})", MAX_FRAME))
        if top is None:
            file = re.sub(r"(:\d+)+$", "", loc)
            top = scrub(f"{_JS_HASH.sub('', file)} in {fn}", MAX_FRAME)
        if len(frames) >= MAX_FRAMES:
            break
    return frames, top


def fingerprint(source: str, exc_type: str, route: str, top_frame: Optional[str]) -> str:
    raw = "\x1f".join((source, exc_type, route, top_frame or ""))
    return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:40]


def release() -> Optional[str]:
    sha = (os.environ.get("VERCEL_GIT_COMMIT_SHA") or "").strip()
    return re.sub(r"[^A-Za-z0-9._\-]", "", sha)[:12] or None


def make_event(*, source: str, exc_type: Any, message: Any, route: Any,
               frames: Iterable[str] = (), top_frame: Optional[str] = None,
               status: Optional[int] = None, method: Optional[str] = None,
               role: Optional[str] = None) -> dict:
    """One occurrence, scrubbed and capped, with its fingerprint."""
    if source not in SOURCES:
        raise ValueError("source")
    et = scrub(exc_type, MAX_TYPE) or "Error"
    rt = normalise_route(route)[:MAX_ROUTE]
    tf = scrub(top_frame, MAX_FRAME) if top_frame else None
    return {
        "source": source,
        "exc_type": et,
        "route": rt,
        "top_frame": tf,
        "fingerprint": fingerprint(source, et, rt, tf),
        "message": scrub(message, MAX_MESSAGE) or None,
        "frames": [scrub(f, MAX_FRAME) for f in list(frames)[:MAX_FRAMES]],
        "status": int(status) if isinstance(status, int) else None,
        "method": (str(method).upper()[:10] if method else None),
        "role": (re.sub(r"[^a-z_]", "", str(role).lower())[:20] or None) if role else None,
        "release": release(),
    }


def backend_event(scope: dict, *, exc: Optional[BaseException] = None,
                  status: int = 500, role: Optional[str] = None) -> dict:
    """The event for one failed request: its exception, or the 5xx alone."""
    route = getattr(scope.get("route"), "path", None) or scope.get("path") or "/"
    route = _cron_route(route, scope.get("path"))
    if exc is not None:
        frames, top = backend_frames(exc)
        return make_event(source="backend", exc_type=type(exc).__name__, message=str(exc),
                          route=route, frames=frames, top_frame=top, status=status,
                          method=scope.get("method"), role=role)
    return make_event(source="backend", exc_type=f"HTTP {int(status)}", message=None,
                      route=route, status=status, method=scope.get("method"), role=role)


CRON_TEMPLATE = "/api/cron/{job}"
# The fixed method label of a failed scheduled job (whatever called it).
CRON_METHOD = "CRON"


def _cron_route(template: str, path: Any) -> str:
    """/api/cron/{job} with the job's name when it is one of the jobs (a
    closed set, no personal data), so every job is its own group."""
    if template != CRON_TEMPLATE:
        return template
    name = str(path or "").rstrip("/").rsplit("/", 1)[-1]
    try:
        from services import cron_jobs
        if name in cron_jobs.BY_NAME:
            return f"/api/cron/{name}"
    except Exception:  # noqa: BLE001
        pass
    return template


async def record_job_failure(name: str, error: Any, *, timed_out: bool = False) -> bool:
    """A scheduled job that failed, as its own group (route
    /api/cron/<job>), with the report's error as the message. Called by
    cron_jobs.run_job, so the dispatcher's runs count too. Never raises."""
    try:
        ev = make_event(source="backend",
                        exc_type="CronJobTimeout" if timed_out else "CronJobFailed",
                        message=error, route=f"/api/cron/{name}", status=500,
                        method=CRON_METHOD, role="cron")
        return await record(ev)
    except BaseException as exc:  # noqa: BLE001
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        return False


# Set on a request's scope when the request already recorded its own
# failure (a failed cron job): the 5xx it answers is then not recorded a
# second time as "HTTP 500".
RECORDED_FLAG = "sm_error_recorded"


# ── throttle ───────────────────────────────────────────────────────────

# fingerprint -> [monotonic time of the last write, occurrences since,
#                 monotonic time of the last reopen check]
_THROTTLE: dict[str, list] = {}
# Counts of slots forgotten while full: (fingerprint, occurrences), added
# to their rows with the next write.
_FLUSH: list[tuple[str, int]] = []
_BREAKER_UNTIL = 0.0
# A throttled occurrence still looks, at most this often per fingerprint,
# whether its group was resolved in the meantime: a resolved error that
# comes back reopens at once, not only after the throttle's minute (an
# instance may be frozen by then and the reopen lost).
REOPEN_CHECK_S = 5.0
MAX_FLUSH = 1000


def reset_state() -> None:
    """For tests: forget the throttle and the breaker."""
    global _BREAKER_UNTIL
    _THROTTLE.clear()
    _FLUSH.clear()
    _BREAKER_UNTIL = 0.0


def _take(fp: str, now: float) -> int:
    """How many occurrences to write now (0: counted, written later)."""
    slot = _THROTTLE.get(fp)
    if slot is None:
        if len(_THROTTLE) >= THROTTLE_MAX_KEYS:
            # Forget the oldest; its counted occurrences are written with
            # the next write of any group (_FLUSH), not dropped.
            oldest = min(_THROTTLE, key=lambda k: _THROTTLE[k][0])
            gone = _THROTTLE.pop(oldest, None)
            if gone and gone[1] > 0 and len(_FLUSH) < MAX_FLUSH:
                _FLUSH.append((oldest, int(gone[1])))
        _THROTTLE[fp] = [now, 0, now]
        return 1
    if now - slot[0] < WRITE_EVERY_S:
        slot[1] += 1
        return 0
    n = slot[1] + 1
    _THROTTLE[fp] = [now, 0, now]
    return n


def _give_back(fp: str, n: int) -> None:
    """A write that failed: its occurrences wait for the next one."""
    slot = _THROTTLE.get(fp)
    if slot is not None:
        slot[1] += n


def _reopen_due(fp: str, now: float) -> int:
    """For a throttled occurrence: the occurrences to hand to a reopen
    check now, or 0 when the last check was less than REOPEN_CHECK_S ago."""
    slot = _THROTTLE.get(fp)
    if slot is None or slot[1] <= 0 or now - slot[2] < REOPEN_CHECK_S:
        return 0
    slot[2] = now
    return int(slot[1])


# ── writing ────────────────────────────────────────────────────────────

# A new fingerprint of a capped source (the public client-errors endpoint)
# is taken only while the source has fewer than $13 OPEN groups (muted and
# resolved ones do not count) and fewer than $14 new groups in the last 24
# hours. When the open groups are at the cap, the oldest open group seen
# only once makes room (deleted in the same statement), so junk cannot
# lock out a real report for good.
_UPSERT = """
with cap as (
  select $13::int > 0 as on_,
         not exists (select 1 from error_events where fingerprint = $1) as fresh,
         (select count(*) from error_events
           where source = $2 and muted_at is null and resolved_at is null) as open_n,
         (select count(*) from error_events
           where source = $2 and first_seen > now() - interval '1 day') as day_n
), evict as (
  delete from error_events
   where id = (select e.id from error_events e, cap
                where cap.on_ and cap.fresh and cap.open_n >= $13::int and cap.day_n < $14::int
                  and e.source = $2 and e.count = 1
                  and e.muted_at is null and e.resolved_at is null
                order by e.last_seen, e.id limit 1)
  returning 1
)
insert into error_events (fingerprint, source, exc_type, route, top_frame, count, release,
                          message, frames, last_status, last_method, last_role)
select $1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10, $11, $12
  from cap
 where not cap.on_ or not cap.fresh
    or (cap.day_n < $14::int and cap.open_n - (select count(*) from evict) < $13::int)
on conflict (fingerprint) do update set
  count        = error_events.count + excluded.count,
  last_seen    = now(),
  release      = coalesce(excluded.release, error_events.release),
  message      = coalesce(excluded.message, error_events.message),
  frames       = case when excluded.frames <> '[]'::jsonb then excluded.frames
                      else error_events.frames end,
  last_status  = excluded.last_status,
  last_method  = excluded.last_method,
  last_role    = excluded.last_role,
  reopened_at  = case when error_events.resolved_at is not null then now()
                      else error_events.reopened_at end,
  alert_due    = case when error_events.resolved_at is not null
                      then error_events.muted_at is null
                      else error_events.alert_due end,
  resolved_at  = null
returning id
"""

# A throttled occurrence of a group that was resolved since its last write:
# reopen it now, with the occurrences counted so far. Nothing when the
# group is not resolved (the usual case: one cheap indexed update).
_REOPEN = """
update error_events set count = count + $2, last_seen = now(), resolved_at = null,
       reopened_at = now(), alert_due = (muted_at is null)
 where fingerprint = $1 and resolved_at is not null
returning id
"""

_FLUSH_SQL = """
update error_events e set count = e.count + x.n
  from unnest($1::text[], $2::bigint[]) as x(fp, n)
 where e.fingerprint = x.fp
"""

DAILY_NEW_FRONTEND_GROUPS = 300


async def _ready() -> bool:
    from db import pg
    return bool(await pg.fetchval("select to_regclass('error_events') is not null"))


async def _write(ev: dict, n: int, cap: int, daily: int) -> bool:
    from db import pg
    if not await _ready():
        return False
    row = await pg.fetchval(
        _UPSERT, ev["fingerprint"], ev["source"], ev["exc_type"], ev["route"], ev["top_frame"],
        n, ev["release"], ev["message"], json.dumps(ev["frames"]), ev["status"], ev["method"],
        ev["role"], cap, daily)
    if _FLUSH:
        batch = _FLUSH[:]
        del _FLUSH[:len(batch)]
        try:
            await pg.execute(_FLUSH_SQL, [f for f, _ in batch], [k for _, k in batch])
        except Exception:  # noqa: BLE001 — best effort: these counts are lost
            pass
    return row is not None


async def _reopen(fp: str, n: int) -> bool:
    from db import pg
    if not await _ready():
        return False
    return (await pg.fetchval(_REOPEN, fp, n)) is not None


async def record(ev: dict, *, cap: int = 0, daily: int = 0,
                 timeout: float = RECORD_TIMEOUT_S) -> bool:
    """Store one occurrence (throttled). True when a row was written now.
    Never raises; gives up after `timeout` seconds. `cap`: refuse a new
    fingerprint once the source has that many open groups, after letting
    the oldest single-occurrence one go (0: no cap); `daily`: and once it
    has that many new groups in 24 hours (0: no ceiling)."""
    global _BREAKER_UNTIL
    fp = None
    try:
        fp = ev["fingerprint"]
        now = monotonic()
        n = _take(fp, now)
        if n == 0:
            if now < _BREAKER_UNTIL:
                return False
            k = _reopen_due(fp, now)
            if k <= 0:
                return False
            try:
                if await asyncio.wait_for(_reopen(fp, k), timeout=timeout):
                    slot = _THROTTLE.get(fp)
                    if slot is not None:
                        slot[1] = max(0, slot[1] - k)
                    return True
            except Exception as exc:  # noqa: BLE001 — never raises
                _BREAKER_UNTIL = monotonic() + BREAKER_S
                log.warning("error_log: reopen check failed (%s); resting %.0f s",
                            type(exc).__name__, BREAKER_S)
            return False
        if now < _BREAKER_UNTIL:
            _give_back(fp, n)
            return False
        try:
            return await asyncio.wait_for(
                _write(ev, n, cap, daily if daily > 0 else 2_000_000_000), timeout=timeout)
        except Exception as exc:  # noqa: BLE001 — never raises
            _BREAKER_UNTIL = monotonic() + BREAKER_S
            _give_back(fp, n)
            log.warning("error_log: could not record %s (%s); resting %.0f s",
                        ev.get("exc_type"), type(exc).__name__, BREAKER_S)
            return False
    except BaseException as exc:  # noqa: BLE001 — not even a cancellation escapes
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        return False


async def role_of(scope_headers: dict, cookies: dict, *, timeout: float = 1.0) -> str:
    """The caller's role for the record: anonymous, admin, or users.role.
    Never raises; 'unknown' when it cannot be told."""
    try:
        import jwt as pyjwt
        from auth import JWT_ALGORITHM, get_jwt_secret, is_admin
        token = cookies.get("access_token")
        if not token:
            h = scope_headers.get("authorization") or ""
            token = h[7:] if h.startswith("Bearer ") else None
        if not token:
            return "anonymous"
        try:
            payload = pyjwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        except Exception:  # noqa: BLE001 — an expired or forged token
            return "anonymous"
        sub = str(payload.get("sub") or "")
        if not sub:
            return "anonymous"
        from db import pg
        row = await asyncio.wait_for(pg.fetchrow(
            "select role::text as role, email, is_email_verified from users "
            "where (id::text = $1 or legacy_id = $1) and deleted_at is null", sub), timeout=timeout)
        if not row:
            return "anonymous"
        return "admin" if is_admin(row) else (row.get("role") or "user")
    except BaseException as exc:  # noqa: BLE001
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        return "unknown"


def _cookies(scope: dict) -> dict:
    out: dict[str, str] = {}
    for k, v in scope.get("headers") or []:
        if k.lower() == b"cookie":
            for part in v.decode("latin-1").split(";"):
                name, _, val = part.strip().partition("=")
                if name:
                    out[name] = val
    return out


def _headers(scope: dict) -> dict:
    return {k.decode("latin-1").lower(): v.decode("latin-1")
            for k, v in scope.get("headers") or []}


async def capture_request(scope: dict, *, exc: Optional[BaseException] = None,
                          status: int = 500) -> bool:
    """For api/index.py: record a failed request. Never raises, and the
    whole of it (role lookup included) ends within RECORD_TIMEOUT_S."""
    try:
        if exc is None and scope.get(RECORDED_FLAG):
            return False

        async def run():
            ev = backend_event(scope, exc=exc, status=status)
            # The role costs a query: only when this occurrence is written.
            slot = _THROTTLE.get(ev["fingerprint"])
            if slot is None or monotonic() - slot[0] >= WRITE_EVERY_S:
                if monotonic() >= _BREAKER_UNTIL:
                    ev["role"] = await role_of(_headers(scope), _cookies(scope))
            return await record(ev)
        return await asyncio.wait_for(run(), timeout=RECORD_TIMEOUT_S + 0.5)
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        return False


# ── admin and the nightly job ──────────────────────────────────────────

STATES = {
    "open": "muted_at is null and resolved_at is null",
    "muted": "muted_at is not null",
    "resolved": "muted_at is null and resolved_at is not null",
    "all": "true",
}

COLUMNS = ("id, fingerprint, source, exc_type, route, top_frame, count, first_seen, last_seen, "
           "release, message, frames, last_status, last_method, last_role, muted_at, resolved_at, "
           "reopened_at, alerted_at")


def row_out(r: dict) -> dict:
    d = dict(r)
    f = d.get("frames")
    if isinstance(f, str):
        try:
            d["frames"] = json.loads(f)
        except ValueError:
            d["frames"] = []
    d["state"] = ("muted" if d.get("muted_at") else "resolved" if d.get("resolved_at") else "open")
    return d


ACTIONS = {
    "mute": "muted_at = now(), alert_due = false",
    # A group that was never mailed, or came back since its last mail, is
    # due again once it is no longer muted.
    "unmute": ("muted_at = null, alert_due = (alerted_at is null or "
               "(reopened_at is not null and reopened_at > alerted_at))"),
    "resolve": "resolved_at = now(), alert_due = false",
    "reopen": "resolved_at = null, reopened_at = now()",
}


def alert_recipients() -> list[str]:
    raw = os.environ.get("ERROR_ALERT_EMAIL") or ""
    return [a.strip() for a in raw.split(",") if "@" in a.strip()][:5]


DIGEST_LIST = 30
DIGEST_FETCH = 500
# Roles that do not say a frontend report came from someone signed in:
# such a report is text from the open internet.
NOT_SIGNED_IN = ("", "anonymous", "unknown")
_URLISH = re.compile(r"(?i)\b(?:[a-z][a-z0-9+.\-]*://|www\.)\S*")
_MAIL_ROUTE = re.compile(r"[^A-Za-z0-9/{}_\-]")


def _line(v: Any, limit: int) -> str:
    """One line of mail text: no line breaks, no links."""
    t = " ".join(str(v or "").split())
    return _URLISH.sub("<link>", t)[:limit]


def _mail_route(route: Any) -> str:
    """A route for the mail: path characters only (no dots, so no host
    name), at most 80."""
    return _MAIL_ROUTE.sub("", str(route or "/"))[:80] or "/"


def digest_text(rows: list[dict], more: int, link: Optional[str]) -> tuple[str, str]:
    """Subject and plain-text body of the digest mail.

    Frontend groups come from a public endpoint, so their type, message and
    frames are text anybody can choose: the mail never carries them. A
    frontend group reported by someone signed in is listed by route and
    count only; those reported without a session are one summary line.
    Every line is a single line without links."""
    n = len(rows) + more
    subject = f"ServiceMarket: {n} neue oder wieder aufgetretene Fehler"
    lines = [f"{n} Fehler sind seit dem letzten Bericht neu oder wieder aufgetreten.", ""]
    listed = [r for r in rows if r["source"] == "backend"
              or (r.get("last_role") or "") not in NOT_SIGNED_IN]
    anon = len(rows) - len(listed)
    for r in listed[:DIGEST_LIST]:
        again = " (wieder aufgetreten)" if r.get("reopened_at") else ""
        seen = f"{r['count']}× · zuletzt {str(r['last_seen'])[:16]} · Version {_line(r.get('release'), 40) or '—'}"
        if r["source"] == "frontend":
            lines.append(f"- [App] Fehler auf {_mail_route(r['route'])}{again}")
            lines.append(f"  {seen}")
            continue
        lines.append(f"- [Server] {_line(r['exc_type'], 120)} auf {_mail_route(r['route'])}{again}")
        lines.append(f"  {seen}")
        if r.get("top_frame"):
            lines.append(f"  {_line(r['top_frame'], 200)}")
        if r.get("message"):
            lines.append(f"  {_line(r['message'], 200)}")
    if anon:
        lines.append(f"- [App] {anon} Fehler ohne Anmeldung gemeldet (Text nur unter Admin → Fehler)")
    rest = n - min(len(listed), DIGEST_LIST) - anon
    if rest > 0:
        lines.append(f"… und {rest} weitere.")
    lines.append("")
    if link:
        lines.append(f"Alle Fehler: {link}")
    return subject, "\n".join(lines)


# Claim the due groups before mailing: a second run at the same time (the
# Vercel entry and a manual purge-due, a cron retry) finds them claimed and
# sends nothing. Their previous alerted_at is returned to undo the claim.
_CLAIM = f"""
with c as (
  select id, alerted_at as prev_alerted_at from error_events
   where alert_due and muted_at is null
   order by first_seen, id limit {DIGEST_FETCH}
   for update skip locked
)
update error_events e set alert_due = false, alerted_at = now()
  from c where e.id = c.id
returning {", ".join("e." + c.strip() for c in COLUMNS.split(","))}, c.prev_alerted_at
"""

_UNCLAIM = """
update error_events e set alert_due = true, alerted_at = x.prev
  from unnest($1::bigint[], $2::timestamptz[]) as x(id, prev)
 where e.id = x.id and e.alerted_at is not null and e.muted_at is null
"""


async def digest() -> dict:
    """The error_digest job: delete what was not seen for RETENTION_DAYS,
    then mail what is new or reopened since the last digest (each
    fingerprint once) to ERROR_ALERT_EMAIL. Unset: no mail, and what is due
    stays due.

    The due groups are claimed first (alert_due off in one statement), then
    mailed under an idempotency key made of their ids and the date. Only
    when every recipient's send was certainly refused is the claim undone,
    for the next run; a send that may have gone out (mailer.UNCLEAR) counts
    as sent, so nobody gets the same list every night. A recipient whose
    send was refused while another's went out is reported, not retried."""
    import hashlib as _h
    from datetime import date
    from db import pg
    from services import mailer
    if not await _ready():
        return {}
    deleted = int(await pg.fetchval(
        "with d as (delete from error_events where last_seen < now() - make_interval(days => $1) "
        "returning 1) select count(*) from d", RETENTION_DAYS) or 0)
    res: dict = {"error_events_deleted": deleted}
    to = alert_recipients()
    if not to:
        res["error_alerts"] = "off"
        return res
    rows = await pg.fetch(_CLAIM)
    if not rows:
        res["error_alerts_mailed"] = 0
        return res
    rows = sorted(rows, key=lambda r: (r["first_seen"], r["id"]))
    more = int(await pg.fetchval(
        "select count(*) from error_events where alert_due and muted_at is null") or 0)
    base = (os.environ.get("FRONTEND_URL") or "").rstrip("/")
    subject, text = digest_text(rows, max(0, more), f"{base}/admin?tab=errors" if base else None)
    ids = [r["id"] for r in rows]
    key = _h.sha256((",".join(str(i) for i in sorted(ids)) + "|" + date.today().isoformat())
                    .encode()).hexdigest()[:40]
    delivered, refused = 0, 0
    for addr in to:
        status = await mailer.send_status(
            to=addr, subject=subject, text=text,
            idempotency_key=f"error-digest-{key}-{_h.sha256(addr.lower().encode()).hexdigest()[:12]}")
        if status == mailer.REFUSED:
            refused += 1
        else:
            delivered += 1
    if not delivered:
        await pg.execute(_UNCLAIM, ids, [r["prev_alerted_at"] for r in rows])
        res["error_alerts"] = "not_sent"
        res["error_alerts_mailed"] = 0
        return res
    res["error_alerts_mailed"] = len(ids)
    if refused:
        res["error_alerts_refused_recipients"] = refused
    return res

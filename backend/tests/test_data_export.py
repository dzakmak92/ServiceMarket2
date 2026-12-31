"""The streamed data export writes the same JSON the in-memory one did
(services/data_export.py, W3 performance)."""
import asyncio
import io
import json
import sys
import uuid
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import data_export as DE  # noqa: E402

META = {"exported_at": "2026-12-30T10:00:00+00:00", "exported_for": "kunde@example.test",
        "policy_version": "v1", "legal_basis": "DSGVO Art. 15", "note": "Hinweis\nmit Umbruch"}


def _sections(spec, chunk):
    async def gen():
        for name, rows in spec:
            if not rows:
                yield name, []
                continue
            for i in range(0, len(rows), chunk):
                yield name, rows[i:i + chunk]
    return gen()


def _expected(spec, single):
    data = {}
    for name, rows in spec:
        data[name] = list(rows)
    for name in single:
        if data.get(name):
            data[name] = data[name][0]
    return json.dumps({**META, "data": data}, default=str, indent=2, ensure_ascii=False)


def _write(spec, single, chunk):
    out = io.BytesIO()
    counts = asyncio.run(DE.write_export_json(out, META, _sections(spec, chunk), single))
    return out.getvalue().decode("utf-8"), counts


ROW = lambda i: {"id": str(uuid.UUID(int=i)), "name": f"Kundin {i} \u00e4\u00f6\u00fc \"x\"",  # noqa: E731
                 "amount": Decimal("12.50") * i, "at": datetime(2026, 1, 1, tzinfo=timezone.utc),
                 "day": date(2026, 2, 3), "tags": ["a", {"b": [1, 2]}], "empty": {}, "none": None}

SPEC = [
    ("account", [ROW(1)]),
    ("consent_history", []),
    ("notifications", [ROW(i) for i in range(2, 9)]),
    ("business_profile", [ROW(20)]),
    ("customers", [ROW(i) for i in range(30, 31)]),
    ("jobs", []),
]


def test_same_text_as_json_dumps_for_every_chunk_size():
    single = ("account", "business_profile")
    want = _expected(SPEC, single)
    for chunk in (1, 2, 3, 500):
        got, counts = _write(SPEC, single, chunk)
        assert got == want, chunk
        assert counts == {"account": 1, "consent_history": 0, "notifications": 7,
                          "business_profile": 1, "customers": 1, "jobs": 0}


def test_empty_single_section_stays_a_list_and_no_sections_is_an_empty_object():
    spec = [("account", []), ("jobs", [ROW(1)])]
    got, _ = _write(spec, ("account",), 1)
    assert got == _expected(spec, ("account",))
    assert json.loads(got)["data"]["account"] == []
    got, counts = _write([], (), 5)
    assert got == _expected([], ()) and counts == {}


def test_zip_entry_and_spool_stream_round_trip():
    f = DE.spool()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        asyncio.run(DE.write_data_export(z, META, _sections(SPEC, 2), ("account",)))
    async def collect():
        return b"".join([p async for p in DE.stream_file(f, chunk=7)])
    blob = asyncio.run(collect())
    assert f.closed
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        assert z.namelist() == ["daten.json"]
        assert z.read("daten.json").decode() == _expected(SPEC, ("account",))


def test_spool_moves_to_disk_beyond_the_threshold(monkeypatch):
    monkeypatch.setattr(DE, "SPOOL_MAX", 1024)
    f = DE.spool()
    f.write(b"x" * 2048)
    assert f._rolled  # noqa: SLF001 — the point of the test
    f.close()

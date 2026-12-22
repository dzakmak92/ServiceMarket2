"""Archiving right after issue must never turn a committed issue into an error.

No database: the archive and audit calls are replaced. Runs under pytest and
as a script.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import invoice_archive  # noqa: E402

INV = {"id": "00000000-0000-0000-0000-000000000001",
       "pro_id": "00000000-0000-0000-0000-000000000002",
       "invoice_number": "RG-2026-0001", "status": "issued"}


def test_a_failing_render_is_audited_not_raised():
    seen = []

    async def boom(*a, **k):
        raise RuntimeError("renderer broke on this invoice")

    async def audit(con, **kw):
        seen.append(kw)

    orig = invoice_archive.archive, invoice_archive.audit
    invoice_archive.archive, invoice_archive.audit = boom, audit
    try:
        asyncio.run(invoice_archive.archive_at_issue(INV, user_id="u1"))
    finally:
        invoice_archive.archive, invoice_archive.audit = orig
    assert [s["action"] for s in seen] == ["archive_failed"]
    assert seen[0]["user_id"] == "u1" and "renderer broke" in seen[0]["detail"]["error"]


if __name__ == "__main__":
    test_a_failing_render_is_audited_not_raised()
    print("  ok   test_a_failing_render_is_audited_not_raised")

"""Prospector identifiers: one reading of a phone number, of the number on a
letter, and of the hashes an erasure keeps (pro-02, pro-03).

The phone rules exist twice, in Python (services/prospect_guard.phone_e164)
and in SQL (prospect_phone_e164, migration 075). PHONE_CASES is the shared
truth: this file checks the Python side, and with SM_DATABASE_URL set
(a database with migration 075) it runs the same cases through SQL.
"""
import asyncio
import hashlib
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories.privacy import normalise_ref_code  # noqa: E402
from services import prospect_guard as guard  # noqa: E402

PHONE_CASES = [
    # (as written, country, E.164)
    ("+43 1 555 0009", "AT", "+4315550009"),
    ("01 555 0009", "AT", "+4315550009"),
    ("0043 1 555 0009", "AT", "+4315550009"),
    ("+43 (0)1 555 0009", "AT", "+4315550009"),
    ("+43 01 555 0009", "AT", "+4315550009"),
    ("4315550009", "AT", "+4315550009"),          # how 070 stored "+43 …"
    ("0664 111 22 23", "AT", "+436641112223"),
    ("06601112223", "AT", "+436601112223"),
    ("030 1234567", "DE", "+49301234567"),
    ("+49 (0)30 1234567", "DE", "+49301234567"),
    ("0049-30-1234567", "DE", "+49301234567"),
    ("030 1234567", "AT", "+43301234567"),        # the country decides
    ("+41 44 123 45 67", "AT", "+41441234567"),   # foreign, written internationally
    ("0041 44 123 45 67", "DE", "+41441234567"),
    ("01 555 0009", None, "+4315550009"),          # no country: Austria
    ("01 555 0009", "", "+4315550009"),
    ("  +43 1 555 0009  ", "AT", "+4315550009"),
    ("n/a", "AT", None),
    ("12", "AT", None),
    (None, "AT", None),
]


@pytest.mark.parametrize("raw,country,want", PHONE_CASES)
def test_phone_e164(raw, country, want):
    assert guard.phone_e164(raw, country) == want


def test_national_and_international_forms_are_one_number():
    forms = ["+43 1 555 0009", "01 555 0009", "0043 1 555 0009", "+43 (0)1 555 0009"]
    assert len({guard.phone_e164(f, "AT") for f in forms}) == 1


def test_objection_entries_store_the_phone_as_e164():
    e = guard.objection_entries({"phone": "01 555 0009", "country": "AT", "place_id": "abc",
                                 "domain": "gmail.com", "email": "Chef@Firma.example"})
    assert ("phone", "+4315550009") in e
    assert ("email", "chef@firma.example") in e
    assert not any(k == "domain" for k, _ in e), "a shared mail host is never blocked as a domain"


def test_phone_hash_is_over_the_e164_digits():
    # The same digits 070 hashed for an internationally written number, so
    # erasures made before 075 keep matching.
    old = "h:" + hashlib.sha256("4315550009".encode()).hexdigest()
    assert guard.hashed("phone", "+4315550009") == old
    assert guard.hashed("email", "a@b.example") == "h:" + hashlib.sha256(b"a@b.example").hexdigest()


@pytest.mark.parametrize("raw,want", [
    ("43/WI/00019", "43/WI/00019"),
    ("43/wi/19", "43/WI/00019"),
    (" 43 WI 00019 ", "43/WI/00019"),
    ("43-WI-00019", "43/WI/00019"),
    ("49/MU/123456", "49/MU/123456"),
    ("43WI19", "43/WI/00019"),
    ("WI/00019", None),
    ("hello", None),
    ("", None),
    (None, None),
])
def test_ref_code_from_a_letter(raw, want):
    assert normalise_ref_code(raw) == want


DB = os.environ.get("SM_DATABASE_URL")


@pytest.mark.skipif(not DB, reason="SM_DATABASE_URL not set")
def test_sql_reads_phones_like_python():
    import asyncpg

    async def run():
        c = await asyncpg.connect(DB, statement_cache_size=0)
        try:
            got = [await c.fetchval("select prospect_phone_e164($1, $2)", raw, country)
                   for raw, country, _ in PHONE_CASES]
            hashes = [await c.fetchval(
                "select value from prospect_suppression_keys(null, null, $1, null, null, 'AT') "
                "where kind = 'phone' and value like 'h:%' limit 1", "+43 1 555 0009")]
        finally:
            try:
                await asyncio.wait_for(c.close(), 3)
            except Exception:  # noqa: BLE001
                pass
        return got, hashes

    got, hashes = asyncio.run(run())
    assert got == [w for _, _, w in PHONE_CASES]
    assert hashes == [guard.hashed("phone", "+4315550009")]

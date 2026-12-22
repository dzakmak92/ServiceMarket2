"""UID (VAT ID) shape per EU country, and the EU's own VIES check.

A customer's UID decides whether intra-EU reverse charge may apply, and it was
stored as typed and never looked at: "ATU 1234" sat on a record next to the
badge "UID ?" forever, and `vat_id_validated_at` was never written by anything.

Two levels, deliberately separate:

* The format check is local, instant and always on. It catches typing errors
  and a German UID filed under Austria. It proves nothing about the business.
* The VIES check asks the member state's register through the Commission's
  public REST service. No account, no key; it does need the network, and
  member-state registers are regularly offline, so "could not check" is a
  normal answer and leaves the record exactly as it was.

The patterns mirror frontend/src/utils/euVat.js, which only exists to say the
same thing while the pro is still typing.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# Greece's UIDs begin "EL", not "GR".
VAT_PREFIX = {"GR": "EL"}

VAT_RE = {
    "AT": r"ATU\d{8}",
    "BE": r"BE[01]\d{9}",
    "BG": r"BG\d{9,10}",
    "CY": r"CY\d{8}[A-Z]",
    "CZ": r"CZ\d{8,10}",
    "DE": r"DE\d{9}",
    "DK": r"DK\d{8}",
    "EE": r"EE\d{9}",
    "GR": r"EL\d{9}",
    "ES": r"ES[A-Z0-9]\d{7}[A-Z0-9]",
    "FI": r"FI\d{8}",
    "FR": r"FR[A-HJ-NP-Z0-9]{2}\d{9}",
    "HR": r"HR\d{11}",
    "HU": r"HU\d{8}",
    "IE": r"IE\d[A-Z0-9+*]\d{5}[A-Z]{1,2}",
    "IT": r"IT\d{11}",
    "LT": r"LT(\d{9}|\d{12})",
    "LU": r"LU\d{8}",
    "LV": r"LV\d{11}",
    "MT": r"MT\d{8}",
    "NL": r"NL\d{9}B\d{2}",
    "PL": r"PL\d{10}",
    "PT": r"PT\d{9}",
    "RO": r"RO\d{2,10}",
    "SE": r"SE\d{12}",
    "SI": r"SI\d{8}",
    "SK": r"SK\d{10}",
}
EU = set(VAT_RE)
_PREFIXES = set(VAT_RE) | set(VAT_PREFIX.values())

VIES_URL = "https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number"


def normalise(vat_id: Optional[str]) -> str:
    """Spaces, dots, dashes and slashes out, upper case: "atu 1234-5678" is a
    perfectly ordinary way to type ATU12345678."""
    return re.sub(r"[\s.\-/]", "", vat_id or "").upper()


def problem(vat_id: Optional[str], country: Optional[str]) -> Optional[str]:
    """Why this UID cannot be right for this country, or None.

    German first, like every message the pro reads here. Countries outside the
    EU have no UID in this sense and are not checked.
    """
    v = normalise(vat_id)
    if not v:
        return None
    c = (country or "AT").upper()
    pattern = VAT_RE.get(c)
    if not pattern:
        return None
    prefix = VAT_PREFIX.get(c, c)
    if not v.startswith(prefix) and v[:2] in _PREFIXES:
        return (f"Die UID {v} gehört nicht zum gewählten Land ({c}). "
                f"Bitte das Land des Kunden oder die UID korrigieren.")
    if not re.fullmatch(pattern, v):
        example = {"AT": "ATU12345678", "DE": "DE123456789"}.get(c, f"{prefix}…")
        return (f"„{v}“ ist keine gültige UID für {c} (Format z. B. {example}).")
    return None


async def vies_check(vat_id: str, *, timeout: float = 8.0) -> dict:
    """Ask VIES. Returns {"status": "valid"|"invalid"|"unavailable", ...}.

    Never raises for a network or register problem: those are "unavailable",
    and the caller leaves the record as it was. Only a definite answer from
    the register is reported as valid or invalid.
    """
    v = normalise(vat_id)
    country, number = v[:2], v[2:]
    if not country or not number:
        return {"status": "invalid", "vat_id": v}
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(VIES_URL, json={"countryCode": country, "vatNumber": number})
        data = r.json() if r.status_code == 200 else {}
    except Exception as exc:  # noqa: BLE001 — offline is an answer, not a crash
        logger.warning("VIES unreachable for %s: %s", country, exc)
        return {"status": "unavailable", "vat_id": v}

    # A register that is down answers 200 with userError set (MS_UNAVAILABLE,
    # TIMEOUT, MS_MAX_CONCURRENT_REQ, ...). That is not "invalid".
    err = data.get("userError")
    if not data or (err and err != "VALID" and err != "INVALID"):
        return {"status": "unavailable", "vat_id": v, "reason": err or f"http {r.status_code}"}
    valid = bool(data.get("valid"))
    clean = lambda s: None if not s or s.strip() in ("", "---") else s.strip()  # noqa: E731
    return {
        "status": "valid" if valid else "invalid",
        "vat_id": v,
        # Germany's register confirms validity but never releases name and
        # address, so both are optional.
        "name": clean(data.get("name")) if valid else None,
        "address": clean(data.get("address")) if valid else None,
        "request_date": data.get("requestDate"),
    }

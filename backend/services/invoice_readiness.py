"""Is this business ready to write invoices? ("Bereit zum Rechnungen schreiben")

The checklist on Heute. Computed here, from the profile row alone, so the
screen only draws what the server says is missing and the rules stay next
to the ones issue() enforces (services/tax_rules.missing_for_issue).

Each item names where it is fixed (`to`, an in-app path). Only `logo` is
optional: an invoice is complete without one, so it never makes the
business "not ready" on its own.
"""
from __future__ import annotations

from typing import Any, Optional

from services.epc_qr import is_valid_iban
from services.tax_rules import DEFAULT_COUNTRY

INVOICE_SETTINGS = "/settings?tab=invoice_details"
DOCUMENTS_SETTINGS = "/settings?tab=services_areas"

# Order is the order the card lists them in.
ITEMS = ("tax_status", "address", "tax_id", "iban", "licence", "logo")
OPTIONAL = frozenset({"logo"})


def _filled(p: dict, *keys: str) -> bool:
    return all((str(p.get(k) or "")).strip() for k in keys)


def _country(p: dict) -> str:
    return (p.get("invoice_country") or p.get("business_country")
            or DEFAULT_COUNTRY).upper()


def items(profile: Optional[dict]) -> list[dict[str, Any]]:
    """Every checklist item with whether it is done, for one profile row."""
    p = profile or {}
    klein = bool(p.get("is_kleinunternehmer"))
    vat_id = (p.get("vat_id") or "").strip()
    tax_no = (p.get("tax_number") or "").strip()
    # The same rule as tax_rules.missing_for_issue: an Austrian business that
    # is not a Kleinunternehmer needs the UID; everyone else one of the two.
    if _country(p) == "AT" and not klein:
        tax_id_ok = bool(vat_id)
    else:
        tax_id_ok = bool(vat_id or tax_no)
    licence = (p.get("licence_status") or "missing").lower()

    out = [
        {"key": "tax_status", "ok": p.get("tax_status_confirmed_at") is not None,
         "to": INVOICE_SETTINGS},
        {"key": "address",
         "ok": _filled(p, "business_name", "business_address",
                       "business_postal_code", "business_city"),
         "to": INVOICE_SETTINGS},
        {"key": "tax_id", "ok": tax_id_ok, "to": INVOICE_SETTINGS},
        # The payment QR (EPC/GiroCode) is drawn only for a valid IBAN.
        {"key": "iban", "ok": is_valid_iban(p.get("bank_iban") or ""),
         "to": INVOICE_SETTINGS},
        # 'pending' is uploaded and waiting for the admin: nothing for the
        # business to do but wait, which the card says.
        {"key": "licence", "ok": licence == "verified", "status": licence,
         "to": DOCUMENTS_SETTINGS},
        {"key": "logo", "ok": bool(p.get("logo_file_id")), "to": INVOICE_SETTINGS},
    ]
    for it in out:
        it["optional"] = it["key"] in OPTIONAL
    return out


def readiness(profile: Optional[dict]) -> dict[str, Any]:
    """`ready` once no required item is missing; `missing` in card order."""
    all_items = items(profile)
    missing = [it for it in all_items if not it["ok"]]
    return {
        "ready": not any(not it["optional"] for it in missing),
        "missing": missing,
        "items": all_items,
    }

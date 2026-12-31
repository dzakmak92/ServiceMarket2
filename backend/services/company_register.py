"""The company-register line on quotes and invoices (migration 111).

Which facts the law asks for on business letters:
  AT  § 14 Abs. 1 UGB: Rechtsform, Sitz, Firmenbuchnummer, Firmenbuchgericht.
      https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10001702&Paragraf=14
  DE  § 35a GmbHG: Rechtsform, Sitz, Registergericht, Registernummer and the
      Geschäftsführer.
Whether a given business must print them, and on which document, depends on
its legal form, so every field is optional and nothing is ever required or
guessed: only what the business filled in is printed.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Optional

FIELDS = ("legal_form", "register_seat", "register_court", "register_number",
          "managing_directors")

_LABELS = {
    "AT": (("legal_form", "Rechtsform"), ("register_seat", "Sitz"),
           ("register_number", "Firmenbuchnummer"),
           ("register_court", "Firmenbuchgericht")),
    "DE": (("legal_form", "Rechtsform"), ("register_seat", "Sitz"),
           ("register_court", "Registergericht"),
           ("register_number", "Registernummer"),
           ("managing_directors", "Geschäftsführer")),
}


def register_line(pro: Optional[Mapping[str, Any]], country: Optional[str] = None) -> str:
    """ "Rechtsform: GmbH · Sitz: Wien · …", or "" when nothing is filled in.

    `pro` is the live profile (quote) or the invoice's own snapshot, which on
    an invoice issued before migration 111 has none of the keys.
    """
    p = pro or {}
    c = (country or p.get("invoice_country") or "AT").upper()
    out = []
    for key, label in _LABELS.get(c, _LABELS["AT"]):
        v = " ".join(str(p.get(key) or "").split())
        if not v:
            continue
        # Entered as "123456a": the register writes it "FN 123456a".
        if c == "AT" and key == "register_number" and re.fullmatch(r"\d+\s?[a-zA-Z]", v):
            v = f"FN {v}"
        out.append(f"{label}: {v}")
    return " · ".join(out)

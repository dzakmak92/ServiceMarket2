"""DATEV EXTF Buchungsstapel (format 700, category 21, version 13).

What the old "DATEV" export got wrong, all reproduced on live data: one row
per invoice booked 8400 against 1200 with every row "S" (which debits the
revenue account), an averaged rate (17 % and 19 % on Austrian invoices), no
EXTF header, Abschlag and Schluss both booked in full, Stornos typed
"Rechnung", and two BOMs. No DATEV installation would import it.

This builds the file DATEV documents:

  · line 1 the EXTF header, line 2 the column names, then one booking per
    invoice and tax class;
  · Windows-1252, semicolons, CRLF, decimal comma, text in double quotes;
  · Umsatz always positive; the debtor account in "Konto" with "S" for an
    invoice and "H" for a Storno, the revenue account in "Gegenkonto";
  · Belegdatum as DDMM inside the header's period, Leistungsdatum and
    Fälligkeit as DDMMYYYY;
  · a Schlussrechnung booked net of the Abschläge it deducts, per rate;
  · unlocked (Festschreibung 0), so the accountant reviews before posting.

Revenue accounts are DATEV automatic accounts (the tax is derived from the
account, so the BU-Schlüssel stays empty). Defaults exist only for German
invoices under SKR03/SKR04. Austrian books are kept in other charts (DATEV
SKR07, BMD, RZL) whose revenue accounts differ by firm, so an Austrian pro
enters the accounts their accountant gives them; nothing is guessed.

Expenses are not in this file: their accounts depend on the expense
category and the payment account, which this app does not know. The
separate expenses CSV carries them.

Pure functions only: the repository fetches, this formats, the test checks
the structure without a database.
"""
from __future__ import annotations

import unicodedata
from collections import OrderedDict
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Optional

CENT = Decimal("0.01")

# Format 700 / category 21 / version 13, the current Buchungsstapel.
HEADER_FIELDS = 31

COLUMNS: list[str] = [
    "Umsatz (ohne Soll/Haben-Kz)", "Soll/Haben-Kennzeichen", "WKZ Umsatz", "Kurs",
    "Basis-Umsatz", "WKZ Basis-Umsatz", "Konto", "Gegenkonto (ohne BU-Schlüssel)",
    "BU-Schlüssel", "Belegdatum", "Belegfeld 1", "Belegfeld 2", "Skonto",
    "Buchungstext", "Postensperre", "Diverse Adressnummer", "Geschäftspartnerbank",
    "Sachverhalt", "Zinssperre", "Beleglink",
    *[f"Beleginfo - {k} {i}" for i in range(1, 9) for k in ("Art", "Inhalt")],
    "KOST1 - Kostenstelle", "KOST2 - Kostenstelle", "Kost-Menge",
    "EU-Land u. UStID (Bestimmung)", "EU-Steuersatz (Bestimmung)",
    "Abw. Versteuerungsart", "Sachverhalt L+L", "Funktionsergänzung L+L",
    "BU 49 Hauptfunktionstyp", "BU 49 Hauptfunktionsnummer", "BU 49 Funktionsergänzung",
    *[f"Zusatzinformation - {k} {i}" for i in range(1, 21) for k in ("Art", "Inhalt")],
    "Stück", "Gewicht", "Zahlweise", "Forderungsart", "Veranlagungsjahr",
    "Zugeordnete Fälligkeit", "Skontotyp", "Auftragsnummer", "Buchungstyp",
    "USt-Schlüssel (Anzahlungen)", "EU-Land (Anzahlungen)",
    "Sachverhalt L+L (Anzahlungen)", "EU-Steuersatz (Anzahlungen)",
    "Erlöskonto (Anzahlungen)", "Herkunft-Kz", "Buchungs GUID", "KOST-Datum",
    "SEPA-Mandatsreferenz", "Skontosperre", "Gesellschaftername",
    "Beteiligtennummer", "Identifikationsnummer", "Zeichnernummer",
    "Postensperre bis", "Bezeichnung SoBil-Sachverhalt", "Kennzeichen SoBil-Buchung",
    "Festschreibung", "Leistungsdatum", "Datum Zuord. Steuerperiode", "Fälligkeit",
    "Generalumkehr (GU)", "Steuersatz", "Land", "Abrechnungsreferenz",
    "BVV-Position", "EU-Land u. UStID (Ursprung)", "EU-Steuersatz (Ursprung)",
    "Abw. Skontokonto",
]
COL = {name: i for i, name in enumerate(COLUMNS)}

# Text columns are quoted in the DATEV format; numbers and dates are not.
_TEXT_COLUMNS = {"Soll/Haben-Kennzeichen", "WKZ Umsatz", "BU-Schlüssel", "Belegfeld 1",
                 "Belegfeld 2", "Buchungstext", "EU-Land u. UStID (Bestimmung)", "Land"}

# Tax classes: the invoice's country and the line's treatment. For Austria the
# treatment fixes the rate (20 / 10 / 13), for Germany "reduced" and
# "reduced_alt" are both 7 %.
CLASS_LABELS: "OrderedDict[str, str]" = OrderedDict([
    ("DE:standard", "Erlöse 19 % USt"),
    ("DE:reduced", "Erlöse 7 % USt"),
    ("DE:reverse_charge_13b", "Erlöse § 13b UStG (Leistungsempfänger schuldet die Steuer)"),
    ("DE:intra_eu", "Erlöse sonstige Leistungen EU, Reverse Charge"),
    ("DE:export", "Erlöse Drittland, im Inland nicht steuerbar"),
    ("DE:kleinunternehmer", "Erlöse Kleinunternehmer § 19 UStG"),
    ("DE:zero", "Erlöse 0 % USt"),
    ("AT:standard", "Erlöse 20 % USt"),
    ("AT:reduced", "Erlöse 10 % USt"),
    ("AT:reduced_alt", "Erlöse 13 % USt"),
    ("AT:reverse_charge_13b", "Erlöse § 19 Abs. 1a UStG (Bauleistungen, Reverse Charge)"),
    ("AT:intra_eu", "Erlöse sonstige Leistungen EU, Reverse Charge"),
    ("AT:export", "Erlöse Drittland"),
    ("AT:kleinunternehmer", "Erlöse Kleinunternehmer § 6 Abs. 1 Z 27 UStG"),
    ("AT:zero", "Erlöse 0 % USt"),
])

# DATEV standard charts, German revenue automatic accounts.
DEFAULT_ACCOUNTS: dict[str, dict[str, str]] = {
    "03": {"DE:standard": "8400", "DE:reduced": "8300",
           "DE:reverse_charge_13b": "8337", "DE:intra_eu": "8336",
           "DE:export": "8338", "DE:kleinunternehmer": "8195"},
    "04": {"DE:standard": "4400", "DE:reduced": "4300",
           "DE:reverse_charge_13b": "4337", "DE:intra_eu": "4336",
           "DE:export": "4338", "DE:kleinunternehmer": "4185"},
}

DEFAULT_SETTINGS = {"skr": "03", "berater": None, "mandant": None,
                    "debitor": "10000", "accounts": {}}

TYPE_TEXT = {"standard": "Rechnung", "abschlag": "Abschlagsrechnung",
             "schluss": "Schlussrechnung", "storno": "Storno", "correction": "Korrektur"}


class MissingAccounts(ValueError):
    """Bookings exist for a tax class with no revenue account configured."""

    def __init__(self, classes: list[str]):
        self.classes = classes
        super().__init__(
            "Für den DATEV-Export fehlen Erlöskonten: "
            + "; ".join(f"{CLASS_LABELS.get(c, c)} ({c.split(':')[0]})" for c in classes)
            + ". Bitte in den DATEV-Einstellungen eintragen — die Konten nennt Ihr "
              "Steuerberater.")


def _d(v: Any) -> Decimal:
    return Decimal(str(v if v is not None else 0))


def normalise_settings(raw: Optional[dict]) -> dict:
    s = {**DEFAULT_SETTINGS, **{k: v for k, v in (raw or {}).items() if v is not None}}
    s["skr"] = s["skr"] if s["skr"] in ("03", "04") else "03"
    s["accounts"] = {k: str(v).strip() for k, v in (s.get("accounts") or {}).items()
                     if k in CLASS_LABELS and str(v or "").strip()}
    return s


def account_length(settings: dict) -> int:
    """The header's Sachkontenlänge. DATEV reads a personal account as one
    digit longer than the G/L accounts, so it follows from the debtor: 10000
    means 4. A fixed "4" next to a six-digit debtor made DATEV read the
    debtor as a G/L account that does not exist."""
    return max(4, min(8, len(str(settings.get("debitor") or "10000")) - 1))


def account_for(cls: str, settings: dict) -> Optional[str]:
    own = settings["accounts"].get(cls)
    if own:
        return own
    default = DEFAULT_ACCOUNTS[settings["skr"]].get(cls)
    # A longer Sachkontenlänge extends the standard accounts with trailing
    # zeros (8400 -> 84000), as DATEV does; left as "8400" it would be read
    # as 08400.
    return default.ljust(account_length(settings), "0") if default else None


def tax_class(country: str, treatment: str) -> str:
    c = (country or "AT").upper()
    t = treatment or "standard"
    if c == "DE" and t == "reduced_alt":
        t = "reduced"
    if c not in ("AT", "DE"):
        c = "AT"
    return f"{c}:{t}"


def _r(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


def effective_discount(inv: dict) -> Any:
    """The document discount a Storno's lines are to be read with: the
    original's. A Storno copies the original's totals, but until 2026-12-22
    it did not copy its discount_pct, so an older Storno of a discounted
    invoice says 0 % while its totals carry the discount."""
    if inv.get("type") == "storno" and inv.get("storno_of_discount_pct") is not None:
        return inv["storno_of_discount_pct"]
    return inv.get("discount_pct")


def invoice_amounts(inv: dict) -> "OrderedDict[str, Decimal]":
    """Gross per tax class, exactly as issue() totals it: each line's net and
    VAT reduced by the document discount and rounded to the cent. A
    Schlussrechnung comes back net of the Abschläge it deducts."""
    keep = Decimal(1) - _d(effective_discount(inv)) / Decimal(100)
    country = inv.get("invoice_country") or "AT"
    out: "OrderedDict[str, Decimal]" = OrderedDict()
    by_rate: dict[Decimal, list[str]] = {}
    for l in inv.get("lines") or []:
        cls = tax_class(country, l.get("tax_treatment"))
        out[cls] = out.get(cls, Decimal(0)) + _r(_d(l.get("net_amount")) * keep) \
            + _r(_d(l.get("vat_amount")) * keep)
        by_rate.setdefault(_d(l.get("vat_rate")), [])
        if cls not in by_rate[_d(l.get("vat_rate"))]:
            by_rate[_d(l.get("vat_rate"))].append(cls)

    # The Abschläge a Schlussrechnung deducted come off its revenue (+1).
    # Its Storno mirrors all the Schluss's lines, so it has to give them back
    # (-1): otherwise the Schluss and its Storno do not net to zero and the
    # Abschläge — still valid, still paid — vanish from the books with it.
    # Same rule as the USt-VA (repositories/tax.py).
    if inv.get("type") == "schluss":
        sign, prior, items = 1, _d(inv.get("prior_payments_gross")), inv.get("prior_abschlaege")
    elif inv.get("type") == "storno" and inv.get("storno_of_type") == "schluss":
        sign, prior, items = (-1, _d(inv.get("storno_of_prior_gross")),
                              inv.get("storno_of_prior_abschlaege"))
    else:
        sign, prior, items = 1, Decimal(0), None
    if prior:
        split = [r for a in (items or []) for r in (a.get("rates") or [])]
        if split:
            for r in split:
                classes = by_rate.get(_d(r.get("vat_rate")))
                cls = classes[0] if classes else next(iter(out), tax_class(country, "standard"))
                out[cls] = out.get(cls, Decimal(0)) - sign * (_d(r.get("net")) + _d(r.get("vat")))
        elif out:
            # Issued before the per-rate split was stored: spread the lump
            # over the classes in proportion, the last one taking the cents.
            total = sum(out.values(), Decimal(0))
            keys = list(out)
            prior = sign * prior
            left = prior
            for k in keys[:-1]:
                share = _r(prior * out[k] / total) if total else Decimal(0)
                out[k] -= share
                left -= share
            out[keys[-1]] -= left
    return OrderedDict((k, v) for k, v in out.items() if v)


def _ddmm(d: Optional[date]) -> str:
    return d.strftime("%d%m") if d else ""


def _ddmmyyyy(d: Optional[date]) -> str:
    return d.strftime("%d%m%Y") if d else ""


def _amount(v: Decimal) -> str:
    return f"{abs(v):.2f}".replace(".", ",")


_BELEG_OK = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$&%*+-/")


def _belegfeld(v: Any) -> str:
    """Belegfeld 1: at most 36 characters from DATEV's allowed set."""
    return "".join(ch for ch in str(v or "") if ch in _BELEG_OK)[:36]


def _cp1252_safe(text: str) -> str:
    """Characters Windows-1252 cannot hold are spelt without their accent
    (Kovačević -> Kovacevic) rather than replaced by "?"."""
    out = []
    for ch in text:
        try:
            ch.encode("cp1252")
            out.append(ch)
        except UnicodeEncodeError:
            base = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
            out.append(base)
    return "".join(out)


def _field(value: Any, text: bool) -> str:
    if value is None or value == "":
        return ""
    s = _cp1252_safe(str(value)).replace("\r", " ").replace("\n", " ")
    if text:
        return '"' + s.replace('"', '""') + '"'
    return s


def bookings(invoices: Iterable[dict], settings: dict) -> list[dict]:
    """One booking per invoice and tax class. Raises MissingAccounts."""
    rows: list[dict] = []
    missing: list[str] = []
    for inv in invoices:
        for cls, gross in invoice_amounts(inv).items():
            acct = account_for(cls, settings)
            if not acct:
                if cls not in missing:
                    missing.append(cls)
                continue
            kind = inv.get("type") or "standard"
            customer = inv.get("customer") or ""
            if kind == "storno":
                text = f"Storno zu {inv.get('storno_of_number') or ''} {customer}"
            else:
                text = f"{TYPE_TEXT.get(kind, 'Rechnung')} {customer}"
            # The debtor in Konto: debited ("S") by an invoice, credited ("H")
            # by its Storno or by a Schluss whose Abschläge exceeded a class.
            rows.append({
                "Umsatz (ohne Soll/Haben-Kz)": _amount(gross),
                "Soll/Haben-Kennzeichen": "S" if gross > 0 else "H",
                "WKZ Umsatz": "EUR",
                "Konto": settings.get("debitor") or "10000",
                "Gegenkonto (ohne BU-Schlüssel)": acct,
                "Belegdatum": _ddmm(inv.get("issue_date")),
                "Belegfeld 1": _belegfeld(inv.get("invoice_number")),
                "Buchungstext": " ".join(text.split())[:60],
                "Festschreibung": "0",
                "Leistungsdatum": _ddmmyyyy(inv.get("service_date_start")),
                "Fälligkeit": _ddmmyyyy(inv.get("due_date")) if kind != "storno" else "",
            })
    if missing:
        raise MissingAccounts(missing)
    return rows


def header_line(*, settings: dict, start: date, end: date, label: str,
                created: Optional[datetime] = None) -> str:
    created = created or datetime.now()
    f: list[str] = [
        '"EXTF"', "700", "21", '"Buchungsstapel"', "13",
        created.strftime("%Y%m%d%H%M%S") + f"{created.microsecond // 1000:03d}",
        "", '"RE"', '"ServiceMarket"', '""',
        str(settings.get("berater") or ""), str(settings.get("mandant") or ""),
        # WJ-Beginn: the calendar year. A different fiscal year is changed
        # by the accountant on import.
        f"{start.year}0101", str(account_length(settings)),
        start.strftime("%Y%m%d"), end.strftime("%Y%m%d"),
        _field(label, True), '""', "1", "0", "0", '"EUR"',
        "", '""', "", "", f'"{settings["skr"]}"', "", "", '""', '""',
    ]
    assert len(f) == HEADER_FIELDS
    return ";".join(f)


def render(rows: list[dict], *, settings: dict, start: date, end: date,
           label: str, created: Optional[datetime] = None) -> bytes:
    """The whole file, encoded Windows-1252 with CRLF and no BOM."""
    lines = [header_line(settings=settings, start=start, end=end, label=label,
                         created=created),
             ";".join(_cp1252_safe(c) for c in COLUMNS)]
    for r in rows:
        lines.append(";".join(_field(r.get(c, ""), c in _TEXT_COLUMNS) for c in COLUMNS))
    return ("\r\n".join(lines) + "\r\n").encode("cp1252")

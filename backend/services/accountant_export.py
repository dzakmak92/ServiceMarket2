"""The accountant ZIP: one period's paperwork in one file.

What is in it (the LIESMICH.txt inside says the same, in German):

  summen.csv                 the period's key figures, as the tax screens
                             compute them (USt-VA and the EÜR's cash basis)
  rechnungen.csv             journal of issued documents (invoices, Abschlags-,
                             Schluss- and Stornorechnungen) by issue date
  rechnungen_steuersaetze.csv  the same documents split by VAT rate and tax
                             treatment; its sums are the USt-VA's by rate
  zahlungen.csv              payments and refunds received, by payment date,
                             each with the net share the EÜR counts
  ausgaben.csv               expenses by expense date, each naming its
                             receipt file in belege/
  rechnungen/*.pdf           the archived copy of each issued document, the
                             same bytes every download serves
  belege/*                   the receipts behind the expenses
  import/*                   BMD or RZL import files (services/bmd.py, rzl.py),
                             only when an Austrian business has set them up

The format is generic and documented here: semicolon-separated, UTF-8 with a
byte order mark, CRLF line ends, German decimal comma without thousands
separator, dates as DD.MM.YYYY, and cells that a spreadsheet would run as a
formula prefixed with an apostrophe (services/csv_safe). It is not a BMD,
RZL or DATEV import format, and the files do not claim to be: those have
their own exports (services/bmd.py, services/rzl.py, services/datev.py).

The routes collect the records; `gather_files` fetches the PDFs and the
receipts a few at a time and refuses a period whose files pass a size or a
time budget; the rest of this module only lays them out, so it can be
tested without a database. The LIESMICH says which part of the period is
locked and what a lock does and does not hold fixed (`lock_lines`).
"""
from __future__ import annotations

import asyncio
import csv
import io
import re
import time
import zipfile
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Awaitable, Callable, Iterable, Optional

from services import csv_safe

KINDS_DE = {"standard": "Rechnung", "abschlag": "Abschlagsrechnung",
            "schluss": "Schlussrechnung", "storno": "Stornorechnung"}
STATUS_DE = {"issued": "ausgestellt", "cancelled": "storniert", "draft": "Entwurf"}
TREATMENT_DE = {
    "standard": "Normalsatz", "reduced": "ermäßigt", "reduced_alt": "ermäßigt (2)",
    "zero": "steuerfrei", "kleinunternehmer": "Kleinunternehmer",
    "reverse_charge_13b": "Reverse Charge", "intra_eu": "innergemeinschaftlich",
    "export": "Ausfuhr",
}
METHOD_DE = {"transfer": "Überweisung", "card": "Karte", "sepa": "SEPA-Lastschrift",
             "sofort": "Sofortüberweisung", "cash": "bar", "other": "sonstige"}

# Column documentation, written into LIESMICH.txt. One entry per column, in
# file order; the tests check that every header is documented.
COLUMNS: dict[str, list[tuple[str, str]]] = {
    "rechnungen.csv": [
        ("Belegdatum", "Rechnungsdatum (Ausstellungsdatum), TT.MM.JJJJ"),
        ("Belegnummer", "Rechnungsnummer"),
        ("Art", "Rechnung, Abschlagsrechnung, Schlussrechnung oder Stornorechnung"),
        ("Storno zu", "bei einer Stornorechnung: die Nummer der stornierten Rechnung"),
        ("Status", "ausgestellt oder storniert (Stand beim Export)"),
        ("Kunde", "Firmen- oder Personenname des Kunden"),
        ("Land", "Land des Kunden (ISO-Code)"),
        ("Leistung von", "Beginn des Leistungszeitraums"),
        ("Leistung bis", "Ende des Leistungszeitraums (leer: ein Tag)"),
        ("Netto", "Netto-Umsatz, den dieser Beleg in der USt-VA ausmacht"),
        ("USt", "Umsatzsteuer, die dieser Beleg in der USt-VA ausmacht"),
        ("Brutto", "Netto plus USt"),
        ("Rechnungsbetrag brutto", "Bruttobetrag laut Beleg"),
        ("abzgl. Abschläge brutto", "bei einer Schlussrechnung: abgezogene Abschläge"),
        ("Fällig am", "Fälligkeitsdatum"),
        ("PDF", "Datei im Ordner rechnungen/ (leer: siehe LIESMICH, fehlende Dateien)"),
    ],
    "rechnungen_steuersaetze.csv": [
        ("Belegdatum", "Rechnungsdatum, TT.MM.JJJJ"),
        ("Belegnummer", "Rechnungsnummer"),
        ("Art", "wie in rechnungen.csv"),
        ("Steuersatz", "USt-Satz in Prozent"),
        ("Steuerart", "Normalsatz, ermäßigt, steuerfrei, Kleinunternehmer, Reverse "
                      "Charge, innergemeinschaftlich oder Ausfuhr"),
        ("Netto", "Netto-Umsatz zu diesem Satz"),
        ("USt", "Umsatzsteuer zu diesem Satz"),
    ],
    "zahlungen.csv": [
        ("Zahlungsdatum", "Tag des Zahlungseingangs (bzw. der Rückzahlung), TT.MM.JJJJ"),
        ("Belegnummer", "Rechnung, auf die gezahlt wurde"),
        ("Art", "Zahlung oder Rückzahlung (negativ)"),
        ("Betrag brutto", "erhaltener (bzw. zurückgezahlter) Betrag"),
        ("davon netto", "Nettoanteil, wie ihn die Einnahmen-Ausgaben-Rechnung zählt"),
        ("davon USt", "Betrag brutto minus davon netto"),
        ("Zahlungsart", "Überweisung, Karte, SEPA-Lastschrift, bar, …"),
        ("Referenz", "Zahlungsreferenz"),
        ("Notiz", "Notiz zur Zahlung"),
    ],
    "ausgaben.csv": [
        ("Belegdatum", "Datum der Ausgabe, TT.MM.JJJJ"),
        ("Lieferant", "Lieferant oder Geschäft"),
        ("Kategorie", "Kategorie der Ausgabe"),
        ("Bezeichnung", "Beschreibung"),
        ("Netto", "Nettobetrag"),
        ("USt-Satz", "USt-Satz in Prozent"),
        ("USt", "Umsatzsteuer laut Beleg"),
        ("Brutto", "Bruttobetrag"),
        ("Vorsteuerabzug", "ja: als Vorsteuer geltend gemacht; nein: nicht"),
        ("Zahlungsart", "wie in zahlungen.csv"),
        ("Beleg", "Datei im Ordner belege/ (leer: kein Beleg hinterlegt; "
                  "\"fehlt\": hinterlegt, aber nicht abrufbar)"),
        ("Beleg-ID", "interne Kennung der Ausgabe"),
    ],
    "summen.csv": [
        ("Kennzahl", "Bezeichnung"),
        ("Betrag", "Betrag in Euro"),
        ("Quelle", "Datei oder Bildschirm, aus dem die Zahl stammt"),
    ],
}


def header(name: str) -> list[str]:
    return [c for c, _ in COLUMNS[name]]


def de_num(v: Any) -> str:
    """1234.5 -> "1234,50". No thousands separator: accountants import raw."""
    return f"{Decimal(str(v or 0)):.2f}".replace(".", ",")


def de_rate(v: Any) -> str:
    d = Decimal(str(v or 0)).normalize()
    return f"{d:f}".replace(".", ",")


def de_date(v: Optional[date]) -> str:
    if not v:
        return ""
    if isinstance(v, datetime):
        v = v.date()
    return v.strftime("%d.%m.%Y")


def csv_text(head: list[str], rows: Iterable[list]) -> bytes:
    """Semicolons, CRLF, BOM, formula-safe cells. Bytes, UTF-8."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(head)
    for r in rows:
        w.writerow(csv_safe.row(["" if v is None else v for v in r]))
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


_SAFE = re.compile(r"[^A-Za-z0-9_-]+")


def safe_name(text: str, limit: int = 60) -> str:
    """A file name every operating system and ZIP tool accepts."""
    t = (text or "").replace("/", "-").replace("\\", "-")
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"),
                 ("Ü", "Ue"), ("ß", "ss")):
        t = t.replace(a, b)
    t = re.sub(r"-{2,}", "-", _SAFE.sub("-", t)).strip("-")
    return t[:limit] or "datei"


def pdf_name(inv: dict, used: set[str]) -> str:
    base = safe_name(inv.get("invoice_number") or str(inv["id"]))
    name = f"{base}.pdf"
    if name in used:
        name = f"{base}-{str(inv['id'])[:8]}.pdf"
    used.add(name)
    return name


def receipt_name(exp: dict, used: set[str]) -> str:
    """belege/ file name: date, vendor and a short id, with the original
    file's extension."""
    ext = ""
    fn = exp.get("filename") or exp.get("storage_ref") or ""
    m = re.search(r"\.([A-Za-z0-9]{1,8})$", fn)
    if m:
        ext = "." + m.group(1).lower()
    d = exp["expense_date"].isoformat() if exp.get("expense_date") else "ohne-datum"
    base = f"{d}_{safe_name(exp.get('vendor') or 'beleg', 40)}_{str(exp['id'])[:8]}"
    name = f"{base}{ext}"
    n = 2
    while name in used:
        name = f"{base}-{n}{ext}"
        n += 1
    used.add(name)
    return name


def invoice_rows(invoices: list[dict], pdfs: dict[str, str]) -> list[list]:
    return [[de_date(i["issue_date"]), i.get("invoice_number") or "",
             KINDS_DE.get(i["type"], i["type"]), i.get("storno_of_number") or "",
             STATUS_DE.get(i.get("status"), i.get("status") or ""),
             i.get("customer") or "", i.get("customer_country") or "",
             de_date(i.get("service_date_start")), de_date(i.get("service_date_end")),
             de_num(i["net"]), de_num(i["vat"]), de_num(i["net"] + i["vat"]),
             de_num(i.get("gross_total")), de_num(i.get("prior_payments_gross")),
             de_date(i.get("due_date")),
             f"rechnungen/{pdfs[str(i['id'])]}" if str(i["id"]) in pdfs else ""]
            for i in invoices]


def rate_rows(invoices: list[dict]) -> list[list]:
    out = []
    for i in invoices:
        for r in i.get("rates") or []:
            out.append([de_date(i["issue_date"]), i.get("invoice_number") or "",
                        KINDS_DE.get(i["type"], i["type"]), de_rate(r["vat_rate"]),
                        TREATMENT_DE.get(r["treatment"], r["treatment"]),
                        de_num(r["net"]), de_num(r["vat"])])
    return out


def payment_rows(payments: list[dict]) -> list[list]:
    return [[de_date(p["paid_on"]), p.get("invoice_number") or "",
             "Rückzahlung" if Decimal(str(p["gross"])) < 0 else "Zahlung",
             de_num(p["gross"]), de_num(p["net"]),
             de_num(Decimal(str(p["gross"])) - Decimal(str(p["net"]))),
             METHOD_DE.get(p.get("method"), p.get("method") or ""),
             p.get("reference") or "", p.get("note") or ""]
            for p in payments]


def expense_rows(expenses: list[dict], receipts: dict[str, Optional[str]]) -> list[list]:
    out = []
    for e in expenses:
        key = str(e["id"])
        if not e.get("storage_ref"):
            beleg = ""
        elif receipts.get(key):
            beleg = f"belege/{receipts[key]}"
        else:
            beleg = "fehlt"
        out.append([de_date(e["expense_date"]), e.get("vendor") or "", e.get("category") or "",
                    e.get("description") or "", de_num(e.get("net_amount")),
                    de_rate(e.get("vat_rate")), de_num(e.get("vat_amount")),
                    de_num(e.get("gross_amount")),
                    "ja" if e.get("vat_deductible") else "nein",
                    METHOD_DE.get(e.get("payment_method"), e.get("payment_method") or ""),
                    beleg, key])
    return out


def totals(records: dict, ust: dict, income: tuple[Decimal, Decimal]) -> list[tuple[str, Decimal, str]]:
    """The summary rows: (label, amount, source)."""
    inv = records["invoices"]
    exp = records["expenses"]
    pay = records["payments"]
    d = lambda v: Decimal(str(v or 0))  # noqa: E731
    return [
        ("Umsatz netto (USt-VA)", d(ust.get("output_net")), "USt-VA; Summe Netto in rechnungen.csv"),
        ("Umsatzsteuer (USt-VA)", d(ust.get("output_vat")), "USt-VA; Summe USt in rechnungen.csv"),
        ("Vorsteuer (USt-VA)", d(ust.get("input_vat")),
         "USt-VA; USt der Ausgaben mit Vorsteuerabzug \"ja\" (0 bei Kleinunternehmern)"),
        ("Zahllast (USt-VA)", d(ust.get("payable")), "USt-VA"),
        ("Belege Rechnungen (Anzahl)", Decimal(len(inv)), "rechnungen.csv"),
        ("Einnahmen brutto (Zahlungseingang)", income[0],
         "Einnahmen-Ausgaben-Rechnung; Summe Betrag brutto in zahlungen.csv"),
        ("Einnahmen netto (Zahlungseingang)", income[1],
         "Einnahmen-Ausgaben-Rechnung; Summe davon netto in zahlungen.csv"),
        ("Zahlungen (Anzahl)", Decimal(len(pay)), "zahlungen.csv"),
        ("Ausgaben netto", sum((d(e.get("net_amount")) for e in exp), Decimal(0)),
         "Einnahmen-Ausgaben-Rechnung; Summe Netto in ausgaben.csv"),
        ("Ausgaben brutto", sum((d(e.get("gross_amount")) for e in exp), Decimal(0)),
         "Summe Brutto in ausgaben.csv"),
        ("Ausgaben (Anzahl)", Decimal(len(exp)), "ausgaben.csv"),
    ]


def summary_rows(rows: list[tuple[str, Decimal, str]]) -> list[list]:
    return [[label, str(int(v)) if "(Anzahl)" in label else de_num(v), src]
            for label, v, src in rows]


# ── what the lock does and does not guarantee ──────────────────────────

def _month_label(y: int, m: int) -> str:
    return f"{m:02d}/{y}"


def _months(start: date, end_incl: date) -> list[tuple[int, int]]:
    out = []
    y, m = start.year, start.month
    while (y, m) <= (end_incl.year, end_incl.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _ranges(months: list[tuple[int, int]]) -> list[str]:
    """Consecutive months as "09/2026" or "11/2026 bis 12/2026"."""
    out: list[str] = []
    run: list[tuple[int, int]] = []

    def flush():
        if run:
            a, b = run[0], run[-1]
            out.append(_month_label(*a) if a == b
                       else f"{_month_label(*a)} bis {_month_label(*b)}")

    for ym in months:
        if run:
            y, m = run[-1]
            nxt = (y + 1, 1) if m == 12 else (y, m + 1)
            if ym != nxt:
                flush()
                run = []
        run.append(ym)
    flush()
    return out


def _as_date(v: Any) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def lock_lines(*, start: date, end_incl: date, locks: list[dict],
               kleinunternehmer: bool) -> list[str]:
    """The LIESMICH's "Sperre" paragraph. Says which part of the exported
    period is locked and which is open, what the lock guarantees (nothing
    dated in the locked part can be written) and what it does not (the sums
    are computed afresh on every export)."""
    if not locks:
        return ["Sperre: Dieser Zeitraum ist nicht gesperrt. Die Zahlen können "
                "sich noch ändern, solange Belege erfasst oder korrigiert werden."]
    months = _months(start, end_incl)
    covered = set()
    for lk in locks:
        a, b = _as_date(lk["start"]), _as_date(lk["end"])
        covered.update(ym for ym in _months(a, b))
    locked = [ym for ym in months if ym in covered]
    open_ = [ym for ym in months if ym not in covered]
    since = "; ".join(f"{lk['label']} gesperrt seit {de_date(lk['locked_at'])}" for lk in locks)
    if not open_:
        lines = [f"Sperre: Der ganze Zeitraum ist gesperrt ({since})."]
    else:
        lines = [f"Sperre: Gesperrt ist nur ein Teil des Zeitraums: {', '.join(_ranges(locked))} "
                 f"({since}). Nicht gesperrt (offen) ist {', '.join(_ranges(open_))}; "
                 "dort können sich die Zahlen noch ändern, solange Belege erfasst oder "
                 "korrigiert werden."]
    lines.append(
        "Was die Sperre sichert: Im gesperrten Teil kann keine Rechnung, Stornorechnung, "
        "Zahlung oder Ausgabe angelegt, geändert oder gelöscht werden.")
    lines.append(
        "Was sie nicht festhält: Die Summen werden bei jedem Export neu berechnet. Eine "
        "später geänderte Steuereinstellung (etwa die Kleinunternehmer-Regelung) wirkt "
        "auch auf den gesperrten Teil. Der Nettoanteil einer Zahlung im gesperrten Teil "
        "kann sich je Rechnung um höchstens einen Cent verschieben, wenn später eine "
        "frühere Teilzahlung derselben Rechnung in einem offenen Zeitraum erfasst wird. "
        "Maßgeblich für die Steuer bleibt die eingereichte Meldung.")
    for lk in locks:
        then = lk.get("kleinunternehmer")
        if then is None or bool(then) == bool(kleinunternehmer):
            continue
        was = "als Kleinunternehmer" if then else "nicht als Kleinunternehmer"
        now = "als Kleinunternehmer" if kleinunternehmer else "nicht als Kleinunternehmer"
        lines.append(
            f"Achtung: Als {lk['label']} gesperrt wurde, war der Betrieb {was} eingestellt, "
            f"heute {now}. Die Summen dieses Exports (Vorsteuer, Zahllast) sind mit der "
            "heutigen Einstellung gerechnet und können von der damals eingereichten "
            "Meldung abweichen.")
    return lines


def readme(*, business: str, period_label: str, start: date, end_incl: date,
           generated: datetime, locks: list[dict], missing_pdfs: list[str],
           missing_receipts: list[str], kleinunternehmer: bool,
           import_files: list[str] = (), import_notes: list[str] = ()) -> str:
    lines = [
        "Buchhaltungs-Export für die Steuerberatung",
        "==========================================",
        "",
        f"Betrieb: {business}",
        f"Zeitraum: {period_label} ({de_date(start)} bis {de_date(end_incl)})",
        f"Erstellt: {generated.strftime('%d.%m.%Y %H:%M')} (UTC)",
        "",
    ]
    lines += lock_lines(start=start, end_incl=end_incl, locks=locks,
                        kleinunternehmer=kleinunternehmer)
    if kleinunternehmer:
        lines.append("Kleinunternehmer: Rechnungen ohne Umsatzsteuer, kein Vorsteuerabzug.")
    lines += [
        "",
        "Format",
        "------",
        "Allgemeines CSV-Format von ServiceMarket. Es ist KEIN BMD-, RZL- oder "
        "DATEV-Importformat. (Dafür gibt es in der App eigene Exporte.)",
        "Trennzeichen Semikolon, Zeichensatz UTF-8 mit BOM, Zeilenende CRLF, "
        "Dezimalkomma ohne Tausenderpunkt, Datum TT.MM.JJJJ. Zellen, die eine "
        "Tabellenkalkulation als Formel ausführen würde (beginnend mit = + - @), "
        "tragen ein vorangestelltes Apostroph.",
        "Rechnungen zählen nach dem Rechnungsdatum (Soll-Versteuerung), Zahlungen "
        "nach dem Tag des Zahlungseingangs, Ausgaben nach dem Belegdatum.",
        "",
        "Inhalt",
        "------",
        "summen.csv                   Kennzahlen des Zeitraums, wie die Steuer-Ansichten der App sie rechnen",
        "rechnungen.csv               ausgestellte Rechnungen, Abschlags-, Schluss- und Stornorechnungen",
        "rechnungen_steuersaetze.csv  dieselben Belege nach Steuersatz und Steuerart",
        "zahlungen.csv                Zahlungseingänge und Rückzahlungen",
        "ausgaben.csv                 Ausgaben mit Verweis auf den Beleg",
        "rechnungen/                  archivierte PDF-Kopie jeder ausgestellten Rechnung",
        "belege/                      Belege zu den Ausgaben",
        "",
        "Eine Schlussrechnung zählt in Netto/USt nur mit dem Restbetrag nach den "
        "abgezogenen Abschlägen, die Abschläge stehen mit ihrem eigenen Betrag in "
        "ihrer eigenen Zeile. Eine Stornorechnung zählt negativ. So ergeben die "
        "Spaltensummen die Werte der USt-VA.",
        "",
        "Spalten",
        "-------",
    ]
    for name, cols in COLUMNS.items():
        lines.append(name)
        for col, text in cols:
            lines.append(f"  {col}: {text}")
        lines.append("")
    if import_files or import_notes:
        lines += ["Import-Dateien für BMD oder RZL (Ordner import/)",
                  "-----------------------------------------------",
                  "Vor dem ersten Import mit der Steuerberatung testen."]
        lines += [f"import/{n}" for n in import_files]
        lines += [f"Nicht enthalten: {n}" for n in import_notes]
        lines += [
            "Zuerst die Personenkonten, dann Ausgangsrechnungen, Zahlungen und Ausgaben "
            "einlesen. Die Beträge sind dieselben wie in rechnungen_steuersaetze.csv, "
            "zahlungen.csv und ausgaben.csv.",
            "Zeichensatz Windows-1252, Trennzeichen Semikolon, Zeilenende CRLF.", ""]
    if missing_pdfs or missing_receipts:
        lines += ["Fehlende Dateien", "----------------"]
        lines += [f"Rechnung {n}: PDF konnte nicht erstellt werden" for n in missing_pdfs]
        lines += [f"Ausgabe {n}: Beleg hinterlegt, aber nicht abrufbar" for n in missing_receipts]
        lines.append("")
    lines.append("Bitte prüfen: Diese Aufstellung ersetzt keine Prüfung durch die "
                 "Steuerberatung.")
    return "\r\n".join(lines) + "\r\n"


def build_zip(*, records: dict, summary: list[tuple[str, Decimal, str]],
              pdfs: dict[str, tuple[str, bytes]], receipts: dict[str, tuple[str, bytes]],
              readme_text: str, import_files: Optional[dict[str, bytes]] = None) -> bytes:
    """`pdfs`: invoice id -> (file name, bytes); `receipts`: expense id ->
    (file name, bytes). Ids absent from them are listed as missing."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("LIESMICH.txt", readme_text.encode("utf-8"))
        z.writestr("summen.csv", csv_text(header("summen.csv"), summary_rows(summary)))
        z.writestr("rechnungen.csv", csv_text(
            header("rechnungen.csv"),
            invoice_rows(records["invoices"], {k: v[0] for k, v in pdfs.items()})))
        z.writestr("rechnungen_steuersaetze.csv", csv_text(
            header("rechnungen_steuersaetze.csv"), rate_rows(records["invoices"])))
        z.writestr("zahlungen.csv", csv_text(header("zahlungen.csv"),
                                             payment_rows(records["payments"])))
        z.writestr("ausgaben.csv", csv_text(
            header("ausgaben.csv"),
            expense_rows(records["expenses"], {k: v[0] for k, v in receipts.items()})))
        for name, data in pdfs.values():
            z.writestr(f"rechnungen/{name}", data)
        for name, data in receipts.values():
            z.writestr(f"belege/{name}", data)
        for name, data in (import_files or {}).items():
            z.writestr(f"import/{name}", data)
    return buf.getvalue()


# ── collecting the files: bounded in parallelism, size and time ─────────

class ExportTooLarge(Exception):
    """The period holds more than one export can carry, or fetching its
    files takes longer than the function may run. Answered 422 with a
    German sentence asking for a shorter period."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def too_large_message(period_label: str, max_bytes: int) -> str:
    return (f"Der Export für {period_label} wird zu groß (mehr als "
            f"{max_bytes // (1024 * 1024)} MB an Rechnungen und Belegen). Bitte einen "
            "kürzeren Zeitraum wählen, etwa ein Quartal oder einen Monat.")


def too_slow_message(period_label: str) -> str:
    return (f"Der Export für {period_label} dauert zu lange. Bitte einen kürzeren "
            "Zeitraum wählen, etwa ein Quartal oder einen Monat.")


async def gather_files(jobs: list[tuple[str, Callable[[], Awaitable[bytes]]]], *,
                       period_label: str, concurrency: int, max_bytes: int,
                       seconds: float, clock: Callable[[], float] = time.monotonic,
                       ) -> tuple[dict[str, bytes], dict[str, Exception]]:
    """Run the fetches (key, coroutine factory) at most `concurrency` at a
    time. Returns (bytes by key, error by key): one file that cannot be had
    is listed as missing, the rest goes out. Raises ExportTooLarge as soon
    as the files together pass `max_bytes`, or when `seconds` run out; the
    fetches still running are cancelled."""
    sem = asyncio.Semaphore(max(1, concurrency))
    got: dict[str, bytes] = {}
    failed: dict[str, Exception] = {}
    total = 0
    deadline = clock() + seconds

    async def one(key: str, fetch: Callable[[], Awaitable[bytes]]) -> None:
        nonlocal total
        async with sem:
            try:
                data = await fetch()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - listed as missing
                failed[key] = exc
                return
            total += len(data)
            if total > max_bytes:
                raise ExportTooLarge(too_large_message(period_label, max_bytes))
            got[key] = data

    if not jobs:
        return got, failed
    tasks = [asyncio.ensure_future(one(k, f)) for k, f in jobs]
    try:
        done, pending = await asyncio.wait(
            tasks, timeout=max(0.0, deadline - clock()),
            return_when=asyncio.FIRST_EXCEPTION)
        for t in done:
            if not t.cancelled() and t.exception() is not None:
                raise t.exception()
        if pending:
            raise ExportTooLarge(too_slow_message(period_label))
    finally:
        for t in tasks:
            if not t.done():
                t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    return got, failed

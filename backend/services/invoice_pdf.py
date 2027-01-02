"""Invoice PDF for the Postgres invoice shape.

Carries over what was good in the Mongo renderer — layout, German labels,
the EPC-QR — and adds what §11 UStG (AT) / §14 UStG (DE) require and the old
one omitted:

  · Leistungszeitpunkt / Leistungszeitraum, which was absent entirely from
    pro-issued invoices.
  · A VAT summary broken out PER RATE. The old renderer printed a single
    `USt ({invoice.vat_rate}%)` row, which silently understates or overstates
    tax on any invoice mixing 20% work with 10% material or a §13b line —
    and a mixed invoice showing one rate is defective.
  · The mandatory legal note for each non-standard treatment.
  · The §35a labour/material split, so a German private customer can claim
    the deduction.
  · Abschlag netting on a Schlussrechnung, so the amount actually due is the
    number the customer sees.
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from html import escape
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from typing import Any, Optional

from services import quote_model, tax_rules
from services.units import label_de
from services.epc_qr import build_epc_qr_png

logger = logging.getLogger(__name__)

TYPE_TITLES = {
    "standard": "Rechnung",
    "abschlag": "Abschlagsrechnung",
    "schluss": "Schlussrechnung",
    "storno": "Stornorechnung",
    "correction": "Korrekturrechnung",
}


CENT = Decimal("0.01")


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


def _eur(v: Any) -> str:
    """German formatting: 1.234,56 €"""
    return f"{_d(v):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(v: Any) -> str:
    """10.00 → "10", 5.50 → "5,5". A numeric(5,2) column formatted with :g
    printed "10.00%" with an English decimal point on a German invoice."""
    return f"{_d(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _qty(v: Any) -> str:
    """10 → "10", 2.5 → "2,50", 1250 → "1.250". With :g a numeric(12,3)
    column printed "10.000" — ten thousand to a German reader, for ten hours.
    Same format as the quote PDF, so the two documents read alike."""
    d = _d(v)
    # A third decimal only when there is one: 0,125 m³ must not print as
    # 0,13, and 2,5 h keeps the familiar "2,50".
    places = 3 if d != d.quantize(CENT) else 2
    s = f"{d:,.{places}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-3] if s.endswith(",00") else s


def _esc(v: Any) -> str:
    """Text for a reportlab Paragraph, which parses its input as markup: a
    customer called "<Nord> GmbH" vanished from the issued invoice, and a
    malformed tag made the PDF a permanent 500. Same rule as quote_pdf."""
    return escape(str(v if v is not None else ""))


def _position(line: dict, lines: list = ()) -> str:
    """Description, plus the line discount when it is not in the "Rabatt" row
    under the table (quote_model.bottom_discounts): the Netto column
    then prints the discounted amount, and without this note 10 × 60,00 € sat
    beside 510,00 € with nothing on the page explaining the difference."""
    text = line.get("description", "") or ""
    disc = _d(line.get("discount_pct"))
    if disc and id(line) not in quote_model.bottom_discounts(lines)["full"]:
        eur = quote_model.discount_eur(line, lines)
        text += f"\nabzgl. {_pct(disc)} % Rabatt" if eur is None else f"\nabzgl. {_eur(eur)} Rabatt"
    return text


def _position_cell(line: dict, style, lines: list = ()) -> Any:
    """The description as a wrapping Paragraph. A bare string in a reportlab
    Table never wraps, so a long position ran across the Menge and price
    columns. The discount note keeps its own line, in the muted size."""
    from reportlab.platypus import Paragraph
    text = _position(line, lines)
    head, _, note = text.partition("\n")
    html = _esc(head).replace("\n", "<br/>")
    if note:
        html += f"<br/><font size=7 color='#555555'>{_esc(note)}</font>"
    return Paragraph(html, style)


def totals_rows(invoice: dict, lines: list) -> list[list[str]]:
    """The rows under the position table, VAT broken out per rate.

    A pure function so it can be checked without rendering a PDF.

    The document discount is applied here exactly as issue() applies it —
    per line, each line's net and VAT rounded to the cent — so the per-rate
    rows add up to the totals printed beside them. Summing the undiscounted
    line amounts, which this did, printed "10 % on 100 = 10, 20 % on 600 =
    120" under a net of 630 and a gross of 747: VAT per rate is a mandatory
    invoice field (§ 11 UStG AT, § 14 Abs. 4 Nr. 8 UStG DE), and those
    figures contradicted the invoice's own total.
    """
    disc = _d(invoice.get("discount_pct"))
    keep = Decimal(1) - disc / Decimal(100)

    def _r(v: Decimal) -> Decimal:
        return v.quantize(CENT, rounding=ROUND_HALF_UP)

    by_rate: dict[Decimal, dict[str, Decimal]] = defaultdict(
        lambda: {"net": Decimal(0), "vat": Decimal(0)})
    subtotal = Decimal(0)
    for l in lines:
        b = by_rate[_d(l.get("vat_rate"))]
        subtotal += _d(l.get("net_amount"))
        b["net"] += _r(_d(l.get("net_amount")) * keep)
        b["vat"] += _r(_d(l.get("vat_amount")) * keep)

    net = _d(invoice.get("net_total"))
    cut = quote_model.bottom_discounts(lines)
    doc = bool(disc and disc < Decimal(100))
    rows: list[list[str]] = []
    if doc or cut["off"]:
        # The positions print the amounts before the discount; without these
        # two rows nothing explains the gap down to the net.
        rows.append(["Zwischensumme", _eur(subtotal + cut["off"])])
        # Signed: negative on an invoice, positive on its Storno.
        if cut["off"]:
            rows.append([f"Rabatt {_pct(cut['pct'])} %" if cut["pct"] else "Rabatt",
                         _eur(-cut["off"])])
        if doc:
            rows.append([f"Rabatt {_pct(disc)} %", _eur(net - subtotal)])
    rows.append(["Nettobetrag", _eur(net)])
    for rate in sorted(by_rate):
        b = by_rate[rate]
        # A 0% band still has to appear — it is what tells the reader which
        # positions carry no VAT and why.
        rows.append([f"zzgl. {_pct(rate)} % USt auf {_eur(b['net'])}", _eur(b["vat"])])
    rows.append(["Gesamtbetrag (brutto)", _eur(invoice.get("gross_total"))])
    return rows


def _date(v: Any) -> str:
    """2026-12-01 → 01.12.2026."""
    s = str(v or "")[:10]
    return f"{s[8:10]}.{s[5:7]}.{s[:4]}" if len(s) == 10 and s[4] == "-" else s


def _prior_list(v: Any) -> list:
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.strip():
        try:
            out = json.loads(v)
        except ValueError:
            return []
        return out if isinstance(out, list) else []
    return []


def deduction_rows(invoice: dict) -> list[list[str]]:
    """What a Schlussrechnung takes off, Abschlag by Abschlag.

    § 14 Abs. 5 UStG (DE) and UStR Rz 1525 (AT): the final invoice states the
    whole Entgelt and the whole tax, then deducts each Abschlag with its net
    and the tax on it. A single gross line "bisherige Abschlagszahlungen"
    restated all of the VAT and took none of it back, and gave the customer
    no invoice number to match against what they had paid.

    Ends with the remainder split the same way — net, VAT per rate, and the
    amount payable — so the tax still owed on this invoice is on the page.

    Invoices issued before the split was stored carry only the gross sum; for
    those the old single line is still printed rather than inventing a split.
    """
    prior = _d(invoice.get("prior_payments_gross"))
    if not prior:
        return []
    gross = _d(invoice.get("gross_total"))
    items = _prior_list(invoice.get("prior_abschlaege"))
    # The Storno of a Schlussrechnung carries the deductions negated: it
    # reverses them, so the same rows read as a reversal with a plus amount.
    verb = ("Rücknahme Abzug" if invoice.get("type") == "storno" else "abzüglich")
    rows: list[list[str]] = []
    if not items:
        rows.append([f"{verb} bisheriger Abschlagszahlungen", _eur(-prior)])
        rows.append(["Restbetrag", _eur(gross - prior)])
        return rows

    rest: dict[Decimal, dict[str, Decimal]] = defaultdict(
        lambda: {"net": Decimal(0), "vat": Decimal(0)})
    disc = _d(invoice.get("discount_pct"))
    keep = Decimal(1) - disc / Decimal(100)
    for l in invoice.get("lines") or []:
        b = rest[_d(l.get("vat_rate"))]
        b["net"] += (_d(l.get("net_amount")) * keep).quantize(CENT, rounding=ROUND_HALF_UP)
        b["vat"] += (_d(l.get("vat_amount")) * keep).quantize(CENT, rounding=ROUND_HALF_UP)

    for a in items:
        when = f" vom {_date(a.get('issue_date'))}" if a.get("issue_date") else ""
        rows.append([f"{verb} Abschlagsrechnung {a.get('invoice_number') or ''}{when}",
                     _eur(-_d(a.get("gross")))])
        for r in a.get("rates") or []:
            rate = _d(r.get("vat_rate"))
            # On one line with no amount in the right-hand column: the gross
            # above is what is deducted, this is what it consisted of.
            rows.append([f"darin netto {_eur(r.get('net'))} zzgl. "
                         f"{_pct(rate)} % USt {_eur(r.get('vat'))}", ""])
            b = rest[rate]
            b["net"] -= _d(r.get("net"))
            b["vat"] -= _d(r.get("vat"))

    rows.append(["Restbetrag netto", _eur(sum((b["net"] for b in rest.values()), Decimal(0)))])
    for rate in sorted(rest):
        b = rest[rate]
        rows.append([f"verbleibende {_pct(rate)} % USt auf {_eur(b['net'])}", _eur(b["vat"])])
    rows.append(["Restbetrag (zahlbar)", _eur(gross - prior)])
    return rows


def _snap(v: Any) -> dict:
    """Snapshots come back from asyncpg as jsonb text."""
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v.strip():
        try:
            return json.loads(v)
        except ValueError:
            return {}
    return {}


def render_invoice_pdf(invoice: dict, logo: Optional[bytes] = None) -> bytes:
    """The invoice as PDF bytes. `logo` is the business's logo file as
    stored (services.pdf_logo.load); when it is absent or unreadable the
    invoice is drawn without it."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate, Spacer,
                                    Table, TableStyle)

    pro = _snap(invoice.get("pro_snapshot"))
    cust = _snap(invoice.get("customer_snapshot"))
    lines = invoice.get("lines") or []
    number = invoice.get("invoice_number") or "ENTWURF"
    country = (invoice.get("invoice_country") or "AT").upper()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=15 * mm, bottomMargin=15 * mm,
        title=number, author=pro.get("business_name") or pro.get("name", ""),
    )
    styles = getSampleStyleSheet()
    # The quote PDF's embedded Liberation Sans: Helvetica has no glyphs for
    # Latin Extended, so a customer called Kovačević got black boxes in their
    # own name on the invoice. Same font, same fallback, as the Angebot.
    from services.quote_pdf import _fonts
    REG, BOLD, _ITAL = _fonts()
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=REG,
                          fontSize=9, leading=11)
    small = ParagraphStyle("small", parent=body, fontSize=7,
                           textColor=colors.HexColor("#666666"))
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName=BOLD, fontSize=20,
                        leading=23, spaceAfter=4)
    el: list[Any] = []

    # ── Logo (top right, when the business uploaded one) ────────────────
    from services import pdf_logo
    logo_img = pdf_logo.flowable(logo)
    if logo_img is not None:
        el.extend([logo_img, Spacer(1, 3 * mm)])

    # ── Sender line ────────────────────────────────────────────────────
    el.append(Paragraph(_esc(" · ".join(filter(None, [
        pro.get("business_name") or pro.get("name", ""),
        pro.get("business_address") or pro.get("address", ""),
        " ".join(filter(None, [pro.get("business_postal_code") or "",
                               pro.get("business_city") or ""])),
    ]))), small))
    el.append(Spacer(1, 9 * mm))

    # ── Recipient + meta ───────────────────────────────────────────────
    cust_block = "<br/>".join(_esc(x) for x in [
        cust.get("company_name") or cust.get("name", ""),
        cust.get("contact_person") or "",
        cust.get("address", ""),
        " ".join(filter(None, [cust.get("postal_code") or "", cust.get("city") or ""])),
        cust.get("country", ""),
    ] if x)

    meta = [f"<b>Rechnungs-Nr.:</b> {_esc(number)}"]
    if invoice.get("issue_date"):
        meta.append(f"<b>Rechnungsdatum:</b> {invoice['issue_date'].strftime('%d.%m.%Y')}")

    # Leistungszeitpunkt — mandatory, and missing from the old renderer.
    s, e = invoice.get("service_date_start"), invoice.get("service_date_end")
    if s and e and s != e:
        meta.append(f"<b>Leistungszeitraum:</b> {s.strftime('%d.%m.%Y')} – {e.strftime('%d.%m.%Y')}")
    elif s:
        meta.append(f"<b>Leistungsdatum:</b> {s.strftime('%d.%m.%Y')}")

    if invoice.get("due_date"):
        meta.append(f"<b>Fällig am:</b> {invoice['due_date'].strftime('%d.%m.%Y')}")
    # Wave E P02: the Skonto carried from the accepted quote (migration 088).
    from services.quote_model import invoice_skonto
    sk = invoice_skonto(invoice)
    if sk:
        meta.append(f"<b>Skonto:</b> {_pct(sk[0])} % bei Zahlung bis {sk[1].strftime('%d.%m.%Y')}")
    # Both when both are set: either satisfies § 14 Abs. 4 Nr. 2 UStG (DE),
    # and a customer's bookkeeper looks for whichever they expect.
    if pro.get("vat_id"):
        meta.append(f"<b>{'USt-IdNr.' if country == 'DE' else 'UID-Nr.'}:</b> {_esc(pro['vat_id'])}")
    if pro.get("tax_number"):
        meta.append(f"<b>Steuernummer:</b> {_esc(pro['tax_number'])}")
    if cust.get("vat_id"):
        meta.append(f"<b>UID Kunde:</b> {_esc(cust['vat_id'])}")

    t = Table([[Paragraph(cust_block, body), Paragraph("<br/>".join(meta), body)]],
              colWidths=[85 * mm, 85 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    el.extend([t, Spacer(1, 9 * mm)])

    el.append(Paragraph(
        f"<b>{TYPE_TITLES.get(invoice.get('type', 'standard'), 'Rechnung')} {_esc(number)}</b>", h1))
    el.append(Spacer(1, 5 * mm))

    # ── Positions ──────────────────────────────────────────────────────
    cell = ParagraphStyle("cell", parent=body, fontSize=8.5, leading=10.5)
    full = quote_model.bottom_discounts(lines)["full"]
    rows = [["Pos.", "Bezeichnung", "Menge", "Einheit", "Einzelpreis", "USt", "Netto"]]
    for i, l in enumerate(lines, 1):
        rows.append([
            str(i), _position_cell(l, cell, lines),
            _qty(l.get("qty")), label_de(l.get("unit")),
            _eur(l.get("unit_price")),
            f"{_pct(l.get('vat_rate'))} %",
            _eur(full.get(id(l), l.get("net_amount"))),
        ])
    tbl = Table(rows, colWidths=[11*mm, 66*mm, 16*mm, 15*mm, 24*mm, 13*mm, 25*mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), REG),
        ("FONTNAME", (0, 0), (-1, 0), BOLD),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8F1F5")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#999999")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    el.extend([tbl, Spacer(1, 4 * mm)])

    # ── Totals, with VAT broken out per rate ───────────────────────────
    trows = totals_rows(invoice, lines)
    gross_row = len(trows) - 1

    prior = _d(invoice.get("prior_payments_gross"))
    due = _d(invoice.get("gross_total"))
    if prior:
        trows.extend(deduction_rows(invoice))
        due = due - prior

    tt = Table(trows, colWidths=[85 * mm, 30 * mm])
    style = [
        ("FONTNAME", (0, 0), (-1, -1), REG),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.black),
        ("FONTNAME", (0, -1), (-1, -1), BOLD),
        ("TOPPADDING", (0, -1), (-1, -1), 4),
    ]
    if prior:
        style.append(("FONTNAME", (0, gross_row), (-1, gross_row), BOLD))
    tt.setStyle(TableStyle(style))
    wrap = Table([["", tt]], colWidths=[55 * mm, 115 * mm])
    wrap.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "RIGHT")]))
    el.extend([wrap, Spacer(1, 5 * mm)])

    # ── §35a split ─────────────────────────────────────────────────────
    # Printed only for a private recipient in Germany, the one reader who can
    # use it: § 35a EStG is a German income-tax deduction for households. It
    # needs an actual recipient — with no customer snapshot the country fell
    # back to the pro's own and the hint went onto invoices addressed to
    # nobody. Not on a Storno, which cancels a bill rather than documenting
    # work.
    #
    # Read from the frozen customer_snapshot rather than the live customer
    # row, so a historic invoice reprints exactly as the customer received it.
    ctx = tax_rules.TaxContext(
        supplier_country=(invoice.get("invoice_country") or "AT"),
        customer_country=(cust.get("country") or invoice.get("invoice_country") or "AT"),
        customer_is_business=(cust.get("type") == "business"),
    )
    split = tax_rules.split_35a(lines, invoice.get("discount_pct"))
    if (cust.get("name") or cust.get("company_name")) and invoice.get("type") != "storno" \
            and tax_rules.is_35a_eligible(ctx) and split["deductible_gross"]:
        # Gross, because the deduction is taken on the labour cost including
        # VAT; "other" positions sit with material, outside the claim.
        el.append(Paragraph(
            f"<b>Aufteilung der Leistung</b> — Arbeits-, Maschinen- und Fahrtkosten "
            f"inkl. USt: {_eur(split['deductible_gross'])} "
            f"(darin USt {_eur(split['deductible_vat'])}) · "
            f"Material und Sonstiges inkl. USt: {_eur(split['other_gross'])}", small))
        el.append(Paragraph(tax_rules.note_35a(), small))
        el.append(Spacer(1, 4 * mm))

    # ── Mandatory legal notes ──────────────────────────────────────────
    for note in (invoice.get("legal_notes") or []):
        el.append(Paragraph(f"<i>{_esc(note)}</i>", small))
    if invoice.get("legal_notes"):
        el.append(Spacer(1, 4 * mm))

    # Read from the frozen customer_snapshot, like the § 35a hint above, so a
    # reprint says what the customer was told. Not on a Storno: it cancels a
    # bill rather than documenting work.
    if invoice.get("type") != "storno":
        notice = tax_rules.retention_notice(
            country, (cust.get("type") == "business"))
        if notice:
            el.append(Paragraph(f"<i>{notice}</i>", small))
            el.append(Spacer(1, 4 * mm))

    if invoice.get("type") == "storno" and invoice.get("storno_reason"):
        el.append(Paragraph(f"<i>Stornogrund: {_esc(invoice['storno_reason'])}</i>", small))
        el.append(Spacer(1, 3 * mm))

    # ── Payment block + GiroCode ───────────────────────────────────────
    iban = pro.get("bank_iban")
    if iban and due > 0:
        pay = [
            f"<b>Bitte überweisen Sie {_eur(due)} auf folgendes Konto:</b>",
            f"Empfänger: {_esc(pro.get('bank_account_holder') or pro.get('business_name') or pro.get('name',''))}",
            f"IBAN: {_esc(iban)}",
        ]
        if pro.get("bank_bic"):
            pay.append(f"BIC: {_esc(pro['bank_bic'])}")
        if pro.get("bank_name"):
            pay.append(f"Bank: {_esc(pro['bank_name'])}")
        pay.append(f"Verwendungszweck: {_esc(number)}")

        qr_img = None
        try:
            png = build_epc_qr_png(
                name=pro.get("bank_account_holder") or pro.get("business_name") or "",
                iban=iban, bic=pro.get("bank_bic"),
                amount=float(due),          # the amount DUE, not the gross
                reference=number, scale=4)
            qr_img = Image(BytesIO(png), width=30 * mm, height=30 * mm)
        except ValueError as exc:
            logger.warning("EPC-QR skipped on %s: %s", number, exc)

        pt = Table([[Paragraph("<br/>".join(pay), body), qr_img or Paragraph("", body)]],
                   colWidths=[120 * mm, 35 * mm])
        pt.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FAFAF7")),
        ]))
        el.extend([pt, Spacer(1, 2 * mm)])
        if qr_img:
            el.append(Paragraph(
                "<i>QR-Code mit der Banking-App scannen — die Überweisung wird "
                "automatisch ausgefüllt.</i>", small))
        el.append(Spacer(1, 4 * mm))

    if invoice.get("note"):
        el.append(Paragraph(f"Anmerkung: {_esc(invoice['note'])}", small))
    # Company-register details as they stood at issue: read from the
    # snapshot, so a later change in Settings leaves this invoice alone.
    from services.company_register import register_line
    reg = register_line(pro, pro.get("invoice_country") or country)
    if reg:
        el.append(Spacer(1, 3 * mm))
        el.append(Paragraph(_esc(reg), small))
    if pro.get("invoice_footer"):
        el.append(Spacer(1, 3 * mm))
        el.append(Paragraph(f"<i>{_esc(pro['invoice_footer'])}</i>", small))

    doc.build(el)
    return buf.getvalue()

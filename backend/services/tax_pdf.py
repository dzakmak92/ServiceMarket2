"""Year-end (UStE-Vorbereitung) PDF — Austrian-compliant Einnahmen-Ausgaben-Rechnung."""
from html import escape
from io import BytesIO
from datetime import datetime
from typing import Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
)


def _fmt(v: float) -> str:
    return f"€{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def render_tax_year_pdf(*, year: int, pro_snapshot: dict, eur: dict,
                        outstanding: float, ust_by_quarter: dict,
                        mileage: dict, liability: Optional[dict],
                        country: str = "AT") -> bytes:
    """Builds a single multi-section PDF the pro hands to the accountant.

    Sections:
      1. Cover (pro details, year, scope note)
      2. Einnahmen-Ausgaben-Rechnung summary
      3. Quarterly USt-VA buckets
      4. Mileage book
      5. SVS + Einkommensteuer estimate

    Every argument is a dict returned verbatim by `repositories.tax` or
    `services.tax_at` — no translation layer. The previous signature took
    reshaped dicts built by hand in the route, and five of the keys it read
    did not exist in the shapes the route actually passed
    (`pending_brutto`, `net`, `vat`, `brutto`, `annual_profit_basis_eur`,
    `total_estimated_km`, `total_eur`). The endpoint raised KeyError on every
    request. Reading the producers' own key names is what stops that
    recurring: a rename now breaks the producer's tests, not only this file.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
        title=f"Steuer-Jahresbericht {year}",
        author=pro_snapshot.get("name", ""),
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=body, fontSize=7, textColor=colors.HexColor("#666"))
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=22, leading=24, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=14, leading=18, spaceBefore=8, spaceAfter=4)

    el: list = []
    el.append(Paragraph(f"Steuer-Jahresbericht {year}", h1))
    sub = " · ".join(filter(None, [
        pro_snapshot.get("business_name") or pro_snapshot.get("name", ""),
        pro_snapshot.get("city", ""),
        f"UID: {pro_snapshot['invoice_tax_id']}" if pro_snapshot.get("invoice_tax_id") else "",
    ]))
    # Escaped: a Paragraph parses markup, and a business name is user text.
    el.append(Paragraph(escape(sub), small))
    el.append(Spacer(1, 4 * mm))
    el.append(Paragraph(
        "<i>Vorbereitende Aufstellung für die Einnahmen-Ausgaben-Rechnung (§4 Abs. 3 EStG). "
        "Keine Steuerberatung — bitte mit Ihrer Steuerberatung abstimmen.</i>", small))
    el.append(Spacer(1, 8 * mm))

    # ── 1. EÜR summary ──
    # Cash-basis: income is what was PAID in the year, which is why the
    # receivables line sits beside it rather than inside it.
    el.append(Paragraph("1. Einnahmen-Ausgaben-Rechnung", h2))
    rev_rows = [
        ["Einnahmen netto (kassenwirksam)", _fmt(eur["income_net"])],
        ["Einnahmen brutto (kassenwirksam)", _fmt(eur["income_gross"])],
        ["Ausstehende Forderungen (brutto)", _fmt(outstanding)],
        ["Ausgaben netto (Betriebskosten)", _fmt(eur["expenses_net"])],
        ["Ergebnis (Gewinn/Verlust)", _fmt(eur["profit"])],
    ]
    t = Table(rev_rows, colWidths=[110 * mm, 50 * mm])
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
        ("ROWBACKGROUNDS", (0, 0), (-1, -2), [colors.HexColor("#FAFAF7"), colors.white]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    el.append(t)
    # Money still held on cancelled invoices. It is in the income above (it
    # was received) but its VAT has left the USt-VA with the Storno, so the
    # two sections disagree by exactly these amounts until the repayment is
    # booked. Said here rather than left for the accountant to find.
    credits = [c for c in (eur.get("open_credits") or []) if c.get("amount")]
    if credits:
        el.append(Spacer(1, 2 * mm))
        el.append(Paragraph(
            "<b>Offene Kundenguthaben:</b> " + escape("; ".join(
                f"{c.get('invoice_number') or ''} "
                f"({'Zahlung auf Stornorechnung' if c.get('kind') == 'payment_on_storno' else 'storniert'}) "
                f"{_fmt(c['amount'])}" for c in credits))
            + ". Diese Zahlungen sind oben als Einnahmen enthalten, die Umsatzsteuer "
              "wurde mit dem Storno zurückgenommen. Bitte die Rückzahlung erfassen.",
            small))
    el.append(Spacer(1, 6 * mm))

    # ── 2. USt-VA quarters ──
    de = (country or "AT").upper() == "DE"
    el.append(Paragraph("2. Umsatzsteuer-Voranmeldung (UStVA)" if de
                        else "2. Umsatzsteuer-Voranmeldung (USt-VA)", h2))
    # Netto, USt and Vorsteuer, then what is actually payable — the last
    # column is the one that gets transcribed onto the form, and computing it
    # from the other three in the reader's head is how it gets transcribed
    # wrong.
    q_rows = [["Quartal", "Umsatz netto", "USt", "Vorsteuer", "Zahllast"]]
    empty = {"output_net": 0, "output_vat": 0, "input_vat": 0, "payable": 0}
    year_net = year_vat = year_in = year_pay = 0.0
    for q in ("Q1", "Q2", "Q3", "Q4"):
        d = ust_by_quarter.get(q) or empty
        year_net += d["output_net"]
        year_vat += d["output_vat"]
        year_in += d["input_vat"]
        year_pay += d["payable"]
        q_rows.append([q, _fmt(d["output_net"]), _fmt(d["output_vat"]),
                       _fmt(d["input_vat"]), _fmt(d["payable"])])
    q_rows.append(["Jahressumme", _fmt(year_net), _fmt(year_vat),
                   _fmt(year_in), _fmt(year_pay)])
    qt = Table(q_rows, colWidths=[28 * mm, 38 * mm, 33 * mm, 33 * mm, 33 * mm])
    qt.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8F1F5")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCC")),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
    ]))
    el.append(qt)

    if pro_snapshot.get("is_kleinunternehmer"):
        el.append(Spacer(1, 3 * mm))
        el.append(Paragraph(
            "<i>Hinweis: Kleinunternehmer gemäß § 19 UStG — keine USt ausgewiesen.</i>" if de else
            "<i>Hinweis: Kleinunternehmer gemäß § 6 Abs. 1 Z. 27 UStG — keine USt ausgewiesen.</i>", small))

    el.append(Spacer(1, 6 * mm))

    # ── 3. Mileage ──
    el.append(Paragraph("3. Fahrtenbuch (Kilometergeld)", h2))
    if mileage["trip_count"]:
        el.append(Paragraph(
            f"{mileage['trip_count']} Fahrten · abgeleitet {mileage['implied_km']} km "
            f"zu {_fmt(mileage['km_rate_eur'])}/km · verrechnete Anfahrt "
            f"<b>{_fmt(mileage['total_net_eur'])}</b>", body))
        # The caveat travels with the number. An accountant handed a derived
        # figure that looks measured will file it as measured.
        el.append(Paragraph(mileage["caveat"], small))
    else:
        el.append(Paragraph(
            "Keine Fahrten erfasst — es gibt keine Anfahrts-Positionen auf "
            "angenommenen Angeboten zu abgeschlossenen Aufträgen.", small))

    el.append(Spacer(1, 6 * mm))

    # ── 4. SVS + ESt ──
    # Austrian only: SVS does not exist in Germany and the tariff is Austria's.
    if liability is None:
        el.append(Spacer(1, 8 * mm))
        el.append(Paragraph(
            f"Erstellt: {datetime.now().strftime('%d.%m.%Y %H:%M')} · ServiceMarket Tax Toolkit", small))
        doc.build(el)
        return buf.getvalue()
    svs, est = liability["svs"], liability["income_tax"]
    el.append(Paragraph("4. SVS-Beiträge (Schätzung)", h2))
    el.append(Paragraph(
        f"Basis: {_fmt(svs['basis_eur'])}"
        + (" (Mindestbeitragsgrundlage)" if svs["basis_floored"] else "")
        + (" (Höchstbeitragsgrundlage)" if svs["basis_capped"] else "")
        + f" · Pension: {_fmt(svs['pension_eur'])} · "
        f"Kranken: {_fmt(svs['health_eur'])} · "
        f"Selbständigenvorsorge: {_fmt(svs.get('vorsorge_eur', 0))} · "
        f"Unfall: {_fmt(svs['accident_eur'])} → "
        f"<b>{_fmt(svs['total_eur'])}/Jahr ({_fmt(svs['monthly_eur'])}/Monat)</b>", body))
    if liability.get("svs_expenses_excluded_eur"):
        el.append(Paragraph(
            f"Als Ausgabe gebuchte SVS-Beiträge ({_fmt(liability['svs_expenses_excluded_eur'])}) "
            "sind im Gewinn für diese Schätzung nicht abgezogen, damit SVS nicht "
            "doppelt zählt.", small))
    if liability.get("values_note"):
        # A year without confirmed values is computed with the latest
        # confirmed ones, and the dossier says which.
        el.append(Paragraph(liability["values_note"], small))

    el.append(Spacer(1, 4 * mm))
    el.append(Paragraph("5. Einkommensteuer (Schätzung)", h2))
    el.append(Paragraph(
        f"Steuerbarer Gewinn: {_fmt(est['taxable_profit_eur'])} · "
        f"Berechnete ESt: <b>{_fmt(est['estimated_tax_eur'])}</b> · "
        f"Effektivsteuersatz: {est['effective_rate_pct']}%", body))
    el.append(Spacer(1, 2 * mm))
    el.append(Paragraph(
        f"SVS und ESt zusammen: <b>{_fmt(liability['total_due_eur'])}</b> — "
        f"das sind {liability['set_aside_pct']} % des Gewinns, die zur Seite "
        f"gelegt werden sollten.", body))

    el.append(Spacer(1, 8 * mm))
    el.append(Paragraph(
        f"Erstellt: {datetime.now().strftime('%d.%m.%Y %H:%M')} · ServiceMarket Tax Toolkit", small))

    doc.build(el)
    return buf.getvalue()

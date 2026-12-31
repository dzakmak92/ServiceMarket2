"""Vertragsübersicht: a one-page PDF of a Wartungsvertrag (W3-DATA).

Built only from what the business entered on the contract: the service
(title and checklist), the interval, the visit time, the price per visit as
entered (the app treats it as net, like every price it stores; the price per
month when the contract is billed by month or quarter), billing,
start, end and the notice terms as typed. No legal text is added: where a
field is empty the overview says "nicht angegeben". The footer says that
this is an overview and not the contract terms.

`render(contract, customer, business)` is pure: dicts in, bytes out.
"""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from html import escape
from io import BytesIO
import re
import textwrap
import unicodedata
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.quote_pdf import ACCENT, INK, MUTED, RULE, _fonts

CADENCE_DE = {
    "weekly": "wöchentlich", "fortnightly": "alle zwei Wochen", "monthly": "monatlich",
    "quarterly": "vierteljährlich", "seasonal": "saisonal", "on_demand": "nach Bedarf",
    "yearly": "jährlich",
}
BILLING_DE = {"per_visit": "pro Termin", "monthly": "monatlich", "quarterly": "vierteljährlich"}
WEEKDAY_DE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
NOT_GIVEN = "nicht angegeben"
FOOTER = ("Diese Übersicht fasst die im Wartungsvertrag erfassten Angaben zusammen. "
          "Sie ist nicht der Vertrag und ersetzt keine Vertragsbedingungen.")


def _e(v: Any) -> str:
    return escape(str(v or ""))


def eur(v: Any) -> Optional[str]:
    if v is None or v == "":
        return None
    try:
        d = Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None
    return f"{d:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def day(v: Any) -> Optional[str]:
    if isinstance(v, datetime):
        v = v.date()
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    if isinstance(v, str) and v:
        try:
            return date.fromisoformat(v[:10]).strftime("%d.%m.%Y")
        except ValueError:
            return v
    return None


def interval(c: dict) -> str:
    cad = c.get("cadence")
    if cad == "every_n_months":
        n = c.get("interval_months")
        text = f"alle {n} Monate" if n else "alle n Monate"
    else:
        text = CADENCE_DE.get(cad or "", cad or NOT_GIVEN)
    wd = c.get("weekday")
    if isinstance(wd, int) and 0 <= wd <= 6 and cad in ("weekly", "fortnightly"):
        text += f", {WEEKDAY_DE[wd]}"
    return text


def visit_slot(c: dict) -> Optional[str]:
    t = c.get("visit_time")
    m = c.get("visit_minutes")
    parts = []
    if isinstance(t, time):
        parts.append(f"{t.strftime('%H:%M')} Uhr")
    elif isinstance(t, str) and t:
        parts.append(f"{t[:5]} Uhr")
    if m:
        parts.append(f"{int(m)} Minuten")
    return ", ".join(parts) or None


def checklist(c: dict) -> list[str]:
    raw = c.get("checklist") or []
    if isinstance(raw, str):
        import json
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = []
    out = []
    for it in raw if isinstance(raw, list) else []:
        if isinstance(it, str) and it.strip():
            out.append(it.strip())
        elif isinstance(it, dict):
            v = it.get("label") or it.get("text") or it.get("title")
            if v:
                out.append(str(v).strip())
    return out


def rows(c: dict) -> list[tuple[str, str]]:
    """The facts, in the order they are printed: (label, value)."""
    by_period = c.get("billing") in ("monthly", "quarterly")
    price = eur(c.get("price_per_month" if by_period else "price_per_visit"))
    return [
        ("Leistung", c.get("title") or NOT_GIVEN),
        ("Intervall", interval(c)),
        ("Termin", visit_slot(c) or NOT_GIVEN),
        ("Preis pro Monat" if by_period else "Preis pro Termin", f"{price} netto" if price else NOT_GIVEN),
        ("Abrechnung", BILLING_DE.get(c.get("billing") or "", c.get("billing") or NOT_GIVEN)),
        ("Beginn", day(c.get("starts_on")) or NOT_GIVEN),
        # Without an end date nothing is said about the term: the real contract
        # may have one that was never entered here.
        ("Ende", day(c.get("ends_on")) or "kein Enddatum erfasst"),
        ("Kündigung", (c.get("notice_terms") or "").strip() or NOT_GIVEN),
        ("Status", "aktiv" if c.get("active", True) else "beendet / pausiert"),
    ]


def _address_lines(name: Optional[str], *parts: Optional[str]) -> list[str]:
    street, postal, city = (parts + (None, None, None))[:3]
    place = " ".join(x for x in (postal, city) if x)
    return [x for x in (name, street, place) if x]


def render(contract: dict, customer: dict, business: dict) -> bytes:
    regular, bold, italic = _fonts()
    body = ParagraphStyle("b", fontName=regular, fontSize=10, leading=14, textColor=colors.HexColor(INK))
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=11, textColor=colors.HexColor(MUTED))
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=18, leading=22,
                        textColor=colors.HexColor(ACCENT), spaceAfter=2)
    label = ParagraphStyle("l", parent=body, fontName=bold)

    biz_name = business.get("business_name") or business.get("name") or ""
    biz_lines = _address_lines(biz_name, business.get("business_address"),
                               business.get("business_postal_code"), business.get("business_city"))
    if business.get("vat_id"):
        biz_lines.append(f"UID: {business['vat_id']}")
    cust_name = customer.get("company_name") or customer.get("name") or ""
    cust_lines = _address_lines(cust_name, customer.get("address"), customer.get("postal_code"),
                                customer.get("city"))
    if customer.get("company_name") and customer.get("name") and customer["name"] != cust_name:
        cust_lines.insert(1, f"z. H. {customer['name']}")

    buf = BytesIO()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(italic, 8)
        canvas.setFillColor(colors.HexColor(MUTED))
        for i, line in enumerate(textwrap.wrap(FOOTER, 105)[:2]):
            canvas.drawString(18 * mm, (12 - 3.5 * i) * mm, line)
        canvas.drawRightString(A4[0] - 18 * mm, 8.5 * mm, f"Seite {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=22 * mm,
                            title=f"Vertragsübersicht {contract.get('title') or ''}".strip(),
                            author=biz_name)
    el: list = []
    head = Table([[Paragraph("<br/>".join(_e(x) for x in biz_lines), small),
                   Paragraph("<br/>".join(_e(x) for x in cust_lines), body)]],
                 colWidths=[87 * mm, 87 * mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    el += [head, Spacer(1, 10 * mm), Paragraph("Vertragsübersicht", h1),
           Paragraph(_e(f"Wartungsvertrag: {contract.get('title') or ''}"), body),
           Spacer(1, 6 * mm)]

    data = [[Paragraph(_e(k), label), Paragraph(_e(v).replace("\n", "<br/>"), body)]
            for k, v in rows(contract)]
    t = Table(data, colWidths=[45 * mm, 129 * mm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor(RULE)),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    el.append(t)

    items = checklist(contract)
    if items:
        el += [Spacer(1, 6 * mm), Paragraph("Leistungsumfang je Termin (wie erfasst)", label),
               Spacer(1, 2 * mm)]
        el += [Paragraph("• " + _e(x), body) for x in items]

    el += [Spacer(1, 8 * mm),
           Paragraph(_e(f"Erstellt am {date.today().strftime('%d.%m.%Y')}"), small)]
    doc.build(el, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def filename(title: Optional[str]) -> str:
    """The download name: ASCII letters, digits and dashes only, because a
    header cannot carry letters outside Latin-1 ("Kovačević", "bakımı").
    Accents are folded (č -> c, ü -> u), anything else becomes a dash."""
    t = (title or "").replace("ß", "ss").replace("ı", "i")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-")[:60].strip("-")
    return f"vertragsuebersicht-{t or 'vertrag'}.pdf"

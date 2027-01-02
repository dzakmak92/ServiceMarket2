"""Quote (Angebot) PDF.

The customer-facing document the wedge depends on. It shares the invoice
renderer's layout so a customer who receives both sees one business, not two
tools, but the content differs in ways that matter legally and commercially:

  · An Angebot is not a Rechnung. It carries no invoice number, no
    Leistungszeitpunkt and no payment demand, because none of those exist yet
    — printing them would make a non-binding offer look like a due invoice.
  · Optional positions are shown and marked, with their value excluded from
    the total. A customer must be able to see what they are declining.
  · The assumptions block is printed in full. It is the difference between an
    estimate and a fixed-price trap when the substrate turns out to be
    rotten, and burying it would defeat the purpose of collecting it.
  · Validity is stated explicitly. §145 BGB / §862 ABGB bind an offer until
    it lapses, so an offer without a date stays open indefinitely.
"""
from __future__ import annotations

import json
import logging
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from services import kva_terms, quote_model, quote_titles, tax_rules
from services.units import label_de

logger = logging.getLogger(__name__)

TIER_LABELS = {"basic": "Basis", "standard": "Standard", "premium": "Premium"}
KIND_LABELS = {"labor": "Arbeit", "material": "Material",
               "travel": "Anfahrt", "other": "Sonstiges"}


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


def _eur(v: Any) -> str:
    """German formatting: 1.234,56 €"""
    return f"{_d(v):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _snap(v: Any) -> dict:
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v.strip():
        try:
            return json.loads(v)
        except ValueError:
            return {}
    return {}


def totals_rows(quote: dict, lines: list) -> list[list[Any]]:
    """The rows under the position table.

    A pure function so it can be checked without rendering a PDF and reading
    the bytes back.

    The document discount gets its own row. The positions above print the
    amount before it and "Nettobetrag" printed the amount after it, with
    nothing in between to explain the gap: on a 20 % quote the single line
    read 1.000,00 € and the net read 800,00 €. A legally binding offer whose
    own figures do not add up is not a rounding complaint — it is a document
    the customer is entitled to query and the pro cannot defend.

    Optional positions are excluded from the subtotal for the same reason
    they are excluded from the total: they are not part of the offer unless
    the customer selects them. So are alternatives not chosen and
    Bedarfspositionen (Wave E P02, quote_model.counts).

    The discounts of the lines that print at their full price are one row
    here (quote_model.bottom_discounts).

    A Pauschal quote calls its net "Pauschalpreis netto"; a Regie quote's
    total is an estimate and says so.
    """
    disc_pct = _d(quote.get("discount_pct"))
    net = _d(quote.get("net_total"))
    cut = quote_model.bottom_discounts(lines)
    mode = quote_model.mode_of(quote)
    rows: list[list[Any]] = []
    doc = bool(disc_pct and disc_pct < Decimal("100"))
    if doc or cut["off"]:
        subtotal = sum(
            (_d(l.get("net_amount")) for l in lines if quote_model.counts(l)),
            Decimal("0"))
        if not subtotal and doc:
            subtotal = (net / (Decimal("1") - disc_pct / Decimal("100"))
                        ).quantize(Decimal("0.01"))
        rows.append(["Zwischensumme", _eur(subtotal + cut["off"])])
        if cut["off"]:
            rows.append([f"Rabatt {_pct(cut['pct'])} %" if cut["pct"] else "Rabatt",
                         _eur(-cut["off"])])
        if doc:
            rows.append([f"Rabatt {_pct(disc_pct)} %",
                         "-" + _eur(subtotal - net)])
    rows.append(["Pauschalpreis netto" if mode == "pauschal" else "Nettobetrag", _eur(net)])
    if _d(quote.get("vat_total")):
        rows.append(["USt.", _eur(quote.get("vat_total"))])
    rows.append(["Gesamt (geschätzt)" if mode == "regie" else "Gesamtbetrag",
                 _eur(quote.get("gross_total"))])
    return rows


# ── Look ────────────────────────────────────────────────────────────────
#
# Helvetica, the PDF base font, only covers Western European letters, so a
# customer called Ilić or Kovačević got a black box in their own name on the
# first document they ever received from the pro. Liberation Sans (SIL OFL,
# metric-compatible with Arial) ships with the backend and covers all of
# Latin Extended. Hex colours are written in six digits: ReportLab reads
# "#666" as 0x000666, which is why every grey on the old Angebot was blue.
FONT_DIR = Path(__file__).resolve().parent.parent / "data" / "fonts"
ACCENT = "#1f5f70"        # petrol, the app's project colour
ACCENT_TINT = "#e8f1f3"
INK = "#1a2e3d"
MUTED = "#5c6f7d"
RULE = "#d5dee5"
ZEBRA = "#f6f8fa"

_FONTS_READY = False


def _fonts() -> tuple[str, str, str]:
    """Register the embedded font once; fall back to Helvetica if missing."""
    global _FONTS_READY
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if not _FONTS_READY:
        try:
            pdfmetrics.registerFont(TTFont("SM", str(FONT_DIR / "LiberationSans-Regular.ttf")))
            pdfmetrics.registerFont(TTFont("SM-Bold", str(FONT_DIR / "LiberationSans-Bold.ttf")))
            pdfmetrics.registerFont(TTFont("SM-Italic", str(FONT_DIR / "LiberationSans-Italic.ttf")))
            from reportlab.lib.fonts import addMapping
            addMapping("SM", 0, 0, "SM")
            addMapping("SM", 1, 0, "SM-Bold")
            addMapping("SM", 0, 1, "SM-Italic")
            addMapping("SM", 1, 1, "SM-Bold")
            _FONTS_READY = True
        except Exception:  # pragma: no cover - a missing file must not stop the PDF
            logger.exception("quote pdf: embedded font missing, using Helvetica")
            return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
    return "SM", "SM-Bold", "SM-Italic"


def _esc(v: Any) -> str:
    return escape(str(v or ""))


def _qty(v: Decimal) -> str:
    places = 3 if v != v.quantize(Decimal("0.01")) else 2
    s = f"{v:,.{places}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-3] if s.endswith(",00") else s


def _pct(v: Any) -> str:
    """20 -> "20", 5.5 -> "5,5". `:.0f` printed a 2,5 % discount as "2 %"
    and a 5,5 % rate as "6 %"."""
    return f"{_d(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _date(v: Any) -> str:
    return v.strftime("%d.%m.%Y") if v else ""


def _key(ln: dict) -> str:
    return str(ln.get("id") or id(ln))


def kleinunternehmer_note(country: str) -> str:
    """The Kleinunternehmer sentence for the business's country, as its
    invoices print it (tax_rules.legal_note)."""
    return tax_rules.legal_note("kleinunternehmer", country) or ""


def alt_note(ln: dict, lines: list, printed_no: dict) -> str:
    """'Alternativ zu Pos. 3 (statt Wandfliese 30×60)' for an alternative
    that is not chosen: it names the line of its group that is in the price."""
    chosen = next((l for l in lines if l.get("alt_group") == ln.get("alt_group")
                   and l.get("is_selected")), None)
    if not chosen:
        return "Alternativposition"
    no = printed_no.get(_key(chosen))
    desc = str(chosen.get("description") or "")[:60]
    return f"Alternativ zu Pos. {no} (statt {desc})" if no else f"Alternativ (statt {desc})"


def _initials(name: str) -> str:
    parts = [p for p in (name or "").replace("-", " ").split() if p[:1].isalpha()]
    return ("".join(p[0] for p in parts[:2]) or "SM").upper()


def render_quote_pdf(quote: dict, *, pro: dict, customer: dict,
                     portal_url: str | None = None, logo: bytes | None = None) -> bytes:
    """The Angebot as PDF bytes. `logo` is the business's logo file as
    stored (services.pdf_logo.load); it replaces the initials badge in the
    letterhead, and when it is absent or unreadable the badge stays."""
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)

    REG, BOLD, ITAL = _fonts()
    C = colors.HexColor
    pro = _snap(pro)
    customer = _snap(customer)
    lines = quote.get("lines") or []
    number = quote.get("quote_number") or "Entwurf"
    business = pro.get("business_name") or pro.get("name") or ""
    contact = pro.get("contact_person") or pro.get("name") or ""
    phone = pro.get("phone") or ""
    email = pro.get("email") or ""
    street = pro.get("business_address") or ""
    town = " ".join(filter(None, [pro.get("business_postal_code") or "",
                                  pro.get("business_city") or ""]))

    W, H = A4
    LM, RM = 20 * mm, 18 * mm
    TW = W - LM - RM
    from services import pdf_logo
    logo_fit = pdf_logo.prepare(logo)

    def st(name, **kw):
        base = dict(fontName=REG, fontSize=9.2, leading=12.4, textColor=C(INK))
        base.update(kw)
        return ParagraphStyle(name, **base)

    body = st("body")
    small = st("small", fontSize=7.6, leading=10, textColor=C(MUTED))
    label = st("label", fontName=BOLD, fontSize=7, leading=9, textColor=C(MUTED))
    title = st("title", fontName=BOLD, fontSize=19, leading=23)
    subject = st("subject", fontName=BOLD, fontSize=11, leading=14, textColor=C(ACCENT))
    cell = st("cell", fontSize=8.8, leading=11.4)
    cell_r = st("cell_r", fontSize=8.8, leading=11.4, alignment=2)
    cell_b = st("cell_b", fontName=BOLD, fontSize=8.8, leading=11.4, alignment=2)
    head = st("head", fontName=BOLD, fontSize=7.4, leading=9, textColor=C(ACCENT))
    head_r = st("head_r", fontName=BOLD, fontSize=7.4, leading=9, textColor=C(ACCENT), alignment=2)
    sect = st("sect", fontName=BOLD, fontSize=8.4, leading=11, textColor=C(ACCENT))

    # ── page furniture: drawn on every page ──────────────────────────────
    footer_cols = [
        [business, street, town],
        [x for x in [f"Tel. {phone}" if phone else "", email,
                     f"UID {pro['vat_id']}" if pro.get("vat_id") else
                     (f"St.-Nr. {pro['tax_number']}" if pro.get("tax_number") else "")] if x],
        [x for x in [pro.get("bank_name") or "",
                     f"IBAN {pro['bank_iban']}" if pro.get("bank_iban") else "",
                     f"BIC {pro['bank_bic']}" if pro.get("bank_bic") else ""] if x],
    ]

    class Paged(rl_canvas.Canvas):
        """Two passes, so the footer can say "Seite 1 von 2"."""
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for state in self._pages:
                self.__dict__.update(state)
                self._furniture(total)
                super().showPage()
            super().save()

        def _furniture(self, total):
            c = self
            # accent band and letterhead
            c.setFillColor(C(ACCENT))
            c.rect(0, H - 4 * mm, W, 4 * mm, stroke=0, fill=1)
            y = H - 19 * mm
            text_x = LM + 14 * mm
            drawn = False
            if logo_fit:
                # The logo in place of the initials badge, centred on the
                # two letterhead lines; the text moves right of it.
                reader, lw, lh = logo_fit
                try:
                    c.drawImage(reader, LM, y + 0.9 * mm - lh / 2, width=lw, height=lh,
                                preserveAspectRatio=True, mask=None)
                    text_x = LM + lw + 3 * mm
                    drawn = True
                except Exception:  # noqa: BLE001 — the badge stands in
                    drawn = False
            if not drawn:
                c.roundRect(LM, y - 3 * mm, 11 * mm, 11 * mm, 2.4 * mm, stroke=0, fill=1)
                c.setFillColor(colors.white)
                c.setFont(BOLD, 10.5)
                c.drawCentredString(LM + 5.5 * mm, y + 0.6 * mm, _initials(business))
            # Both lines stop short of "ANGEBOT" and the number on the right.
            room = W - RM - 35 * mm - text_x

            def fit(txt, font, size):
                while txt and c.stringWidth(txt, font, size) > room:
                    txt = txt[:-1]
                return txt

            c.setFillColor(C(INK))
            c.setFont(BOLD, 13)
            c.drawString(text_x, y + 2.6 * mm, fit(business[:60], BOLD, 13))
            c.setFillColor(C(MUTED))
            c.setFont(REG, 7.8)
            c.drawString(text_x, y - 1.6 * mm,
                         fit("  ·  ".join(x for x in [street, town, phone, email] if x)[:120], REG, 7.8))
            c.setFont(BOLD, 8)
            c.setFillColor(C(ACCENT))
            c.drawRightString(W - RM, y + 2.6 * mm, "ANGEBOT")
            c.setFont(REG, 7.8)
            c.setFillColor(C(MUTED))
            c.drawRightString(W - RM, y - 1.6 * mm, number)
            # footer
            fy = 16 * mm
            c.setStrokeColor(C(RULE))
            c.setLineWidth(0.6)
            c.line(LM, fy + 6 * mm, W - RM, fy + 6 * mm)
            colw = TW / 3
            c.setFont(REG, 6.9)
            c.setFillColor(C(MUTED))
            for i, col in enumerate(footer_cols):
                for j, txt in enumerate(col[:3]):
                    c.drawString(LM + i * colw, fy + 2.6 * mm - j * 3.2 * mm, str(txt)[:52])
            c.drawRightString(W - RM, fy - 6.6 * mm, f"Seite {self._pageNumber} von {total}")

    buf = BytesIO()
    doc = SimpleDocTemplate(
        # The frame pads its content by 6 pt; the margins absorb that so a
        # full-width table lines up with the letterhead instead of spilling.
        buf, pagesize=A4, leftMargin=LM - 6, rightMargin=RM - 6,
        topMargin=30 * mm, bottomMargin=30 * mm,
        title=f"Angebot {number}", author=business, subject=quote.get("title") or "",
    )
    el: list[Any] = []

    # ── address and facts ────────────────────────────────────────────────
    sender = " · ".join(x for x in [business, street, town] if x)
    is_business = customer.get("type") == "business" or bool(customer.get("company_name"))
    recip = [customer.get("company_name") or customer.get("name") or "",
             customer.get("contact_person") or "" if is_business else "",
             customer.get("address") or "",
             " ".join(filter(None, [customer.get("postal_code") or "", customer.get("city") or ""]))]
    addr = [Paragraph(f'<u>{_esc(sender)}</u>', st("snd", fontSize=6.6, leading=9, textColor=C(MUTED))),
            Spacer(1, 2.2 * mm),
            Paragraph("<br/>".join(_esc(x) for x in recip if x), st("rcp", fontSize=10, leading=13.5))]

    facts = [["Angebot Nr.", number]]
    if quote.get("created_at"):
        facts.append(["Datum", _date(quote["created_at"])])
    if quote.get("valid_until"):
        facts.append(["Gültig bis", _date(quote["valid_until"])])
    kva = kva_terms.clause(pro.get("invoice_country"), quote.get("kva_binding"),
                           bool(quote.get("subject_to_site_visit")))
    if quote.get("subject_to_site_visit"):
        facts.append(["Art", "Unverbindlich, vorbehaltlich Besichtigung"])
    elif kva:
        facts.append(["Art", kva["label"]])
    if quote.get("tier") and quote.get("tier") != "standard":
        facts.append(["Variante", TIER_LABELS.get(quote["tier"], quote["tier"])])
    if quote.get("version") and int(quote["version"]) > 1:
        facts.append(["Version", str(quote["version"])])
    if contact:
        facts.append(["Ansprechpartner", contact])
    if phone:
        facts.append(["Telefon", phone])
    fact_tbl = Table([[Paragraph(_esc(k), small), Paragraph(_esc(v), st("fv", fontSize=8.6, leading=11))]
                      for k, v in facts],
                     colWidths=[28 * mm, 42 * mm],
                     style=TableStyle([
                         ("BACKGROUND", (0, 0), (-1, -1), C(ACCENT_TINT)),
                         ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                         ("LEFTPADDING", (0, 0), (-1, -1), 7),
                         ("TOPPADDING", (0, 0), (-1, -1), 2.2),
                         ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
                         ("TOPPADDING", (0, 0), (-1, 0), 6),
                         ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
                     ]))
    el.append(Table([[addr, fact_tbl]], colWidths=[TW - 70 * mm, 70 * mm],
                    style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                      ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                      ("RIGHTPADDING", (0, 0), (-1, -1), 0)])))
    el.append(Spacer(1, 11 * mm))

    # ── title, greeting, intro ───────────────────────────────────────────
    el.append(Paragraph(f"Angebot {_esc(number)}", title))
    if quote.get("title"):
        el.append(Paragraph(_esc(quote["title"]), subject))
    el.append(Spacer(1, 5 * mm))
    if is_business:
        greet = "Sehr geehrte Damen und Herren,"
    else:
        greet = f"Guten Tag {_esc(customer.get('name'))}," if customer.get("name") else "Guten Tag,"
    el.append(Paragraph(greet, body))
    el.append(Spacer(1, 2 * mm))
    intro = quote.get("intro") or ("vielen Dank für Ihre Anfrage. Gerne bieten wir Ihnen die "
                                   "folgenden Leistungen zu den angeführten Preisen an.")
    el.append(Paragraph(_esc(intro).replace("\n", "<br/>"), body))
    el.append(Spacer(1, 6 * mm))

    # ── positions, grouped by kind ───────────────────────────────────────
    # A line whose discount is the one "Rabatt" row below prints, and is
    # added up, at its full price.
    full = quote_model.bottom_discounts(lines)["full"]

    def amount_of(ln) -> tuple[Decimal, Decimal]:
        qty = _d(ln.get("qty"))
        eff = qty * (Decimal("1") + _d(ln.get("waste_factor")))
        if id(ln) in full:
            return eff, full[id(ln)]
        amt = _d(ln.get("net_amount"))
        if not amt:
            amt = eff * _d(ln.get("unit_price"))
            amt -= amt * _d(ln.get("discount_pct")) / Decimal("100")
        return eff, amt

    # What is in the price, and the three kinds of line that are printed but
    # are not (Wave E P02): optional add-ons, alternatives not chosen,
    # Bedarfspositionen. quote_model.counts is the trigger's rule.
    mode = quote_model.mode_of(quote)
    order = ["labor", "material", "travel", "other"]
    main = [l for l in lines if quote_model.counts(l)]
    opts = [l for l in lines if quote_model.is_offered_option(l)]
    alts = [l for l in lines if l.get("alt_group") and not l.get("is_selected")]
    conts = [l for l in lines if l.get("contingent")]
    printed_no: dict[str, str] = {}
    kinds = [k for k in order if any((l.get("kind") or "other") == k for l in main)]
    kinds += sorted({(l.get("kind") or "other") for l in main} - set(order))

    widths = [10 * mm, TW - 10 * mm - 24 * mm - 25 * mm - 26 * mm, 24 * mm, 25 * mm, 26 * mm]
    rows: list[list[Any]] = [[Paragraph("POS.", head), Paragraph("LEISTUNG", head),
                              Paragraph("MENGE", head_r), Paragraph("EINZELPREIS", head_r),
                              Paragraph("GESAMT", head_r)]]
    style: list[Any] = [
        ("LINEBELOW", (0, 0), (-1, 0), 1, C(ACCENT)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.2),
        ("FONTNAME", (0, 0), (-1, -1), REG),
        ("FONTSIZE", (0, 0), (-1, -1), 8.8),
        ("TEXTCOLOR", (0, 0), (-1, -1), C(INK)),
    ]

    def desc_of(ln) -> str:
        d = f"<b>{_esc(ln.get('description'))}</b>"
        extra = []
        if ln.get("detail"):
            extra.append(_esc(ln["detail"]))
        waste = _d(ln.get("waste_factor"))
        # Verschnitt is stated, not folded silently into the quantity — the
        # customer is paying for it and can ask why.
        if waste:
            extra.append(f"inkl. {waste * 100:.0f} % Verschnitt")
        # The Gesamt column is after the line discount; without this note the
        # customer saw qty x price and a smaller total with no reason given.
        if _d(ln.get("discount_pct")) and id(ln) not in full:
            eur = quote_model.discount_eur(ln, lines)
            # A Pauschal quote shows no amounts per position.
            if eur is None:
                extra.append(f"abzgl. {_pct(ln['discount_pct'])} % Rabatt")
            elif mode != "pauschal":
                extra.append(f"abzgl. {_eur(eur)} Rabatt")
        # Regie (Wave E P02): a quantity marked as estimated, and material
        # billed by what is used.
        # Only an hour line is billed by the Stundennachweis
        # (quote_model.regie_invoice_lines); any other estimated quantity just
        # says that it is one.
        hourly = quote_model.is_hour_line(ln)
        if ln.get("estimated") or (mode == "regie" and hourly):
            extra.append("Menge geschätzt, Abrechnung nach Stundennachweis"
                         if hourly else "Menge geschätzt")
        elif mode == "regie" and (ln.get("kind") or "") == "material":
            extra.append("Abrechnung nach Verbrauch")
        if extra:
            d += f"<br/><font size=7.6 color='{MUTED}'>{' · '.join(extra)}</font>"
        return d

    def price_cells(ln, amt) -> list[Any]:
        # A Pauschal quote is a scope list and one price (calc_tool-14): the
        # positions say what is done, not what each costs.
        if mode == "pauschal":
            return ["", ""]
        return [Paragraph(_eur(ln.get("unit_price")), cell_r), Paragraph(_eur(amt), cell_r)]

    if mode == "pauschal":
        rows[0][3] = ""
        rows[0][4] = ""

    # A multi-trade quote prints by Titel (E23): one heading per Gewerk, OZ
    # numbers 1.1, 1.2, 2.1 and a subtotal per Titel, then a Zusammenstellung
    # of the Titel with the Arbeit / Material sums. Single-trade and
    # hand-written quotes keep the grouping by kind below.
    titled = quote_titles.group(main)
    if titled:
        widths[0] = 13 * mm
        widths[1] -= 3 * mm
    pos = 0
    multi = len(kinds) > 1 and not titled
    sub_label = st("sl", fontSize=8, leading=10, textColor=C(MUTED), alignment=2)
    for t in titled or []:
        rows.append([Paragraph(f"<b>{t['n']}</b>", sect),
                     Paragraph(_esc(t["label"]).upper(), sect), "", "", ""])
        r = len(rows) - 1
        style += [("SPAN", (1, r), (-1, r)), ("TOPPADDING", (0, r), (-1, r), 8),
                  ("BOTTOMPADDING", (0, r), (-1, r), 2)]
        sub = Decimal("0")
        for i, ln in enumerate(t["lines"], start=1):
            pos += 1
            eff, amt = amount_of(ln)
            sub += amt
            printed_no[_key(ln)] = quote_titles.oz(t["n"], i)
            rows.append([quote_titles.oz(t["n"], i), Paragraph(desc_of(ln), cell),
                         Paragraph(f"{_qty(eff)} {_esc(label_de(ln.get('unit')))}", cell_r),
                         *price_cells(ln, amt)])
            if pos % 2 == 0:
                style.append(("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), C(ZEBRA)))
        t["net"] = sub
        if mode == "pauschal":
            continue
        rows.append(["", Paragraph(f"Summe Titel {t['n']} {_esc(t['label'])}", sub_label),
                     "", "", Paragraph(_eur(sub), cell_b)])
        r = len(rows) - 1
        style += [("SPAN", (1, r), (3, r)), ("LINEABOVE", (1, r), (-1, r), 0.5, C(RULE))]
    for k in (kinds if not titled else []):
        group = [l for l in main if (l.get("kind") or "other") == k]
        if multi:
            rows.append(["", Paragraph(KIND_LABELS.get(k, k).upper(), sect), "", "", ""])
            style += [("SPAN", (1, len(rows) - 1), (-1, len(rows) - 1)),
                      ("TOPPADDING", (0, len(rows) - 1), (-1, len(rows) - 1), 8),
                      ("BOTTOMPADDING", (0, len(rows) - 1), (-1, len(rows) - 1), 2)]
        sub = Decimal("0")
        for ln in group:
            pos += 1
            eff, amt = amount_of(ln)
            sub += amt
            printed_no[_key(ln)] = str(pos)
            rows.append([str(pos), Paragraph(desc_of(ln), cell),
                         Paragraph(f"{_qty(eff)} {_esc(label_de(ln.get('unit')))}", cell_r),
                         *price_cells(ln, amt)])
            if pos % 2 == 0:
                style.append(("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), C(ZEBRA)))
        if multi and mode != "pauschal":
            rows.append(["", Paragraph(f"Summe {KIND_LABELS.get(k, k)}", sub_label),
                         "", "", Paragraph(_eur(sub), cell_b)])
            r = len(rows) - 1
            style += [("SPAN", (1, r), (3, r)), ("LINEABOVE", (1, r), (-1, r), 0.5, C(RULE))]
    el.append(Table(rows, colWidths=widths, repeatRows=1, style=TableStyle(style)))
    el.append(Spacer(1, 4 * mm))

    # ── Zusammenstellung (Titel quotes only) ─────────────────────────────
    #
    # The Titel subtotals once more, then what of it is Arbeit and Material
    # (the split a customer needs for § 35a EStG and asks about anyway). The
    # totals below are unchanged: they come from the stored quote figures.
    if titled and mode != "pauschal":
        srows: list[list[Any]] = [[Paragraph("ZUSAMMENSTELLUNG", head), "", ""]]
        sstyle: list[Any] = [("SPAN", (0, 0), (-1, 0)),
                             ("LINEBELOW", (0, 0), (-1, 0), 0.6, C(RULE)),
                             ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 4),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                             ("TOPPADDING", (0, 0), (-1, -1), 2.6),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6)]
        for t in titled:
            srows.append([Paragraph(f"Titel {t['n']}", cell), Paragraph(_esc(t["label"]), cell),
                          Paragraph(_eur(t["net"]), cell_r)])
        first_kind = len(srows)
        for k in kinds:
            amt = sum((amount_of(l)[1] for l in main if (l.get("kind") or "other") == k),
                      Decimal("0"))
            srows.append(["", Paragraph(f"davon {KIND_LABELS.get(k, k)}", sub_label),
                          Paragraph(_eur(amt), st("sv", fontSize=8, leading=10,
                                                  textColor=C(MUTED), alignment=2))])
        if len(srows) > first_kind:
            sstyle.append(("LINEABOVE", (0, first_kind), (-1, first_kind), 0.5, C(RULE)))
        el.append(KeepTogether([Table(srows, colWidths=[16 * mm, TW - 16 * mm - 30 * mm, 30 * mm],
                                      style=TableStyle(sstyle)),
                                Spacer(1, 4 * mm)]))

    # ── totals ───────────────────────────────────────────────────────────
    #
    # The document discount gets its own row (see totals_rows): a legally
    # binding offer whose own figures do not add up is a document the
    # customer is entitled to query and the pro cannot defend.
    rates = {_d(l.get("vat_rate")) for l in main if l.get("vat_rate") is not None}
    trows = totals_rows(quote, lines)
    shown = []
    for k, v in trows:
        if k == "USt." and len(rates) == 1:
            k = f"USt. {_pct(next(iter(rates)))} %"
        shown.append([Paragraph(k, st("tk", fontSize=9, leading=12, alignment=2, textColor=C(MUTED))),
                      Paragraph(v, st("tv", fontSize=9, leading=12, alignment=2))])
    shown[-1] = [Paragraph(trows[-1][0], st("gk", fontName=BOLD, fontSize=10.5, leading=13, alignment=2, textColor=colors.white)),
                 Paragraph(trows[-1][1], st("gv", fontName=BOLD, fontSize=12, leading=14, alignment=2, textColor=colors.white))]
    tot = Table(shown, colWidths=[46 * mm, 32 * mm], hAlign="RIGHT",
                style=TableStyle([
                    ("BACKGROUND", (0, -1), (-1, -1), C(ACCENT)),
                    ("LINEABOVE", (0, -2), (-1, -2), 0.5, C(RULE)) if len(shown) > 2 else ("LEFTPADDING", (0, 0), (0, 0), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4),
                    ("TOPPADDING", (0, -1), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]))
    # The Kleinunternehmer sentence of the business's own country, the one
    # its invoices carry (tax_rules.legal_note): § 6 Abs. 1 Z 27 UStG in
    # Austria, § 19 UStG in Germany. This printed the Austrian statute on
    # every German Kleinunternehmer's quote (Wave E critic).
    supplier = quote.get("invoice_country") or pro.get("invoice_country") or "AT"
    if quote.get("is_kleinunternehmer") or pro.get("is_kleinunternehmer"):
        el.append(KeepTogether([tot, Spacer(1, 1.5 * mm), Paragraph(
            _esc(kleinunternehmer_note(supplier)),
            st("ku", fontSize=7.6, leading=10, textColor=C(MUTED), alignment=2))]))
    else:
        el.append(tot)

    # Pauschal: what the one price is made of, for § 35a and because the
    # customer asks (calc_tool-14). The positions above carry no prices.
    if mode == "pauschal":
        split = quote_model.kind_split(
            [{**l, "net_amount": amount_of(l)[1]} for l in main])
        parts = [f"{KIND_LABELS.get(k, k)} {_eur(split[k])}" for k in order if split.get(k)]
        if parts:
            el.append(Spacer(1, 2 * mm))
            el.append(Paragraph(
                _esc("Im Pauschalpreis enthalten (netto, vor Rabatt): " + ", ".join(parts) + "."),
                st("psplit", fontSize=8, leading=10.5, textColor=C(MUTED), alignment=2)))

    # ── § 35a EStG (E26) ─────────────────────────────────────────────────
    # A German household deducts 20 % of the labour share from its income
    # tax; at the quote stage that is a reason to sign. Only on a German
    # business's quote to a German private customer, from the same lines the
    # invoice splits (tax_rules.quote_credit_35a / split_35a). Not on AT, not
    # to a business, not to nobody.
    # Not when the contract waits for a Förderzusage: § 35a Abs. 3 Satz 2
    # EStG excludes öffentlich geförderte Maßnahmen (buyer_vu-01).
    if tax_rules.show_35a_on_quote(supplier, customer) and not quote.get("subject_to_funding"):
        credit = tax_rules.quote_credit_35a(lines, quote.get("discount_pct"),
                                            classes=quote.get("classes_35a"))
        if credit["credit"] > 0:
            el.append(Spacer(1, 2.5 * mm))
            el.append(Paragraph(_esc(tax_rules.line_35a(credit)),
                                st("t35a", fontSize=8, leading=10.5, textColor=C(INK),
                                   alignment=2)))

    # ── optional positions ───────────────────────────────────────────────
    if opts:
        el.append(Spacer(1, 7 * mm))
        orows = [[Paragraph("OPTIONAL – NICHT IM GESAMTBETRAG ENTHALTEN", head), "", "", "", ""]]
        ostyle: list[Any] = [("SPAN", (0, 0), (-1, 0)), ("LINEBELOW", (0, 0), (-1, 0), 0.6, C(RULE)),
                             ("FONTNAME", (0, 0), (-1, -1), REG), ("FONTSIZE", (0, 0), (-1, -1), 8.8),
                             ("TEXTCOLOR", (0, 0), (-1, -1), C(MUTED)),
                             ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
        opt_sum = Decimal("0")
        for n, ln in enumerate(opts, start=1):
            eff, amt = amount_of(ln)
            opt_sum += amt
            orows.append([f"O{n}", Paragraph(desc_of(ln), cell),
                          Paragraph(f"{_qty(eff)} {_esc(label_de(ln.get('unit')))}", cell_r),
                          Paragraph(_eur(ln.get("unit_price")), cell_r),
                          Paragraph(_eur(amt), cell_r)])
        el.append(Table(orows, colWidths=widths, style=TableStyle(ostyle)))
        el.append(Paragraph(f"Auf Wunsch zusätzlich beauftragbar, zusammen {_eur(opt_sum)} netto.", small))

    def side_table(heading: str, prefix: str, items: list, note, gp) -> None:
        trs = [[Paragraph(heading, head), "", "", "", ""]]
        tst: list[Any] = [("SPAN", (0, 0), (-1, 0)), ("LINEBELOW", (0, 0), (-1, 0), 0.6, C(RULE)),
                          ("FONTNAME", (0, 0), (-1, -1), REG), ("FONTSIZE", (0, 0), (-1, -1), 8.8),
                          ("TEXTCOLOR", (0, 0), (-1, -1), C(MUTED)),
                          ("VALIGN", (0, 0), (-1, -1), "TOP"),
                          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
        for n, ln in enumerate(items, start=1):
            eff, amt = amount_of(ln)
            d = desc_of(ln) + f"<br/><font size=7.6 color='{MUTED}'>{_esc(note(ln))}</font>"
            trs.append([f"{prefix}{n}", Paragraph(d, cell),
                        Paragraph(f"{_qty(eff)} {_esc(label_de(ln.get('unit')))}", cell_r),
                        Paragraph(_eur(ln.get("unit_price")), cell_r),
                        Paragraph(gp(amt), cell_r)])
        el.append(Spacer(1, 7 * mm))
        el.append(Table(trs, colWidths=widths, style=TableStyle(tst)))

    # ── Alternativpositionen (calc_tool-05) ──────────────────────────────
    # Offered instead of a position above, priced in full, not in the total.
    if alts:
        side_table("ALTERNATIVPOSITIONEN – NICHT IM GESAMTBETRAG ENTHALTEN", "A", alts,
                   lambda ln: alt_note(ln, lines, printed_no), _eur)
        el.append(Paragraph("Statt der genannten Position beauftragbar; der Gesamtbetrag "
                            "ändert sich dann um die Differenz.", small))

    # ── Bedarfspositionen (calc_tool-06) ─────────────────────────────────
    # The unit price is binding; the work is done, and billed by the actual
    # quantity, only if it turns out to be needed. Never in the total.
    if conts:
        side_table("BEDARFSPOSITIONEN – NUR BEI BEDARF, NICHT IM GESAMTBETRAG ENTHALTEN", "B",
                   conts, lambda ln: "Ausführung nur nach Bedarf und Rücksprache",
                   lambda amt: "nur EP")
        el.append(Paragraph("Die Einheitspreise der Bedarfspositionen gelten verbindlich; "
                            "berechnet wird die tatsächlich ausgeführte Menge.", small))

    # ── Zahlungsplan (calc_tool-12) ──────────────────────────────────────
    plan = quote_model.plan_rows(quote) if quote.get("payment_plan") else []
    if plan:
        prow = [[Paragraph("ZAHLUNGSPLAN", head), "", ""]]
        for lbl, when, amt in plan:
            prow.append([Paragraph(_esc(lbl), cell), Paragraph(_esc(when), cell),
                         Paragraph(_eur(amt), cell_r)])
        el.append(Spacer(1, 6 * mm))
        el.append(KeepTogether([Table(
            prow, colWidths=[TW - 40 * mm - 30 * mm, 40 * mm, 30 * mm],
            style=TableStyle([("SPAN", (0, 0), (-1, 0)),
                              ("LINEBELOW", (0, 0), (-1, 0), 0.6, C(RULE)),
                              ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 4),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                              ("TOPPADDING", (0, 0), (-1, -1), 2.6),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6)])),
            Paragraph("Beträge brutto, bezogen auf den Gesamtbetrag.", small)]))

    # ── conditions and assumptions ───────────────────────────────────────
    el.append(Spacer(1, 8 * mm))
    cond = []
    # First, and in bold: to a consumer a Kostenvoranschlag is binding unless
    # the opposite is stated expressly (AT § 5 Abs. 2 KSchG). The pro chooses
    # per quote (migration 080); a site-visit template (migration 051) is
    # always unverbindlich. Wording and sources: services/kva_terms.py.
    if kva:
        cond.append(f"<b>{_esc(kva['label'])}:</b> {_esc(kva['text'])}")
    # The Förderklausel, in bold like the KVA clause: without it, signing is
    # a schädlicher Vorhabenbeginn for KfW 458 (buyer_vu-01).
    funding = quote_model.funding_clause(quote, supplier)
    if funding:
        cond.append(f"<b>Förderklausel:</b> {_esc(funding)}")
    if mode == "pauschal":
        cond.append(_esc(quote_model.PAUSCHAL_CLAUSE))
    elif mode == "regie":
        cond.append(_esc(quote_model.REGIE_CLAUSE))
    if quote.get("valid_until"):
        cond.append(f"Dieses Angebot gilt bis <b>{_date(quote['valid_until'])}</b>.")
    if quote.get("execution_period"):
        cond.append(f"Ausführungszeitraum: {_esc(str(quote['execution_period']).strip().rstrip('.'))}.")
    else:
        cond.append("Ausführung nach Terminvereinbarung.")
    days = pro.get("payment_terms_days") or 14
    # "ohne Abzug" unless the quote carries a Skonto (calc_tool-11).
    cond.append(_esc(quote_model.payment_sentence(quote, days)))
    left = [Paragraph("KONDITIONEN", label), Spacer(1, 1.6 * mm)]
    left += [Paragraph(f"• {c}", st("c", fontSize=8.4, leading=11.6)) for c in cond]
    right: list[Any] = []
    if quote.get("assumptions"):
        right = [Paragraph("ANNAHMEN UND VORBEHALTE", label), Spacer(1, 1.6 * mm)]
        right += [Paragraph(f"• {_esc(a.strip().lstrip('-•').strip())}", st("a", fontSize=8.4, leading=11.6))
                  for a in str(quote["assumptions"]).splitlines() if a.strip()]
    # Ausschlüsse (calc_tool-15): what the price does not include.
    if quote.get("exclusions"):
        if right:
            right.append(Spacer(1, 3 * mm))
        right += [Paragraph("NICHT IM ANGEBOT ENTHALTEN", label), Spacer(1, 1.6 * mm)]
        right += [Paragraph(f"• {_esc(a.strip().lstrip('-•').strip())}", st("x", fontSize=8.4, leading=11.6))
                  for a in str(quote["exclusions"]).splitlines() if a.strip()]
    el.append(Table([[left, right]], colWidths=[TW / 2, TW / 2],
                    style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                      ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                      ("RIGHTPADDING", (0, 0), (0, -1), 8)])))

    # ── acceptance ───────────────────────────────────────────────────────
    el.append(Spacer(1, 8 * mm))
    sign_lines = Table(
        [["", "", ""], [Paragraph("Ort, Datum", small), "", Paragraph("Unterschrift Auftraggeber", small)]],
        colWidths=[48 * mm, 6 * mm, 52 * mm], rowHeights=[12 * mm, None], hAlign="LEFT",
        style=TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.6, C(INK)),
                          ("LINEBELOW", (2, 0), (2, 0), 0.6, C(INK)),
                          ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    acc_text = [Paragraph("AUFTRAG ERTEILEN", st("al", fontName=BOLD, fontSize=8, leading=10, textColor=C(ACCENT))),
                Spacer(1, 1.5 * mm),
                Paragraph("Mit Ihrer Unterschrift beauftragen Sie die oben angeführten Leistungen "
                          "zu den genannten Preisen." + (" Oder nehmen Sie das Angebot direkt online an."
                                                          if portal_url else ""),
                          st("at", fontSize=8.4, leading=11.4)),
                Spacer(1, 2 * mm), sign_lines]
    if portal_url:
        qr = QrCodeWidget(portal_url)
        b = qr.getBounds()
        size = 24 * mm
        d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
        d.add(qr)
        qr_cell = [d, Paragraph("Online ansehen<br/>und annehmen",
                                st("qc", fontSize=7, leading=8.6, textColor=C(MUTED), alignment=1))]
        acc = Table([[acc_text, qr_cell]], colWidths=[TW - 36 * mm, 36 * mm])
    else:
        acc = Table([[acc_text]], colWidths=[TW])
    acc.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, C(RULE)),
                             ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("ALIGN", (-1, 0), (-1, 0), "CENTER"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 9),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                             ("TOPPADDING", (0, 0), (-1, -1), 8),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    closing = [Spacer(1, 7 * mm),
               Paragraph("Wir freuen uns auf Ihren Auftrag.", body),
               Spacer(1, 3 * mm),
               Paragraph("Mit freundlichen Grüßen", body),
               Spacer(1, 1.2 * mm),
               Paragraph(f"<b>{_esc(contact or business)}</b>", body)]
    if contact and business and contact != business:
        closing.append(Paragraph(_esc(business), small))
    # Company-register details, only when the business filled them in.
    from services.company_register import register_line
    reg = register_line(pro)
    if reg:
        closing += [Spacer(1, 3 * mm), Paragraph(_esc(reg), small)]
    if pro.get("invoice_footer"):
        closing += [Spacer(1, 3 * mm), Paragraph(_esc(pro["invoice_footer"]), small)]
    el.append(KeepTogether([acc] + closing))

    # ── Wave E P01 (calc_tool-03): Aufmaßblatt ───────────────────────────
    # The rooms a position's quantity was measured from, one table per
    # position, as an annex after the offer. Stored with the position's
    # snapshot (job_estimates.aufmass, migration 087); summed by
    # services/aufmass.py, the same arithmetic the calculator used.
    sheets = [s for s in (quote.get("aufmass_sheets") or []) if s.get("rows")]
    if sheets:
        from reportlab.platypus import PageBreak
        from services import aufmass as aufmass_mod

        def m(v, places=2) -> str:
            return f"{float(v):,.{places}f}".replace(",", "X").replace(".", ",").replace("X", ".")

        el.append(PageBreak())
        el.append(Paragraph("Aufmaßblatt", subject))
        el.append(Paragraph(f"Anlage zu Angebot {_esc(number)}", small))
        basis_label = {"boden": "Bodenfläche", "decke": "Deckenfläche",
                       "wand": "Wandfläche abzgl. Öffnungen", "umfang": "Umfang abzgl. Türen"}
        for sh in sheets:
            res = aufmass_mod.totals(sh, sh.get("trade"))
            head_txt = " · ".join(x for x in (sh.get("label"), sh.get("job_label")) if x)
            el.append(Spacer(1, 5 * mm))
            el.append(Paragraph(f"<b>{_esc(head_txt)}</b>", body))
            arows: list[list[Any]] = [[Paragraph(h, head) for h in
                                       ("RAUM", "L × B × H (m)", "BODEN m²", "UMFANG m",
                                        "WAND m²", "ABZUG m²")]]
            for raw, r in zip(sh.get("rows") or [], res["rows"]):
                dims = " × ".join(m(raw.get(k)) for k in ("l", "b", "h") if raw.get(k))
                if r["square"]:
                    dims = f"{m(raw.get('area'))} m² (quadratisch)" + (
                        f" × {m(raw.get('h'))}" if raw.get("h") else "")
                arows.append([Paragraph(_esc(raw.get("name") or "–"), cell), Paragraph(dims, cell),
                              Paragraph(m(r["floor"]), cell_r), Paragraph(m(r["perimeter"], 2), cell_r),
                              Paragraph(m(r["wall_gross"]), cell_r), Paragraph(m(r["deducted"]), cell_r)])
            arows.append([Paragraph("<b>Summe</b>", cell), "",
                          Paragraph(f"<b>{m(res['floor'])}</b>", cell_r),
                          Paragraph(f"<b>{m(res['perimeter'], 1)}</b>", cell_r),
                          Paragraph(f"<b>{m(res['wall_gross'])}</b>", cell_r),
                          Paragraph(f"<b>{m(res['deducted'])}</b>", cell_r)])
            el.append(Table(arows, colWidths=[38 * mm, TW - 38 * mm - 4 * 24 * mm] + [24 * mm] * 4,
                            repeatRows=1, style=TableStyle([
                                ("LINEBELOW", (0, 0), (-1, 0), 0.6, C(RULE)),
                                ("LINEABOVE", (0, -1), (-1, -1), 0.6, C(RULE)),
                                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 3)])))
            unit = "m" if res["unit"] == "lfm" else "m²"
            dec = 1 if res["unit"] == "lfm" else 2
            text = (f"Menge der Position: {basis_label.get(res['basis'], '')} "
                    f"{m(res['qty'], dec)} {unit}")
            if res["basis"] == "wand":
                text += (f" (Öffnungen über {m(res['threshold'])} m² abgezogen)"
                         if res["threshold"] else " (alle Öffnungen abgezogen)")
            if res["edge"] != res["perimeter"]:
                text += f" · Umfang abzgl. Türen {m(res['edge'], 1)} m"
            el.append(Paragraph(_esc(text), small))

    doc.build(el, canvasmaker=Paged)
    return buf.getvalue()


# ── loading what the PDF needs (the download route and the platform mail) ──

async def aufmass_sheets(quote_id: str) -> list[dict]:
    """Wave E P01: the Aufmaß of each position of this quote, from the
    position snapshots (migration 087), for the Aufmaßblatt annex. A database
    without the column yet prints no annex rather than no PDF."""
    from db import pg
    from services import estimator as _est
    try:
        rows = await pg.fetch(
            "select job_key, trade, position_label, aufmass from job_estimates "
            "where quote_id = $1 and aufmass is not null order by created_at, id", quote_id)
    except Exception:  # noqa: BLE001 — annex only
        return []
    out = []
    for r in rows:
        a = json.loads(r["aufmass"]) if isinstance(r["aufmass"], str) else (r["aufmass"] or {})
        job = _est.get_job(r["job_key"]) or {}
        out.append({**a, "trade": r["trade"], "label": r.get("position_label"),
                    "job_label": job.get("label_de") or r["job_key"]})
    return out


async def classes_35a(quote_id: str, lines: list) -> dict | None:
    """job_key -> § 35a class of this quote's lines, read with the answers of
    the estimates behind them: where an answer decides the class
    (`tax_35a_by_answer`, a lightning conductor on a new house) the key alone
    would promise a deduction nobody gets. None when no job of the quote has
    such a question, so every other quote counts as before. Two estimates of
    the same job with different answers: "none" wins, it can only understate."""
    from db import pg
    from services import estimate_links
    from services import estimator as _est
    jobs = {k: _est.get_job(k) or {} for k in {l.get("job_key") for l in lines or []} if k}
    if not any(j.get("tax_35a_by_answer") for j in jobs.values()):
        return None
    out = {k: estimate_links.tax_class(j) for k, j in jobs.items()}
    try:
        rows = await pg.fetch(
            "select job_key, answers from job_estimates where quote_id = $1", quote_id)
    except Exception:  # noqa: BLE001 — the line falls back to the job's class
        return out
    for r in rows:
        job = jobs.get(r["job_key"])
        if not job or not job.get("tax_35a_by_answer"):
            continue
        a = json.loads(r["answers"]) if isinstance(r["answers"], str) else (r["answers"] or {})
        if estimate_links.tax_class(job, a) == "none":
            out[r["job_key"]] = "none"
    return out


def file_name(quote: dict) -> str:
    return f"Angebot-{quote.get('quote_number') or str(quote.get('id') or '')[:8]}.pdf"


# The statuses whose quote the customer's page offers to accept: the PDF's
# QR code ("Online ansehen und annehmen") and the mailed quote's portal
# line (services/document_mail) use the same set.
PORTAL_STATUSES = ("sent", "viewed", "negotiating")


async def build_for_pro(pro_id: str, quote: dict, *, base_url: str) -> tuple[bytes, str]:
    """The Angebot PDF of one of this business's quotes (`quote` as
    repositories/quotes.get returns it) and its file name. Used by the
    download (GET /api/quotes/{id}/pdf) and by "Per E-Mail senden", so the
    customer gets the same document either way."""
    import asyncio

    from db import pg
    from services import pdf_logo

    pro = await pg.fetchrow("select * from pro_profiles where id = $1", pro_id)
    customer = await pg.fetchrow(
        "select * from customers where id = $1 and pro_id = $2",
        quote.get("customer_id"), pro_id) if quote.get("customer_id") else {}

    pro = dict(pro or {})
    # The letterhead needs a phone number and an e-mail address, which live on
    # the user, not on the business profile.
    owner = await pg.fetchrow("select name, email, phone from users where id = $1",
                              pro.get("user_id")) if pro.get("user_id") else None
    if owner:
        pro["contact_person"] = pro.get("contact_person") or owner.get("name")
        pro["phone"] = pro.get("phone") or owner.get("phone")
        pro["email"] = pro.get("email") or (str(owner["email"]) if owner.get("email") else None)

    # A QR code to the customer's page, but only once the quote is on it:
    # the portal lists sent quotes, so a draft's code would open a page that
    # does not show this offer.
    portal_url = None
    if quote.get("share_token") and quote.get("status") in PORTAL_STATUSES:
        portal_url = f"{base_url.rstrip('/')}/p/{quote['share_token']}"

    quote = dict(quote)
    quote["aufmass_sheets"] = await aufmass_sheets(str(quote["id"]))
    quote["classes_35a"] = await classes_35a(str(quote["id"]), quote.get("lines") or [])
    # The business's logo in the letterhead, when there is one; a missing or
    # unreadable file leaves the initials badge (pdf_logo never raises).
    logo = await pdf_logo.load(pro.get("logo_file_id"))
    # Drawn in a worker thread like the invoice: decoding a logo and laying
    # out the pages must not hold up the event loop for other requests.
    pdf = await asyncio.to_thread(render_quote_pdf, quote, pro=pro, customer=dict(customer or {}),
                                  portal_url=portal_url, logo=logo)
    return pdf, file_name(quote)

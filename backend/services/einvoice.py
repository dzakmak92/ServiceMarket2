"""Structured e-invoices from an issued invoice: XRechnung (UBL 2.1), EN 16931
CII (the XML inside ZUGFeRD 2 / Factur-X) and ebInterface 6.1 for Austria.

German B2B issuers above 800.000 € prior-year turnover must send e-invoices
from 2027 and everyone from 2028; Austrian public-sector customers take
ebInterface. The app produced PDFs only.

Everything comes from the frozen invoice: the stored lines and totals and the
seller/buyer snapshots taken at issue. Only contact details (e-mail, phone)
may come from the live rows, because XRechnung needs an electronic address
and old snapshots may not carry one; none of that is invoice content.

Built with the standard library alone. The structure follows the published
syntaxes and is checked by tests/test_einvoice.py (mandatory business terms
present, totals and VAT breakdown consistent), but it has NOT been run through
the official validators (KoSIT for XRechnung, the ebInterface XSD), which are
not installed here. The output says so; nothing here claims certification.
In review (2026-12-22), sample UBL and CII output — standard, Storno,
Schluss, Kleinunternehmer, reverse charge, export, AT and DE, plus every
issued invoice in the local test data — passed the UBL 2.1 and Factur-X
EN 16931 XSDs and the CEN EN 16931 schematron (both as shipped in the
factur-x package, run with Saxon outside this app). Not run: the XRechnung
CIUS rules (BR-DE-*) of the KoSIT validator, and any ebInterface XSD.

Decisions worth knowing:
  · The document discount is folded into each line's allowance, exactly as
    issue() applies it, so the lines sum to the stored net total.
  · VAT per category is the sum of the per-line amounts the invoice was
    issued with, so the XML and the PDF never disagree by a cent.
  · A Storno is a credit note (381, UBL CreditNote, ebInterface CreditMemo)
    with positive amounts and a reference to the invoice it cancels.
  · A Schlussrechnung carries the deducted Abschläge as the prepaid amount
    and references each one.
"""
from __future__ import annotations

import json
from collections import OrderedDict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional
from xml.etree import ElementTree as ET

from services import tax_rules
from services.units import uncefact_code

CENT = Decimal("0.01")

XRECHNUNG_CUSTOMIZATION = "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
PEPPOL_PROFILE = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
EN16931_GUIDELINE = "urn:cen.eu:en16931:2017"

NS_UBL_INV = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
NS_UBL_CN = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
NS_CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
NS_CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
NS_RSM = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
NS_RAM = "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
NS_UDT = "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"
NS_QDT = "urn:un:unece:uncefact:data:standard:QualifiedDataType:100"
NS_EBI = "http://www.ebinterface.at/schema/6p1/"

for _p, _u in (("ubl", NS_UBL_INV), ("ubl-cn", NS_UBL_CN), ("cac", NS_CAC), ("cbc", NS_CBC), ("rsm", NS_RSM), ("ram", NS_RAM),
               ("udt", NS_UDT), ("qdt", NS_QDT), ("eb", NS_EBI)):
    ET.register_namespace(_p, _u)

FORMATS = {
    "xrechnung": {"filename": "{n}_xrechnung.xml", "label": "XRechnung 3.0 (UBL 2.1)"},
    "cii": {"filename": "{n}_en16931_cii.xml", "label": "EN 16931 CII (ZUGFeRD 2 / Factur-X)"},
    "ebinterface": {"filename": "{n}_ebinterface.xml", "label": "ebInterface 6.1"},
}

# UNTDID 5305 VAT category per line treatment.
CATEGORY = {"standard": "S", "reduced": "S", "reduced_alt": "S", "zero": "Z",
            "kleinunternehmer": "E", "reverse_charge_13b": "AE", "intra_eu": "AE",
            "export": "G"}
EXEMPTION_CODE = {"AE": "VATEX-EU-AE", "G": "VATEX-EU-G"}

COUNTRY_NAMES = {"AT": "Österreich", "DE": "Deutschland", "CH": "Schweiz", "IT": "Italien",
                 "SI": "Slowenien", "HU": "Ungarn", "CZ": "Tschechien", "SK": "Slowakei"}


class MissingData(ValueError):
    """The invoice lacks a field the format requires."""

    def __init__(self, missing: list[str]):
        self.missing = missing
        super().__init__("Für diese E-Rechnung fehlen: " + ", ".join(missing) + ".")


def _skonto_note(inv: dict) -> str:
    """" Bei Zahlung bis … abzüglich 2 % Skonto." or "" (no Skonto: the note
    is exactly what it always was)."""
    from services.quote_model import invoice_skonto_sentence
    s = invoice_skonto_sentence(inv)
    return f" {s}" if s else ""


def _d(v: Any) -> Decimal:
    return Decimal(str(v if v is not None else 0))


def _r(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


def _amt(v: Decimal) -> str:
    return f"{_r(v):.2f}"


def _qty(v: Decimal) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s or "0"


def _rate(v: Decimal) -> str:
    return f"{v:.2f}"


def _snap(v: Any) -> dict:
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v.strip():
        try:
            out = json.loads(v)
            return out if isinstance(out, dict) else {}
        except ValueError:
            return {}
    return {}


def _list(v: Any) -> list:
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.strip():
        try:
            out = json.loads(v)
            return out if isinstance(out, list) else []
        except ValueError:
            return []
    return []


def _iso(v: Any) -> Optional[str]:
    if not v:
        return None
    if isinstance(v, date):
        return v.isoformat()
    return str(v)[:10]


def _val(*vals: Any) -> str:
    for v in vals:
        if v is not None and str(v).strip() and str(v) != "None":
            return str(v).strip()
    return ""


def model(inv: dict, *, contact: Optional[dict] = None) -> dict:
    """The invoice as EN 16931 business terms, independent of syntax.

    `contact` may carry live e-mail/phone for seller and buyer
    ({"seller_email", "seller_phone", "buyer_email"}), used only where the
    snapshot has none.
    """
    contact = contact or {}
    pro = _snap(inv.get("pro_snapshot"))
    cust = _snap(inv.get("customer_snapshot"))
    country = (inv.get("invoice_country") or "AT").upper()
    kind = inv.get("type") or "standard"
    credit = kind == "storno"
    sign = Decimal(-1) if credit else Decimal(1)
    # A Storno's lines are read with the original's discount: Stornos made
    # before 2026-12-22 carry the discounted totals but discount_pct 0.
    disc = inv.get("discount_pct")
    if credit and inv.get("storno_of_discount_pct") is not None:
        disc = inv["storno_of_discount_pct"]
    keep = Decimal(1) - _d(disc) / Decimal(100)

    lines = []
    breakdown: "OrderedDict[tuple, dict]" = OrderedDict()
    for i, l in enumerate(inv.get("lines") or [], 1):
        treatment = l.get("tax_treatment") or "standard"
        cat = CATEGORY.get(treatment, "S")
        rate = _d(l.get("vat_rate")) if cat in ("S",) else Decimal(0)
        qty = _d(l.get("qty"))
        price = _d(l.get("unit_price")) * sign
        net = _r(_d(l.get("net_amount")) * keep) * sign
        vat = _r(_d(l.get("vat_amount")) * keep) * sign
        allowance = _r(qty * price) - net
        lines.append({
            "id": str(i), "name": _val(l.get("description")) or "Position",
            "qty": qty, "unit": uncefact_code(l.get("unit")), "price": price,
            "allowance": allowance, "net": net, "category": cat, "rate": rate,
            "discount_pct": _d(l.get("discount_pct")),
        })
        key = (cat, rate)
        b = breakdown.setdefault(key, {"category": cat, "rate": rate, "base": Decimal(0),
                                       "tax": Decimal(0), "reason": None, "code": None})
        b["base"] += net
        b["tax"] += vat
        if cat not in ("S", "Z") and not b["reason"]:
            b["reason"] = tax_rules.legal_note(treatment, country) or {
                "E": "Steuerbefreit", "AE": "Reverse Charge", "G": "Ausfuhr"}.get(cat)
            b["code"] = EXEMPTION_CODE.get(cat)

    net_total = _d(inv.get("net_total")) * sign
    vat_total = _d(inv.get("vat_total")) * sign
    gross = _d(inv.get("gross_total")) * sign
    prepaid = _d(inv.get("prior_payments_gross")) if kind == "schluss" else Decimal(0)

    preceding = []
    if credit and inv.get("storno_of_number"):
        preceding.append({"number": inv["storno_of_number"],
                          "date": _iso(inv.get("storno_of_date"))})
    if kind == "schluss":
        for a in _list(inv.get("prior_abschlaege")):
            if a.get("invoice_number"):
                preceding.append({"number": a["invoice_number"],
                                  "date": _iso(a.get("issue_date"))})

    notes = list(inv.get("legal_notes") or [])
    if credit and inv.get("storno_reason"):
        notes.append(f"Stornogrund: {inv['storno_reason']}")
    if inv.get("note"):
        notes.append(str(inv["note"]))

    type_code = {"storno": "381", "abschlag": "326"}.get(kind, "380")
    number = inv.get("invoice_number") or ""
    return {
        "number": number,
        "kind": kind,
        "credit": credit,
        "type_code": type_code,
        "issue_date": _iso(inv.get("issue_date")),
        "due_date": _iso(inv.get("due_date")),
        # Wave E P02: the Skonto sentence, appended to the payment terms.
        "skonto_note": _skonto_note(inv),
        "service_start": _iso(inv.get("service_date_start")),
        "service_end": _iso(inv.get("service_date_end")) or _iso(inv.get("service_date_start")),
        "currency": inv.get("currency") or "EUR",
        "buyer_reference": _val(inv.get("job_number"), number),
        "notes": notes,
        "preceding": preceding,
        "seller": {
            "name": _val(pro.get("business_name"), pro.get("name")),
            "contact": _val(pro.get("name"), pro.get("contact_person"), pro.get("business_name")),
            "street": _val(pro.get("business_address"), pro.get("address")),
            "zip": _val(pro.get("business_postal_code"), pro.get("postal_code")),
            "city": _val(pro.get("business_city"), pro.get("city")),
            "country": country,
            "vat_id": _val(pro.get("vat_id")),
            "tax_number": _val(pro.get("tax_number")),
            "email": _val(pro.get("business_email"), pro.get("email"), contact.get("seller_email")),
            "phone": _val(pro.get("business_phone"), pro.get("phone"), contact.get("seller_phone")),
        },
        "buyer": {
            "name": _val(cust.get("company_name"), cust.get("name")),
            "contact": _val(cust.get("contact_person")),
            "street": _val(cust.get("address")),
            "zip": _val(cust.get("postal_code")),
            "city": _val(cust.get("city")),
            "country": _val(cust.get("country"), country).upper(),
            "vat_id": _val(cust.get("vat_id")),
            "email": _val(cust.get("email"), contact.get("buyer_email")),
        },
        "lines": lines,
        "breakdown": list(breakdown.values()),
        "totals": {"lines": sum((l["net"] for l in lines), Decimal(0)),
                   "net": net_total, "vat": vat_total, "gross": gross,
                   "prepaid": prepaid, "payable": gross - prepaid},
        "payment": {
            "iban": _val(pro.get("bank_iban")).replace(" ", ""),
            "bic": _val(pro.get("bank_bic")),
            "holder": _val(pro.get("bank_account_holder"), pro.get("business_name")),
            "terms_days": inv.get("payment_terms_days"),
        },
    }


def missing(m: dict, fmt: str) -> list[str]:
    """What the format needs and the invoice lacks, in words a pro can fix."""
    out = []
    s, b = m["seller"], m["buyer"]
    for key, label in (("name", "Firmenname"), ("street", "Straße des Betriebs"),
                       ("zip", "PLZ des Betriebs"), ("city", "Ort des Betriebs")):
        if not s[key]:
            out.append(label)
    if not (s["vat_id"] or s["tax_number"]):
        out.append("UID-Nr. oder Steuernummer des Betriebs")
    for key, label in (("name", "Name des Kunden"), ("zip", "PLZ des Kunden"),
                       ("city", "Ort des Kunden")):
        if not b[key]:
            out.append(label)
    if fmt == "xrechnung":
        if not s["email"]:
            out.append("E-Mail des Betriebs")
        if not s["phone"]:
            out.append("Telefonnummer des Betriebs")
        if not b["email"]:
            out.append("E-Mail-Adresse des Kunden (elektronische Adresse)")
    if any(x["category"] == "AE" for x in m["breakdown"]) and not b["vat_id"]:
        out.append("UID-Nr. des Kunden (Reverse Charge)")
    if not m["lines"]:
        out.append("Positionen")
    return out


# ── UBL 2.1 / XRechnung ─────────────────────────────────────────────────────
def _c(parent, tag, text=None, ns=NS_CBC, **attrs):
    el = ET.SubElement(parent, f"{{{ns}}}{tag}", {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _a(parent, tag):
    return ET.SubElement(parent, f"{{{NS_CAC}}}{tag}")


def _ubl_party(parent, p: dict, *, seller: bool):
    party = _a(parent, "Party")
    if p.get("email"):
        _c(party, "EndpointID", p["email"], schemeID="EM")
    pn = _a(party, "PartyName")
    _c(pn, "Name", p["name"])
    addr = _a(party, "PostalAddress")
    if p.get("street"):
        _c(addr, "StreetName", p["street"])
    _c(addr, "CityName", p["city"])
    _c(addr, "PostalZone", p["zip"])
    _c(_a(addr, "Country"), "IdentificationCode", p["country"])
    if p.get("vat_id"):
        ts = _a(party, "PartyTaxScheme")
        _c(ts, "CompanyID", p["vat_id"])
        _c(_a(ts, "TaxScheme"), "ID", "VAT")
    if seller and p.get("tax_number"):
        ts = _a(party, "PartyTaxScheme")
        _c(ts, "CompanyID", p["tax_number"])
        _c(_a(ts, "TaxScheme"), "ID", "FC")
    le = _a(party, "PartyLegalEntity")
    _c(le, "RegistrationName", p["name"])
    if seller:
        ct = _a(party, "Contact")
        _c(ct, "Name", p.get("contact") or p["name"])
        if p.get("phone"):
            _c(ct, "Telephone", p["phone"])
        if p.get("email"):
            _c(ct, "ElectronicMail", p["email"])


def _ubl_tax_category(parent, tag, cat, rate, reason=None, code=None):
    tc = _a(parent, tag)
    _c(tc, "ID", cat)
    _c(tc, "Percent", _rate(rate))
    if code:
        _c(tc, "TaxExemptionReasonCode", code)
    if reason:
        _c(tc, "TaxExemptionReason", reason)
    _c(_a(tc, "TaxScheme"), "ID", "VAT")


def xrechnung_ubl(m: dict) -> bytes:
    credit = m["credit"]
    root_ns = NS_UBL_CN if credit else NS_UBL_INV
    root = ET.Element(f"{{{root_ns}}}{'CreditNote' if credit else 'Invoice'}")
    cur = m["currency"]
    _c(root, "CustomizationID", XRECHNUNG_CUSTOMIZATION)
    _c(root, "ProfileID", PEPPOL_PROFILE)
    _c(root, "ID", m["number"])
    _c(root, "IssueDate", m["issue_date"])
    if m["due_date"] and not credit:
        _c(root, "DueDate", m["due_date"])
    _c(root, "CreditNoteTypeCode" if credit else "InvoiceTypeCode", m["type_code"])
    for n in m["notes"]:
        _c(root, "Note", n)
    _c(root, "DocumentCurrencyCode", cur)
    _c(root, "BuyerReference", m["buyer_reference"])
    if m["service_start"]:
        ip = _a(root, "InvoicePeriod")
        _c(ip, "StartDate", m["service_start"])
        _c(ip, "EndDate", m["service_end"])
    for p in m["preceding"]:
        br = _a(_a(root, "BillingReference"), "InvoiceDocumentReference")
        _c(br, "ID", p["number"])
        if p.get("date"):
            _c(br, "IssueDate", p["date"])
    _ubl_party(_a(root, "AccountingSupplierParty"), m["seller"], seller=True)
    _ubl_party(_a(root, "AccountingCustomerParty"), m["buyer"], seller=False)
    pay = m["payment"]
    pm = _a(root, "PaymentMeans")
    if pay["iban"]:
        _c(pm, "PaymentMeansCode", "58")
        _c(pm, "PaymentID", m["number"])
        acct = _a(pm, "PayeeFinancialAccount")
        _c(acct, "ID", pay["iban"])
        if pay["holder"]:
            _c(acct, "Name", pay["holder"])
        if pay["bic"]:
            _c(_a(acct, "FinancialInstitutionBranch"), "ID", pay["bic"])
    else:
        _c(pm, "PaymentMeansCode", "1")
    if not credit:
        terms = _a(root, "PaymentTerms")
        _c(terms, "Note", (f"Zahlbar bis {m['due_date']} ohne Abzug." if m["due_date"]
           else "Zahlbar sofort ohne Abzug.") + m.get("skonto_note", ""))
    t = m["totals"]
    tt = _a(root, "TaxTotal")
    _c(tt, "TaxAmount", _amt(t["vat"]), currencyID=cur)
    for b in m["breakdown"]:
        st = _a(tt, "TaxSubtotal")
        _c(st, "TaxableAmount", _amt(b["base"]), currencyID=cur)
        _c(st, "TaxAmount", _amt(b["tax"]), currencyID=cur)
        _ubl_tax_category(st, "TaxCategory", b["category"], b["rate"], b["reason"], b["code"])
    lm = _a(root, "LegalMonetaryTotal")
    _c(lm, "LineExtensionAmount", _amt(t["lines"]), currencyID=cur)
    _c(lm, "TaxExclusiveAmount", _amt(t["net"]), currencyID=cur)
    _c(lm, "TaxInclusiveAmount", _amt(t["gross"]), currencyID=cur)
    if t["prepaid"]:
        _c(lm, "PrepaidAmount", _amt(t["prepaid"]), currencyID=cur)
    _c(lm, "PayableAmount", _amt(t["payable"]), currencyID=cur)
    for l in m["lines"]:
        ln = _a(root, "CreditNoteLine" if credit else "InvoiceLine")
        _c(ln, "ID", l["id"])
        _c(ln, "CreditedQuantity" if credit else "InvoicedQuantity", _qty(l["qty"]),
           unitCode=l["unit"])
        _c(ln, "LineExtensionAmount", _amt(l["net"]), currencyID=cur)
        if l["allowance"]:
            ac = _a(ln, "AllowanceCharge")
            _c(ac, "ChargeIndicator", "false")
            _c(ac, "AllowanceChargeReason", "Rabatt")
            _c(ac, "Amount", _amt(l["allowance"]), currencyID=cur)
        item = _a(ln, "Item")
        _c(item, "Name", l["name"][:300])
        _ubl_tax_category(item, "ClassifiedTaxCategory", l["category"], l["rate"])
        price = _a(ln, "Price")
        _c(price, "PriceAmount", f"{l['price']:.4f}".rstrip("0").rstrip(".") or "0",
           currencyID=cur)
    return _serialise(root)


# ── UN/CEFACT CII, EN 16931 profile (ZUGFeRD 2 / Factur-X) ───────────────────
def _r_(parent, tag, text=None, ns=NS_RAM, **attrs):
    el = ET.SubElement(parent, f"{{{ns}}}{tag}", {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _cii_date(parent, tag, iso):
    d = _r_(parent, tag)
    _r_(d, "DateTimeString", iso.replace("-", ""), ns=NS_UDT, format="102")


def _cii_party(parent, tag, p: dict, *, seller: bool):
    party = _r_(parent, tag)
    _r_(party, "Name", p["name"])
    if seller:
        ct = _r_(party, "DefinedTradeContact")
        _r_(ct, "PersonName", p.get("contact") or p["name"])
        if p.get("phone"):
            _r_(_r_(ct, "TelephoneUniversalCommunication"), "CompleteNumber", p["phone"])
        if p.get("email"):
            _r_(_r_(ct, "EmailURIUniversalCommunication"), "URIID", p["email"])
    addr = _r_(party, "PostalTradeAddress")
    _r_(addr, "PostcodeCode", p["zip"])
    if p.get("street"):
        _r_(addr, "LineOne", p["street"])
    _r_(addr, "CityName", p["city"])
    _r_(addr, "CountryID", p["country"])
    if p.get("email"):
        _r_(_r_(party, "URIUniversalCommunication"), "URIID", p["email"], schemeID="EM")
    if p.get("vat_id"):
        _r_(_r_(party, "SpecifiedTaxRegistration"), "ID", p["vat_id"], schemeID="VA")
    if seller and p.get("tax_number"):
        _r_(_r_(party, "SpecifiedTaxRegistration"), "ID", p["tax_number"], schemeID="FC")


def cii(m: dict) -> bytes:
    root = ET.Element(f"{{{NS_RSM}}}CrossIndustryInvoice")
    ctx = ET.SubElement(root, f"{{{NS_RSM}}}ExchangedDocumentContext")
    _r_(_r_(ctx, "GuidelineSpecifiedDocumentContextParameter"), "ID", EN16931_GUIDELINE)
    doc = ET.SubElement(root, f"{{{NS_RSM}}}ExchangedDocument")
    _r_(doc, "ID", m["number"])
    _r_(doc, "TypeCode", m["type_code"])
    _cii_date(doc, "IssueDateTime", m["issue_date"])
    for n in m["notes"]:
        _r_(_r_(doc, "IncludedNote"), "Content", n)

    tx = ET.SubElement(root, f"{{{NS_RSM}}}SupplyChainTradeTransaction")
    cur = m["currency"]
    for l in m["lines"]:
        li = _r_(tx, "IncludedSupplyChainTradeLineItem")
        _r_(_r_(li, "AssociatedDocumentLineDocument"), "LineID", l["id"])
        _r_(_r_(li, "SpecifiedTradeProduct"), "Name", l["name"][:300])
        agr = _r_(li, "SpecifiedLineTradeAgreement")
        _r_(_r_(agr, "NetPriceProductTradePrice"), "ChargeAmount",
            f"{l['price']:.4f}".rstrip("0").rstrip(".") or "0")
        _r_(_r_(li, "SpecifiedLineTradeDelivery"), "BilledQuantity", _qty(l["qty"]),
            unitCode=l["unit"])
        st = _r_(li, "SpecifiedLineTradeSettlement")
        tax = _r_(st, "ApplicableTradeTax")
        _r_(tax, "TypeCode", "VAT")
        _r_(tax, "CategoryCode", l["category"])
        _r_(tax, "RateApplicablePercent", _rate(l["rate"]))
        if l["allowance"]:
            ac = _r_(st, "SpecifiedTradeAllowanceCharge")
            _r_(_r_(ac, "ChargeIndicator"), "Indicator", "false", ns=NS_UDT)
            _r_(ac, "ActualAmount", _amt(l["allowance"]))
            _r_(ac, "Reason", "Rabatt")
        _r_(_r_(st, "SpecifiedTradeSettlementLineMonetarySummation"), "LineTotalAmount",
            _amt(l["net"]))

    agr = _r_(tx, "ApplicableHeaderTradeAgreement")
    _r_(agr, "BuyerReference", m["buyer_reference"])
    _cii_party(agr, "SellerTradeParty", m["seller"], seller=True)
    _cii_party(agr, "BuyerTradeParty", m["buyer"], seller=False)

    dl = _r_(tx, "ApplicableHeaderTradeDelivery")
    if m["service_start"]:
        _cii_date(_r_(dl, "ActualDeliverySupplyChainEvent"), "OccurrenceDateTime",
                  m["service_end"] or m["service_start"])

    st = _r_(tx, "ApplicableHeaderTradeSettlement")
    _r_(st, "PaymentReference", m["number"])
    _r_(st, "InvoiceCurrencyCode", cur)
    pay = m["payment"]
    pm = _r_(st, "SpecifiedTradeSettlementPaymentMeans")
    if pay["iban"]:
        _r_(pm, "TypeCode", "58")
        acct = _r_(pm, "PayeePartyCreditorFinancialAccount")
        _r_(acct, "IBANID", pay["iban"])
        if pay["holder"]:
            _r_(acct, "AccountName", pay["holder"])
        if pay["bic"]:
            _r_(_r_(pm, "PayeeSpecifiedCreditorFinancialInstitution"), "BICID", pay["bic"])
    else:
        _r_(pm, "TypeCode", "1")
    for b in m["breakdown"]:
        tax = _r_(st, "ApplicableTradeTax")
        _r_(tax, "CalculatedAmount", _amt(b["tax"]))
        _r_(tax, "TypeCode", "VAT")
        if b["reason"]:
            _r_(tax, "ExemptionReason", b["reason"])
        _r_(tax, "BasisAmount", _amt(b["base"]))
        _r_(tax, "CategoryCode", b["category"])
        if b["code"]:
            _r_(tax, "ExemptionReasonCode", b["code"])
        _r_(tax, "RateApplicablePercent", _rate(b["rate"]))
    if m["service_start"]:
        bp = _r_(st, "BillingSpecifiedPeriod")
        _cii_date(bp, "StartDateTime", m["service_start"])
        _cii_date(bp, "EndDateTime", m["service_end"])
    if not m["credit"]:
        terms = _r_(st, "SpecifiedTradePaymentTerms")
        _r_(terms, "Description", (f"Zahlbar bis {m['due_date']} ohne Abzug."
            if m["due_date"] else "Zahlbar sofort ohne Abzug.") + m.get("skonto_note", ""))
        if m["due_date"]:
            _cii_date(terms, "DueDateDateTime", m["due_date"])
    t = m["totals"]
    ms = _r_(st, "SpecifiedTradeSettlementHeaderMonetarySummation")
    _r_(ms, "LineTotalAmount", _amt(t["lines"]))
    _r_(ms, "TaxBasisTotalAmount", _amt(t["net"]))
    _r_(ms, "TaxTotalAmount", _amt(t["vat"]), currencyID=cur)
    _r_(ms, "GrandTotalAmount", _amt(t["gross"]))
    if t["prepaid"]:
        _r_(ms, "TotalPrepaidAmount", _amt(t["prepaid"]))
    _r_(ms, "DuePayableAmount", _amt(t["payable"]))
    for p in m["preceding"]:
        ref = _r_(st, "InvoiceReferencedDocument")
        _r_(ref, "IssuerAssignedID", p["number"])
        if p.get("date"):
            fmt = _r_(ref, "FormattedIssueDateTime")
            _r_(fmt, "DateTimeString", p["date"].replace("-", ""), ns=NS_QDT, format="102")
    return _serialise(root)


# ── ebInterface 6.1 (Austria) ───────────────────────────────────────────────
def _e(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, f"{{{NS_EBI}}}{tag}", {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _ebi_address(parent, p: dict):
    a = _e(parent, "Address")
    _e(a, "Name", p["name"])
    _e(a, "Street", p.get("street") or "-")
    _e(a, "Town", p["city"])
    _e(a, "ZIP", p["zip"])
    _e(a, "Country", COUNTRY_NAMES.get(p["country"], p["country"]), CountryCode=p["country"])
    if p.get("phone"):
        _e(a, "Phone", p["phone"])
    if p.get("email"):
        _e(a, "Email", p["email"])


def ebinterface(m: dict) -> bytes:
    doc_type = {"storno": "CreditMemo", "abschlag": "InvoiceForAdvancePayment",
                "schluss": "FinalSettlement"}.get(m["kind"], "Invoice")
    root = ET.Element(f"{{{NS_EBI}}}Invoice", {
        "GeneratingSystem": "ServiceMarket", "DocumentType": doc_type,
        "InvoiceCurrency": m["currency"], "Language": "ger"})
    _e(root, "InvoiceNumber", m["number"])
    _e(root, "InvoiceDate", m["issue_date"])
    if m["credit"] and m["preceding"]:
        c = _e(root, "CancelledOriginalDocument")
        _e(c, "InvoiceNumber", m["preceding"][0]["number"])
        if m["preceding"][0].get("date"):
            _e(c, "InvoiceDate", m["preceding"][0]["date"])
        _e(c, "DocumentType", "Invoice")
    elif m["preceding"]:
        for p in m["preceding"]:
            rd = _e(root, "RelatedDocument")
            _e(rd, "InvoiceNumber", p["number"])
            if p.get("date"):
                _e(rd, "InvoiceDate", p["date"])
            _e(rd, "DocumentType", "InvoiceForAdvancePayment")
    if m["service_start"]:
        dlv = _e(root, "Delivery")
        if m["service_end"] and m["service_end"] != m["service_start"]:
            per = _e(dlv, "Period")
            _e(per, "FromDate", m["service_start"])
            _e(per, "ToDate", m["service_end"])
        else:
            _e(dlv, "Date", m["service_start"])
    biller = _e(root, "Biller")
    _e(biller, "VATIdentificationNumber", m["seller"]["vat_id"] or "00000000")
    _ebi_address(biller, m["seller"])
    rec = _e(root, "InvoiceRecipient")
    # The schema requires the element; "00000000" is the documented value
    # for a recipient without a UID (a private customer).
    _e(rec, "VATIdentificationNumber", m["buyer"]["vat_id"] or "00000000")
    _ebi_address(rec, m["buyer"])

    details = _e(root, "Details")
    items = _e(details, "ItemList")
    for l in m["lines"]:
        li = _e(items, "ListLineItem")
        _e(li, "PositionNumber", l["id"])
        _e(li, "Description", l["name"][:300])
        _e(li, "Quantity", _qty(l["qty"]), Unit=l["unit"])
        _e(li, "UnitPrice", f"{l['price']:.4f}".rstrip("0").rstrip(".") or "0")
        if l["allowance"]:
            rs = _e(li, "ReductionAndSurchargeListLineItemDetails")
            red = _e(rs, "ReductionListLineItem")
            _e(red, "BaseAmount", _amt(l["net"] + l["allowance"]))
            _e(red, "Amount", _amt(l["allowance"]))
            _e(red, "Comment", "Rabatt")
        ti = _e(li, "TaxItem")
        _e(ti, "TaxableAmount", _amt(l["net"]))
        _e(ti, "TaxPercent", _rate(l["rate"]), TaxCategoryCode=l["category"])
        if l["category"] not in ("S", "Z"):
            b = next((x for x in m["breakdown"] if x["category"] == l["category"]), None)
            if b and b["reason"]:
                _e(ti, "Comment", b["reason"])
        _e(li, "LineItemAmount", _amt(l["net"]))

    tax = _e(root, "Tax")
    for b in m["breakdown"]:
        ti = _e(tax, "TaxItem")
        _e(ti, "TaxableAmount", _amt(b["base"]))
        _e(ti, "TaxPercent", _rate(b["rate"]), TaxCategoryCode=b["category"])
        _e(ti, "TaxAmount", _amt(b["tax"]))
        if b["reason"]:
            _e(ti, "Comment", b["reason"])
    t = m["totals"]
    _e(root, "TotalGrossAmount", _amt(t["gross"]))
    if t["prepaid"]:
        _e(root, "PrepaidAmount", _amt(t["prepaid"]))
    _e(root, "PayableAmount", _amt(t["payable"]))
    pay = m["payment"]
    pm = _e(root, "PaymentMethod")
    if pay["iban"] and not m["credit"]:
        ubt = _e(pm, "UniversalBankTransaction")
        acct = _e(ubt, "BeneficiaryAccount")
        if pay["bic"]:
            _e(acct, "BIC", pay["bic"])
        _e(acct, "IBAN", pay["iban"])
        if pay["holder"]:
            _e(acct, "BankAccountOwner", pay["holder"])
        _e(ubt, "PaymentReference", m["number"])
    else:
        _e(pm, "NoPayment")
    if m["due_date"] and not m["credit"]:
        _e(_e(root, "PaymentConditions"), "DueDate", m["due_date"])
    if m["notes"]:
        _e(root, "Comment", "\n".join(m["notes"]))
    return _serialise(root)


def _serialise(root) -> bytes:
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="UTF-8", xml_declaration=True)


BUILDERS = {"xrechnung": xrechnung_ubl, "cii": cii, "ebinterface": ebinterface}


def build(inv: dict, fmt: str, *, contact: Optional[dict] = None) -> bytes:
    """The XML for an issued invoice. Raises MissingData naming what is
    missing rather than writing a document a validator would reject."""
    if fmt not in BUILDERS:
        raise ValueError(f"unknown e-invoice format {fmt!r}")
    if inv.get("status") == "draft" or not inv.get("invoice_number"):
        raise ValueError("Eine E-Rechnung gibt es erst für eine ausgestellte Rechnung.")
    m = model(inv, contact=contact)
    gaps = missing(m, fmt)
    if gaps:
        raise MissingData(gaps)
    return BUILDERS[fmt](m)

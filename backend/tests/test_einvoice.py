"""E-invoice XML: XRechnung (UBL), EN 16931 CII and ebInterface 6.1.

No official validator or XSD is installed here, so this checks what can be
checked without one: the documents are well-formed, carry the business terms
EN 16931 / XRechnung / ebInterface make mandatory, and their amounts agree —
lines sum to the net, the VAT breakdown sums to the VAT total, net + VAT is
the gross, gross - prepaid is the amount due. Runs under pytest and as a
script.
"""
import sys
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import einvoice  # noqa: E402

NS = {"cbc": einvoice.NS_CBC, "cac": einvoice.NS_CAC, "ram": einvoice.NS_RAM,
      "rsm": einvoice.NS_RSM, "udt": einvoice.NS_UDT, "eb": einvoice.NS_EBI,
      "inv": einvoice.NS_UBL_INV, "cn": einvoice.NS_UBL_CN}

PRO = {"business_name": "Weber Malerei GmbH", "name": "Max Weber",
       "business_address": "Hauptstraße 1", "business_postal_code": "80331",
       "business_city": "München", "vat_id": "DE123456789", "email": "max@weber.de",
       "phone": "+49 89 123456", "bank_iban": "DE89 3704 0044 0532 0130 00",
       "bank_bic": "COBADEFFXXX", "bank_account_holder": "Weber Malerei GmbH"}
CUST = {"name": "Erika Muster", "company_name": "Muster Bau GmbH", "address": "Gasse 2",
        "postal_code": "80333", "city": "München", "country": "DE",
        "email": "rechnung@muster.de", "vat_id": "DE987654321"}


def _inv(**kw):
    inv = {"id": "x", "invoice_number": "RG-2026-0007", "type": "standard", "status": "issued",
           "issue_date": date(2026, 12, 1), "due_date": date(2026, 12, 15),
           "service_date_start": date(2026, 11, 20), "service_date_end": date(2026, 11, 28),
           "invoice_country": "DE", "discount_pct": D("10"),
           "net_total": D("1197.00"), "vat_total": D("222.58"), "gross_total": D("1419.58"),
           "prior_payments_gross": D("0"), "pro_snapshot": PRO, "customer_snapshot": CUST,
           "legal_notes": [],
           "lines": [
               # 7,5 h at 60 with 10 % line discount = 405
               {"description": "Malerarbeiten", "qty": D("7.500"), "unit": "h",
                "unit_price": D("60.00"), "discount_pct": D("10"), "tax_treatment": "standard",
                "vat_rate": D("19"), "net_amount": D("405.00"), "vat_amount": D("76.95")},
               {"description": "Farbe", "qty": D("10"), "unit": "pcs", "unit_price": D("88.00"),
                "discount_pct": D("0"), "tax_treatment": "standard", "vat_rate": D("19"),
                "net_amount": D("880.00"), "vat_amount": D("167.20")},
               {"description": "Fachbuch", "qty": D("1"), "unit": "Stk", "unit_price": D("45.00"),
                "discount_pct": D("0"), "tax_treatment": "reduced", "vat_rate": D("7"),
                "net_amount": D("45.00"), "vat_amount": D("3.15")}]}
    inv.update(kw)
    return inv


def _d(el):
    return D(el.text)


def _consistent(m):
    """The model's own arithmetic, shared by all three syntaxes."""
    t = m["totals"]
    assert sum(l["net"] for l in m["lines"]) == t["lines"] == t["net"]
    assert sum(b["base"] for b in m["breakdown"]) == t["net"]
    assert sum(b["tax"] for b in m["breakdown"]) == t["vat"]
    assert t["net"] + t["vat"] == t["gross"]
    assert t["gross"] - t["prepaid"] == t["payable"]


def test_model_totals_match_the_issued_invoice():
    m = einvoice.model(_inv())
    _consistent(m)
    # The document discount is in each line's allowance: 405 * 0.9 etc.
    assert [l["net"] for l in m["lines"]] == [D("364.50"), D("792.00"), D("40.50")]
    assert m["lines"][0]["allowance"] == D("450.00") - D("364.50")
    assert [(b["category"], b["rate"]) for b in m["breakdown"]] == [("S", D("19")), ("S", D("7"))]


def test_xrechnung_carries_the_mandatory_terms():
    root = ET.fromstring(einvoice.build(_inv(), "xrechnung"))
    assert root.tag == f"{{{einvoice.NS_UBL_INV}}}Invoice"
    g = lambda p: root.find(p, NS)  # noqa: E731
    assert g("cbc:CustomizationID").text == einvoice.XRECHNUNG_CUSTOMIZATION   # BT-24
    assert g("cbc:ID").text == "RG-2026-0007"                                  # BT-1
    assert g("cbc:IssueDate").text == "2026-12-01"                             # BT-2
    assert g("cbc:InvoiceTypeCode").text == "380"                              # BT-3
    assert g("cbc:DocumentCurrencyCode").text == "EUR"                         # BT-5
    assert g("cbc:BuyerReference").text                                        # BT-10
    assert g("cac:InvoicePeriod/cbc:StartDate").text == "2026-11-20"           # BG-14
    sp = "cac:AccountingSupplierParty/cac:Party/"
    assert g(sp + "cbc:EndpointID").text == "max@weber.de"                     # BT-34
    assert g(sp + "cac:PartyName/cbc:Name").text == "Weber Malerei GmbH"       # BT-27
    assert g(sp + "cac:PostalAddress/cbc:CityName").text == "München"          # BT-37
    assert g(sp + "cac:PartyTaxScheme/cbc:CompanyID").text == "DE123456789"    # BT-31
    assert g(sp + "cac:Contact/cbc:Telephone").text                            # BT-42
    assert g(sp + "cac:Contact/cbc:ElectronicMail").text                       # BT-43
    bp = "cac:AccountingCustomerParty/cac:Party/"
    assert g(bp + "cbc:EndpointID").text == "rechnung@muster.de"               # BT-49
    assert g(bp + "cac:PostalAddress/cbc:PostalZone").text == "80333"          # BT-53
    assert g("cac:PaymentMeans/cbc:PaymentMeansCode").text == "58"             # BT-81
    assert g("cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID").text == "DE89370400440532013000"
    lm = "cac:LegalMonetaryTotal/"
    assert _d(g(lm + "cbc:LineExtensionAmount")) == D("1197.00")               # BT-106
    assert _d(g(lm + "cbc:TaxExclusiveAmount")) == D("1197.00")                # BT-109
    assert _d(g(lm + "cbc:TaxInclusiveAmount")) == D("1419.58")                # BT-112
    assert _d(g(lm + "cbc:PayableAmount")) == D("1419.58")                     # BT-115
    assert _d(g("cac:TaxTotal/cbc:TaxAmount")) == D("222.58")                  # BT-110
    subs = root.findall("cac:TaxTotal/cac:TaxSubtotal", NS)
    assert sum(_d(s.find("cbc:TaxAmount", NS)) for s in subs) == D("222.58")
    lines = root.findall("cac:InvoiceLine", NS)
    assert len(lines) == 3
    assert lines[0].find("cbc:InvoicedQuantity", NS).get("unitCode") == "HUR"
    assert lines[1].find("cbc:InvoicedQuantity", NS).get("unitCode") == "H87"
    assert sum(_d(l.find("cbc:LineExtensionAmount", NS)) for l in lines) == D("1197.00")
    # BT-131 = quantity x price - allowance, line by line
    for l in lines:
        q = _d(l.find("cbc:InvoicedQuantity", NS))
        p = _d(l.find("cac:Price/cbc:PriceAmount", NS))
        a = l.find("cac:AllowanceCharge/cbc:Amount", NS)
        assert (q * p - (_d(a) if a is not None else 0)).quantize(D("0.01")) \
            == _d(l.find("cbc:LineExtensionAmount", NS))


def test_cii_carries_the_mandatory_terms():
    root = ET.fromstring(einvoice.build(_inv(), "cii"))
    assert root.tag == f"{{{einvoice.NS_RSM}}}CrossIndustryInvoice"
    g = lambda p: root.find(p, NS)  # noqa: E731
    assert g("rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID").text \
        == "urn:cen.eu:en16931:2017"
    assert g("rsm:ExchangedDocument/ram:ID").text == "RG-2026-0007"
    assert g("rsm:ExchangedDocument/ram:TypeCode").text == "380"
    assert g("rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString").text == "20261201"
    tx = "rsm:SupplyChainTradeTransaction/"
    st = tx + "ram:ApplicableHeaderTradeSettlement/"
    ms = st + "ram:SpecifiedTradeSettlementHeaderMonetarySummation/"
    assert _d(g(ms + "ram:LineTotalAmount")) == D("1197.00")
    assert _d(g(ms + "ram:TaxTotalAmount")) == D("222.58")
    assert _d(g(ms + "ram:GrandTotalAmount")) == D("1419.58")
    assert _d(g(ms + "ram:DuePayableAmount")) == D("1419.58")
    taxes = root.findall(st + "ram:ApplicableTradeTax", NS)
    assert sum(_d(t.find("ram:CalculatedAmount", NS)) for t in taxes) == D("222.58")
    assert sum(_d(t.find("ram:BasisAmount", NS)) for t in taxes) == D("1197.00")
    assert g(tx + "ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/"
             "ram:SpecifiedTaxRegistration/ram:ID").text == "DE123456789"
    items = root.findall(tx + "ram:IncludedSupplyChainTradeLineItem", NS)
    assert len(items) == 3


def test_storno_is_a_credit_note_with_positive_amounts_and_a_reference():
    st = _inv(invoice_number="RG-2026-0008", type="storno", storno_of_number="RG-2026-0007",
              storno_of_date=date(2026, 12, 1), storno_reason="Doppelt",
              net_total=D("-1197.00"), vat_total=D("-222.58"), gross_total=D("-1419.58"),
              lines=[{**l, "unit_price": -l["unit_price"], "net_amount": -l["net_amount"],
                      "vat_amount": -l["vat_amount"]} for l in _inv()["lines"]])
    m = einvoice.model(st)
    _consistent(m)
    assert m["totals"]["gross"] == D("1419.58") and m["type_code"] == "381"
    root = ET.fromstring(einvoice.build(st, "xrechnung"))
    assert root.tag == f"{{{einvoice.NS_UBL_CN}}}CreditNote"
    assert root.find("cbc:CreditNoteTypeCode", NS).text == "381"
    assert root.find("cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID", NS).text \
        == "RG-2026-0007"
    assert len(root.findall("cac:CreditNoteLine", NS)) == 3
    eb = ET.fromstring(einvoice.build(st, "ebinterface"))
    assert eb.get("DocumentType") == "CreditMemo"
    assert eb.find("eb:CancelledOriginalDocument/eb:InvoiceNumber", NS).text == "RG-2026-0007"


def test_older_storno_is_read_with_the_originals_discount():
    # Stornos made before 2026-12-22 copied the discounted totals but not the
    # 10 % discount_pct; read with 0 % their lines summed to more than their
    # net and the credit note broke BR-CO-13 / BR-CO-14.
    st = _inv(invoice_number="RG-2026-0008", type="storno", storno_of_number="RG-2026-0007",
              discount_pct=D("0"), storno_of_discount_pct=D("10"),
              net_total=D("-1197.00"), vat_total=D("-222.58"), gross_total=D("-1419.58"),
              lines=[{**l, "unit_price": -l["unit_price"], "net_amount": -l["net_amount"],
                      "vat_amount": -l["vat_amount"]} for l in _inv()["lines"]])
    _consistent(einvoice.model(st))


def test_schluss_shows_the_prepaid_abschlaege():
    s = _inv(type="schluss", prior_payments_gross=D("595.00"),
             prior_abschlaege=[{"invoice_number": "RG-2026-0003", "issue_date": "2026-10-01",
                                "gross": "595.00"}])
    m = einvoice.model(s)
    _consistent(m)
    root = ET.fromstring(einvoice.build(s, "xrechnung"))
    lm = "cac:LegalMonetaryTotal/"
    assert _d(root.find(lm + "cbc:PrepaidAmount", NS)) == D("595.00")
    assert _d(root.find(lm + "cbc:PayableAmount", NS)) == D("824.58")
    assert root.find("cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID", NS).text \
        == "RG-2026-0003"


def test_reverse_charge_and_exemptions_name_their_reason():
    rc = _inv(invoice_country="AT", discount_pct=D("0"),
              net_total=D("500.00"), vat_total=D("0.00"), gross_total=D("500.00"),
              lines=[{"description": "Bauleistung", "qty": D("1"), "unit": "psch",
                      "unit_price": D("500"), "tax_treatment": "reverse_charge_13b",
                      "vat_rate": D("0"), "net_amount": D("500.00"), "vat_amount": D("0")}])
    m = einvoice.model(rc)
    b = m["breakdown"][0]
    assert b["category"] == "AE" and b["code"] == "VATEX-EU-AE"
    assert "§ 19 Abs. 1a" in b["reason"]
    root = ET.fromstring(einvoice.build(rc, "cii"))
    tax = root.find("rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/"
                    "ram:ApplicableTradeTax", NS)
    assert tax.find("ram:CategoryCode", NS).text == "AE"
    assert tax.find("ram:ExemptionReason", NS).text


def test_ebinterface_for_austria():
    at = _inv(invoice_country="AT", pro_snapshot={**PRO, "vat_id": "ATU12345678"},
              customer_snapshot={**CUST, "country": "AT", "vat_id": None})
    root = ET.fromstring(einvoice.build(at, "ebinterface"))
    assert root.tag == f"{{{einvoice.NS_EBI}}}Invoice"
    assert root.get("DocumentType") == "Invoice" and root.get("InvoiceCurrency") == "EUR"
    g = lambda p: root.find(p, NS)  # noqa: E731
    assert g("eb:InvoiceNumber").text == "RG-2026-0007"
    assert g("eb:Biller/eb:VATIdentificationNumber").text == "ATU12345678"
    assert g("eb:InvoiceRecipient/eb:VATIdentificationNumber").text == "00000000"
    assert g("eb:Delivery/eb:Period/eb:FromDate").text == "2026-11-20"
    items = root.findall("eb:Details/eb:ItemList/eb:ListLineItem", NS)
    assert len(items) == 3
    assert sum(_d(i.find("eb:LineItemAmount", NS)) for i in items) == D("1197.00")
    taxes = root.findall("eb:Tax/eb:TaxItem", NS)
    assert sum(_d(t.find("eb:TaxAmount", NS)) for t in taxes) == D("222.58")
    assert _d(g("eb:TotalGrossAmount")) == D("1419.58")
    assert _d(g("eb:PayableAmount")) == D("1419.58")
    assert g("eb:PaymentMethod/eb:UniversalBankTransaction/eb:BeneficiaryAccount/eb:IBAN").text
    # The element order the schema expects at the top level.
    order = [c.tag.split("}")[1] for c in root]
    expected = ["InvoiceNumber", "InvoiceDate", "Delivery", "Biller", "InvoiceRecipient",
                "Details", "Tax", "TotalGrossAmount", "PayableAmount", "PaymentMethod",
                "PaymentConditions"]
    assert order == expected, order


def test_missing_data_is_named_not_papered_over():
    bare = _inv(customer_snapshot={"name": "Herr Gruber", "country": "DE"},
                pro_snapshot={**PRO, "phone": None})
    try:
        einvoice.build(bare, "xrechnung")
        raise AssertionError("expected MissingData")
    except einvoice.MissingData as exc:
        text = str(exc)
        assert "PLZ des Kunden" in text and "Telefonnummer des Betriebs" in text
        assert "E-Mail-Adresse des Kunden" in text
    # Live contact details fill what the snapshot lacks, address still missing.
    try:
        einvoice.build(bare, "xrechnung", contact={"seller_phone": "+49 1", "buyer_email": "a@b.de"})
    except einvoice.MissingData as exc:
        assert "Telefonnummer" not in str(exc) and "PLZ des Kunden" in str(exc)


def test_drafts_have_no_e_invoice():
    try:
        einvoice.build(_inv(status="draft", invoice_number=None), "cii")
        raise AssertionError("a draft must be refused")
    except ValueError as exc:
        assert "ausgestellte" in str(exc)


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("  FAIL", name, repr(e))
    sys.exit(1 if fails else 0)

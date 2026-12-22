"""Tax treatment resolution — DE/AT divergence, §13b, §35a, cross-border.

Pure logic, so this is genuinely testable without a database. Each case
below is a rule from the P0 deep-dive's compliance section.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.tax_rules import (
    TaxContext, resolve_treatment, vat_rate, legal_note, is_35a_eligible, RATES,
    missing_for_issue, missing_message, change_order_rate, retention_notice,
    site_country_of, foreign_site_refusal,
)

fails = []
def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)

print("── VAT rates diverge by country ──")
check(vat_rate("standard", "AT") == 20.0, "AT standard is 20%")
check(vat_rate("standard", "DE") == 19.0, "DE standard is 19%")
check(vat_rate("reduced", "AT") == 10.0, "AT reduced is 10%")
check(vat_rate("reduced", "DE") == 7.0,  "DE reduced is 7%")
check(vat_rate("standard", "XX") == 20.0, "unknown country falls back to AT, not to a crash")

print("\n── zero-rated treatments carry no VAT in any country ──")
for t in ("kleinunternehmer", "reverse_charge_13b", "intra_eu", "export"):
    check(vat_rate(t, "DE") == 0.0 and vat_rate(t, "AT") == 0.0, f"{t} is 0%")

print("\n── §13b reverse charge (Bauleistung to another Bauleister) ──")
b2b_bau = TaxContext(supplier_country="DE", customer_country="DE",
                     customer_is_business=True, customer_is_bauleister=True,
                     is_bauleistung=True)
check(resolve_treatment(b2b_bau) == "reverse_charge_13b", "Bauleistung to a Bauleister shifts liability")
check(resolve_treatment(TaxContext(supplier_country="DE", customer_country="DE",
      customer_is_business=True, customer_is_bauleister=True, is_bauleistung=False))
      == "standard", "non-Bauleistung to the same customer stays standard")
check(resolve_treatment(TaxContext(supplier_country="DE", customer_country="DE",
      customer_is_business=True, is_bauleistung=True))
      == "standard", "Bauleistung to a NON-Bauleister stays standard")

print("\n── Kleinunternehmer overrides everything ──")
check(resolve_treatment(TaxContext(supplier_is_kleinunternehmer=True, is_bauleistung=True,
      customer_is_bauleister=True)) == "kleinunternehmer",
      "Kleinunternehmer wins over §13b (they may not show VAT at all)")

print("\n── cross-border ──")
check(resolve_treatment(TaxContext(supplier_country="AT", customer_country="DE",
      customer_is_business=True, customer_has_valid_vat_id=True)) == "intra_eu",
      "EU B2B with a validated UID is intra-EU reverse charge")
check(resolve_treatment(TaxContext(supplier_country="AT", customer_country="DE",
      customer_is_business=True, customer_has_valid_vat_id=False)) == "standard",
      "EU B2B WITHOUT a validated UID is NOT zero-rated")
check(resolve_treatment(TaxContext(supplier_country="AT", customer_country="CH",
      customer_is_business=True)) == "export", "Switzerland is a third country")
check(resolve_treatment(TaxContext(supplier_country="AT", customer_country="DE"))
      == "standard", "EU private customer is taxed normally")

print("\n── explicit reduced rate is honoured only when nothing overrides ──")
check(resolve_treatment(TaxContext(), requested="reduced") == "reduced", "reduced honoured")
check(resolve_treatment(TaxContext(supplier_is_kleinunternehmer=True), requested="reduced")
      == "kleinunternehmer", "reduced ignored for a Kleinunternehmer")

print("\n── mandatory legal notes ──")
check("6 Abs. 1 Z 27" in legal_note("kleinunternehmer", "AT"), "AT cites §6(1)27 UStG")
check("19 UStG" in legal_note("kleinunternehmer", "DE"), "DE cites §19 UStG")
check("19 Abs. 1a UStG 1994" in legal_note("reverse_charge_13b", "AT")
      and "13b" not in legal_note("reverse_charge_13b", "AT"),
      "AT reverse charge cites § 19 Abs. 1a UStG 1994, not the German § 13b")
check("§ 13b UStG" in legal_note("reverse_charge_13b", "DE")
      and "Steuerschuldnerschaft des Leistungsempfängers" in legal_note("reverse_charge_13b", "DE"),
      "DE reverse charge cites § 13b with the § 14a wording")
at_bau = TaxContext(supplier_country="AT", customer_country="AT", customer_is_business=True,
                    customer_is_bauleister=True)
check(resolve_treatment(at_bau, requested="reverse_charge_13b") == "reverse_charge_13b",
      "AT: a line marked Bauleistung to an AT Bauleister is reverse charge")
try:
    resolve_treatment(TaxContext(supplier_country="AT", customer_country="AT"),
                      requested="reverse_charge_13b")
    check(False, "reverse charge to a non-Bauleister is refused")
except Exception as exc:
    check("Bauleister" in str(exc), "reverse charge to a non-Bauleister is refused")
check(legal_note("standard") is None, "standard needs no note")

print("\n── §35a eligibility ──")
check(is_35a_eligible(TaxContext(customer_country="DE", customer_is_business=False)),
      "German private customer is eligible")
check(not is_35a_eligible(TaxContext(customer_country="DE", customer_is_business=True)),
      "German business customer is not")
check(not is_35a_eligible(TaxContext(customer_country="AT", customer_is_business=False)),
      "Austrian customer has no §35a equivalent")

print("\n── issue() refuses an invoice missing a mandatory field ──")
PRO = {"business_name": "Bau GmbH", "business_address": "Weg 1",
       "business_postal_code": "1010", "business_city": "Wien", "vat_id": "ATU12345678"}
CUST = {"name": "Erika", "address": "Gasse 2", "postal_code": "1020", "city": "Wien"}
def miss(**kw):
    args = dict(country="AT", is_kleinunternehmer=False, pro=PRO, customer=CUST,
                service_date_start="2026-12-01", line_count=1)
    args.update(kw)
    return missing_for_issue(**args)
check(miss() == [], "a complete AT invoice passes")
check(miss(pro={**PRO, "vat_id": None, "tax_number": "12 345/6789"}) == ["supplier_vat_id"],
      "AT (not Kleinunternehmer): a Steuernummer does not replace the UID")
check(miss(is_kleinunternehmer=True, pro={**PRO, "vat_id": None, "tax_number": "12 345/6789"}) == [],
      "AT Kleinunternehmer: the Steuernummer is enough")
check(miss(country="DE", pro={**PRO, "vat_id": None, "tax_number": "12/345/67890"}) == [],
      "DE: the Steuernummer is enough")
check(miss(country="DE", pro={**PRO, "vat_id": None}) == ["supplier_tax_id"],
      "DE: neither UID nor Steuernummer is refused")
check(miss(pro={**PRO, "business_city": ""}) == ["supplier_address"], "supplier address checked")
check(miss(pro={**PRO, "business_name": "", "name": ""}) == ["supplier_name"], "supplier name checked")
check(miss(customer=None) == ["customer"], "no recipient is refused")
check(miss(customer={**CUST, "address": None}) == ["customer_address"], "recipient address checked")
check(miss(service_date_start=None) == ["service_date"], "no Leistungsdatum is refused")
check(miss(line_count=0) == ["lines"], "no lines is refused")
check(miss(reverse_charge=True) == ["customer_vat_id"],
      "AT reverse charge needs the recipient's UID (§ 11 Abs. 1a)")
check(miss(country="DE", reverse_charge=True) == [], "DE § 13b asks for no recipient UID")
check(miss(customer={**CUST, "type": "business"}, gross=10_000.01) == ["customer_vat_id"],
      "AT over 10.000 € to a business needs the recipient's UID")
check(miss(customer={**CUST, "type": "business"}, gross=9_999) == [], "below the threshold it does not")
msg = missing_message(["customer", "service_date"])
check("Leistungsdatum" in msg and "service date" in msg, "the message names the field in German and English")

print("\n── Nachträge take the pro's country rules, not a hard-coded 20 % ──")
check(change_order_rate(TaxContext(supplier_country="DE", customer_country="DE")) == 19.0,
      "DE Nachtrag is 19 %")
check(change_order_rate(TaxContext(supplier_country="DE", customer_country="DE"), 20) == 19.0,
      "a 20 % sent for a DE pro is not kept")
check(change_order_rate(TaxContext(supplier_country="DE", customer_country="DE"), 7) == 7.0,
      "a DE reduced rate is kept")
check(change_order_rate(TaxContext(supplier_country="AT", customer_country="AT")) == 20.0,
      "AT Nachtrag is 20 %")
check(change_order_rate(TaxContext(supplier_country="AT", supplier_is_kleinunternehmer=True), 20) == 0.0,
      "a Kleinunternehmer's Nachtrag carries no VAT")

print("\n── § 14 Abs. 4 Nr. 9 UStG retention notice ──")
check(retention_notice("DE", False) and "zwei Jahre" in retention_notice("DE", False),
      "DE household gets the notice")
check(retention_notice("DE", True) is None, "DE business does not")
check(retention_notice("AT", False) is None, "AT has no such notice")

print("\n── work on a property abroad is refused, not billed at home VAT ──")
check(site_country_of({"site_country": "AT"}) is None,
      "a site with no address is not a stated place (the column defaults to AT)")
check(site_country_of({"site_country": "DE", "site_city": "Freilassing"}) == "DE",
      "a site with a city is")
check(foreign_site_refusal("AT", "DE") and "Freilassing" not in foreign_site_refusal("AT", "DE")
      and "DE" in foreign_site_refusal("AT", "DE"), "AT pro, DE site: refused, naming the country")
check(foreign_site_refusal("AT", "AT") is None, "AT pro, AT site: fine")
check(foreign_site_refusal("DE", None) is None, "no stated site: fine")

print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
sys.exit(1 if fails else 0)

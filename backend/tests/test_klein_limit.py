"""Kleinunternehmer limits and the company-register line — no database."""
import sys
from datetime import date
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pypdf import PdfReader  # noqa: E402

from services import klein_limit as K  # noqa: E402
from services.company_register import register_line  # noqa: E402
from services.invoice_pdf import render_invoice_pdf  # noqa: E402
from services.quote_pdf import render_quote_pdf  # noqa: E402

fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def state(c, cur, prev="0", year=2027):
    r = K.assess(c, year, D(cur), D(prev))
    return r["state"], r["next_year"], r["previous_over"]


print("── Austria: 55.000, 10 % tolerance ──")
for amount, want in (("43999.99", "ok"), ("44000", "near"), ("55000", "near"),
                     ("55000.01", "tolerance"), ("60500", "tolerance"), ("60500.01", "over")):
    check(state("AT", amount)[0] == want, f"{amount} → {want}")
check(state("AT", "0", "55000")[2] is False and state("AT", "0", "55000.01")[2] is True,
      "the previous year is over only above 55.000")
check(state("AT", "55000.01")[1] == "over", "within the tolerance, next year is still over")

print("── Germany: 25.000 for next year, 100.000 for this one ──")
check(state("DE", "19999.99")[:2] == ("ok", "ok"), "under both")
check(state("DE", "20000")[:2] == ("ok", "near"), "near 25.000")
check(state("DE", "25000")[1] == "near" and state("DE", "25000.01")[:2] == ("ok", "over"),
      "over 25.000 counts for next year only")
check(state("DE", "80000")[0] == "near" and state("DE", "100000")[0] == "near", "near 100.000")
check(state("DE", "100000.01")[0] == "over", "no tolerance in Germany")
check(state("DE", "0", "25000.01")[2] is True, "previous year over 25.000")

old = K.assess("AT", 2024, D("90000"), D("0"))
check(old["applies"] and not old["limits_known"] and "state" not in old,
      "a year before 2025 is not compared")

print("── the register line ──")
check(register_line({}) == "" and register_line(None) == "", "nothing filled in, nothing printed")
AT = {"invoice_country": "AT", "legal_form": "GmbH", "register_seat": "Wien",
      "register_court": "Handelsgericht Wien", "register_number": "123456a",
      "managing_directors": "Erika Muster"}
line = register_line(AT)
check(line == "Rechtsform: GmbH · Sitz: Wien · Firmenbuchnummer: FN 123456a · "
              "Firmenbuchgericht: Handelsgericht Wien", line)
check("FN FN" not in register_line({**AT, "register_number": "FN 123456a"}), "FN is not doubled")
de = register_line({**AT, "invoice_country": "DE", "register_court": "Amtsgericht Köln",
                    "register_number": "HRB 12345"})
check(de == "Rechtsform: GmbH · Sitz: Wien · Registergericht: Amtsgericht Köln · "
            "Registernummer: HRB 12345 · Geschäftsführer: Erika Muster", de)
check(register_line({"register_seat": "Linz"}) == "Sitz: Linz", "one field alone")


def text(pdf):
    return " ".join(" ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages).split())


LINES = [{"description": "Arbeit", "qty": D(1), "unit": "h", "unit_price": D(100),
          "net_amount": D(100), "vat_rate": D(20), "vat_amount": D(20), "kind": "labor",
          "tax_treatment": "standard"}]
INV = {"invoice_number": "RE-1", "invoice_country": "AT", "issue_date": date(2027, 1, 4),
       "service_date_start": date(2027, 1, 4), "net_total": D(100), "vat_total": D(20),
       "gross_total": D(120), "labor_net": D(100), "lines": LINES,
       "customer_snapshot": {"name": "Kundin"}}
seller = {"business_name": "Muster GmbH <Bau>"}
check("Firmenbuchnummer: FN 123456a" in text(render_invoice_pdf(
    {**INV, "pro_snapshot": {**seller, **AT}})), "printed on the invoice")
check("Firmenbuch" not in text(render_invoice_pdf({**INV, "pro_snapshot": seller})),
      "an invoice without the details prints none")
check("&amp;" not in text(render_invoice_pdf(
    {**INV, "pro_snapshot": {**seller, **AT, "register_seat": "<b>A & B"}})),
      "markup in a field is escaped")
QUOTE = {"quote_number": "AN-1", "net_total": D(100), "vat_total": D(20), "gross_total": D(120),
         "lines": LINES}
check("Firmenbuchnummer: FN 123456a" in text(render_quote_pdf(
    QUOTE, pro={**seller, **AT}, customer={"name": "Kundin"})), "printed on the quote")
check("Firmenbuch" not in text(render_quote_pdf(QUOTE, pro=seller, customer={"name": "Kundin"})),
      "a quote without them prints none")

print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
sys.exit(1 if fails else 0)

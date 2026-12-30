"""Wave E P02, end to end against a scratch database with migration 088.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_quote_doc_model_db.py

A script, like test_calc_price_guard_db.py. Without DATABASE_URL it skips.

What it pins down:

  · an Alternativposition and a Bedarfsposition saved through PUT /lines do
    not change net_total (the recalc_quote_totals trigger, migration 088);
    the Grundposition is selected, the alternative not, alt_of is written;
  · PATCH /quotes/{id}: document discount recomputes the totals, Skonto must
    come as a pair, a payment plan must add up to 100 %, a German
    Verbraucherbauvertrag over 90 % before Abnahme warns (§ 650m BGB);
  · the PDF prints the new sections; POST /duplicate copies the document;
  · the customer picks the alternative on the portal and the accepted total
    follows; the invoice inherits neither the Bedarfsposition nor the
    alternative not chosen, and takes the quote's Skonto.
"""
from __future__ import annotations

import os
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the quote model test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "quote-model-test-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from services import estimator as E  # noqa: E402

# Onboarding with every catalogue trade: the trade lock (migration 091)
# would otherwise give a new test business no catalogue at all.
ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning", "handyman", "flooring", "windows", "roofing", "hvac", "drywall", "masonry", "demolition", "carpentry", "moving", "scaffolding", "solar", "surveying"]

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def step(title):
    print(f"\n── {title} ──")


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


JOB = "maler.innenanstrich"
QKEY = next(q["key"] for q in E.survey(JOB)["form"] if q.get("is_quantity"))


def pro(c, country):
    email = f"qmodel-{country.lower()}-{os.getpid()}@qmodel-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    at = country == "AT"
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": country, "address": "Werkgasse 4", "postal_code": "1100" if at else "10115",
        "city": "Wien" if at else "Berlin", "contact_person": "Test Betrieb",
        "company_name": f"Testbetrieb {country}", "lang": "de"})
    assert r.status_code < 400, detail(r)
    r = c.patch("/api/profile/pro", json={"invoice_country": country, "business_country": country})
    assert r.status_code < 400, detail(r)
    cust = c.post("/api/customers", json={
        "name": "Paula Fiktiv", "address": "Probeweg 9", "postal_code": "1010" if at else "10117",
        "city": "Wien" if at else "Berlin", "country": country,
        "email": f"paula-{country.lower()}@qmodel-local.example.com", "force": True}).json()
    return (cust.get("customer") or cust)["id"]


def as_payload(lines):
    return [{"position": i + 1, "kind": ln["kind"], "description": ln["description"],
             "qty": float(ln["qty"]), "unit": ln["unit"], "unit_price": float(ln["unit_price"]),
             "waste_factor": float(ln.get("waste_factor") or 0),
             "discount_pct": float(ln.get("discount_pct") or 0),
             "is_optional": bool(ln.get("is_optional")), "rate_key": ln.get("rate_key"),
             "alt_group": ln.get("alt_group"), "contingent": bool(ln.get("contingent"))}
            for i, ln in enumerate(lines)]


def money(v):
    return round(float(v), 2)


with TestClient(entry.app) as c:
    cid = pro(c, "AT")

    step("default Skonto from Settings")
    r = c.put("/api/profile/pro/skonto", json={"skonto_pct": 2})
    check(r.status_code == 400, f"a percentage without days is refused ({r.status_code})")
    r = c.put("/api/profile/pro/skonto", json={"skonto_pct": 2, "skonto_days": 10})
    check(r.status_code == 200 and money(r.json()["skonto_pct"]) == 2.0, "saved")

    step("a multi quote with a document discount (MultiQuoteIn.discount_pct)")
    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "40"}}],
        "customer_id": cid, "discount_pct": 10})
    check(r.status_code == 201, f"created ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    q = c.get(f"/api/quotes/{r.json()['quotes'][0]['id']}").json()
    lines_net = round(sum(float(ln["net_amount"]) for ln in q["lines"]), 2)
    check(money(q["discount_pct"]) == 10.0, "the discount is on the quote")
    check(abs(money(q["net_total"]) - round(lines_net * 0.9, 2)) < 0.02,
          f"and in its net ({q['net_total']} = 0.9 × {lines_net})")
    check(money(q["skonto_pct"]) == 2.0 and q["skonto_days"] == 10,
          "the new quote starts with the Settings Skonto")
    net_before = money(q["net_total"])

    step("Alternativ- and Bedarfsposition leave the total alone")
    base = dict(q["lines"][0])
    base["alt_group"] = "g1"
    alt = {**base, "description": "Alternative: Premium-Dispersionsfarbe",
           "unit_price": float(base["unit_price"]) * 1.5, "rate_key": None}
    cont = {"kind": "labor", "description": "Risse spachteln (bei Bedarf)", "qty": 5,
            "unit": "m", "unit_price": 18, "contingent": True}
    new_lines = [base] + [dict(ln) for ln in q["lines"][1:]] + [alt, cont]
    r = c.put(f"/api/quotes/{q['id']}/lines", json={"lines": as_payload(new_lines)})
    check(r.status_code == 200, f"saved ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    saved = r.json()
    check(abs(money(saved["net_total"]) - net_before) < 0.005,
          f"net unchanged ({saved['net_total']} = {net_before})")
    g = [ln for ln in saved["lines"] if ln["alt_group"] == "g1"]
    check(len(g) == 2 and g[0]["is_selected"] and not g[1]["is_selected"],
          "the Grundposition is selected, the alternative not")
    check(all(ln["alt_of"] == 1 for ln in g), "alt_of points at position 1")
    ct = [ln for ln in saved["lines"] if ln["contingent"]]
    check(len(ct) == 1 and ct[0]["is_selected"] and not ct[0]["is_optional"],
          "the Bedarfsposition is stored, outside the total by its own flag")
    alt_line = g[1]
    base_line = g[0]

    step("header patch")
    r = c.patch(f"/api/quotes/{q['id']}", json={"discount_pct": 0})
    check(r.status_code == 200 and abs(money(r.json()["net_total"]) - lines_net) < 0.02,
          f"discount 0 recomputes the net ({r.json().get('net_total')} = {lines_net})")
    r = c.patch(f"/api/quotes/{q['id']}", json={"skonto_days": 14})
    check(r.status_code == 400, f"half a Skonto is refused ({r.status_code})")
    r = c.patch(f"/api/quotes/{q['id']}", json={"payment_plan": [
        {"label": "Anzahlung", "pct": 30, "due": "order"},
        {"label": "Rest", "pct": 60, "due": "acceptance"}]})
    check(r.status_code == 400, f"a plan of 90 % is refused ({r.status_code} {detail(r)})")
    r = c.patch(f"/api/quotes/{q['id']}", json={
        "title": "Wohnzimmer streichen", "intro": "Gerne bieten wir an:",
        "exclusions": "Möbel rücken", "execution_period": "KW 3 2027",
        "skonto_pct": 3, "skonto_days": 7,
        "payment_plan": [{"label": "Anzahlung", "pct": 30, "due": "order"},
                         {"label": "Schlussrechnung", "pct": 70, "due": "acceptance"}]})
    check(r.status_code == 200, f"saved ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    h = r.json()
    check(h["title"] == "Wohnzimmer streichen" and h["exclusions"] == "Möbel rücken",
          "title and exclusions stored")
    check(isinstance(h["payment_plan"], list) and len(h["payment_plan"]) == 2,
          "the plan comes back as a list")
    check(h["plan_warnings"] == [], "no § 650m warning on an Austrian quote")

    pdf = c.get(f"/api/quotes/{q['id']}/pdf")
    from pypdf import PdfReader  # noqa: E402
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages)
    check(pdf.status_code == 200, "the PDF renders")
    for needle in ("ALTERNATIVPOSITIONEN", "Alternativ zu Pos. 1", "BEDARFSPOSITIONEN",
                   "ZAHLUNGSPLAN", "abzüglich 3 % Skonto", "NICHT IM ANGEBOT ENTHALTEN",
                   "Ausführungszeitraum: KW 3 2027."):
        check(needle in text, f"the PDF prints {needle!r}")

    step("Angebot kopieren")
    r = c.post(f"/api/quotes/{q['id']}/duplicate", json={})
    check(r.status_code == 201, f"copied ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    dup = r.json()
    check(dup["id"] != q["id"] and dup["status"] == "draft" and dup["version"] == 1,
          "a new draft, version 1")
    check(len(dup["lines"]) == len(saved["lines"]) and dup["title"] == "Wohnzimmer streichen",
          "with every line and the header")
    check(abs(money(dup["net_total"]) - lines_net) < 0.02, "at the same net")
    check(dup["exclusions"] == "Möbel rücken" and len(dup["payment_plan"] or []) == 2,
          "exclusions and payment plan copied")
    check(any(ln["alt_group"] == "g1" for ln in dup["lines"]), "the alternative group too")

    step("the customer chooses the alternative")
    r = c.post(f"/api/quotes/{q['id']}/send")
    check(r.status_code == 200, f"sent ({r.status_code})")
    token = r.json().get("share_token")
    pro_cookies = dict(c.cookies)
    c.cookies.clear()
    portal = c.get(f"/api/portal/{token}").json()
    pq = next(x for x in portal["quotes"] if x["id"] == q["id"])
    check(any(ln.get("alt_group") == "g1" for ln in pq["lines"]),
          "the portal sees the alternative group")
    expect_net = round(lines_net - float(base_line["net_amount"]) + float(alt_line["net_amount"]), 2)
    r = c.post(f"/api/portal/{token}/quotes/{q['id']}/accept",
               json={"name": "Paula Fiktiv", "alternatives": {"g1": ct[0]["id"]}})
    check(r.status_code == 409, f"a line outside the group is refused ({r.status_code})")
    r = c.post(f"/api/portal/{token}/quotes/{q['id']}/accept",
               json={"name": "Paula Fiktiv", "version": pq["version"],
                     "alternatives": {"g1": alt_line["id"]}})
    check(r.status_code == 200, f"accepted ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    acc = r.json()
    check(abs(money(acc["net_total"]) - expect_net) < 0.02,
          f"the accepted net follows the choice ({acc['net_total']} = {expect_net})")

    for k, v in pro_cookies.items():
        c.cookies.set(k, v)
    prev = c.get(f"/api/jobs/{q['job_id']}/invoice-preview").json()
    descs = [ln["description"] for ln in prev["lines"]]
    check(alt["description"] in descs and base["description"] not in descs,
          "the invoice inherits the chosen alternative, not the Grundposition")
    check(cont["description"] not in descs, "nor the Bedarfsposition")
    r = c.post(f"/api/jobs/{q['job_id']}/draft-invoice")
    check(r.status_code in (200, 201), f"invoice draft ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    inv = r.json().get("invoice") or r.json()
    check(money(inv.get("skonto_pct") or 0) == 3.0 and inv.get("skonto_days") == 7,
          f"the invoice takes the quote's Skonto ({inv.get('skonto_pct')}/{inv.get('skonto_days')})")

    step("Zahlungsplan: an Abschlag per instalment (calc_tool-12)")
    job_at = q["job_id"]
    r = c.get(f"/api/jobs/{job_at}/payment-plan")
    check(r.status_code == 200, f"plan read ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    steps = r.json().get("steps") or []
    check(len(steps) == 2 and not steps[0]["final"] and steps[1]["final"] and not steps[0]["billed"],
          f"two instalments, the second after Abnahme ({[(s['pct'], s['due']) for s in steps]})")
    check(abs(money(steps[0]["gross"]) - round(float(acc["gross_total"]) * 0.3, 2)) < 0.02,
          f"30 % of the accepted gross ({steps[0]['gross']} of {acc['gross_total']})")
    r = c.post(f"/api/jobs/{job_at}/abschlag-invoice", json={"plan_step": 2})
    check(r.status_code == 400, f"the final instalment is not an Abschlag ({r.status_code})")
    r = c.post(f"/api/jobs/{job_at}/abschlag-invoice", json={"plan_step": 1})
    check(r.status_code == 201, f"Abschlag drafted ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    ab = r.json()
    check(all("(Anzahlung)" in ln["description"] and "Zahlungsplan" in ln["description"]
              for ln in ab["lines"]), f"under the instalment's name ({ab['lines'][0]['description']})")
    ab_net = round(sum(float(ln["net_amount"]) for ln in ab["lines"]), 2)
    check(abs(ab_net - round(float(acc["net_total"]) * 0.3, 2)) < 0.03,
          f"at 30 % of the contract net ({ab_net})")

    step("Nachtrag kalkulieren (calc_tool-13, migration 089)")
    co_body = {"job_id": job_at, "positions": [{"job_key": JOB, "answers": {QKEY: "8"}}]}
    r = c.post("/api/estimate/change-order", json={**co_body, "same_site": False})
    check(r.status_code == 201, f"priced Nachtrag, new visit ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    co_full = r.json()["change_order"]
    r = c.post("/api/estimate/change-order", json=co_body)
    check(r.status_code == 201, f"priced Nachtrag, same site ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    co = r.json()["change_order"]
    check(r.json()["same_site_cut"] > 0 and money(co["net_amount"]) < money(co_full["net_amount"]),
          f"the same site charges no setup ({co['net_amount']} < {co_full['net_amount']})")
    check(not any(str(ln.get("rate_key") or "").endswith(".stundensatz") for ln in co["lines"]),
          "no setup line")
    check(abs(money(co["net_amount"]) - round(sum(float(ln["net_amount"]) for ln in co["lines"]), 2)) < 0.005,
          f"the Nachtrag is its lines' sum ({co['net_amount']})")
    check(co["description"] and str(len(co["lines"])) and co["lines"][0]["description"] in co["description"],
          "the positions are in the description the customer approves")
    r = c.post(f"/api/jobs/{job_at}/change-orders/{co['id']}/send")
    check(r.status_code == 200, f"sent ({r.status_code})")
    c.cookies.clear()
    r = c.post(f"/api/portal/{token}/change-orders/{co['id']}/approve", json={"name": "Paula Fiktiv"})
    check(r.status_code == 200, f"approved ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    for k, v in pro_cookies.items():
        c.cookies.set(k, v)
    prev = c.get(f"/api/jobs/{job_at}/invoice-preview").json()
    col = [ln for ln in prev["lines"] if ln.get("source_change_order_id") == co["id"]]
    check(len(col) == len(co["lines"]) and {ln["kind"] for ln in col} >= {"labor", "material"},
          f"the invoice carries the Nachtrag's positions with their kinds ({[ln['kind'] for ln in col]})")

    step("Aus Kalkulation hinzufügen (calc_tool-17)")
    both = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "30"}},
                      {"job_key": JOB, "answers": {QKEY: "10"}}], "customer_id": cid}).json()
    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "30"}}], "customer_id": cid})
    qa = r.json()["quotes"][0]
    r = c.post(f"/api/estimate/quote/{qa['id']}/append", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "10"}}], "expected_lines_net": 1})
    check(r.status_code == 409, f"a different price on screen is refused ({r.status_code})")
    r = c.post(f"/api/estimate/quote/{qa['id']}/append", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "10"}}]})
    check(r.status_code == 200, f"appended ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    qa2 = r.json()["quote"]
    check(abs(money(qa2["net_total"]) - money(both["quotes"][0]["net_total"])) < 0.005,
          f"as one quote of both ({qa2['net_total']} = {both['quotes'][0]['net_total']})")
    check(sum(ln["description"].endswith("(weitere Position, 25 %)") for ln in qa2["lines"]) == 1,
          "the second setup merged at 25 %")
    r = c.post(f"/api/estimate/quote/{q['id']}/append", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "10"}}]})
    check(r.status_code == 409, f"an accepted quote is not appended to ({r.status_code})")

    step("§ 650m BGB on a German Verbraucherbauvertrag")
    c.cookies.clear()
    cid_de = pro(c, "DE")
    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "40"}, }],
        "customer_id": cid_de, "country": "DE"})
    check(r.status_code == 201, f"DE quote ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    qde = r.json()["quotes"][0]["id"]
    r = c.patch(f"/api/quotes/{qde}", json={
        "consumer_building_contract": True,
        "payment_plan": [{"label": "Abschlag", "pct": 95, "due": "progress"},
                         {"label": "Schluss", "pct": 5, "due": "acceptance"}]})
    check(r.status_code == 200, f"saved ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    codes = [w["code"] for w in r.json()["plan_warnings"]]
    check(codes == ["650m_cap", "650m_security"], f"warns ({codes})")
    r = c.patch(f"/api/quotes/{qde}", json={"subject_to_funding": True})
    check(r.json()["funding_condition"] == "aufschiebend" and "KfW" in (r.json()["funding_clause"] or ""),
          "the Förderklausel defaults to aufschiebend")

    step("Regie: the invoice from the Stundennachweis (calc_tool-07)")
    job_de = c.get(f"/api/quotes/{qde}").json()["job_id"]
    r = c.put(f"/api/quotes/{qde}/lines", json={"lines": [
        {"position": 1, "kind": "labor", "description": "Malerarbeiten", "qty": 6, "unit": "h",
         "unit_price": 60},
        {"position": 2, "kind": "material", "description": "Farbe und Kleinmaterial", "qty": 1,
         "unit": "psch", "unit_price": 80}]})
    check(r.status_code == 200, f"hour lines ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    r = c.patch(f"/api/quotes/{qde}", json={"pricing_mode": "regie", "subject_to_funding": False,
                                           "payment_plan": None, "consumer_building_contract": False})
    check(r.status_code == 200 and r.json()["pricing_mode"] == "regie", "Regie mode")
    check(c.post(f"/api/quotes/{qde}/send").status_code == 200, "sent")
    r = c.post(f"/api/quotes/{qde}/accept", json={"accepted_by": "Paula Fiktiv"})
    check(r.status_code == 200, f"accepted on site ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    import uuid  # noqa: E402
    for start, end, billable in (("2027-02-03T07:00:00+01:00", "2027-02-03T11:00:00+01:00", True),
                                 ("2027-02-04T08:00:00+01:00", "2027-02-04T11:30:00+01:00", True),
                                 ("2027-02-04T12:00:00+01:00", "2027-02-04T13:00:00+01:00", False)):
        r = c.post(f"/api/jobs/{job_de}/time-logs", json={
            "client_id": str(uuid.uuid4()), "started_at": start, "stopped_at": end,
            "billable": billable})
        check(r.status_code == 201, f"time log ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    r = c.post(f"/api/jobs/{job_de}/draft-invoice")
    check(r.status_code in (200, 201), f"invoice draft ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    inv = r.json().get("invoice") or r.json()
    hours = [ln for ln in inv["lines"] if ln["unit"] == "h"]
    check(len(hours) == 1 and abs(float(hours[0]["qty"]) - 7.5) < 0.001
          and hours[0]["description"].startswith("Arbeitszeit laut Stundennachweis (03.02.–04.02.2027)"),
          f"7.5 billable hours billed at the quoted rate ({[(ln['description'], ln['qty']) for ln in hours]})")
    check(any(ln["description"] == "Farbe und Kleinmaterial" for ln in inv["lines"]), "material stays")

if fails:
    print(f"\n{len(fails)} FAILED")
    for f in fails:
        print("  ·", f)
    sys.exit(1)
print("\nALL PASS")
sys.exit(0)

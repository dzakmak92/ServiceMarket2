"""Wave E P04 through the API, against a scratch database.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_wave_e_p04_db.py

A script, like test_calc_price_guard_db.py. Without DATABASE_URL it skips.

What it pins down:

  · POST /api/estimate carries the § 35a class, "Passt dazu", note targets
    and, for a German Wärmepumpe, the KfW range 8,400-22,400 EUR for an
    application before 01.02.2027 — and the price is the estimator's own;
  · an expected application date from 01.02.2027 gives the lower cap and
    bonus, and a landlord gets the Grundförderung only;
  · GET /api/estimate/packages and POST /api/estimate/package price a
    package as its merged positions;
  · POST /api/estimate/versions returns Gut / Besser / Best, 404 without a
    version axis;
  · GET /api/estimate/jobs?q=Wand entfernen lists the wall job first.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the Wave E P04 test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "wave-e-p04-test-local-only-not-a-secret")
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


def pro(c, country):
    email = f"p04-{country.lower()}-{os.getpid()}@p04-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    city = {"AT": ("1100", "Wien"), "DE": ("10115", "Berlin")}[country]
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": country, "address": "Werkgasse 4", "postal_code": city[0], "city": city[1],
        "contact_person": "Test Betrieb", "company_name": f"Testbetrieb {country}", "lang": "de"})
    assert r.status_code < 400, detail(r)
    r = c.patch("/api/profile/pro", json={"invoice_country": country, "business_country": country})
    assert r.status_code < 400, detail(r)


with TestClient(entry.app) as c:
    pro(c, "DE")

    step("estimate: links and subsidies beside the price")
    r = c.post("/api/estimate", json={"job_key": "heizung.waermepumpe", "answers": {},
                                      "country": "DE", "application_date": "2026-12-24"})
    check(r.status_code == 200, f"estimate ({r.status_code} {detail(r) if r.status_code != 200 else ''})")
    est = r.json()
    plain = E.estimate("heizung.waermepumpe", {}, country="DE")
    check(abs(est["lines_net"] - plain["lines_net"]) < 0.01,
          f"the price is the estimator's ({est['lines_net']} vs {plain['lines_net']})")
    kfw = next((s for s in est.get("subsidies") or [] if s["key"] == "kfw_458"), None)
    check(kfw and kfw["range_eur"] == [8400.0, 22400.0], f"KfW 8,400-22,400 ({kfw and kfw['range_eur']})")
    check(kfw and kfw["valid_until"] == "2027-01-31", "valid for applications until 31.01.2027")
    # P09a added the old oil tank and the yearly service after P04's two.
    check([x["job_key"] for x in est.get("cross_sell") or []]
          == ["heizung.hydraulischer_abgleich", "heizung.heizkoerper",
              "heizung.oeltank_entsorgen", "heizung.wartung"], "Passt dazu")
    check(est.get("tax_35a_class") == "handwerker", "Handwerkerleistung")

    r = c.post("/api/estimate", json={"job_key": "heizung.waermepumpe", "answers": {},
                                      "country": "DE", "application_date": "2027-02-01"})
    kfw = next(s for s in r.json()["subsidies"] if s["key"] == "kfw_458")
    check(kfw["cap_eur"] == 27250 and kfw["kgb_pct"] == 12, f"from 01.02.2027: 27,250 and 12 % ({kfw['cap_eur']})")
    r = c.post("/api/estimate", json={"job_key": "heizung.waermepumpe", "answers": {},
                                      "country": "DE", "application_date": "2026-12-24",
                                      "applicant": {"auftraggeber": "vermieter"}})
    kfw = next(s for s in r.json()["subsidies"] if s["key"] == "kfw_458")
    check(kfw["range_eur"] == [8400.0, 8400.0], f"a landlord: Grundförderung only ({kfw['range_eur']})")

    r = c.post("/api/estimate", json={"job_key": "garten.rasenmaehen", "answers": {}})
    check(r.json().get("tax_35a_class") == "haushaltsnah", "mowing is haushaltsnah")

    step("packages")
    r = c.get("/api/estimate/packages")
    keys = [p["key"] for p in r.json().get("packages") or []]
    check({"mieterwechsel", "bad_teilsanierung", "wohnung_sanieren"} <= set(keys), f"listed ({keys})")
    r = c.post("/api/estimate/package", json={"key": "wohnung_sanieren",
                                              "inputs": {"wohnflaeche": 75}})
    check(r.status_code == 200, f"priced ({r.status_code} {detail(r) if r.status_code != 200 else ''})")
    pk = r.json()
    check(pk["total_net"] > 0 and pk["country"] == "DE" and pk["reference"]["per_m2"] == [1500, 2500],
          f"DE, held against clean-invoice ({pk.get('per_m2_gross')} €/m² gross)")
    check(c.post("/api/estimate/package", json={"key": "nope"}).status_code == 404, "unknown: 404")

    step("versions")
    r = c.post("/api/estimate/versions", json={"job_key": "fenster.tausch", "answers": {}})
    check(r.status_code == 200, f"versions ({r.status_code})")
    vs = r.json().get("versions") or []
    nets = [v["lines_net"] for v in vs]
    check([v["name"] for v in vs] == ["Gut", "Besser", "Best"] and nets == sorted(nets),
          f"Gut < Besser < Best ({nets})")
    check(c.post("/api/estimate/versions", json={"job_key": "maler.innenanstrich", "answers": {}})
          .status_code == 404, "a job without versions: 404")

    step("search")
    r = c.get("/api/estimate/jobs", params={"q": "Wand entfernen"})
    rows = r.json()
    rows = rows if isinstance(rows, list) else (rows.get("jobs") or [])
    check(rows and rows[0]["key"] == "abriss.nichttragende_wand",
          f"'Wand entfernen' -> {[x['key'] for x in rows][:3]}")

print(f"\n{'ALL PASS' if not fails else f'{len(fails)} FAILURE(S)'}")
sys.exit(1 if fails else 0)

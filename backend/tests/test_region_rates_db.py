"""The region factor and "Ihr Satz vs. Markt" through the real routes
(rates-06, rates-15, catalogue Wave D).

The region comes from the request, else from the business's postcode in the
profile; it scales the catalogue hourly rate only, and the pro's own
Stundensatz wins. Needs a scratch database with the demo pro:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_region_rates_db.py
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "region-local-only-not-a-secret")

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from services import estimator as E  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def main() -> int:
    with TestClient(entry.app) as c:
        r = c.post("/api/auth/login", json={"email": "demo@servicemarket.at", "password": "Demo1234!"})
        check(r.status_code == 200, f"demo pro logs in ({r.status_code})")
        tok = (r.json() or {}).get("access_token") or (r.json() or {}).get("token")
        if tok:
            c.headers["Authorization"] = f"Bearer {tok}"

        before = c.get("/api/profile/pro").json()
        country = None
        try:
            r = c.patch("/api/profile/pro", json={"business_postal_code": "1100"})
            check(r.status_code < 400, f"postcode 1100 saved ({r.status_code})")

            meta = c.get("/api/estimate/catalogue").json()
            mr = meta.get("market_rates") or {}
            country = mr.get("country")
            check(country in ("AT", "DE"), f"market rates carry the invoicing country ({country})")
            enabled = [t for t in meta.get("enabled_trades") or [] if t in E.OFFERED_TRADES]
            check(bool(enabled), f"the demo pro has an offered trade ({enabled})")
            trade = enabled[0]
            if country == "AT":
                check(mr.get("region") == "AT-9" and mr.get("region_label") == "Wien",
                      f"1100 is Wien (got {mr.get('region')})")
                el = mr["rates"]["elektrik"]
                check(el["band"] == [76.16, 128.8] and el["sourced"] and el["as_of"] == "2026",
                      f"Markt Wien Elektrik 76.16-128.80 €/h, Stand 2026 ({el})")

            rows = c.get("/api/estimate/jobs", params={"trade": trade}).json()["jobs"]
            check(all(row.get("rate_trade") for row in rows), "job rows say whose rate prices them")
            job = rows[0]["key"]
            qty = E.app_open_qty(E.get_job(job))

            def est(**extra):
                r = c.post("/api/estimate", json={"job_key": job, "answers": {"qty": qty},
                                                  "use_own_rates": False,
                                                  "use_calibration": False, **extra})
                check(r.status_code == 200, f"estimate {extra or ''} ({r.status_code})")
                return r.json()

            nat = E.estimate(job, {"qty": qty}, country=country)
            from_profile = est()
            if country == "AT":
                check(from_profile["region"] == "AT-9" and from_profile["region_factor"]
                      == (1.0 if E.rate_trade(E.get_job(job)) == "rauchfangkehrer" else 1.12),
                      f"the profile postcode prices Wien ({from_profile['region']}, "
                      f"{from_profile['region_factor']})")
                check(from_profile["lines_net"] > nat["lines_net"],
                      f"Wien above the national rate ({from_profile['lines_net']} > {nat['lines_net']})")
                asked = est(region="AT-3")
                check(asked["region"] == "AT-3" and asked["region_factor"] == 0.95,
                      "a region in the request wins over the profile")
                own = est(hourly_rate=90)
                check(own["region_factor"] == 1.0 and own["rate_basis"] == "pro",
                      "the pro's own Stundensatz is never scaled")
                r = c.post("/api/estimate", json={"job_key": job, "answers": {"qty": qty},
                                                  "region": "XX-1"})
                check(r.status_code == 422, f"an unknown region key is refused ({r.status_code})")

            r = c.patch("/api/profile/pro", json={"business_postal_code": ""})
            plain = est()
            check(plain["region"] is None and plain["region_factor"] == 1.0
                  and abs(plain["lines_net"] - nat["lines_net"]) < 0.01,
                  "without a postcode the national catalogue price, unchanged")
        finally:
            c.patch("/api/profile/pro",
                    json={"business_postal_code": before.get("business_postal_code") or ""})
    print("ALL PASS" if not fails else f"{len(fails)} FAIL", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

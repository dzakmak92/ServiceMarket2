#!/usr/bin/env python3
"""Source prospects from Google Maps through treg, one (term, area) at a time.

    TREG_TOKEN=…  SUPABASE_URL=…  SUPABASE_ANON_KEY=…  PROSPECTOR_SECRET=… \
    python source.py grid.json --budget-usd 4.30 --state state.json

Resumable: every finished (term, area) is recorded in the state file and
skipped on the next start. Stops when the budget is spent or treg refuses for
funds. Order: Austria complete, then Germany wave 1 by city size, then
Germany wave 2 by city size.

Results go straight to Postgres through the `prospector_ingest` RPC and are
also appended to a local JSONL file as a backup of what was paid for.
"""
import argparse, gzip, json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from services.prospect_categories import CATEGORIES  # noqa: E402

ENDPOINT = "https://treg.to/call/crawl4ai.google.serp.maps"
CAP = 100         # the provider limit: a list this long means the area holds more

REGION_DE = {
    "Vienna": "Wien", "Styria": "Steiermark", "Upper Austria": "Oberösterreich",
    "Lower Austria": "Niederösterreich", "Carinthia": "Kärnten", "Tyrol": "Tirol",
    "Bavaria": "Bayern", "Hesse": "Hessen", "Lower Saxony": "Niedersachsen",
    "North Rhine-Westphalia": "Nordrhein-Westfalen", "Rhineland-Palatinate": "Rheinland-Pfalz",
    "Saxony": "Sachsen", "Saxony-Anhalt": "Sachsen-Anhalt", "Thuringia": "Thüringen",
    "State of Berlin": "Berlin", "Baden-Wurttemberg": "Baden-Württemberg",
    "Mecklenburg-Western Pomerania": "Mecklenburg-Vorpommern", "Free and Hanseatic City of Hamburg": "Hamburg",
}

LEGAL = [  # (pattern, form, sole proprietor?)
    (r"\bgmbh\s*&\s*co\.?\s*kg\b", "GmbH & Co KG", False),
    (r"\b(gmbh|ges\.?\s?m\.?\s?b\.?\s?h\.?|gesmbh)\b", "GmbH", False),
    (r"\bug\b(\s*\(haftungsbeschränkt\))?", "UG", False),
    (r"\bag\b", "AG", False),
    (r"\bkg\b", "KG", False),
    (r"\bog\b", "OG", False),
    (r"\bohg\b", "OHG", False),
    (r"\bgbr\b", "GbR", False),
    (r"\be\.?\s?u\.?(\s|$)", "e.U.", True),
    (r"\be\.?\s?k\.?(\s|$)", "e.K.", True),
    (r"\b(inh\.|inhaber)\b", "Einzelunternehmen", True),
]
SOCIAL = ("facebook.com", "instagram.com", "linkedin.com", "google.com", "youtube.com",
          "tiktok.com", "herold.at", "gelbeseiten.de", "wko.at", "firmenabc.at", "11880.com",
          "business.site", "linktr.ee", "wa.me")

def legal_form(name):
    low = name.lower()
    for pat, form, sole in LEGAL:
        if re.search(pat, low):
            return form, sole
    return None, None

def domain_of(url):
    if not url:
        return None
    try:
        host = urlparse(url if "//" in url else "//" + url).netloc.lower().split(":")[0]
    except ValueError:
        return None
    host = host[4:] if host.startswith("www.") else host
    if not host or any(host == s or host.endswith("." + s) for s in SOCIAL):
        return None
    return host

class State:
    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()
        self.d = {"done": {}, "spent_micro": 0, "rows": 0, "new": 0, "errors": 0}
        if os.path.exists(path):
            self.d.update(json.load(open(path)))
    def save(self):
        tmp = self.path + ".tmp"
        json.dump(self.d, open(tmp, "w"))
        os.replace(tmp, self.path)

def plan(grid):
    at = [g for g in grid if g["country"] == "AT"]
    de = [g for g in grid if g["country"] == "DE"]
    for g in at:
        for c in CATEGORIES:
            yield g, c
    for wave in (1, 2):
        for g in de:
            for c in CATEGORIES:
                if c[3] == wave:
                    yield g, c

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid")
    ap.add_argument("--budget-usd", type=float, required=True)
    ap.add_argument("--state", default="state.json")
    ap.add_argument("--backup", default="raw.jsonl.gz")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-queries", type=int, default=0)
    a = ap.parse_args()

    grid = json.load(open(a.grid))
    st = State(a.state)
    budget = int(a.budget_usd * 1_000_000)
    stop = threading.Event()
    backup = gzip.open(a.backup, "at", encoding="utf-8")
    sb = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/rpc/prospector_ingest"
    key, secret = os.environ["SUPABASE_ANON_KEY"], os.environ["PROSPECTOR_SECRET"]
    token = os.environ.get("TREG_TOKEN", "proxy-injected")
    sess = threading.local()

    def http():
        if not hasattr(sess, "s"):
            sess.s = requests.Session()
        return sess.s

    def one(job):
        g, c = job
        ckey, _label, _group, wave, term_at, term_de = c
        term = term_at if g["country"] == "AT" else term_de
        jid = f'{term}|{g["area"]}'
        if stop.is_set() or jid in st.d["done"]:
            return
        if st.d["spent_micro"] >= budget:
            stop.set(); return
        rows, cost = None, 0
        for attempt in range(3):
            try:
                r = http().post(ENDPOINT, json={"query": term, "location": g["area"], "limit": 100},
                                headers={"X-Treg-Token": token}, timeout=90)
            except requests.RequestException:
                time.sleep(2 + 3 * attempt); continue
            if r.status_code == 402:
                stop.set(); print("treg: out of funds", flush=True); return
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(4 + 6 * attempt); continue
            if r.status_code != 200:
                break
            cost = int(r.headers.get("X-Treg-Cost-Micro") or 0)
            try:
                rows = r.json().get("rows") or []
            except ValueError:
                rows = None
            break
        if rows is None:
            with st.lock:
                st.d["errors"] += 1
            return
        out, seen = [], set()
        for x in rows:
            pid = x.get("place_id")
            if not pid or pid in seen or not x.get("name"):
                continue
            if x.get("business_status") and x["business_status"] != "operational":
                continue
            if x.get("country") and x["country"] != g["country"]:
                continue          # a border town's neighbours
            seen.add(pid)
            form, sole = legal_form(x["name"])
            out.append({
                "place_id": pid, "name": x["name"][:300],
                "category_key": ckey, "wave": wave,
                "gmaps_category": x.get("category"),
                "address": x.get("address"), "street": x.get("street"),
                "postal_code": x.get("postal_code"), "city": x.get("city"),
                "region": REGION_DE.get(g.get("region"), g.get("region")), "country": g["country"],
                "lat": x.get("latitude"), "lng": x.get("longitude"),
                "phone": x.get("phone"), "website": x.get("website"),
                "domain": domain_of(x.get("website")),
                "rating": x.get("rating"), "review_count": x.get("review_count"),
                "business_status": x.get("business_status"),
                "legal_form": form, "sole_proprietor": sole,
                "source_query": f'{term} · {g["area"]}',
            })
        run = {"category_key": ckey, "term": term, "area": g["area"], "country": g["country"],
               "lat": g["lat"], "lng": g["lng"], "result_count": len(rows),
               "capped": len(rows) >= CAP, "cost_micro": cost}
        new = 0
        for attempt in range(4):
            try:
                r = http().post(sb, json={"p_secret": secret, "p_rows": out, "p_run": run},
                                headers={"apikey": key, "Authorization": "Bearer " + key}, timeout=60)
                if r.status_code == 200:
                    new = r.json().get("new", 0); break
                print("ingest", r.status_code, r.text[:200], flush=True)
            except requests.RequestException as e:
                print("ingest error", e, flush=True)
            time.sleep(3 + 4 * attempt)
        else:
            with st.lock:                         # paid but not stored: keep it in the backup, retry later
                backup.write(json.dumps({"run": run, "rows": out, "stored": False}, ensure_ascii=False) + "\n")
                st.d["spent_micro"] += cost; st.d["errors"] += 1
            return
        with st.lock:
            backup.write(json.dumps({"run": run, "rows": out}, ensure_ascii=False) + "\n")
            st.d["done"][jid] = len(rows)
            st.d["spent_micro"] += cost
            st.d["rows"] += len(out); st.d["new"] += new
            n = len(st.d["done"])
            if n % 25 == 0:
                st.save(); backup.flush()
                print(f'{n} queries · ${st.d["spent_micro"]/1e6:.3f} · {st.d["rows"]} rows · '
                      f'{st.d["new"]} new · {st.d["errors"]} errors · last: {jid}', flush=True)

    jobs = [j for j in plan(grid)]
    if a.max_queries:
        jobs = jobs[: a.max_queries]
    print(f"{len(jobs)} planned, {len(st.d['done'])} already done, budget ${a.budget_usd}", flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, jobs))
    st.save(); backup.close()
    print(f'finished · {len(st.d["done"])} queries · ${st.d["spent_micro"]/1e6:.3f} · '
          f'{st.d["rows"]} rows · {st.d["new"]} new · {st.d["errors"]} errors', flush=True)

if __name__ == "__main__":
    main()

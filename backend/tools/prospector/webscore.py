"""Score the websites of sourced prospects: bad / lacking / good.

Reads prospects whose web_label is 'pending', fetches the homepage plus the
Kontakt and Impressum pages, and writes back a 0-100 score, the label, the
checks behind it and any e-mail address the business publishes. Sites that
only render in a browser get a second pass through headless Chromium.

Resumable: a scored prospect is no longer 'pending', so a second run picks up
where the first one stopped. Polite: one homepage and at most two sub-pages
per business, with an honest User-Agent that says what this is.

    SUPABASE_URL=... SUPABASE_ANON_KEY=... PROSPECTOR_SECRET=... \\
        python webscore.py --workers 48 [--follow]      # fast pass
        python webscore.py --render                     # then the app shells
"""
from __future__ import annotations

import argparse, json, os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from urllib.parse import urlparse

import requests
import urllib3

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from services.webscore import analyse, find_subpages, label_for, is_social, normalise_url  # noqa: E402

urllib3.disable_warnings()
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36 ServiceMarketProspector/1.0 (+https://servicemarket.at)")
HEADERS = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
           "Accept-Language": "de-AT,de;q=0.9,en;q=0.5"}
MAX_BYTES = 700_000


def get(url, timeout=12, verify=True):
    r = requests.get(url, headers=HEADERS, timeout=(6, timeout), stream=True, verify=verify,
                     allow_redirects=True)
    ctype = r.headers.get("content-type", "").lower()
    if "html" not in ctype and "text" not in ctype and ctype:
        r.close()
        return r, ""
    raw = r.raw.read(MAX_BYTES, decode_content=True)
    r.close()
    enc = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else None
    if not enc:
        head = raw[:3000].decode("ascii", "ignore").lower()
        enc = "iso-8859-1" if ("charset=iso-8859" in head or "charset=windows-1252" in head) else "utf-8"
    return r, raw.decode(enc, "replace")


def fetch(url):
    """-> (final_url, html, elapsed_ms, tls_ok) or raises RequestException."""
    t0 = time.time()
    tls_ok = True
    try:
        r, html = get(url)
    except requests.exceptions.SSLError:
        tls_ok = False
        r, html = get(url, verify=False)
    except requests.exceptions.ConnectionError:
        if url.startswith("http://"):
            host = urlparse(url).netloc
            alt = "https://" + (host[4:] if host.startswith("www.") else "www." + host)
            r, html = get(alt)
        else:
            raise
    return r, html, int((time.time() - t0) * 1000), tls_ok


def slim(checks):
    """Store what is true, not every False: a quarter of the bytes per row."""
    return {k: v for k, v in checks.items() if v not in (False, None) and k != "final_url"}


def score_one(row):
    url = normalise_url(row["website"])
    if not url or is_social(url):
        return {"id": row["id"], "web_label": "none", "web_score": None,
                "web_checks": {"social_only": bool(url), "final_url": url[:300]}}
    try:
        r, html, ms, tls_ok = fetch(url)
    except (requests.RequestException, ValueError) as e:
        return {"id": row["id"], "web_label": "unreachable", "web_score": 0,
                "web_checks": {"error": type(e).__name__, "final_url": url[:300]}}
    except Exception as e:  # malformed URLs, decoding surprises
        return {"id": row["id"], "web_label": "unreachable", "web_score": 0,
                "web_checks": {"error": type(e).__name__, "final_url": url[:300]}}
    if r.status_code >= 400 or not html.strip():
        # 403/429 from a bot wall says nothing about the site: leave it unrated.
        blocked = r.status_code in (401, 403, 406, 429, 503)
        return {"id": row["id"], "web_label": "unreachable", "web_score": None if blocked else 0,
                "web_checks": {"http_status": r.status_code, "blocked": blocked, "final_url": r.url[:300]}}
    if is_social(r.url):
        return {"id": row["id"], "web_label": "none", "web_score": None,
                "web_checks": {"social_only": True, "final_url": r.url[:300]}}
    extra = ""
    for sub in find_subpages(html, r.url):
        try:
            _, h = get(sub, timeout=8, verify=tls_ok)
            extra += "\n" + h
        except Exception:
            pass
    res = analyse(r.url, html, extra, ms)
    if not tls_ok:
        res["checks"]["tls_invalid"] = True
        res["score"] = max(0, res["score"] - 10)
        res["label"] = label_for(res["score"])
    out = {"id": row["id"], "web_label": res["label"], "web_score": res["score"],
           "web_checks": slim(res["checks"]), "emails": res["emails"]}
    if res["checks"].get("js_shell"):
        out["_render"] = r.url
    return out


def safe_score(row):
    try:
        return score_one(row)
    except Exception as e:  # one odd page must not stop the run
        return {"id": row["id"], "web_label": "unreachable", "web_score": 0,
                "web_checks": {"error": type(e).__name__}}


WALL = re.compile(r"(?i)just a moment|attention required|access denied|security check|"
                  r"captcha|ddos|bot protection|checking your browser")


def render_pass(results):
    todo = [x for x in results if x.get("_render")]
    if not todo:
        return
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump([x["_render"] for x in todo], f)
    try:
        p = subprocess.run(["node", str(Path(__file__).with_name("render.js")), f.name],
                           capture_output=True, text=True, timeout=60 + 12 * len(todo))
    except Exception:
        return
    finally:
        os.unlink(f.name)
    by_url = {}
    for line in p.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("html"):
            by_url[d["url"]] = d
    for x in todo:
        d = by_url.get(x["_render"])
        if not d:
            continue
        title = re.search(r"(?is)<title[^>]*>(.*?)</title>", d["html"][:20000])
        if title and WALL.search(title.group(1)):
            # A bot wall rendered in a browser is still a wall, not the website.
            x.setdefault("web_checks", {})["challenge"] = True
            continue
        res = analyse(d["final"], d["html"], "", x["web_checks"].get("response_ms"))
        res["checks"]["rendered"] = True
        res["checks"]["js_shell"] = True
        x.update(web_label=res["label"], web_score=res["score"], web_checks=res["checks"],
                 emails=res["emails"] or x.get("emails") or [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=48)
    ap.add_argument("--batch", type=int, default=400)
    ap.add_argument("--follow", action="store_true", help="keep polling while sourcing is still running")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--country", default=None, help="AT or DE; default both")
    ap.add_argument("--deadline", type=int, default=300,
                    help="seconds a batch may take before hanging sites count as unreachable")
    ap.add_argument("--late-unreachable", action="store_true",
                    help="final pass: record sites that miss the deadline as unreachable")
    ap.add_argument("--render", action="store_true",
                    help="run JavaScript-only sites through headless Chromium (slow; do it last)")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1, help="run several processes side by side")
    a = ap.parse_args()
    base = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/rpc/"
    key, secret = os.environ["SUPABASE_ANON_KEY"], os.environ["PROSPECTOR_SECRET"]
    h = {"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"}
    s = requests.Session()

    def rpc(fn, body):
        for attempt in range(5):
            try:
                r = s.post(base + fn, json={"p_secret": secret, **body}, headers=h, timeout=120)
                if r.status_code < 300:
                    return r.json() if r.text else None
                print("rpc", fn, r.status_code, r.text[:200], flush=True)
            except requests.RequestException as e:
                print("rpc", fn, type(e).__name__, flush=True)
            time.sleep(3 + 5 * attempt)
        raise SystemExit("database unreachable")

    done, tally, idle, cursor, deferred = 0, {}, 0, None, set()
    if True:
        while True:
            rows = rpc("prospector_web_batch", {"p_after": cursor, "p_limit": a.batch,
                                                "p_shard": a.shard, "p_shards": a.shards,
                                                "p_country": a.country})
            if not rows:
                if cursor is not None and not a.follow:
                    break
                if cursor is None or idle >= 40:
                    if not a.follow or idle >= 40:
                        break
                # End of the id range: wait for sourcing to add more, then rescan.
                cursor = None
                idle += 1
                time.sleep(30)
                continue
            cursor = rows[-1]["id"]
            rows = [r for r in rows if r["id"] not in deferred]
            if not rows:
                continue
            # A fresh pool per batch with a hard deadline: a site that hangs in the
            # proxy tunnel is left pending instead of blocking the whole run.
            pool = ThreadPoolExecutor(a.workers)
            futs = {pool.submit(safe_score, r): r for r in rows}
            fin, late = wait(futs, timeout=a.deadline)
            pool.shutdown(wait=False, cancel_futures=True)
            results = [f.result() for f in fin]
            if a.late_unreachable:
                # Final pass: a site that has not answered by the deadline counts as down.
                results += [{"id": futs[f]["id"], "web_label": "unreachable", "web_score": 0,
                             "web_checks": {"error": "Timeout"}} for f in late]
            else:
                # Sites still hanging stay pending and are skipped for the rest of this run.
                deferred.update(futs[f]["id"] for f in late)
            if a.render:
                render_pass(results)
            else:
                # App shells wait for the browser pass (--render) and stay pending.
                deferred.update(x["id"] for x in results if x.get("_render"))
                results = [x for x in results if not x.get("_render")]
            for x in results:
                x.pop("_render", None)
                if x.get("emails"):
                    x["email"] = x["emails"][0]
                tally[x["web_label"]] = tally.get(x["web_label"], 0) + 1
            for i in range(0, len(results), 200):
                rpc("prospector_web_update", {"p_rows": results[i:i + 200]})
            if results:
                idle = 0
            done += len(results)
            print(f"{done} scored · {tally} · {len(deferred)} deferred", flush=True)
            if a.limit and done >= a.limit:
                break
    print("finished", done, tally, flush=True)
    os._exit(0)  # stuck fetch threads must not keep the process alive


if __name__ == "__main__":
    main()

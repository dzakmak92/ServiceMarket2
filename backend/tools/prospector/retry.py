"""Second, more patient look at websites recorded as unreachable.

The first pass gives each site one quick request. Many "unreachable" sites
only fail that: a deep link that now 404s while the home page works, a host
that answers on www.* but not the bare domain (or on http only), a slow
shared server, or a bot wall that turns away scripts but not browsers.

This pass tries the home page, the www/non-www twin and plain http with
longer timeouts, and opens bot-walled or empty pages in headless Chromium.
Every row it touches is marked `retried`, so it is never picked up twice.

    SUPABASE_URL=... SUPABASE_ANON_KEY=... PROSPECTOR_SECRET=... \\
        python retry.py --shard 0 --shards 4
"""
from __future__ import annotations

import argparse, os, sys, time
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urlparse

import requests

sys.path.insert(0, os.path.dirname(__file__))
import webscore as ws  # noqa: E402

_get = ws.get
ws.get = lambda url, timeout=25, verify=True: _get(url, timeout=timeout, verify=verify)

BLOCKED = {401, 403, 406, 429, 503}


def candidates(website: str) -> list[str]:
    url = ws.normalise_url(website)
    if not url:
        return []
    p = urlparse(url)
    host = p.netloc
    twin = host[4:] if host.startswith("www.") else "www." + host
    out = [url, f"https://{host}/", f"https://{twin}/", f"http://{host}/", f"http://{twin}/"]
    seen, uniq = set(), []
    for u in out:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq


def retry_one(row: dict) -> dict:
    last = None
    render_target = None
    for u in candidates(row["website"]):
        res = ws.safe_score({"id": row["id"], "website": u})
        if res["web_label"] != "unreachable":
            res.setdefault("web_checks", {})["retried"] = True
            return res
        last = res
        chk = res.get("web_checks") or {}
        if render_target is None and (chk.get("http_status") in BLOCKED or chk.get("http_status") == 200):
            render_target = chk.get("final_url") or u
    last = last or {"id": row["id"], "web_label": "unreachable", "web_score": 0, "web_checks": {}}
    last.setdefault("web_checks", {})["retried"] = True
    if render_target:
        last["_render"] = render_target
    return last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=30)
    ap.add_argument("--batch", type=int, default=150)
    ap.add_argument("--deadline", type=int, default=240)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    a = ap.parse_args()

    base = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/rpc/"
    key, secret = os.environ["SUPABASE_ANON_KEY"], os.environ["PROSPECTOR_SECRET"]
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    s = requests.Session()

    def rpc(fn, body):
        for attempt in range(6):
            try:
                r = s.post(base + fn, json={"p_secret": secret, **body}, headers=h, timeout=120)
                if r.status_code < 300:
                    return r.json() if r.text else None
                print("rpc", fn, r.status_code, r.text[:200], flush=True)
            except requests.RequestException as e:
                print("rpc", fn, type(e).__name__, flush=True)
            time.sleep(3 + 5 * attempt)
        raise SystemExit("database unreachable")

    done, tally, cursor = 0, {}, None
    while True:
        rows = rpc("prospector_retry_batch", {"p_after": cursor, "p_limit": a.batch,
                                               "p_shard": a.shard, "p_shards": a.shards})
        if not rows:
            break
        cursor = rows[-1]["id"]
        pool = ThreadPoolExecutor(a.workers)
        futs = {pool.submit(retry_one, r): r for r in rows}
        fin, late = wait(futs, timeout=a.deadline)
        pool.shutdown(wait=False, cancel_futures=True)
        results = [f.result() for f in fin] + [
            {"id": futs[f]["id"], "web_label": "unreachable", "web_score": 0,
             "web_checks": {"error": "Timeout", "retried": True}} for f in late]
        ws.render_pass(results)
        for x in results:
            x.pop("_render", None)
            x.setdefault("web_checks", {})["retried"] = True
            if x.get("emails"):
                x["email"] = x["emails"][0]
            tally[x["web_label"]] = tally.get(x["web_label"], 0) + 1
        for i in range(0, len(results), 200):
            rpc("prospector_web_update", {"p_rows": results[i:i + 200]})
        done += len(results)
        print(f"{done} retried · {tally}", flush=True)
    print("finished", done, tally, flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()

"""Pass B helpers: choose the reference sites to render, and lay their screenshots out on contact sheets.

    python refsheet.py pick  --feat 'feat_*.jsonl' --per-trade 32 --out picks.json
    node refvisual.js picks.json shots/ > visual.jsonl
    python refsheet.py sheets --visual visual.jsonl --shots shots/ --out sheets/ --per-sheet 16

The pick favours well-reviewed businesses whose markup already shows modern craft (fluid type,
CSS grid, self-hosted fonts, motion, reviews, a contact path), so the sheets show the upper end of
each trade rather than a random sample.
"""
from __future__ import annotations

import argparse, glob, json
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse


def modern(r):
    return sum([
        bool(r.get("clamp")), bool(r.get("css_grid")), bool(r.get("font_selfhosted")), not r.get("gfonts_remote"),
        bool(r.get("motion")), bool(r.get("reviews_widget")), r.get("tel", 0) > 0, r.get("forms", 0) > 0,
        bool(r.get("reduced_motion")), r.get("img_webp", 0) > 0, bool(r.get("h1")), len(r.get("sections") or []) >= 4,
    ])


def pick(a):
    best = defaultdict(list)
    seen = set()
    # trades sourced without Google ratings: rank by site quality alone
    unrated = set(filter(None, (a.unrated or "").split(",")))
    for path in glob.glob(a.feat):
        for line in open(path):
            r = json.loads(line)
            if "err" in r or not r.get("url"):
                continue
            host = urlparse(r["url"]).netloc.lower().removeprefix("www.")
            if host in seen:
                continue
            seen.add(host)
            if r["t"] not in unrated and ((r.get("ra") or 0) < 4.5 or (r.get("rv") or 0) < 10):
                continue
            best[r["t"]].append(r)
    picks = []
    for t, rows in best.items():
        rows.sort(key=lambda r: (modern(r), min(r.get("rv") or 0, 150), r.get("ws") or 0), reverse=True)
        for r in rows[:a.per_trade]:
            picks.append({"id": r["id"], "url": r["url"], "trade": t, "country": r.get("c"),
                          "reviews": r.get("rv"), "rating": r.get("ra")})
    Path(a.out).write_text(json.dumps(picks, ensure_ascii=False))
    print(f"{len(picks)} picks across {len(best)} trades")


def sheets(a):
    from PIL import Image, ImageDraw, ImageFont
    recs = list({(r := json.loads(l))["id"]: r for l in open(a.visual)}.values())
    if a.trades:
        recs = [r for r in recs if r["trade"] in a.trades.split(",")]
    by = defaultdict(list)
    for r in recs:
        if not r.get("error") and (Path(a.shots) / f"{r['id']}-d.jpg").exists():
            by[r["trade"]].append(r)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    W, H, LBL, COLS = 480, 300, 34, 4
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except Exception:
        font = ImageFont.load_default()
    index = {}
    for t, rows in sorted(by.items()):
        for s in range(0, len(rows), a.per_sheet):
            chunk = rows[s:s + a.per_sheet]
            rows_n = (len(chunk) + COLS - 1) // COLS
            sheet = Image.new("RGB", (COLS * W, rows_n * (H + LBL)), "white")
            d = ImageDraw.Draw(sheet)
            for i, r in enumerate(chunk):
                x, y = (i % COLS) * W, (i // COLS) * (H + LBL)
                im = Image.open(Path(a.shots) / f"{r['id']}-d.jpg").convert("RGB")
                im.thumbnail((W - 8, H - 8))
                sheet.paste(im, (x + 4, y + 4))
                n = s + i + 1
                host = urlparse(r["url"]).netloc.removeprefix("www.")[:38]
                d.text((x + 6, y + H + 2), f"{t[:3].upper()}{n:02d} {host}", fill="black", font=font)
                d.text((x + 6, y + H + 17), f"LCP {r.get('lcp', 0) / 1000:.1f}s anim {r.get('anim_peak', 0)} {(r.get('h1s') or {}).get('font', '')[:18]}",
                       fill="#555", font=font)
                index[f"{t[:3].upper()}{n:02d}"] = {"url": r["url"], "id": r["id"], "trade": t,
                                                     "mobile_shot": f"{r['id']}-m.jpg"}
            name = out / f"{t}-{s // a.per_sheet + 1}.jpg"
            sheet.save(name, quality=72)
    old = json.loads((out / "index.json").read_text()) if (out / "index.json").exists() else {}
    (out / "index.json").write_text(json.dumps({**old, **index}, indent=1))
    print(f"{sum(len(v) for v in by.values())} sites on sheets in {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick"); p.add_argument("--feat", required=True); p.add_argument("--per-trade", type=int, default=32); p.add_argument("--out", required=True); p.add_argument("--unrated", default="")
    s = sub.add_parser("sheets"); s.add_argument("--visual", required=True); s.add_argument("--shots", required=True); s.add_argument("--trades", default="")
    s.add_argument("--out", required=True); s.add_argument("--per-sheet", type=int, default=16)
    a = ap.parse_args()
    pick(a) if a.cmd == "pick" else sheets(a)

#!/usr/bin/env python3
"""Build the search grid (areas to ask Google Maps about) from GeoNames dumps.

    python build_grid.py AT.txt DE.txt admin1CodesASCII.txt > grid.json

Austria: every district seat plus every place of 5,000+ inhabitants, plus the
Vienna districts. Germany: places and city boroughs by population, largest
first, so a fixed budget covers the most businesses.
"""
import json, math, sys

def load(path):
    out = []
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if f[6] != "P":
            continue
        out.append({"name": f[1], "lat": float(f[4]), "lng": float(f[5]), "code": f[7],
                    "cc": f[8], "adm1": f[10], "pop": int(f[14] or 0)})
    return out

def km(a, b):
    dx = (a["lng"] - b["lng"]) * 111 * math.cos(math.radians(a["lat"]))
    dy = (a["lat"] - b["lat"]) * 111
    return math.hypot(dx, dy)

def main():
    at, de = load(sys.argv[1]), load(sys.argv[2])
    adm = {}
    for line in open(sys.argv[3], encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        adm[f[0]] = f[1]
    grid = []
    for cc, places, country, minpop in (("AT", at, "Österreich", 5000), ("DE", de, "Deutschland", 20000)):
        big = [p for p in places if p["code"] != "PPLX" and p["pop"] >= 250000]
        seen = set()
        picked = []
        for p in places:
            seat = p["code"] in ("PPLC", "PPLA", "PPLA2") or (cc == "AT" and p["code"] == "PPLA3" and p["pop"] >= 2500)
            if p["code"] == "PPLX":
                parent = next((b for b in big if km(p, b) < 18), None)
                if not parent or p["pop"] < (15000 if cc == "AT" else 40000):
                    continue
                area = f'{p["name"]}, {parent["name"]}, {country}'
            elif p["pop"] >= minpop or seat:
                area = f'{p["name"]}, {adm.get(cc + "." + p["adm1"], "")}, {country}'.replace(", ,", ",")
            else:
                continue
            if area in seen:
                continue
            seen.add(area)
            picked.append({"area": area, "country": cc, "region": adm.get(cc + "." + p["adm1"]),
                           "lat": p["lat"], "lng": p["lng"], "pop": p["pop"]})
        picked.sort(key=lambda x: -x["pop"])
        # drop places within 4 km of a larger one already kept: the same result list
        kept = []
        for p in picked:
            if any(km(p, k) < 4 for k in kept):
                continue
            kept.append(p)
        grid += kept
    json.dump(grid, sys.stdout, ensure_ascii=False)

if __name__ == "__main__":
    main()

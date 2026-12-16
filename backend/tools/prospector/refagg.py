"""Aggregate the reference-site features (refsites.py) into the hosting-manager skill.

Writes, under the skill directory:
  references/data/findings.json      every aggregate, for scripts and later batches
  references/findings-overview.md    cross-trade comparison
  references/trades/<trade>.md       one data playbook per trade
and refreshes the block between the findings markers in SKILL.md.

"Top performers" are sites whose business has >= 20 Google reviews at >= 4.7 stars:
the closest thing in the data to "a site that works for a business that wins".
Lift = share among top performers / share among the rest. It shows what travels with
success, not what causes it; small groups (< 30) get no lift.

    python refagg.py --feat '/path/feat_*.jsonl' --skill .claude/skills/hosting-manager --batch 3
"""
from __future__ import annotations

import argparse, glob, json, re, statistics as st
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

TRADES = {
    "elektrik": "Elektriker / Elektrotechnik",
    "reinigung": "Reinigung / Gebäudereinigung",
    "garten": "Garten- und Landschaftsbau",
    "sanitaer": "Sanitär / Installateur",
    "werbetechnik": "Werbetechnik / Beschriftung",
    "hausmeister": "Hausmeisterservice / Hausbetreuung",
    "heizung": "Heizung / Klima / Wärmepumpe",
    "maler": "Maler / Anstreicher",
    "boden": "Bodenleger / Parkett",
    "fliesen": "Fliesenleger",
    "folierung": "Fahrzeugfolierung / Scheibentönung",
    "aufbereitung": "Fahrzeugaufbereitung / Detailing",
    "tischler": "Tischler / Schreiner",
    "pv": "Photovoltaik / Solar",
    "lack": "Lackiererei / Karosserie",
    "fenster": "Fenster und Türen",
    "kfz": "Kfz-Werkstatt",
    "dach": "Dachdecker",
    "schluessel": "Schlüsseldienst / Aufsperrdienst",
    "zimmerer": "Zimmerei / Holzbau",
    "sonnenschutz": "Sonnenschutz / Rollladen / Markisen",
    "umzug": "Umzugsunternehmen",
    "zweirad": "Fahrrad- und Zweiradwerkstatt",
    "klima": "Klima- und Kältetechnik",
    "trockenbau": "Trockenbau",
    "entruempelung": "Entrümpelung / Haushaltsauflösung",
    "spengler": "Spengler / Klempner (Bauspenglerei)",
    "pflaster": "Pflasterbau / Wegebau",
    "zaun": "Zaunbau / Tore",
    "metallbau": "Metallbau / Schlosserei",
}
SECTION_LABEL = {
    "leistungen": "Leistungen", "ueber_uns": "Über uns", "referenzen": "Referenzen / Galerie",
    "bewertungen": "Bewertungen", "kontakt": "Kontakt / Anfrage", "faq": "FAQ", "ablauf": "Ablauf / Schritte",
    "team": "Team", "karriere": "Karriere / Jobs", "einzugsgebiet": "Einsatzgebiet", "notdienst": "Notdienst",
    "preise": "Preise", "zertifikate": "Zertifikate / Partner", "vorteile": "Vorteile / Warum wir",
    "news": "News / Ratgeber", "foerderung": "Förderung",
}
FLAGS = [  # key, label, predicate
    ("tel", "Klickbare Telefonnummer (tel:)", lambda r: r.get("tel", 0) > 0),
    ("whatsapp", "WhatsApp-Link", lambda r: r.get("whatsapp")),
    ("form", "Formular auf der Startseite", lambda r: r.get("forms", 0) > 0),
    ("form_upload", "Foto-Upload im Formular", lambda r: r.get("form_upload")),
    ("booking", "Online-Termin / Buchung", lambda r: r.get("booking")),
    ("calc", "Rechner / Konfigurator", lambda r: r.get("calc")),
    ("chat", "Chat-Widget", lambda r: r.get("chat")),
    ("reviews_widget", "Bewertungs-Widget / -Siegel", lambda r: bool(r.get("reviews_widget"))),
    ("proof_count", "Zahlen-Beweis (x Kunden/Projekte)", lambda r: r.get("proof_count")),
    ("since", "Gründungsjahr genannt", lambda r: bool(r.get("since"))),
    ("years_exp", "Jahre Erfahrung genannt", lambda r: bool(r.get("years_exp"))),
    ("opening_hours", "Öffnungszeiten", lambda r: r.get("opening_hours")),
    ("price_shown", "Preise / ab-Preise sichtbar", lambda r: r.get("price_shown")),
    ("map", "Karte eingebettet", lambda r: r.get("iframe_map")),
    ("video", "Video (eigenes oder YouTube)", lambda r: r.get("video", 0) > 0 or r.get("yt_embed")),
    ("video_bg", "Autoplay-Hintergrundvideo", lambda r: r.get("video_autoplay", 0) > 0),
    ("h1_one", "Genau eine H1", lambda r: r.get("n_h1") == 1),
    ("h1_city", "Ort in der H1", lambda r: r.get("h1_city")),
    ("h1_trade", "Gewerk in der H1", lambda r: r.get("h1_trade")),
    ("meta_desc", "Meta-Description", lambda r: r.get("meta_desc", 0) > 50),
    ("og_img", "Open-Graph-Bild", lambda r: r.get("og_img")),
    ("schema_lb", "LocalBusiness-Schema (JSON-LD)", lambda r: any(t.endswith("Business") or t in (
        "LocalBusiness", "HomeAndConstructionBusiness", "Electrician", "Plumber", "HousePainter",
        "HVACBusiness", "RoofingContractor", "GeneralContractor", "Organization", "ProfessionalService")
        for t in r.get("ld", []))),
    ("schema_faq", "FAQ-Schema", lambda r: "FAQPage" in r.get("ld", [])),
    ("gfonts_remote", "Google Fonts extern geladen (DSGVO-Risiko)", lambda r: r.get("gfonts_remote")),
    ("font_selfhosted", "Schriften selbst gehostet", lambda r: r.get("font_selfhosted")),
    ("consent", "Consent-Tool erkannt", lambda r: bool(r.get("consent"))),
    ("tracking", "Tracking (GA/GTM/Pixel)", lambda r: bool(r.get("tracking"))),
    ("barrierefrei", "Barrierefreiheit erwähnt", lambda r: r.get("barrierefrei")),
    ("img_webp", "WebP-Bilder", lambda r: r.get("img_webp", 0) > 0),
    ("img_lazy", "Lazy Loading", lambda r: r.get("img_lazy", 0) > 0),
    ("img_srcset", "Responsive Bilder (srcset)", lambda r: r.get("img_srcset", 0) > 0),
    ("motion_any", "Scroll-/Einblend-Animationen", lambda r: bool(set(r.get("motion", [])) & {
        "gsap", "aos", "animate_css", "wow", "elementor_motion", "divi_motion", "lottie", "locomotive",
        "lenis", "framer", "scrolltrigger"}) or bool(r.get("anim_names"))),
    ("slider", "Slider / Karussell", lambda r: bool(set(r.get("motion", [])) & {
        "swiper", "slick", "owl", "revslider", "splide", "smartslider"})),
    ("parallax", "Parallax", lambda r: "parallax" in r.get("motion", [])),
    ("counter", "Zähler-Animation", lambda r: "typed_counter" in r.get("motion", [])),
    ("hover_transform", "Hover-Bewegung (transform)", lambda r: r.get("hover_transform", 0) > 0),
    ("reduced_motion", "prefers-reduced-motion beachtet", lambda r: r.get("reduced_motion")),
    ("gradients", "Verläufe", lambda r: r.get("gradients", 0) > 0),
    ("shadows", "Schatten", lambda r: r.get("shadows", 0) > 2),
    ("backdrop", "Glas-Effekt (backdrop-filter)", lambda r: r.get("backdrop")),
    ("clamp", "Fluide Typografie (clamp)", lambda r: r.get("clamp")),
    ("css_grid", "CSS Grid", lambda r: r.get("css_grid")),
    ("dark_bg", "Dunkler Seitenhintergrund", lambda r: r.get("dark_bg")),
    ("social", "Social-Media-Links", lambda r: bool(r.get("social"))),
    ("du", "Du-Ansprache", lambda r: r.get("register") == "du"),
    ("karriere_nav", "Karriere im Menü", lambda r: any(re.search(r"karriere|jobs|stellen", x) for x in r.get("nav", []))),
]
NAV_TYPES = [
    ("leistungen", r"leistung|service|angebot|was wir"), ("ueber_uns", r"über uns|ueber uns|unternehmen|wir\b|firma|team|philosophie"),
    ("referenzen", r"referenz|projekt|galerie|gallery|portfolio|arbeiten"), ("kontakt", r"kontakt|anfrage"),
    ("karriere", r"karriere|jobs|stellen|ausbildung"), ("bewertungen", r"bewertung|kundenstimm|rezension"),
    ("faq", r"faq|fragen"), ("news", r"news|aktuell|blog|ratgeber"), ("notdienst", r"notdienst|notfall"),
    ("preise", r"preis|kosten"), ("foerderung", r"förder"), ("downloads", r"download"), ("shop", r"shop"),
]
NAV_TYPES = [(k, re.compile(p)) for k, p in NAV_TYPES]
CTA_LABEL = {"anrufen": "Anrufen", "whatsapp": "WhatsApp", "angebot": "Angebot anfordern", "anfrage": "Anfrage",
             "termin": "Termin / Besichtigung", "beratung": "Beratung", "rueckruf": "Rückruf", "kontakt": "Kontakt",
             "rechner": "Rechner", "mehr": "Mehr erfahren / Entdecken", "other": "Sonstiges"}
NAV_JUNK = re.compile(r"^(home|startseite|start|menü|menu|impressum|datenschutz.*|agb|zum inhalt springen|"
                      r"skip.*|back to top|nach oben|instagram|facebook|de|en|suche|search|login|anmelden|×|x)$")


def pct(n, d):
    return round(100 * n / d, 1) if d else 0.0


def med(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(st.median(xs), 1) if xs else None


def is_top(r):
    return (r.get("rv") or 0) >= 20 and (r.get("ra") or 0) >= 4.7


def load(pattern):
    rows, errs, seen = [], Counter(), set()
    for path in sorted(glob.glob(pattern)):
        for line in open(path):
            try:
                r = json.loads(line)
            except Exception:
                continue
            if "err" in r:
                errs[r["err"].split("_")[0] if r["err"].startswith("http") else r["err"]] += 1
                continue
            host = urlparse(r.get("url", "")).netloc.lower().removeprefix("www.")
            if not host or host in seen:  # one listing per site: portals and chains count once
                errs["duplicate_host"] += 1
                continue
            seen.add(host)
            rows.append(r)
    # "opensans" and "open sans" are the same family: map space-less spellings to the spaced one.
    # The most common spelling wins, so a stray "robo to" cannot rename "roboto".
    spell = Counter(f for r in rows for f in r.get("fonts") or [])
    spaced = {}
    for f, c in spell.most_common():
        spaced.setdefault(f.replace(" ", ""), f)
    for r in rows:
        if r.get("fonts"):
            r["fonts"] = list(dict.fromkeys(spaced.get(f, f) for f in r["fonts"]))
        # keyframes defined by animate.css and spinners, not used as entrance effects
        r["anim_names"] = [x for x in r.get("anim_names", []) if x not in ("pulse",)]
    return rows, errs


def aggregate(rows):
    n = len(rows)
    top = [r for r in rows if is_top(r)]
    rest = [r for r in rows if not is_top(r)]
    A = {"n": n, "n_top": len(top)}

    flags = {}
    for key, label, fn in FLAGS:
        a = sum(1 for r in rows if fn(r))
        t = sum(1 for r in top if fn(r))
        o = sum(1 for r in rest if fn(r))
        pt, po = pct(t, len(top)), pct(o, len(rest))
        flags[key] = {"label": label, "all": pct(a, n), "top": pt, "rest": po,
                      "lift": round(pt / po, 2) if len(top) >= 30 and po > 0 else None}
    A["flags"] = flags

    # section types: share of sites, median relative position -> canonical order
    sec_share, sec_pos, sec_top = Counter(), defaultdict(list), Counter()
    seqs = Counter()
    for r in rows:
        s = r.get("sections") or []
        for i, k in enumerate(dict.fromkeys(s)):
            sec_share[k] += 1
            sec_pos[k].append(i / max(1, len(s) - 1) if len(s) > 1 else 0.5)
            if is_top(r):
                sec_top[k] += 1
        if len(s) >= 3:
            seqs[" > ".join(list(dict.fromkeys(s))[:6])] += 1
    A["sections"] = sorted(
        [{"key": k, "label": SECTION_LABEL.get(k, k), "share": pct(c, n), "top": pct(sec_top[k], len(top)),
          "pos": round(st.median(sec_pos[k]), 2)} for k, c in sec_share.items()], key=lambda x: x["pos"])
    A["section_count_med"] = med([len(r.get("sections") or []) for r in rows])
    A["sequences"] = seqs.most_common(8)

    nav_types, nav_labels = Counter(), Counter()
    for r in rows:
        got = set()
        for lab in r.get("nav", []):
            if NAV_JUNK.match(lab):
                continue
            nav_labels[lab] += 1
            for k, rx in NAV_TYPES:
                if rx.search(lab):
                    got.add(k)
                    break
        nav_types.update(got)
    A["nav_pages"] = [(k, pct(c, n)) for k, c in nav_types.most_common()]
    A["nav_labels"] = nav_labels.most_common(25)
    A["nav_len_med"] = med([len([x for x in r.get("nav", []) if not NAV_JUNK.match(x)]) for r in rows])

    cta_texts, first_kind, kinds_top = Counter(), Counter(), Counter()
    for r in rows:
        for t in r.get("cta", [])[:6]:
            t2 = re.sub(r"[→›»>✓★▾▸→\s]+$", "", t.strip()).strip()
            if 2 <= len(t2) <= 40 and not re.match(r"^[\d\s+()/-]+$", t2):
                cta_texts[t2.lower()] += 1
        ks = [k for k in r.get("cta_kind", []) if k not in ("mehr", "other")]
        if ks:
            first_kind[ks[0]] += 1
            if is_top(r):
                kinds_top[ks[0]] += 1
    tot_fk = sum(first_kind.values())
    A["cta_texts"] = cta_texts.most_common(25)
    A["cta_primary"] = [(CTA_LABEL[k], pct(c, tot_fk)) for k, c in first_kind.most_common()]
    A["cta_none"] = pct(sum(1 for r in rows if not r.get("cta")), n)

    trust = Counter(t for r in rows for t in r.get("trust", []))
    trust_top = Counter(t for r in top for t in r.get("trust", []))
    trust_rest = Counter(t for r in rest for t in r.get("trust", []))
    A["trust"] = [{"key": k, "all": pct(c, n), "top": pct(trust_top[k], len(top)),
                   "lift": round(pct(trust_top[k], len(top)) / pct(trust_rest[k], len(rest)), 2)
                   if len(top) >= 30 and trust_rest[k] else None} for k, c in trust.most_common()]
    A["review_widgets"] = Counter(w for r in rows for w in r.get("reviews_widget", [])).most_common(8)

    A["builders"] = [(k, pct(c, n)) for k, c in Counter(b for r in rows for b in r.get("builder", [])).most_common(14)]
    A["themes"] = Counter(r["theme"] for r in rows if r.get("theme")).most_common(12)
    A["consent_tools"] = [(k, pct(c, n)) for k, c in Counter(x for r in rows for x in r.get("consent", [])).most_common(10)]
    A["tracking"] = [(k, pct(c, n)) for k, c in Counter(x for r in rows for x in r.get("tracking", [])).most_common(8)]
    A["motion_libs"] = [(k, pct(c, n)) for k, c in Counter(m for r in rows for m in r.get("motion", [])).most_common(16)]
    A["anim_names"] = Counter(a for r in rows for a in r.get("anim_names", [])).most_common(14)

    fonts = Counter(f for r in rows for f in (r.get("fonts") or [])[:2])
    fonts_top = Counter(f for r in top for f in (r.get("fonts") or [])[:2])
    A["fonts"] = [(f, pct(c, n), pct(fonts_top[f], len(top))) for f, c in fonts.most_common(20)]
    A["google_fonts"] = Counter(f for r in rows for f in r.get("gfonts", [])).most_common(15)
    pairs = Counter()
    for r in rows:
        fs = (r.get("fonts") or [])[:2]
        if len(fs) == 2 and fs[0] != fs[1]:
            pairs[" + ".join(fs)] += 1
    A["font_pairs"] = pairs.most_common(10)

    fam = Counter(r.get("primary_fam") for r in rows if r.get("primary_fam"))
    fam_top = Counter(r.get("primary_fam") for r in top if r.get("primary_fam"))
    tf = sum(fam.values())
    tt = sum(fam_top.values())
    A["color_families"] = [(k, pct(c, tf), pct(fam_top[k], tt)) for k, c in fam.most_common()]
    A["primary_colors"] = Counter(r["primary"] for r in rows if r.get("primary")).most_common(16)
    A["radius_med"] = med([r.get("radius_med") for r in rows])
    radius_bins = Counter()
    for r in rows:
        x = r.get("radius_med")
        if x is None:
            continue
        radius_bins["0-2px (eckig)" if x <= 2 else "3-8px (leicht)" if x <= 8 else "9-20px (weich)" if x <= 20 else ">20px (pill)"] += 1
    rb = sum(radius_bins.values())
    A["radius"] = [(k, pct(c, rb)) for k, c in radius_bins.most_common()]

    A["numbers"] = {
        "html_kb": med([r.get("kb") for r in rows]), "scripts": med([r.get("n_js") for r in rows]),
        "stylesheets": med([r.get("n_css") for r in rows]), "images": med([r.get("n_img") for r in rows]),
        "words": med([r.get("words") for r in rows]), "words_top": med([r.get("words") for r in top]),
        "h1_words": med([r.get("h1_words") for r in rows]), "form_fields": med([r.get("form_fields") for r in rows if r.get("forms")]),
        "response_ms": med([r.get("ms") for r in rows]), "since_year": med([r.get("since") for r in rows]),
        "keyframes": med([r.get("keyframes") for r in rows]), "transitions": med([r.get("transitions") for r in rows]),
    }
    reg = Counter(r.get("register") for r in rows)
    A["register"] = [(k, pct(c, n)) for k, c in reg.most_common()]
    return A


def examples(rows, k=12):
    """Strong references: well-reviewed businesses whose sites carry the most of what top sites share."""
    good = [r for r in rows if (r.get("ra") or 0) >= 4.6 and (r.get("rv") or 0) >= 15 and r.get("h1")]

    def richness(r):
        return sum([r.get("tel", 0) > 0, r.get("forms", 0) > 0, bool(r.get("sections") and len(r["sections"]) >= 4),
                    bool(r.get("reviews_widget")), bool(r.get("motion")), r.get("h1_city", False),
                    r.get("meta_desc", 0) > 50, not r.get("gfonts_remote"), bool(r.get("trust"))])
    good.sort(key=lambda r: (richness(r), r.get("ws") or 0, r.get("rv") or 0), reverse=True)
    out = []
    for r in good[:k]:
        out.append({"url": r["url"].split("?")[0], "country": r.get("c"), "reviews": r.get("rv"), "rating": r.get("ra"),
                    "h1": (r.get("h1") or [""])[0][:100], "sections": r.get("sections", [])[:8],
                    "cta": (r.get("cta") or [])[:3], "primary": r.get("primary"), "fonts": (r.get("fonts") or [])[:2],
                    "motion": r.get("motion", [])[:5], "builder": r.get("builder", [])[:3]})
    return out


def hero_lines(rows, k=14):
    tops = [r for r in rows if is_top(r) and r.get("h1") and 3 <= (r.get("h1_words") or 0) <= 12]
    tops.sort(key=lambda r: (bool(r.get("h1_city")) + bool(r.get("h1_trade")), r.get("rv") or 0), reverse=True)
    seen, out = set(), []
    for r in tops:
        h = r["h1"][0]
        if h.lower() not in seen:
            seen.add(h.lower())
            out.append(h)
        if len(out) >= k:
            break
    return out


def visual_summary(recs):
    """Pass B: what a real browser shows for the strongest reference sites of a trade."""
    ok = [r for r in recs if not r.get("error")]
    if not ok:
        return None
    def px(v):
        try:
            return float(str(v).replace("px", ""))
        except ValueError:
            return None
    fonts = Counter((r.get("h1s") or {}).get("font", "").lower() for r in ok if r.get("h1s"))
    body_fonts = Counter((r.get("body") or {}).get("font", "").lower() for r in ok if r.get("body"))
    radii = [px((r.get("cta") or {}).get("radius", "").split(" ")[0]) for r in ok if r.get("cta")]
    radii = [x for x in radii if x is not None]
    return {
        "n": len(ok),
        "lcp_med_s": round(st.median([r["lcp"] for r in ok if r.get("lcp")]) / 1000, 2) if any(r.get("lcp") for r in ok) else None,
        "lcp_under_2_5": pct(sum(1 for r in ok if r.get("lcp") and r["lcp"] <= 2500), sum(1 for r in ok if r.get("lcp"))),
        "cls_med": round(st.median([r.get("cls", 0) for r in ok]), 3),
        "h1_size_med": med([px((r.get("h1s") or {}).get("size", "")) for r in ok if r.get("h1s")]),
        "h1_weight_med": med([float((r.get("h1s") or {}).get("weight", 0) or 0) for r in ok if r.get("h1s")]),
        "h1_upper": pct(sum(1 for r in ok if (r.get("h1s") or {}).get("transform") == "uppercase"), sum(1 for r in ok if r.get("h1s"))),
        "body_size_med": med([px((r.get("body") or {}).get("size", "")) for r in ok if r.get("body")]),
        "h1_fonts": fonts.most_common(8), "body_fonts": body_fonts.most_common(8),
        "cta_radius_med": med(radii), "cta_pill": pct(sum(1 for x in radii if x >= 20), len(radii)),
        "sticky_header": pct(sum(1 for r in ok if r.get("header_sticky")), len(ok)),
        "anim_running": pct(sum(1 for r in ok if (r.get("anim_peak") or 0) > 0), len(ok)),
        "anim_peak_med": med([r.get("anim_peak") for r in ok]),
        "anim_kinds": Counter(k for r in ok for k in (r.get("anim_kinds") or [])).most_common(12),
        "m_tel_visible": pct(sum(1 for r in ok if r.get("m_tel_visible")), sum(1 for r in ok if "m_tel_visible" in r)),
        "m_overflow": pct(sum(1 for r in ok if r.get("m_overflow")), sum(1 for r in ok if "m_overflow" in r)),
        "page_h_med": med([r.get("page_h") for r in ok]),
    }


VISUAL_DOC = """
## Rendered in a browser (Pass B, {n} strongest sites)

- Largest contentful paint: median **{lcp_med_s} s**; {lcp_under_2_5}% within 2.5 s. Layout shift (CLS) median {cls_med}.
- H1 rendered at a median **{h1_size_med}px**, weight {h1_weight_med}; {h1_upper}% uppercase. Body text {body_size_med}px.
- H1 fonts: {h1_fonts}. Body fonts: {body_fonts}.
- First visible button: median radius {cta_radius_med}px, {cta_pill}% pill-shaped.
- Sticky or fixed header: {sticky_header}%. Page length median {page_h_med}px.
- Animations actually running while scrolling: {anim_running}% of sites (median peak {anim_peak_med} at once). Kinds: {anim_kinds}.
- Mobile: tap-to-call visible without scrolling on {m_tel_visible}%; horizontal overflow on {m_overflow}%.
"""


# ---------------------------------------------------------------- markdown
def table(headers, rows):
    s = "| " + " | ".join(headers) + " |\n|" + "|".join("---" for _ in headers) + "|\n"
    for r in rows:
        s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s


def flag_rows(A, keys=None, sort_lift=False):
    items = [(k, v) for k, v in A["flags"].items() if keys is None or k in keys]
    if sort_lift:
        items.sort(key=lambda kv: -(kv[1]["lift"] or 0))
    return [(v["label"], f'{v["all"]}%', f'{v["top"]}%', v["lift"] if v["lift"] is not None else "–") for k, v in items]


def lift_bullets(A, minlift=1.25, minshare=8):
    out = []
    for k, v in sorted(A["flags"].items(), key=lambda kv: -(kv[1]["lift"] or 0)):
        if v["lift"] and v["lift"] >= minlift and v["top"] >= minshare and k not in ("gfonts_remote", "tracking"):
            out.append(f'- **{v["label"]}**: {v["top"]}% der Top-Betriebe vs. {v["rest"]}% der übrigen (×{v["lift"]})')
    for t in A["trust"]:
        if t["lift"] and t["lift"] >= minlift and t["top"] >= minshare:
            out.append(f'- Vertrauenssignal **{t["key"]}**: {t["top"]}% der Top-Betriebe (×{t["lift"]})')
    return out[:12]


TRADE_DOC = """# {title}

> Generated by `backend/tools/prospector/refagg.py` from batch {batch} ({when}). Do not edit by hand:
> the next batch overwrites this file. Put judgement and rules in `../design-system.md` or `SKILL.md`.

Basis: **{n} good reference sites** (web score ≥ 80), of which **{n_top} top performers**
(≥ 20 Google reviews at ≥ 4.7★). Percentages are shares of sites; "Top" is the share among top performers;
"Lift" is Top divided by the share among the rest (shown when the top group has ≥ 30 sites).

## Homepage structure (in the order these sections usually appear)

{sections}
Median number of distinct sections on the homepage: **{sec_med}**.

Most common sequences:
{sequences}

## Pages in the main menu

{nav}
Median menu items (without Home/legal): **{nav_med}**. Most frequent labels: {nav_labels}.

## Hero: what the H1 says

Median H1 length: **{h1_words} words**. {h1_city}% name the town, {h1_trade}% name the trade, {h1_one}% have exactly one H1.

Examples from top performers (use the pattern, never the text):
{heroes}

## Calls to action

Primary action (first non-"mehr erfahren" button): {cta_primary}.
{cta_none}% show no styled button at all.
Most used button texts: {cta_texts}.

## Contact paths and conversion

{conv}
Median form fields when a form is on the homepage: **{form_fields}**.

## Trust signals in the copy

{trust}
Review widgets and badges: {widgets}.

## What travels with success (top performers vs. the rest)

{lift}

## Look and feel

Primary colour family (all / top): {colors}.
Most frequent primary colours: {primary_colors}.
Corner radius: {radius}.
Fonts (share of all / top): {fonts}.
Common pairs: {pairs}.

{visual}

## Motion

Libraries and effects: {motion}.
Most used entrance animations: {anims}.

{motion_flags}

## Technology, legal and performance

Builders: {builders}.
Consent tools: {consent}. Tracking: {tracking}.

{tech}
Median HTML size {kb} KB, {scripts} scripts, {css} stylesheets, {imgs} images, {words} words
(top performers {words_top}), first response {ms} ms. Address: {register}.

## Reference sites for visual review (Pass B)

{examples}
"""


def fmt_pairs(pairs, unit="%"):
    return ", ".join(f"{k} {v}{unit}" for k, v in pairs) or "–"


def trade_md(key, A, ex, heroes, batch, when):
    secs = table(["Section", "Share", "Top", "Typical position (0 = top, 1 = bottom)"],
                 [(s["label"], f'{s["share"]}%', f'{s["top"]}%', s["pos"]) for s in A["sections"] if s["share"] >= 3])
    seqs = "\n".join(f"- {s} ({c})" for s, c in A["sequences"][:6]) or "- –"
    nav = table(["Page", "Share of menus"], [(SECTION_LABEL.get(k, k.capitalize()), f"{v}%") for k, v in A["nav_pages"][:12]])
    F = A["flags"]
    conv_keys = ["tel", "whatsapp", "form", "form_upload", "booking", "calc", "chat", "opening_hours", "price_shown", "map"]
    trust = table(["Signal", "All", "Top", "Lift"], [(t["key"], f'{t["all"]}%', f'{t["top"]}%', t["lift"] or "–") for t in A["trust"][:14]])
    visual_keys = ["gradients", "shadows", "backdrop", "dark_bg", "clamp", "css_grid", "video", "video_bg", "slider"]
    motion_keys = ["motion_any", "slider", "parallax", "counter", "hover_transform", "reduced_motion"]
    tech_keys = ["meta_desc", "og_img", "schema_lb", "schema_faq", "gfonts_remote", "font_selfhosted", "consent",
                 "tracking", "barrierefrei", "img_webp", "img_lazy", "img_srcset"]
    N = A["numbers"]
    exs = "\n".join(
        f'{i + 1}. {e["url"]} ({e["country"]}, {e["reviews"]} reviews, {e["rating"]}★): "{e["h1"]}" | '
        f'sections: {" > ".join(e["sections"]) or "–"} | primary #{e["primary"] or "?"} | fonts: {", ".join(e["fonts"]) or "?"} | '
        f'motion: {", ".join(e["motion"]) or "none"} | {", ".join(e["builder"]) or "custom"}'
        for i, e in enumerate(ex)) or "–"
    return TRADE_DOC.format(
        title=TRADES.get(key, key) if key != "_all" else "All 10 trades", batch=batch, when=when,
        n=A["n"], n_top=A["n_top"], sections=secs, sec_med=A["section_count_med"], sequences=seqs,
        nav=nav, nav_med=A["nav_len_med"], nav_labels=", ".join(f"{k} ({c})" for k, c in A["nav_labels"][:15]),
        h1_words=N["h1_words"], h1_city=F["h1_city"]["all"], h1_trade=F["h1_trade"]["all"], h1_one=F["h1_one"]["all"],
        heroes="\n".join(f"- {h}" for h in heroes) or "- –",
        cta_primary=fmt_pairs(A["cta_primary"]), cta_none=A["cta_none"],
        cta_texts=", ".join(f'"{k}" ({c})' for k, c in A["cta_texts"][:15]),
        conv=table(["Element", "All", "Top", "Lift"], flag_rows(A, conv_keys)), form_fields=N["form_fields"],
        trust=trust, widgets=", ".join(f"{k} ({c})" for k, c in A["review_widgets"]) or "–",
        lift="\n".join(lift_bullets(A)) or "- (not enough top performers yet)",
        colors=", ".join(f"{k} {a}% / {t}%" for k, a, t in A["color_families"]),
        primary_colors=", ".join(f"#{k} ({c})" for k, c in A["primary_colors"][:12]),
        radius=fmt_pairs(A["radius"]),
        fonts=", ".join(f"{f} {a}% / {t}%" for f, a, t in A["fonts"][:14]),
        pairs=", ".join(f"{p} ({c})" for p, c in A["font_pairs"][:8]) or "–",
        visual=table(["Visual element", "All", "Top", "Lift"], flag_rows(A, visual_keys)),
        motion=fmt_pairs(A["motion_libs"]), anims=", ".join(f"{k} ({c})" for k, c in A["anim_names"][:10]) or "–",
        motion_flags=table(["Motion", "All", "Top", "Lift"], flag_rows(A, motion_keys)),
        builders=fmt_pairs(A["builders"][:10]), consent=fmt_pairs(A["consent_tools"][:8]), tracking=fmt_pairs(A["tracking"]),
        tech=table(["Marker", "All", "Top", "Lift"], flag_rows(A, tech_keys)),
        kb=N["html_kb"], scripts=N["scripts"], css=N["stylesheets"], imgs=N["images"], words=N["words"],
        words_top=N["words_top"], ms=N["response_ms"], register=fmt_pairs(A["register"]), examples=exs)


def overview_md(per, allA, errs, batch, when, total_in):
    keys = ["tel", "form", "whatsapp", "booking", "reviews_widget", "h1_city", "schema_lb", "motion_any", "slider",
            "gfonts_remote", "consent", "du"]
    hdr = ["Trade", "Sites", "Top"] + [allA["flags"][k]["label"].split(" (")[0] for k in keys]
    rows = []
    for t, A in per.items():
        rows.append([TRADES[t], A["n"], A["n_top"]] + [f'{A["flags"][k]["all"]}%' for k in keys])
    rows.append(["**All**", allA["n"], allA["n_top"]] + [f'{allA["flags"][k]["all"]}%' for k in keys])
    sec_rows = []
    for t, A in per.items():
        order = [s["label"] for s in A["sections"] if s["share"] >= 15]
        sec_rows.append([TRADES[t], " > ".join(order)])
    col_rows = [[TRADES[t], ", ".join(f"{k} {a}%" for k, a, _ in A["color_families"][:4]),
                 ", ".join(f for f, _, _ in A["fonts"][:4])] for t, A in per.items()]
    done = allA["n"] + sum(errs.values())
    return f"""# Findings overview: good trade websites in AT and DE

> Generated by `backend/tools/prospector/refagg.py`, batch {batch} ({when}). Regenerated after every batch.

Progress: **{done:,} of {total_in:,}** reference sites processed. **{allA['n']:,}** analysed;
skipped: {", ".join(f"{k} {v:,}" for k, v in errs.most_common(8))}.
Top performers (≥ 20 reviews at ≥ 4.7★): **{allA['n_top']:,}**.

## Key markers by trade

{table(hdr, rows)}
## Homepage section order by trade (sections on ≥ 15% of homepages)

{table(["Trade", "Typical order"], sec_rows)}
## Colours and fonts by trade

{table(["Trade", "Primary colour families", "Leading fonts"], col_rows)}
## What travels with success across all trades

{chr(10).join(lift_bullets(allA, 1.2, 5)) or "- –"}

## Builders and motion across all trades

Builders: {fmt_pairs(allA['builders'][:10])}.
WordPress themes: {", ".join(f"{k} ({c})" for k, c in allA['themes'][:10])}.
Motion: {fmt_pairs(allA['motion_libs'][:12])}.
Entrance animations: {", ".join(f"{k} ({c})" for k, c in allA['anim_names'][:10])}.
Google Fonts: {", ".join(f"{k} ({c})" for k, c in allA['google_fonts'][:12])}.
"""


def summary_block(allA, per, batch, when, done, total_in):
    F = allA["flags"]
    lines = [
        f"_Batch {batch}, {when}: {done:,} of {total_in:,} reference sites processed, {allA['n']:,} analysed, "
        f"{allA['n_top']:,} top performers._",
        "",
        f"- Phone: {F['tel']['all']}% have a tap-to-call link; homepage form {F['form']['all']}%; "
        f"WhatsApp {F['whatsapp']['all']}%; online booking {F['booking']['all']}%.",
        f"- Hero: {F['h1_city']['all']}% name the town in the H1, {F['h1_trade']['all']}% the trade; "
        f"primary CTA: {fmt_pairs(allA['cta_primary'][:4])}.",
        f"- Motion: {F['motion_any']['all']}% use entrance/scroll animation, {F['slider']['all']}% a slider, "
        f"only {F['reduced_motion']['all']}% respect prefers-reduced-motion.",
        f"- Legal: {F['gfonts_remote']['all']}% still load Google Fonts from Google; consent tool on {F['consent']['all']}%.",
        "- Strongest success markers: " + "; ".join(
            b.lstrip("- ").replace("**", "") for b in lift_bullets(allA, 1.2, 5)[:4]),
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feat", required=True)
    ap.add_argument("--sites", default="", help="sites.jsonl, for the progress total")
    ap.add_argument("--skill", required=True)
    ap.add_argument("--batch", default="?")
    ap.add_argument("--visual", default="", help="Pass B visual.jsonl (optional)")
    ap.add_argument("--exemplars", default="", help="hand-curated exemplars JSON (optional)")
    a = ap.parse_args()
    rows, errs = load(a.feat)
    total_in = sum(1 for _ in open(a.sites)) if a.sites else 0
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    skill = Path(a.skill)
    (skill / "references" / "trades").mkdir(parents=True, exist_ok=True)
    (skill / "references" / "data").mkdir(parents=True, exist_ok=True)

    by = defaultdict(list)
    for r in rows:
        by[r["t"]].append(r)
    per = {t: aggregate(by[t]) for t in TRADES if by.get(t)}
    allA = aggregate(rows)
    data = {"batch": a.batch, "generated": when, "processed": allA["n"] + sum(errs.values()), "total": total_in,
            "skipped": dict(errs), "all": allA, "trades": per,
            "examples": {t: examples(by[t]) for t in per}, "heroes": {t: hero_lines(by[t]) for t in per}}
    (skill / "references" / "data" / "findings.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    vis = defaultdict(list)
    if a.visual and Path(a.visual).exists():
        for line in open(a.visual):
            try:
                r = json.loads(line)
                vis[r["trade"]].append(r)
            except Exception:
                pass
    data["visual"] = {t: visual_summary(v) for t, v in vis.items()}
    data["visual_all"] = visual_summary([r for v in vis.values() for r in v]) if vis else None
    ex_cur = json.loads(Path(a.exemplars).read_text()) if a.exemplars and Path(a.exemplars).exists() else {}
    rv_path = skill / "references" / "data" / "visual-review.json"  # hand-curated, per trade
    rev = json.loads(rv_path.read_text()) if rv_path.exists() else {}
    (skill / "references" / "data" / "findings.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    for t, A in per.items():
        md = trade_md(t, A, data["examples"][t], data["heroes"][t], a.batch, when)
        if data["visual"].get(t):
            V = data["visual"][t]
            md += VISUAL_DOC.format(**{k: (", ".join(f"{x} ({c})" for x, c in v) if isinstance(v, list) else v) for k, v in V.items()})
        if ex_cur.get(t):
            md += "\n## Visual exemplars (hand-picked from the rendered review)\n\n" + "\n".join(
                f"- {e['url']}: {e['why']}" for e in ex_cur[t]) + "\n"
        if rev.get(t):
            R = rev[t]
            md += f"\n## What the rendered review taught (top ~100 sites, {R.get('reviewed', '?')} reviewed)\n\n"
            if R.get("trade_notes"):
                md += R["trade_notes"] + "\n"
            for key, title in (("patterns", "Patterns"), ("hero_lines", "Hero line formulas"),
                               ("avoid", "Avoid"), ("competitor_notes", "How competing agencies sell")):
                v = R.get(key)
                if v:
                    md += f"\n**{title}**\n\n" + ("\n".join(f"- {x}" for x in v) if isinstance(v, list) else v) + "\n"
        (skill / "references" / "trades" / f"{t}.md").write_text(md)
    (skill / "references" / "findings-overview.md").write_text(overview_md(per, allA, errs, a.batch, when, total_in))

    sk = skill / "SKILL.md"
    if sk.exists():
        s = sk.read_text()
        block = summary_block(allA, per, a.batch, when, data["processed"], total_in)
        s2 = re.sub(r"(<!-- findings:start -->\n).*?(\n<!-- findings:end -->)",
                    lambda m: m.group(1) + block + m.group(2), s, flags=re.S)
        sk.write_text(s2)
    print(f"batch {a.batch}: {allA['n']} analysed, {allA['n_top']} top, skipped {dict(errs)}")


if __name__ == "__main__":
    main()

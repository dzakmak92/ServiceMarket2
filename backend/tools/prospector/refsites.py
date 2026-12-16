"""Pass A of the reference-site analysis: what do good trade websites have in common?

Reads reference sites (JSON lines with id, website, category_key, country, city,
web_score, review_count, rating), fetches each homepage plus at most two of its own
stylesheets, and writes one compact feature record per site: section order, hero
and calls to action, contact paths, trust signals, colours, fonts, motion libraries,
builder, weight, legal and SEO markers. refagg.py turns the records into the
hosting-manager skill's playbooks.

Resumable (ids already in --out are skipped) and shardable (--shard 2/4), so four
processes can use four cores. Polite: one homepage and two stylesheets per site.

    python refsites.py --in sites.jsonl --out feat_0.jsonl --shard 0/4 --workers 40
"""
from __future__ import annotations

import argparse, colorsys, hashlib, json, os, re, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs, unquote

import requests
import urllib3
from lxml import html as LH

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from webscore import get  # noqa: E402  (same UA, size cap and charset handling)
from services.webscore import normalise_url, is_social, BUILDERS  # noqa: E402

urllib3.disable_warnings()
CSS_MAX = 400_000


def C(p: str):
    """Compile for lower-cased input. Case-insensitive regexes lose Python's fast literal
    scan and were the CPU bottleneck (10x slower), so lower-case the text once instead."""
    return re.compile(re.sub(r"(?<!\\)[A-Z]", lambda m: m.group().lower(), p))

# ---------------------------------------------------------------- vocabularies
SECTIONS = [  # first match wins; order matters (specific before generic)
    ("notdienst", r"notdienst|notfall|24/7|24 ?stunden|rund um die uhr"),
    ("karriere", r"karriere|jobs?\b|stellen|ausbildung|lehrling|wir suchen|bewerb|verstärkung|join"),
    ("faq", r"\bfaq|häufig|fragen und antworten|fragen & antworten|oft gefragt"),
    ("ablauf", r"ablauf|so funktioniert|so arbeiten wir|in \d+ schritten|schritt|vorgehen|prozess|wie wir arbeiten"),
    ("bewertungen", r"bewertung|kundenstimm|rezension|meinung|testimonial|sagen unsere|feedback|erfahrungen unserer|google"),
    ("referenzen", r"referenz|projekt|galerie|gallery|impression|vorher|unsere arbeiten|bilder|portfolio"),
    ("preise", r"preis|kosten|tarif|paket|festpreis"),
    ("foerderung", r"förder|zuschuss|bafa|kfw|bundesförderung|sanierungsbonus|raus aus"),
    ("vorteile", r"warum|vorteil|gründe|darum|auszeichnet|was uns|versprechen|unser anspruch|qualität"),
    ("team", r"team|mitarbeiter|ansprechpartner|köpfe|menschen"),
    ("zertifikate", r"zertifi|auszeichnung|unsere partner|partnerbetrieb|hersteller|marken|mitglied|siegel|meisterbetrieb|innung"),
    ("einzugsgebiet", r"einsatzgebiet|einzugsgebiet|region|standort|in ihrer nähe|wo wir|im raum|umgebung|anfahrt"),
    ("ueber_uns", r"über uns|ueber uns|wir sind|wer wir|unternehmen|firma|philosophie|familien|geschichte|tradition|willkommen|herzlich"),
    ("leistungen", r"leistung|service|angebot|was wir|dienstleist|unsere arbeit|kompetenz|bereich|spektrum|sortiment|produkte|lösung"),
    ("news", r"news|aktuell|blog|neuigkeit|ratgeber|magazin"),
    ("kontakt", r"kontakt|anfrage|erreichen|schreiben sie|rufen sie|termin|sprechen sie|melden sie|nachricht|öffnungszeit"),
]
SECTIONS = [(k, C(p)) for k, p in SECTIONS]

CTA_KINDS = [
    ("anrufen", r"anruf|rufen|telefon|tel\.|\+43|\+49|^0\d"),
    ("whatsapp", r"whatsapp"),
    ("angebot", r"angebot|kostenvoranschlag|offerte|preis"),
    ("anfrage", r"anfrag|anfordern"),
    ("termin", r"termin|buch|vereinbar|besichtigung|vor-ort"),
    ("beratung", r"beratung|berat"),
    ("rueckruf", r"rückruf|rueckruf"),
    ("kontakt", r"kontakt|schreib|nachricht|e-?mail"),
    ("rechner", r"rechn|kalkul|konfigur"),
    ("mehr", r"mehr|erfahren|weiter|entdeck|details|ansehen|lesen|zu den|zur|zum"),
]
CTA_KINDS = [(k, C(p)) for k, p in CTA_KINDS]

MOTION = {
    "gsap": r"gsap(\.min)?\.js|cdnjs\.cloudflare\.com/ajax/libs/gsap|\bgsap\.(to|from|timeline)",
    "scrolltrigger": r"ScrollTrigger",
    "aos": r"aos(\.min)?\.(js|css)|data-aos=",
    "lottie": r"lottie|bodymovin",
    "animate_css": r"animate(\.min)?\.css|animate__animated",
    "wow": r"wow(\.min)?\.js|class=\"[^\"]*\bwow\b",
    "elementor_motion": r"elementor-invisible|\"_?animation\":\"[a-zA-Z]+\"|motion_fx",
    "divi_motion": r"et_animated|et-waypoint",
    "locomotive": r"locomotive-scroll",
    "lenis": r"lenis",
    "barba_swup": r"barba(\.min)?\.js|swup",
    "parallax": r"parallax|rellax|jarallax",
    "typed_counter": r"typed(\.min)?\.js|countup|counter-up|elementor-counter|odometer",
    "swiper": r"swiper",
    "slick": r"slick(\.min)?\.(js|css)|slick-slider",
    "owl": r"owl\.carousel|owl-carousel",
    "revslider": r"revslider|rev_slider|sr7",
    "splide": r"splide",
    "smartslider": r"smart-slider|n2-section-smartslider",
    "framer": r"framerusercontent|framer\.com/m/",
}
MOTION = {k: C(p) for k, p in MOTION.items()}
ANIM_NAMES = C(r"\b(fadeIn(?:Up|Down|Left|Right)?|slideIn(?:Up|Down|Left|Right)|zoomIn(?:Up|Down)?|"
                        r"bounceIn(?:Up|Down|Left|Right)?|flipIn[XY]|rotateIn|lightSpeedIn(?:Left|Right)?|pulse|"
                        r"fade-up|fade-down|fade-left|fade-right|zoom-in|flip-up|slide-up)\b")

EXTRA_BUILDERS = [
    ("elementor", r"class=\"elementor|elementor-kit-\d"),
    ("divi", r"class=\"et_pb_|/themes/divi/"),
    ("avada", r"/themes/avada|fusion-builder|fusion-row"),
    ("wpbakery", r"class=\"vc_row|js_composer"),
    ("beaver", r"class=\"fl-builder|fl-row "),
    ("oxygen", r"/plugins/oxygen/|oxygen-body"),
    ("bricks", r"class=\"brxe-|/themes/bricks/"),
    ("gutenberg", r"class=\"wp-block-"),
    ("enfold", r"/themes/enfold|avia-section"),
    ("astra", r"astra-theme|/themes/astra"),
    ("generatepress", r"generatepress|/themes/generatepress"),
    ("kadence", r"/themes/kadence|kb-row-layout"),
    ("hostinger", r"hostinger|zyro"),
    ("strato", r"strato-|stratoserver|strato\.de/"),
    ("one_com", r"one\.com|onecom"),
    ("webnode", r"webnode"),
    ("site123", r"site123"),
    ("framer", r"framerusercontent"),
    ("hubspot", r"hs-scripts|hubspot"),
    ("nextjs", r"/_next/static"),
    ("nuxt", r"/_nuxt/"),
]
EXTRA_BUILDERS = [(k, C(p)) for k, p in EXTRA_BUILDERS]
CORE_BUILDERS = [(k, C(p)) for k, p in BUILDERS]
THEME = C(r"/wp-content/themes/([a-z0-9_\-]+)/")

CONSENT = {
    "borlabs": r"borlabs", "cookiebot": r"cookiebot", "usercentrics": r"usercentrics",
    "complianz": r"complianz|cmplz", "real_cookie_banner": r"real-cookie-banner|rcb-",
    "cookieyes": r"cookieyes|cookie-law-info", "onetrust": r"onetrust|optanon",
    "klaro": r"klaro", "ccm19": r"ccm19", "iubenda": r"iubenda", "cookie_notice": r"cookie-notice",
    "moove_gdpr": r"moove_gdpr|gdpr-cookie-compliance", "consentmanager": r"consentmanager",
    "wix_consent": r"consent-policy",
}
CONSENT = {k: C(p) for k, p in CONSENT.items()}
TRACKING = {
    "ga": r"google-analytics\.com|gtag\(|googletagmanager\.com/gtag",
    "gtm": r"googletagmanager\.com/gtm|GTM-[A-Z0-9]{4,}",
    "meta_pixel": r"connect\.facebook\.net|fbq\(",
    "hotjar": r"hotjar", "matomo": r"matomo|piwik", "clarity": r"clarity\.ms",
    "google_ads": r"googleadservices|AW-\d{6,}",
}
TRACKING = {k: C(p) for k, p in TRACKING.items()}
CHAT = C(r"tawk\.to|crisp\.chat|tidio|userlike|intercom|livechat|smartsupp|zendesk|chatwoot|"
                  r"jivosite|drift\.com|chatbot")
BOOKING = C(r"calendly\.com|etermin\.net|timify|shore\.com|simplybook|bookingkit|terminland|"
                     r"doctolib|cal\.com|acuityscheduling|microsoft bookings|outlook\.office365\.com/owa/calendar|"
                     r"amelia|bookly|termin(buchung| buchen)|online[- ]?termin")
CALC = C(r"rechner|kalkulator|konfigurator|preisberechn|kosten berechnen|angebotsrechner")
REVIEW_WIDGET = {
    "provenexpert": r"provenexpert", "trustpilot": r"trustpilot", "trustindex": r"trustindex",
    "elfsight": r"elfsight", "google_reviews": r"google[- ]?bewertung|google reviews|g-review|grw-",
    "trusted_shops": r"trustedshops", "kennstdueinen": r"kennstdueinen", "myhammer": r"my-?hammer",
    "check24": r"check24", "werkenntdenbesten": r"werkenntdenbesten", "herold_bewertung": r"herold\.at/.*bewertung",
    "11880": r"11880\.com", "wko": r"wko\.at|firmen\.wko", "trustlocal": r"trustlocal",
}
REVIEW_WIDGET = {k: C(p) for k, p in REVIEW_WIDGET.items()}
TRUST = {
    "meister": r"meisterbetrieb|meisterfachbetrieb|meister(in)? (im|des|für)|\bmeister\b",
    "innung": r"innung|landesinnung",
    "handwerkskammer": r"handwerkskammer|\bhwk\b",
    "wko": r"wirtschaftskammer|\bwko\b",
    "fachbetrieb": r"fachbetrieb|fachfirma|fachunternehmen",
    "familienbetrieb": r"familienbetrieb|familienunternehmen|in (\d\.|zweiter|dritter|vierter) generation",
    "iso": r"iso ?9001|iso ?14001|din en iso",
    "tuev": r"tüv|tuev|dekra",
    "zertifiziert": r"zertifiziert",
    "garantie": r"garantie|gewährleistung",
    "festpreis": r"festpreis|fixpreis|pauschalpreis|transparente preise",
    "kostenlos": r"kostenlos(e|en)? (besichtigung|beratung|angebot|vor-ort|kostenvoranschlag|erstberatung)",
    "unverbindlich": r"unverbindlich",
    "schnell": r"innerhalb von \d+|binnen \d+|24 ?h|schnelle? (hilfe|reaktion|termin)|kurzfristig",
    "regional": r"aus der region|regional|vor ort|in ihrer nähe",
    "nachhaltig": r"nachhaltig|umweltfreundlich|ökologisch|klimaneutral|bio\b",
    "versichert": r"versichert|haftpflicht",
    "ausbildungsbetrieb": r"ausbildungsbetrieb|lehrbetrieb|wir bilden aus",
    "foerderung": r"förderung|förderfähig|bafa|kfw|beg\b|zuschuss",
}
TRUST = {k: C(p) for k, p in TRUST.items()}
SINCE = C(r"(?:seit|gegründet|gründung|since|est\.?)\s*(?:dem jahr|anno|im jahr|in)?\s*((?:18|19|20)\d\d)")
YEARS = C(r"(\d{1,3})\+?\s*jahre?n?\s+(?:erfahrung|berufserfahrung|tradition|kompetenz|am markt|im geschäft)")
COUNTS = C(r"(\d{2,6})\+?\s*(?:zufriedene|glückliche)?\s*(?:kunden|projekte|aufträge|referenzen|bäder|anlagen|gärten)")

FONT_SKIP = C(r"emoji|nonbreaking|monaco|^star$|^xing$|^social|^modules$|sfmono|menlo|consolas|courier|liberation|noto color|freesans|fontello|swiper-icons|slick|revicons|awesome|fontawesome|eicons|dashicons|icomoon|glyph|icon|elementskit|themify|"
                       r"genericons|fa-|ionicons|linearicons|et-?modules|etmodules|material|bootstrap-icons|"
                       r"^inherit$|^initial$|^var\(|^-apple-system|^system-ui|^blinkmacsystemfont|^segoe ui|"
                       r"^helvetica|^arial|^sans-serif$|^serif$|^monospace$|^cursive$|^roboto, ?sans|^ui-")
CSS_LIB = C(r"bootstrap|font-?awesome|jquery|animate|aos|swiper|slick|owl|lightbox|fancybox|"
                     r"dashicons|wp-block-library|eicons|elementor-icons|frontend-lite|frontend\.min|"
                     r"woocommerce|contact-form-7|revslider|magnific|cookie|borlabs|complianz|fonts\.googleapis")
# Framework and builder defaults (WordPress core palette, Elementor kit, Divi, Astra, Wix,
# Bootstrap 3-5, Tailwind blue): present on sites that never chose them, so they are not brand colours.
DEFAULT_COLORS = {
    "abb8c3", "f78da7", "cf2e2e", "ff6900", "fcb900", "7bdcb5", "00d084", "8ed1fc", "0693e3", "9b51e0",
    "6ec1e4", "54595f", "7a7a7a", "61ce70", "2ea3f2", "0274be", "116dff", "0d6efd", "007bff", "337ab7",
    "23527c", "286090", "204d74", "0a58ca", "0056b3", "1d4ed8", "2563eb", "3b82f6", "dc3545", "198754",
    "28a745", "ffc107", "17a2b8", "0dcaf0", "6c757d", "6610f2", "6f42c1", "d63384", "e83e8c", "fd7e14",
    "20c997", "5cb85c", "5bc0de", "f0ad4e", "d9534f", "2271b1", "135e96", "72aee6", "d63638", "00a32a",
    "dba617", "3858e9", "007cba", "006ba1", "cc3366", "ee2e24", "4054b2", "0073aa", "00a0d2", "e2264d",
}
HEX = C(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RGB = C(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")
VAR_PRIMARY = C(r"--(?:e-global-color-primary|wp--preset--color--primary|primary(?:-color)?|color-primary|"
                         r"main-color|theme-color|accent(?:-color)?|e-global-color-accent|brand(?:-color)?)\s*:\s*"
                         r"(#[0-9a-fA-F]{3,6}\b|rgba?\([^)]+\))")
FONT_FAMILY = C(r"font-family\s*:\s*([^;}{]{2,160})")
FONT_FACE = C(r"@font-face\s*{[^}]{0,600}?font-family\s*:\s*['\"]?([^;'\"}]{2,60})")
KEYFRAMES = C(r"@(?:-webkit-)?keyframes\s+([a-zA-Z0-9_\-]+)")
TRANSITION = C(r"transition\s*:")
TRANSFORM_HOVER = C(r":hover[^{]{0,80}{[^}]{0,200}transform")
REDUCED = C(r"prefers-reduced-motion")
RADIUS = C(r"border-radius\s*:\s*(\d{1,3})px")
SHADOW = C(r"box-shadow\s*:\s*(?!none)")
GRADIENT = C(r"(?:linear|radial)-gradient\(")
CLAMP = C(r"clamp\(")
GRID = C(r"display\s*:\s*grid")
BACKDROP = C(r"backdrop-filter")
UPPER = C(r"text-transform\s*:\s*uppercase")

DU = C(r"\b(du|dich|dir|dein|deine|deinen|deinem|deiner)\b")
SIE = re.compile(r"\b(Sie|Ihnen|Ihr|Ihre|Ihren|Ihrem|Ihrer)\b")
WS = C(r"\s+")

TRADE_WORDS = {
    "garten": r"garten|gärten|grün|landschaft|pflaster|rasen|baum|hecke",
    "elektrik": r"elektr|strom|photovoltaik|pv|smart ?home|licht|e-?mobil|wallbox",
    "reinigung": r"reinig|sauber|putz|glas|fenster|gebäude",
    "hausmeister": r"hausmeister|hausbetreu|facility|objekt|winterdienst|hauswart",
    "werbetechnik": r"werb|beschrift|schild|druck|folie|leuchtreklame|digitaldruck|fahrzeug",
    "sanitaer": r"sanitär|bad|bäder|installat|wasser|rohr",
    "maler": r"maler|anstrich|fassade|lackier|tapez|farbe|raumgestalt",
    "heizung": r"heiz|wärme|wärmepumpe|klima|kessel|installat|haustechnik",
    "boden": r"boden|parkett|laminat|vinyl|estrich|teppich",
    "fliesen": r"fliese|platten|keramik|naturstein|mosaik",
    "folierung": r"folier|folie|wrap|tönung|scheibentönung|car ?wrapping|beschriftung",
    "aufbereitung": r"aufbereit|detailing|polier|keramikversiegel|fahrzeugpflege|autopflege",
    "tischler": r"tischler|schreiner|möbel|innenausbau|küche|holz",
    "pv": r"photovoltaik|solar|pv|stromspeicher|wallbox|energie",
    "lack": r"lackier|lack|smart ?repair|karosserie|unfall",
    "fenster": r"fenster|türen|tür|haustür|glas|wintergarten",
    "kfz": r"kfz|werkstatt|auto|reparatur|reifen|inspektion|tüv|karosserie",
    "dach": r"dach|spengler|klempner|abdichtung|flachdach|ziegel",
    "schluessel": r"schlüssel|schloss|aufsperr|schlüsseldienst|tresor|sicherheit",
    "zimmerer": r"zimmer|holzbau|dachstuhl|carport|holzhaus|abbund",
    "sonnenschutz": r"sonnenschutz|markise|rollladen|rolladen|jalousie|raffstore|insektenschutz|beschattung",
    "umzug": r"umzug|umzüge|möbeltransport|transport|spedition|lagerung",
    "zweirad": r"fahrrad|e-?bike|zweirad|motorrad|roller|bike",
    "klima": r"klima|kälte|wärmepumpe|lüftung",
    "trockenbau": r"trockenbau|akustik|innenausbau|decken|wände|gips",
    "entruempelung": r"entrümpel|haushaltsauflös|wohnungsauflös|räumung|entsorg",
    "spengler": r"spengler|klempner|blech|dachrinne|dach",
    "pflaster": r"pflaster|einfahrt|terrass|galabau|wegebau|naturstein",
    "zaun": r"zaun|zäune|tor|tore|gitter|sichtschutz",
    "metallbau": r"metallbau|schlosser|stahl|geländer|edelstahl|schweiß|treppe",
}
TRADE_WORDS = {k: C(p) for k, p in TRADE_WORDS.items()}


# ---------------------------------------------------------------- helpers
def clean(s: str, n: int = 120) -> str:
    return WS.sub(" ", s or "").strip()[:n]


def tx(el) -> str:
    """Element text with spaces between child nodes (<br>, spans), unlike text_content()."""
    return " ".join(el.itertext())


def font_key(f: str) -> str:
    f = re.sub(r"[-_ ]?(extralight|light|regular|medium|semibold|bold|extrabold|black|italic|thin|variable|vf|webfont)$", "", f.strip().lower())
    return re.sub(r"[^a-z0-9]", " ", f).strip().replace("  ", " ")


def norm_hex(h: str) -> str:
    h = h.lower()
    return "".join(c * 2 for c in h) if len(h) == 3 else h


def color_info(hexv: str):
    r, g, b = (int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h * 360, s, l


def hue_family(hexv: str) -> str:
    h, s, l = color_info(hexv)
    if s < 0.18 or l < 0.08 or l > 0.95:
        return "neutral-dark" if l < 0.35 else ("neutral-light" if l > 0.8 else "neutral")
    if h < 15 or h >= 345:
        fam = "red"
    elif h < 40:
        fam = "orange"
    elif h < 65:
        fam = "yellow"
    elif h < 160:
        fam = "green"
    elif h < 195:
        fam = "teal"
    elif h < 255:
        fam = "blue"
    elif h < 290:
        fam = "purple"
    else:
        fam = "pink"
    return fam


def is_brandish(hexv: str) -> bool:
    _, s, l = color_info(hexv)
    return s >= 0.25 and 0.12 <= l <= 0.88


def first_family(decl: str) -> str | None:
    for part in decl.split(","):
        f = part.strip().strip("'\"").strip()
        f = re.sub(r"\s*!important$", "", f)
        if f and not FONT_SKIP.search(f) and len(f) < 40:
            return f
    return None


def google_fonts(urls):
    fams = []
    for u in urls:
        if "fonts.googleapis.com" not in u:
            continue
        q = parse_qs(urlparse(u.replace("&amp;", "&")).query)
        for v in q.get("family", []):
            for fam in unquote(v).split("|"):
                fam = fam.split(":")[0].replace("+", " ").strip()
                if fam:
                    fams.append(fam)
    return fams


def visible_text(doc) -> str:
    for bad in doc.xpath("//script|//style|//noscript|//svg|//template"):
        bad.drop_tree()
    return clean(doc.text_content(), 60_000)


def section_of(text: str):
    text = text.lower()
    for key, rx in SECTIONS:
        if rx.search(text):
            return key
    return None


def cta_kind(text: str):
    text = text.lower()
    for key, rx in CTA_KINDS:
        if rx.search(text):
            return key
    return "other"


# ---------------------------------------------------------------- extraction
def extract(row) -> dict:
    url = normalise_url(row["website"])
    out = {"id": row["id"], "t": row["category_key"], "c": row["country"], "rv": row.get("review_count"),
           "ra": row.get("rating"), "ws": row.get("web_score")}
    if not url or is_social(url):
        out["err"] = "no_url"
        return out
    t0 = time.time()
    try:
        r, raw = get(url, timeout=12)
    except requests.exceptions.SSLError:
        try:
            r, raw = get(url, timeout=12, verify=False)
        except Exception as e:
            out["err"] = type(e).__name__
            return out
    except Exception as e:
        out["err"] = type(e).__name__
        return out
    out["ms"] = int((time.time() - t0) * 1000)
    if r.status_code >= 400 or len(raw) < 200:
        out["err"] = f"http_{r.status_code}"
        return out
    final = r.url
    out["url"] = final[:200]
    out["kb"] = len(raw.encode("utf-8", "ignore")) // 1024
    low = raw.lower()

    try:
        doc = LH.fromstring(raw)
    except Exception as e:
        out["err"] = "parse_" + type(e).__name__
        return out

    # --- builder / theme
    head = low[:300_000]
    b = [k for k, rx in CORE_BUILDERS if rx.search(head)]
    b += [k for k, rx in EXTRA_BUILDERS if rx.search(head)]
    out["builder"] = b
    m = THEME.search(low)
    if m:
        out["theme"] = m.group(1).lower()[:40]

    # --- head / SEO
    out["lang"] = (doc.get("lang") or "")[:8].lower()
    out["title"] = clean(" ".join(doc.xpath("//title/text()")), 140)
    md = doc.xpath("//meta[translate(@name,'DESCRIPTION','description')='description']/@content")
    out["meta_desc"] = len(clean(md[0], 400)) if md else 0
    out["og_img"] = bool(doc.xpath("//meta[@property='og:image']"))
    out["viewport"] = bool(doc.xpath("//meta[@name='viewport']"))
    out["favicon"] = bool(doc.xpath("//link[contains(@rel,'icon')]"))
    ld_types = []
    for s in doc.xpath("//script[@type='application/ld+json']/text()")[:8]:
        ld_types += re.findall(r'"@type"\s*:\s*"([A-Za-z]+)"', s)
    out["ld"] = sorted(set(ld_types))[:12]

    # --- assets (before text extraction drops scripts)
    scripts = doc.xpath("//script/@src")
    out["n_js"] = len(scripts)
    out["n_js_inline"] = len(doc.xpath("//script[not(@src)]"))
    css_links = [h for h in doc.xpath("//link[contains(@rel,'stylesheet')]/@href")]
    out["n_css"] = len(css_links)
    imgs = doc.xpath("//img")
    out["n_img"] = len(imgs)
    out["img_lazy"] = sum(1 for i in imgs if (i.get("loading") == "lazy" or "lazy" in (i.get("class") or "")))
    out["img_srcset"] = sum(1 for i in imgs if i.get("srcset") or i.get("data-srcset"))
    srcs = " ".join((i.get("src") or "") + " " + (i.get("data-src") or "") for i in imgs).lower()
    out["img_webp"] = srcs.count(".webp") + low.count("image/webp")
    out["img_avif"] = srcs.count(".avif")
    out["n_svg"] = len(doc.xpath("//svg"))
    vids = doc.xpath("//video")
    out["video"] = len(vids)
    out["video_autoplay"] = sum(1 for v in vids if v.get("autoplay") is not None)
    out["yt_embed"] = bool(re.search(r"youtube(-nocookie)?\.com/embed|player\.vimeo", low))
    out["n_section"] = len(doc.xpath("//section")) or low.count("elementor-section ") + low.count("e-con ")
    out["iframe_map"] = bool(re.search(r"google\.com/maps/embed|maps\.google|openstreetmap|leaflet", low))

    # --- contact paths
    hrefs = [h.strip() for h in doc.xpath("//a/@href")]
    out["tel"] = sum(1 for h in hrefs if h.lower().startswith("tel:"))
    out["mailto"] = sum(1 for h in hrefs if h.lower().startswith("mailto:"))
    out["whatsapp"] = any(("wa.me/" in h or "api.whatsapp.com" in h or "whatsapp://" in h) for h in hrefs)
    forms = doc.xpath("//form")
    out["forms"] = len(forms)
    fields = []
    for f in forms[:4]:
        n = len(f.xpath(".//input[not(@type='hidden') and not(@type='submit') and not(@type='button')]"
                        "|.//textarea|.//select"))
        if n:
            fields.append(n)
    out["form_fields"] = max(fields) if fields else 0
    out["form_upload"] = bool(doc.xpath("//form//input[@type='file']"))
    out["booking"] = bool(BOOKING.search(low))
    out["calc"] = bool(CALC.search(" ".join(hrefs).lower()) or CALC.search(clean(" ".join(doc.xpath("//a/text()|//button/text()")), 5000).lower()))
    out["chat"] = bool(CHAT.search(low))
    social = Counter()
    for h in hrefs:
        hl = h.lower()
        for s in ("facebook", "instagram", "linkedin", "youtube", "tiktok", "pinterest", "xing"):
            if s + ".com" in hl:
                social[s] = 1
    out["social"] = sorted(social)

    # --- navigation labels
    nav = doc.xpath("//nav//a|//header//a|//*[contains(@class,'menu')]//a")
    labels = []
    for a in nav[:60]:
        t = clean(tx(a), 40)
        if 2 <= len(t) <= 30 and not t.startswith(("+", "0")) and "@" not in t:
            tl = t.lower()
            if tl not in labels:
                labels.append(tl)
    out["nav"] = labels[:14]

    # --- CTAs: buttons and button-styled links, in document order
    ctas = []
    for el in doc.xpath("//a|//button|//input[@type='submit']"):
        cls = (el.get("class") or "").lower()
        role = (el.get("role") or "").lower()
        text = clean(tx(el) if el.tag != "input" else (el.get("value") or ""), 60)
        if not text or len(text) > 45:
            continue
        if el.tag in ("button", "input") or role == "button" or re.search(r"btn|button|cta|elementor-button|wp-block-button|et_pb_button|fusion-button", cls):
            if text.lower() in ("menu", "menü", "x", "schließen", "close", "akzeptieren", "alle akzeptieren",
                                "ablehnen", "einstellungen", "speichern", "ok", "suchen", "search", "zustimmen"):
                continue
            if re.search(r"cookie|consent|akzeptier|ablehn|datenschutz|einstellung|^zurück$|^weiter$|^previous$|^next$|^prev$|^schließen$", text, re.I):
                continue
            ctas.append(text)
        if len(ctas) >= 8:
            break
    out["cta"] = ctas[:8]
    out["cta_kind"] = [cta_kind(t) for t in ctas[:8]]

    # --- headings: hero + section sequence
    h1 = [clean(tx(h), 140) for h in doc.xpath("//h1")]
    h1 = [h for h in h1 if h]
    out["h1"] = h1[:2]
    out["n_h1"] = len(h1)
    heads = []
    for h in doc.xpath("//h1|//h2|//h3"):
        t = clean(tx(h), 90)
        if t:
            heads.append((h.tag, t))
    h2s = [t for tag, t in heads if tag == "h2"]
    # The H1 is the hero, not a section: classify H2s (or H2+H3 on thin pages).
    use = h2s if len(h2s) >= 3 else [t for tag, t in heads if tag != "h1"]
    seq = []
    for t in use[:40]:
        k = section_of(t)
        if k and (not seq or seq[-1] != k):
            seq.append(k)
    out["sections"] = seq[:16]
    out["h2"] = h2s[:12]
    out["n_h2"] = len(h2s)
    if h1:
        hl = h1[0].lower()
        city = (row.get("city") or "").lower().split(" ")[0]
        out["h1_city"] = bool(city and len(city) > 2 and city in hl)
        out["h1_trade"] = bool(TRADE_WORDS.get(row["category_key"]) and TRADE_WORDS[row["category_key"]].search(hl))
        out["h1_words"] = len(hl.split())

    # --- legal / tracking / consent (on raw markup)
    out["gfonts_remote"] = "fonts.googleapis.com" in low or "fonts.gstatic.com" in low
    out["typekit"] = "use.typekit.net" in low
    out["consent"] = [k for k, rx in CONSENT.items() if rx.search(low)]
    out["tracking"] = [k for k, rx in TRACKING.items() if rx.search(low)]
    out["impressum"] = bool(re.search(r"impressum|imprint", low))
    out["datenschutz"] = bool(re.search(r"datenschutz|privacy", low))
    out["barrierefrei"] = bool(re.search(r"barrierefrei|accessibility|erklärung zur barriere", low))
    out["agb"] = bool(re.search(r"\bagb\b|geschäftsbedingungen", low))
    out["reviews_widget"] = [k for k, rx in REVIEW_WIDGET.items() if rx.search(low)]

    # --- motion (markup)
    motion = {k for k, rx in MOTION.items() if rx.search(low)}
    anims = Counter(ANIM_NAMES.findall(low))

    # --- stylesheets: inline + 2 own files
    css = "\n".join(s.text or "" for s in doc.xpath("//style")
                    if not re.search(r"global-styles|wp-block|core-block|classic-theme|wp-emoji|wp-img-auto", s.get("id") or ""))[:200_000]
    css += "\n" + " ".join(doc.xpath("//@style"))[:50_000]
    gf = google_fonts(css_links + re.findall(r"@import\s+url\(['\"]?([^'\")]+)", css))
    host = urlparse(final).netloc.split(":")[0].removeprefix("www.")
    own = []
    for h in css_links:
        u = urljoin(final, h.replace("&amp;", "&"))
        uh = urlparse(u).netloc.removeprefix("www.")
        if uh.endswith(host) and not CSS_LIB.search(u):
            own.append(u)
    # Elementor writes the page's own design into post-NNN.css and the kit's globals into post-<kit>.css
    own.sort(key=lambda u: (0 if re.search(r"elementor/css/post-|style\.css|custom|theme|main|global|kit", u) else 1))
    fetched = 0
    for u in own[:4]:
        if fetched >= 2:
            break
        try:
            _, c = get(u, timeout=8)
            if c:
                css += "\n" + c[:CSS_MAX]
                fetched += 1
        except Exception:
            pass
    out["css_fetched"] = fetched
    gf += google_fonts(re.findall(r"@import\s+url\(['\"]?([^'\")]+)", css))
    css = css.lower()
    out["gfonts"] = sorted(set(gf))[:6]
    if "fonts.googleapis.com" in css or "fonts.gstatic.com" in css:
        out["gfonts_remote"] = True

    motion |= {k for k, rx in MOTION.items() if k in ("aos", "animate_css", "parallax", "swiper", "slick", "owl") and rx.search(css)}
    anims.update(ANIM_NAMES.findall(css))
    out["motion"] = sorted(motion)
    out["anim_names"] = [a for a, _ in anims.most_common(5)]
    out["keyframes"] = len(set(KEYFRAMES.findall(css)))
    out["transitions"] = len(TRANSITION.findall(css))
    out["hover_transform"] = len(TRANSFORM_HOVER.findall(css))
    out["reduced_motion"] = bool(REDUCED.search(css))
    radii = [int(x) for x in RADIUS.findall(css) if int(x) < 200]
    out["radius_med"] = sorted(radii)[len(radii) // 2] if radii else None
    out["shadows"] = len(SHADOW.findall(css))
    out["gradients"] = len(GRADIENT.findall(css))
    out["clamp"] = bool(CLAMP.search(css))
    out["css_grid"] = bool(GRID.search(css))
    out["backdrop"] = bool(BACKDROP.search(css))
    out["uppercase"] = len(UPPER.findall(css))

    # colours
    cols = Counter()
    for m in HEX.finditer(css):
        cols[norm_hex(m.group(1))] += 1
    for m in RGB.finditer(css):
        try:
            rgb = tuple(min(255, int(x)) for x in m.groups())
            cols["%02x%02x%02x" % rgb] += 1
        except ValueError:
            pass
    brand = [c for c, _ in cols.most_common(80) if is_brandish(c) and c not in DEFAULT_COLORS][:4]
    out["colors"] = brand
    vp = VAR_PRIMARY.findall(css)
    prim = None
    for v in vp:
        if v.startswith("#"):
            hv = norm_hex(v[1:])
        else:
            mm = RGB.search(v)
            hv = "%02x%02x%02x" % tuple(min(255, int(x)) for x in mm.groups()) if mm else None
        if hv and len(hv) == 6 and hv not in DEFAULT_COLORS and is_brandish(hv):
            prim = hv
            break
    out["primary"] = prim or (brand[0] if brand else None)
    out["primary_fam"] = hue_family(out["primary"]) if out["primary"] else None
    # dark theme? body/background declarations that are dark
    bgs = re.findall(r"(?:body|html)\s*{[^}]{0,300}background(?:-color)?\s*:\s*#([0-9a-fA-F]{3,6})", css)
    if bgs:
        _, _, l = color_info(norm_hex(bgs[0]) if len(bgs[0]) in (3, 6) else "ffffff")
        out["dark_bg"] = l < 0.3

    fonts = Counter()
    for m in FONT_FAMILY.finditer(css):
        f = first_family(m.group(1))
        if f:
            fonts[font_key(f)] += 1
    for m in FONT_FACE.finditer(css):
        f = first_family(m.group(1))
        if f:
            fonts[font_key(f)] += 2
    for f in out["gfonts"]:
        fonts[font_key(f)] += 5
    out["fonts"] = [f for f, _ in fonts.most_common(3)]
    out["font_selfhosted"] = bool(FONT_FACE.search(css)) and not out["gfonts_remote"]

    # --- visible text: trust, register, numbers
    text = visible_text(doc)
    out["words"] = len(text.split())
    tl = text.lower()
    out["trust"] = [k for k, rx in TRUST.items() if rx.search(tl)]
    m = SINCE.search(tl)
    if m:
        y = int(m.group(1))
        if 1850 <= y <= 2026:
            out["since"] = y
    m = YEARS.search(tl)
    if m:
        out["years_exp"] = int(m.group(1))
    m = COUNTS.search(tl)
    if m:
        out["proof_count"] = True
    du, sie = len(DU.findall(tl)), len(SIE.findall(text))
    out["register"] = "du" if du > sie and du >= 3 else ("sie" if sie >= 3 else "neutral")
    out["opening_hours"] = bool(re.search(r"öffnungszeit|mo\.?\s*[-–]\s*fr|montag\s*(bis|-|–)\s*freitag", text, re.I))
    out["price_shown"] = bool(re.search(r"(ab|von)\s*(€|eur)\s*\d|\d+[,.]?\d*\s*(€|eur)\b", text, re.I))
    return out


def safe_extract(row):
    try:
        return extract(row)
    except Exception as e:
        return {"id": row["id"], "t": row["category_key"], "c": row["country"], "err": "x_" + type(e).__name__}


# ---------------------------------------------------------------- runner
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--workers", type=int, default=40)
    ap.add_argument("--batch", type=int, default=400)
    ap.add_argument("--deadline", type=int, default=150)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    k, n = (int(x) for x in a.shard.split("/"))

    done = set()
    if os.path.exists(a.out):
        for line in open(a.out):
            try:
                done.add(json.loads(line)["id"])
            except Exception:
                pass
    rows = []
    for line in open(a.inp):
        r = json.loads(line)
        # Stable pseudo-random order across trades, so every batch is a fair sample.
        hk = int(hashlib.md5(r["id"].encode()).hexdigest()[:8], 16)
        if hk % n == k and r["id"] not in done:
            rows.append((hk, r))
    rows = [r for _, r in sorted(rows, key=lambda x: x[0])]
    if a.limit:
        rows = rows[:a.limit]
    print(f"shard {k}/{n}: {len(rows)} to do, {len(done)} done", flush=True)

    t0 = time.time()
    total = 0
    with open(a.out, "a") as fo:
        for i in range(0, len(rows), a.batch):
            chunk = rows[i:i + a.batch]
            pool = ThreadPoolExecutor(a.workers)
            futs = {pool.submit(safe_extract, r): r for r in chunk}
            fin, late = wait(futs, timeout=a.deadline)
            for f in fin:
                fo.write(json.dumps(f.result(), ensure_ascii=False, separators=(",", ":")) + "\n")
            for f in late:
                r = futs[f]
                fo.write(json.dumps({"id": r["id"], "t": r["category_key"], "c": r["country"], "err": "deadline"}) + "\n")
            fo.flush()
            pool.shutdown(wait=False, cancel_futures=True)
            total += len(chunk)
            rate = total / max(1, time.time() - t0)
            print(f"shard {k}: {total}/{len(rows)}  {rate:.1f}/s  late={len(late)}", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()

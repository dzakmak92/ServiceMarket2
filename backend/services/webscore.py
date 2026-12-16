"""Website scoring for the Prospector: how dated is a business's web presence?

Pure analysis, no network: callers hand in the fetched HTML and get back a
0-100 score, a label and the checks behind it. The batch tool
(tools/prospector/webscore.py) and the on-demand re-check route share this
module so a site scored in bulk and one re-scored from the page agree.

The score measures what a visitor notices and what dates a site, from the
markup alone. It is a triage signal for outreach, not a design review:
`bad` and `lacking` are the businesses most likely to be running on paper.

    https       8   served over HTTPS
    mobile     18   responsive viewport, no fixed-width layout
    modern     16   HTML5, semantic markup, no table/frame/font-tag layout
    fresh       8   copyright year is current (unknown earns a little, stale nothing)
    content    12   enough text, images, headings
    contact    12   tappable phone, e-mail, enquiry form
    engage     10   online booking or quote tool, chat/messenger, social links,
                    analytics or a consent tool -- signs somebody tends the site
    legal       8   Impressum and Datenschutz reachable
    meta        8   title, description, social/structured data, favicon

    good >= 80, lacking 55-79, bad < 55. The thresholds were set against a
    hand-checked sample: a current template with everything in place lands
    above 80, a tidy but untended site in the middle, and anything without a
    mobile layout or HTTPS falls below 55.
"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin, urlparse

SOCIAL_HOSTS = ("facebook.com", "instagram.com", "linkedin.com", "google.com", "youtube.com",
                "tiktok.com", "herold.at", "gelbeseiten.de", "wko.at", "firmenabc.at",
                "11880.com", "business.site", "linktr.ee", "wa.me", "xing.com",
                "meinestadt.de", "dasoertliche.de", "golocal.de", "yelp.com", "yelp.de")

PARKED = re.compile(
    r"domain (is|ist) (for sale|zu verkaufen)|this domain (is parked|has been registered)|"
    r"diese domain (steht zum verkauf|wurde registriert|ist geparkt)|sedo(parking)?\.com|"
    r"hier entsteht|website (geht|ist) bald online|in kürze (online|verfügbar|wieder)|coming soon|under construction|website im aufbau|"
    r"webseite (ist )?im aufbau|baustelle|default web ?page|apache2 (ubuntu|debian) default|"
    r"account (has been )?suspended|parkingcrew|domain-parking", re.I)

BUILDERS = [
    ("wordpress", r"wp-content|wp-includes|<meta[^>]+generator[^>]+wordpress"),
    ("wix", r"wixstatic\.com|x-wix-|wix\.com website builder|_wixCssImports"),
    ("jimdo", r"jimdo(free)?\.com|jimdofree|jimstatic|jimcdn"),
    ("squarespace", r"squarespace(-cdn)?\.com|static1\.squarespace"),
    ("webflow", r"webflow\.(com|io)|data-wf-(page|site)"),
    ("shopify", r"cdn\.shopify\.com"),
    ("ionos", r"mywebsite|website-editor\.net|ionos|1und1"),
    ("typo3", r"typo3(conf|temp)|<meta[^>]+generator[^>]+typo3"),
    ("joomla", r"<meta[^>]+generator[^>]+joomla|/media/jui/|/components/com_"),
    ("drupal", r"<meta[^>]+generator[^>]+drupal|/sites/default/files"),
    ("contao", r"<meta[^>]+generator[^>]+contao|/assets/contao/"),
    ("weebly", r"weebly\.com|editmysite\.com"),
    ("godaddy", r"godaddy|wsimg\.com"),
    ("herold", r"herold\.at/|heroldwebsite|website\.herold"),
    ("google_sites", r"sites\.google\.com"),
    ("frontpage", r"<meta[^>]+generator[^>]+(frontpage|microsoft word|golive|dreamweaver|namo)"),
]
BOOKING = re.compile(
    r"calendly\.com|termin(buchung|vereinbarung| buchen| online)|online[- ]?termin|"
    r"booking\.|etermin\.net|timify|shore\.com|simplybook|bookingkit|terminland|"
    r"angebot(srechner| anfordern|sanfrage)|preisrechner|kostenrechner|konfigurator", re.I)
def _is_html5(html: str) -> bool:
    """True when the page opens with <!doctype html>, after leading comments.

    A regex with a repeated lazy comment group backtracks without end on pages
    that start with an unclosed comment, so the comments are skipped by hand.
    """
    head = html[:20000].lstrip()
    while head.startswith("<!--"):
        end = head.find("-->")
        if end < 0:
            return False
        head = head[end + 3:].lstrip()
    return bool(re.match(r"(?i)<!doctype html\s*>", head))


EMAIL = re.compile(r"[a-z0-9][a-z0-9._%+\-]{0,63}@[a-z0-9][a-z0-9.\-]{0,62}\.[a-z]{2,10}", re.I)
EMAIL_JUNK = re.compile(
    r"\.(png|jpe?g|gif|svg|webp|css|js|woff2?)$|sentry|wixpress|example\.|domain\.|"
    r"@(2x|3x)|noreply|no-reply|mustermann|ihre?-?(e-?)?mail|name@|email@|user@|"
    r"schema\.org|w3\.org|googlemail\.l|your@|@sentry|@email\.|@domain|@test\.", re.I)
GENERIC_MAIL_HOSTS = ("gmail.com", "gmx.at", "gmx.de", "gmx.net", "web.de", "aon.at", "a1.net",
                      "chello.at", "t-online.de", "outlook.com", "hotmail.com", "yahoo.com",
                      "yahoo.de", "icloud.com", "live.at", "live.de", "freenet.de", "liwest.at",
                      "kabsi.at", "drei.at", "utanet.at", "inode.at", "aol.com", "posteo.de",
                      "mail.de", "arcor.de", "online.de", "me.com", "msn.com", "gmx.ch")


def label_for(score: int) -> str:
    return "good" if score >= 80 else "lacking" if score >= 55 else "bad"


def is_social(url: str) -> bool:
    try:
        host = urlparse(url if "//" in url else "//" + url).netloc.lower().split(":")[0]
    except ValueError:
        return False
    host = host[4:] if host.startswith("www.") else host
    return any(host == s or host.endswith("." + s) for s in SOCIAL_HOSTS)


def normalise_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, re.I):
        url = "http://" + url.lstrip("/")
    return url


def _strip(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript|svg|template)\b.*?</\1>", " ", html)
    html = re.sub(r"(?s)<!--.*?-->", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()


def _deobfuscate(text: str) -> str:
    text = re.sub(r"\s*(\[|\(|\{)\s*(at|ät|æt)\s*(\]|\)|\})\s*", "@", text, flags=re.I)
    text = re.sub(r"\s*(\[|\(|\{)\s*(dot|punkt)\s*(\]|\)|\})\s*", ".", text, flags=re.I)
    return text.replace("&#64;", "@").replace("&#x40;", "@").replace("%40", "@")


def extract_emails(html: str, site_host: str = "") -> list[str]:
    """E-mail addresses published on the page, best first.

    Addresses on the site's own domain come before free-mail ones, and
    role addresses (office@, info@) before personal-looking ones, so the
    first entry is the one the business itself puts forward.
    """
    found: dict[str, int] = {}
    for m in EMAIL.finditer(_deobfuscate(html)):
        e = m.group(0).lower().strip(".")
        if EMAIL_JUNK.search(e) or len(e) > 80:
            continue
        local, _, host = e.partition("@")
        if re.fullmatch(r"[0-9a-f]{16,}", local):
            continue
        rank = 2
        if site_host and (host == site_host or host.endswith("." + site_host)
                          or site_host.endswith("." + host)):
            rank = 0
        elif host in GENERIC_MAIL_HOSTS:
            rank = 1
        if re.match(r"(office|info|kontakt|contact|mail|buero|büro|anfrage|service|hallo|hello|"
                    r"post|firma|team|welcome|willkommen)$", local):
            rank -= 0.5
        found[e] = min(found.get(e, 9), rank)
    return [e for e, _ in sorted(found.items(), key=lambda kv: (kv[1], len(kv[0])))][:5]


def find_subpages(html: str, base: str) -> list[str]:
    """Kontakt and Impressum links on the same host, at most two."""
    host = urlparse(base).netloc.lower()
    out: list[str] = []
    for want in (r"impressum|imprint|legal-notice", r"kontakt|contact"):
        for m in re.finditer(r'(?is)<a\b[^>]*href\s*=\s*["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html):
            href, label = m.group(1).strip(), _strip(m.group(2))
            if href.lower().startswith(("mailto:", "tel:", "javascript:")):
                continue
            if re.search(want, href, re.I) or re.search(want, label, re.I):
                try:
                    full = urljoin(base, href)
                    same = urlparse(full).netloc.lower() == host
                except ValueError:          # "[shortcode id=4]" in an href reads as a bad IPv6 literal
                    continue
                if same and full not in out and full != base:
                    out.append(full)
                    break
    return out[:2]


def analyse(final_url: str, html: str, extra_html: str = "", elapsed_ms: int | None = None,
            today: date | None = None) -> dict:
    """Score one site. `html` is the homepage, `extra_html` any sub-pages."""
    today = today or date.today()
    low = html.lower()
    allhtml = html + "\n" + extra_html
    text = _strip(html)
    host = urlparse(final_url).netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    c: dict = {}
    parts: dict[str, int] = {}

    # --- parked / placeholder pages short-circuit to the bottom of the scale
    if len(text) < 1500 and PARKED.search(text[:1500]) or (len(text) < 400 and PARKED.search(low[:3000])):
        return {"label": "bad", "score": 5, "checks": {"parked": True, "final_url": final_url},
                "parts": {}, "emails": extract_emails(allhtml, host), "builder": None}

    # --- JavaScript app shells: the markup says nothing until a browser runs it
    c["js_shell"] = (len(text) < 250 and len(re.findall(r"(?i)<script\b", html)) >= 1
                     and bool(re.search(r'(?i)id\s*=\s*["\'](root|app|__next|__nuxt|q-app)["\']|ng-app|'
                                        r"data-reactroot|<app-root|__NEXT_DATA__|window\.__NUXT__", html)))

    # --- https
    c["https"] = final_url.lower().startswith("https://")
    parts["https"] = 8 if c["https"] else 0

    # --- mobile
    vp = re.search(r'(?is)<meta[^>]+name\s*=\s*["\']viewport["\'][^>]*>', html)
    c["viewport"] = bool(vp and "width=device-width" in vp.group(0).lower().replace(" ", ""))
    c["media_queries"] = "@media" in low or bool(re.search(
        r"bootstrap|tailwind|elementor|foundation|uikit|bulma|w3\.css|flex(box)?|display:\s*grid", low))
    fixed = re.search(r'(?i)<(table|div|body)[^>]+width\s*=\s*["\']?(7[5-9]\d|[89]\d\d|1[0-2]\d\d)\b', html)
    c["fixed_width"] = bool(fixed)
    parts["mobile"] = (13 if c["viewport"] else 0) + (5 if c["media_queries"] else 0)
    if c["fixed_width"]:
        parts["mobile"] = max(0, parts["mobile"] - 8)

    # --- modern
    n_tables = len(re.findall(r"(?i)<table\b", html))
    c["table_layout"] = n_tables >= 4 and len(re.findall(r"(?i)<(div|section|article|main)\b", html)) < n_tables * 3
    c["frames"] = bool(re.search(r"(?i)<frame(set)?\b", html))
    c["font_tags"] = len(re.findall(r"(?i)<(font|center|marquee|blink)\b", html)) >= 3
    c["flash"] = bool(re.search(r"(?i)\.swf\b|shockwave-flash", html))
    c["html5"] = _is_html5(html)
    c["semantic"] = bool(re.search(r"(?i)<(header|nav|main|section|footer|article)\b", html))
    jq = re.search(r"(?i)jquery[-./]?(\d)\.(\d+)", html)
    c["old_jquery"] = bool(jq and int(jq.group(1)) == 1 and int(jq.group(2)) < 12)
    years = [int(y) for y in re.findall(
        r"(?i)(?:©|&copy;|copyright|\(c\))[^<]{0,40}?((?:19|20)\d\d)(?:\s*[-–]\s*((?:19|20)\d\d))?", allhtml)
        for y in y if y]
    years = [y for y in years if 1995 <= y <= today.year + 1]
    c["copyright_year"] = max(years) if years else None
    modern = 0
    modern += 4 if c["html5"] else 0
    modern += 4 if c["semantic"] else 0
    modern += 0 if (c["table_layout"] or c["frames"]) else 5
    modern += 0 if (c["font_tags"] or c["flash"] or c["old_jquery"]) else 3
    if c["frames"] or c["flash"]:
        modern = min(modern, 4)
    parts["modern"] = modern
    if c["copyright_year"]:
        age = today.year - c["copyright_year"]
        parts["fresh"] = 8 if age <= 1 else 4 if age <= 3 else 0
    else:
        parts["fresh"] = 3

    # --- content
    c["text_chars"] = len(text)
    c["images"] = len(re.findall(r"(?i)<img\b", html)) + len(re.findall(r"(?i)background-image", html))
    c["headings"] = len(re.findall(r"(?i)<h[1-3]\b", html))
    parts["content"] = ((5 if len(text) >= 1500 else 3 if len(text) >= 700 else 1 if len(text) >= 250 else 0)
                        + (4 if c["images"] >= 4 else 2 if c["images"] >= 1 else 0)
                        + (3 if c["headings"] >= 3 else 1 if c["headings"] >= 1 else 0))

    # --- contact
    c["tel_link"] = "href=\"tel:" in low or "href='tel:" in low
    emails = extract_emails(allhtml, host)
    c["email_shown"] = bool(emails)
    c["form"] = bool(re.search(r"(?is)<form\b(?![^>]*search).*?<(textarea|input[^>]+type=[\"']?email)", allhtml))
    c["messenger"] = bool(re.search(r"(?i)wa\.me/|api\.whatsapp\.com|whatsapp://|m\.me/|tawk\.to|crisp\.chat|"
                                    r"userlike|intercom|tidio|smartsupp", allhtml))
    c["booking"] = bool(BOOKING.search(_strip(allhtml)) or re.search(
        r"(?i)calendly\.com|etermin\.net|timify|simplybook|terminland", allhtml))
    c["social_links"] = bool(re.search(r"(?i)href=[\"'][^\"']*(facebook\.com|instagram\.com|linkedin\.com|"
                                       r"youtube\.com|tiktok\.com)/", html))
    c["analytics"] = bool(re.search(r"(?i)googletagmanager|google-analytics|gtag\(|matomo|plausible\.io|"
                                    r"fbq\(|hotjar|clarity\.ms", html))
    c["reviews_widget"] = bool(re.search(r"(?i)provenexpert|trustpilot|trustindex|elfsight|"
                                         r"google[- ]?(reviews|bewertungen)|ausgezeichnet\.org", html))
    parts["contact"] = min(12, (4 if c["tel_link"] else 0) + (4 if c["email_shown"] else 0)
                           + (4 if c["form"] else 0)
                           + (2 if re.search(r"(\+4[39]|0)\s?[\d /()\-]{7,}", text) and not c["tel_link"] else 0))

    # --- legal
    c["impressum"] = bool(re.search(r"(?i)impressum|imprint|offenlegung", html))
    c["datenschutz"] = bool(re.search(r"(?i)datenschutz|privacy|dsgvo", html))
    c["cookie_banner"] = bool(re.search(r"(?i)cookie(bot|consent|-banner|hinweis| settings|yes)|borlabs|"
                                        r"usercentrics|complianz|onetrust|klaro", html))
    parts["legal"] = (4 if c["impressum"] else 0) + (4 if c["datenschutz"] else 0)
    parts["engage"] = min(10, (4 if c["booking"] else 0) + (3 if c["messenger"] else 0)
                          + (2 if c["social_links"] else 0) + (2 if c["analytics"] else 0)
                          + (2 if c["cookie_banner"] else 0) + (2 if c["reviews_widget"] else 0))

    # --- meta
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
    c["title"] = bool(title and len(_strip(title.group(1))) >= 8)
    c["description"] = bool(re.search(r'(?is)<meta[^>]+name\s*=\s*["\']description["\'][^>]+content\s*=\s*["\'][^"\']{30,}', html)
                            or re.search(r'(?is)<meta[^>]+content\s*=\s*["\'][^"\']{30,}["\'][^>]+name\s*=\s*["\']description', html))
    c["open_graph"] = 'property="og:' in low or "property='og:" in low
    c["structured_data"] = "application/ld+json" in low or "itemtype=" in low
    c["favicon"] = bool(re.search(r'(?i)<link[^>]+rel\s*=\s*["\'][^"\']*icon', html))
    parts["meta"] = ((2 if c["title"] else 0) + (3 if c["description"] else 0)
                     + (2 if (c["open_graph"] or c["structured_data"]) else 0) + (1 if c["favicon"] else 0))

    builder = next((name for name, pat in BUILDERS if re.search(pat, html, re.I)), None)
    c["builder"] = builder
    if builder == "frontpage":
        parts["modern"] = min(parts["modern"], 4)
    if elapsed_ms is not None:
        c["response_ms"] = elapsed_ms
    c["final_url"] = final_url[:300]
    c["parts"] = parts

    score = max(0, min(100, sum(parts.values())))
    # A page with almost nothing on it cannot be "good" however clean its markup.
    # An unrendered app shell is the exception: it is judged on what can be seen.
    if c["js_shell"]:
        score = max(score, 55) if c["viewport"] else score
    elif c["text_chars"] < 250 and c["images"] < 2:
        score = min(score, 45)
    label = label_for(score)
    return {"label": label, "score": score, "checks": c, "parts": parts,
            "emails": emails, "builder": builder}

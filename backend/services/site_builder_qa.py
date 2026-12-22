"""Static quality check for one self-contained demo page (index.html).

Standard library only, on purpose: the same file is imported by the backend,
which refuses a build whose page fails it, and is mounted into the Managed
Agents sandbox as /mnt/session/uploads/site_qa.py so the building agent runs
exactly the check its output will meet:

    python3 /mnt/session/uploads/site_qa.py /mnt/session/outputs/index.html

Exit code 0 means no errors (warnings may remain); the JSON report goes to
stdout. What a browser would measure (overflow at 360 px, contrast, LCP) is not
checked here; those stay with the agent's own judgement and, where a browser
is available in the sandbox, its screenshots.
"""
from __future__ import annotations

import html as _html
import json
import re
import sys
from html.parser import HTMLParser

MAX_BYTES = 4_000_000
BADGE_PREFIX = "Entwurf von ServiceMarket für"
BADGE_SUFFIX = "nicht öffentlich"
IMPRESSUM_PROVIDER = "ServiceMarket (Demo-Entwurf)"

# Attributes that make a browser fetch something, per tag. <a href> is absent
# on purpose: a link is a click, not a request.
_RESOURCE_ATTRS = {
    "script": ("src",), "img": ("src", "srcset"), "source": ("src", "srcset"),
    "iframe": ("src",), "frame": ("src",), "embed": ("src",), "object": ("data",),
    "video": ("src", "poster"), "audio": ("src",), "track": ("src",),
    "input": ("src",), "image": ("href", "xlink:href"), "use": ("href", "xlink:href"),
    "feimage": ("href", "xlink:href"),
}
_CSS_URL = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""", re.I | re.S)
_CSS_IMPORT = re.compile(r"""@import\s+(?:url\()?\s*['"]?([^'")\s;]+)""", re.I)


# Embedded raster images (JPEG/PNG/WebP/AVIF/GIF/HEIC as data: URIs). A demo
# is built from SVG and CSS: we may not use the business's photos and hold no
# stock licence, so anything photo-sized is refused. Small rasters (a texture,
# a favicon) pass with a warning.
_RASTER = re.compile(r"data:image/(jpe?g|png|webp|avif|gif|heic|heif|bmp|tiff?)[^,]*;base64,([A-Za-z0-9+/=\s]+)", re.I)
PHOTO_BYTES = 15_000


def _rasters(text: str) -> list[int]:
    """Decoded sizes of every embedded raster image."""
    return [len(re.sub(r"\s+", "", m.group(2))) * 3 // 4 for m in _RASTER.finditer(text)]


def _is_local(ref: str) -> bool:
    """True when a resource reference needs no request at all."""
    ref = (ref or "").strip()
    return not ref or ref.startswith(("data:", "#", "about:blank", "blob:"))


class _Scan(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.saw_html = False
        self.h1 = 0
        self.robots: list[str] = []
        self.tel_links = 0
        self.external: list[str] = []
        self.imgs_without_alt = 0
        self.iframes = 0
        self.text: list[str] = []
        self.css: list[str] = []
        self.inline_styles: list[str] = []
        self._in = ""

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.saw_html = True
            self.html_lang = a.get("lang")
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta" and a.get("name", "").lower() == "robots":
            self.robots.append(a.get("content", "").lower())
        elif tag == "a" and a.get("href", "").strip().lower().startswith("tel:"):
            self.tel_links += 1
        elif tag == "link":
            href = a.get("href", "")
            if not _is_local(href):
                self.external.append(f"<link rel={a.get('rel', '')!r} href={href[:120]!r}>")
        if tag == "img" and "alt" not in a:
            self.imgs_without_alt += 1
        if tag == "iframe":
            self.iframes += 1
        for attr in _RESOURCE_ATTRS.get(tag, ()):
            val = a.get(attr, "")
            refs = [p.strip().split(" ")[0] for p in val.split(",")] if attr == "srcset" else [val]
            for ref in refs:
                if not _is_local(ref):
                    self.external.append(f"<{tag} {attr}={ref[:120]!r}>")
        if a.get("style"):
            self.inline_styles.append(a["style"])
        if tag in ("script", "style"):
            self._in = tag

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._in = ""

    def handle_data(self, data):
        if self._in == "style":
            self.css.append(data)
        elif self._in == "script":
            pass
        else:
            self.text.append(data)


def check_html(page: str | bytes) -> dict:
    """Return {"ok", "errors", "warnings", "stats"} for one demo page."""
    raw = page.encode("utf-8") if isinstance(page, str) else page
    text = raw.decode("utf-8", errors="replace")
    errors: list[str] = []
    warnings: list[str] = []

    if len(raw) >= MAX_BYTES:
        errors.append(f"Seite ist {len(raw) / 1e6:.1f} MB groß (Grenze 4 MB)")
    if "<html" not in text[:5000].lower():
        errors.append("Kein <html>-Element am Anfang der Datei")

    s = _Scan()
    try:
        s.feed(text)
        s.close()
    except Exception as exc:  # noqa: BLE001 — a page the parser chokes on is a finding
        errors.append(f"HTML nicht lesbar: {type(exc).__name__}")

    if not any("noindex" in r and "nofollow" in r for r in s.robots):
        errors.append('Fehlt: <meta name="robots" content="noindex, nofollow">')
    visible = re.sub(r"\s+", " ", _html.unescape(" ".join(s.text)))
    if BADGE_PREFIX not in visible or BADGE_SUFFIX not in visible:
        errors.append(f'Fehlt: Demo-Hinweis "{BADGE_PREFIX} <Firma> · {BADGE_SUFFIX}"')
    if IMPRESSUM_PROVIDER not in visible:
        errors.append(f'Fehlt: Impressum nennt "{IMPRESSUM_PROVIDER}"')
    if s.h1 != 1:
        errors.append(f"Genau eine H1 erwartet, gefunden: {s.h1}")
    if not s.tel_links:
        errors.append("Kein tel:-Link")
    if s.iframes:
        errors.append(f"{s.iframes} iframe(s): keine Einbettungen in der Demo")

    css = "\n".join(s.css + s.inline_styles)
    ext = list(s.external)
    for m in _CSS_URL.finditer(css):
        if not _is_local(m.group(2)):
            ext.append(f"CSS url({m.group(2)[:120]})")
    for m in _CSS_IMPORT.finditer(css):
        if not _is_local(m.group(1)):
            ext.append(f"CSS @import {m.group(1)[:120]}")
    if ext:
        errors.append("Externe oder relative Ressourcen (die Seite muss alles inline enthalten): "
                      + "; ".join(sorted(set(ext))[:10]))

    sizes = _rasters(text)
    photos = [n for n in sizes if n >= PHOTO_BYTES]
    if photos:
        errors.append(f"{len(photos)} eingebettete(s) Foto/Rasterbild(er) ab {PHOTO_BYTES // 1000} KB: "
                      "keine Fotos und kein Stock – Bildwelt aus SVG/CSS, Platz für echte Fotos als "
                      'Illustration mit "Platz für Ihr Foto"')
    elif sizes:
        warnings.append(f"{len(sizes)} kleine(s) Rasterbild(er): besser als SVG/CSS")

    if "prefers-reduced-motion" not in text:
        errors.append("prefers-reduced-motion wird nicht berücksichtigt")
    lang = (s.html_lang or "").lower()
    if not lang.startswith("de"):
        warnings.append(f'<html lang> sollte "de-AT" oder "de-DE" sein, ist {s.html_lang!r}')
    if s.imgs_without_alt:
        warnings.append(f"{s.imgs_without_alt} <img> ohne alt")
    if re.search(r"(?i)cookie[- ]?(banner|consent|hinweis)|cookiebot|usercentrics|borlabs", text):
        warnings.append("Sieht nach Cookie-Banner aus: die Demo braucht keinen")
    if "IntersectionObserver" not in text:
        warnings.append("Kein IntersectionObserver: Reveals bitte damit statt mit Scroll-Listenern")
    if re.search(r"addEventListener\(\s*['\"]scroll['\"]", text):
        warnings.append("Scroll-Listener gefunden: für Animationen IntersectionObserver nutzen")
    if "font-face" in text and "base64" not in text:
        warnings.append("@font-face ohne base64: Schriften müssen inline eingebettet sein")

    stats = {
        "bytes": len(raw),
        "h1": s.h1,
        "tel_links": s.tel_links,
        "placeholders": text.count("[[BITTE ERGÄNZEN"),
        "beispiel_labels": len(re.findall(r"\bBeispiel\b", visible)),
    }
    return {"ok": not errors, "errors": errors, "warnings": warnings, "stats": stats}


def main(argv: list[str]) -> int:
    path = argv[1] if len(argv) > 1 else "/mnt/session/outputs/index.html"
    with open(path, "rb") as fh:
        report = check_html(fh.read())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

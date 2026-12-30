"""The business logo on the quote and invoice PDFs (services/pdf_logo.py).

Both documents are drawn with and without a logo; a transparent PNG, a JPEG,
a file that is not an image and an image too big to print as it is. The
storage read is mocked: no network.
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import date
from decimal import Decimal as D
from io import BytesIO

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PIL import Image, ImageFile  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402

from services import invoice_archive, pdf_logo, storage  # noqa: E402
from services.invoice_pdf import render_invoice_pdf  # noqa: E402
from services.quote_pdf import render_quote_pdf  # noqa: E402


def _png(w=400, h=100, mode="RGBA") -> bytes:
    im = Image.new(mode, (w, h), (0, 90, 120, 0) if mode == "RGBA" else (0, 90, 120))
    if mode == "RGBA":
        for x in range(w // 4, w // 2):
            for y in range(h // 4, h // 2):
                im.putpixel((x, y), (0, 90, 120, 255))
    out = BytesIO()
    im.save(out, format="PNG")
    return out.getvalue()


def _jpeg(w=300, h=300) -> bytes:
    out = BytesIO()
    Image.new("RGB", (w, h), (200, 40, 40)).save(out, format="JPEG")
    return out.getvalue()


def _images(pdf: bytes) -> int:
    return pdf.count(b"/Subtype /Image")


QUOTE = {"quote_number": "AN-2026-0001", "title": "Malerarbeiten", "status": "draft",
         "net_total": D("100"), "vat_total": D("20"), "gross_total": D("120"),
         "lines": [{"kind": "labor", "description": "Wände streichen", "qty": D("1"),
                    "unit": "Pauschal", "unit_price": D("100"), "vat_rate": D("20"),
                    "net_amount": D("100"), "vat_amount": D("20")}]}
PRO = {"business_name": "Malerei Muster e.U.", "business_address": "Werkgasse 4",
       "business_postal_code": "1100", "business_city": "Wien", "invoice_country": "AT"}
INVOICE = {
    "invoice_number": "RE-2026-0001", "type": "standard", "status": "issued",
    "issue_date": date(2026, 12, 1), "service_date_start": date(2026, 11, 30),
    "due_date": date(2026, 12, 15), "invoice_country": "AT",
    "net_total": D("100"), "vat_total": D("20"), "gross_total": D("120"),
    "pro_snapshot": {"business_name": "Malerei Muster e.U.", "business_address": "Werkgasse 4"},
    "customer_snapshot": {"name": "Erika Kundin", "address": "Teststraße 1"},
    "lines": [{"kind": "labor", "description": "Wände streichen", "qty": D("1"), "unit": "Pauschal",
               "unit_price": D("100"), "vat_rate": D("20"), "tax_treatment": "standard",
               "net_amount": D("100"), "vat_amount": D("20")}],
}


def quote_pdf(logo=None) -> bytes:
    return render_quote_pdf(dict(QUOTE), pro=dict(PRO), customer={"name": "Erika Kundin"}, logo=logo)


# ── the two documents ──────────────────────────────────────────────────

def test_quote_without_logo_has_no_extra_image():
    base = quote_pdf()
    assert base.startswith(b"%PDF") and _images(base) == 0


def test_quote_draws_the_logo_on_every_page_header():
    with_logo = quote_pdf(_png())
    assert with_logo.startswith(b"%PDF") and _images(with_logo) >= 1


def test_invoice_with_and_without_logo():
    base = render_invoice_pdf(dict(INVOICE))
    with_logo = render_invoice_pdf(dict(INVOICE), _jpeg())
    assert base.startswith(b"%PDF") and with_logo.startswith(b"%PDF")
    assert _images(with_logo) == _images(base) + 1


def test_broken_logo_never_breaks_a_document():
    for bad in (b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"\x89PNG\r\n\x1a\n-truncated", b""):
        q = quote_pdf(bad)
        i = render_invoice_pdf(dict(INVOICE), bad)
        assert q.startswith(b"%PDF") and _images(q) == 0
        assert i.startswith(b"%PDF") and _images(i) == _images(render_invoice_pdf(dict(INVOICE)))


# ── fitting ────────────────────────────────────────────────────────────

def test_logo_is_scaled_into_the_header_box():
    _, w, h = pdf_logo.prepare(_png(4000, 1000))
    assert h <= 18 * mm + 0.01 and w <= 45 * mm + 0.01
    _, w, h = pdf_logo.prepare(_jpeg(300, 300))
    assert abs(h - 18 * mm) < 0.01 and abs(w - 18 * mm) < 0.01   # square: height-bound


def test_transparency_goes_on_white_not_black():
    fitted = pdf_logo._fit(_png(), 45, 18)
    im = Image.open(BytesIO(fitted[0]))
    assert im.mode == "RGB" and im.getpixel((0, 0)) == (255, 255, 255)


def test_a_logo_over_the_decode_budget_is_skipped_before_decoding(monkeypatch):
    # A flat-colour PNG compresses to almost nothing, so the 2 MB upload cap
    # says nothing about its pixels. Over the budget it is not decoded.
    monkeypatch.setattr(pdf_logo, "MAX_DECODE_PIXELS", 1_000_000)
    big = _png(1200, 1000, mode="RGB")
    loaded = []
    real_load = ImageFile.ImageFile.load

    def spy(self):
        loaded.append(self.size)
        return real_load(self)
    monkeypatch.setattr(ImageFile.ImageFile, "load", spy)
    assert pdf_logo.prepare(big) is None and loaded == []
    assert pdf_logo.prepare(_png(900, 1000, mode="RGB")) is not None


def test_a_big_jpeg_is_decoded_reduced():
    out = BytesIO()
    Image.new("RGB", (4800, 3200), (200, 40, 40)).save(out, format="JPEG")
    fitted = pdf_logo._fit(out.getvalue(), 45, 18)
    im = Image.open(BytesIO(fitted[0]))
    assert max(im.size) <= pdf_logo.MAX_PIXELS
    assert abs(fitted[1] / fitted[2] - 1.5) < 0.01            # aspect kept


def test_a_big_transparent_palette_png_still_goes_on_white():
    im = Image.new("P", (3000, 1000), 0)
    im.putpalette([0, 0, 0, 0, 90, 120] + [0] * 762)
    im.paste(1, (1000, 300, 2000, 700))
    out = BytesIO()
    im.save(out, format="PNG", transparency=0)
    fitted = pdf_logo._fit(out.getvalue(), 45, 18)
    flat = Image.open(BytesIO(fitted[0]))
    assert flat.mode == "RGB" and max(flat.size) <= pdf_logo.MAX_PIXELS
    assert flat.getpixel((0, 0)) == (255, 255, 255)            # not black
    assert flat.getpixel((flat.width // 2, flat.height // 2)) == (0, 90, 120)


def test_unreadable_logo_is_none():
    assert pdf_logo.prepare(None) is None
    assert pdf_logo.prepare(b"not an image") is None
    assert pdf_logo.flowable(b"not an image") is None


# ── reading the file (storage mocked) ──────────────────────────────────

def test_load_reads_through_the_storage_helper(monkeypatch):
    seen = {}

    async def fake_download(bucket, key):
        seen["at"] = (bucket, key)
        return b"LOGO"
    monkeypatch.setattr(storage, "is_configured", lambda: True)
    monkeypatch.setattr(storage, "download", fake_download)
    assert asyncio.run(pdf_logo.load("logos/pro-1/logo.png")) == b"LOGO"
    assert seen["at"] == ("logos", "pro-1/logo.png")


def test_load_never_raises(monkeypatch):
    async def gone(bucket, key):
        raise storage.StorageError("download failed (404)")
    monkeypatch.setattr(storage, "is_configured", lambda: True)
    monkeypatch.setattr(storage, "download", gone)
    assert asyncio.run(pdf_logo.load("logos/pro-1/logo.png")) is None
    assert asyncio.run(pdf_logo.load("logos/../etc/passwd")) is None     # refused ref
    assert asyncio.run(pdf_logo.load(None)) is None
    monkeypatch.setattr(storage, "is_configured", lambda: False)
    assert asyncio.run(pdf_logo.load("logos/pro-1/logo.png")) is None


def test_issued_invoice_takes_the_logo_it_was_issued_with():
    snap = {"business_name": "X", "logo_file_id": "logos/p/alt.png"}
    assert asyncio.run(invoice_archive.logo_ref({"pro_snapshot": snap, "pro_id": "p"})) == "logos/p/alt.png"
    import json
    assert asyncio.run(invoice_archive.logo_ref({"pro_snapshot": json.dumps(snap), "pro_id": "p"})) \
        == "logos/p/alt.png"
    # Snapshots store values as text, so a missing logo reads "None".
    assert asyncio.run(invoice_archive.logo_ref(
        {"pro_snapshot": {"business_name": "X", "logo_file_id": "None"}, "pro_id": "p"})) is None


def test_invoice_renderer_passes_the_logo(monkeypatch):
    async def fake_download(bucket, key):
        return _png()
    monkeypatch.setattr(storage, "is_configured", lambda: True)
    monkeypatch.setattr(storage, "download", fake_download)
    inv = {**INVOICE, "pro_snapshot": {**INVOICE["pro_snapshot"], "logo_file_id": "logos/p/l.png"},
           "pro_id": "p"}
    with_logo = asyncio.run(invoice_archive.pdf_renderer(inv)())
    assert _images(with_logo) == _images(render_invoice_pdf(dict(INVOICE))) + 1

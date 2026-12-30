"""The business's logo on the Angebot and the Rechnung.

The logo is uploaded in Einstellungen (POST /api/profile/pro/logo) into the
logos bucket, and its storage ref sits on pro_profiles.logo_file_id. Until
now only the Job File export drew it. Both document PDFs now put it in the
header when there is one.

Best effort throughout: a missing logo, a storage that is not configured or
does not answer, a file that is gone or will not decode (an SVG renamed to
.png, a truncated upload) costs the logo, never the document. Each such case
is logged and the PDF is drawn without it.

Two halves, so the renderers stay synchronous and free of I/O:

  * `load(ref)`      – async: the raw bytes through the storage helper;
  * `prepare(raw)`   – sync: decoded, transparency put on white, scaled into
                       a box (about 18 mm high at most), as a reportlab
                       ImageReader with its printed width and height.
"""
from __future__ import annotations

import asyncio
import logging
from io import BytesIO
from typing import Any, Optional

logger = logging.getLogger(__name__)

# The header box. 18 mm high is about the height of the letterhead block;
# 45 mm wide keeps a wide word mark from pushing the business name aside.
MAX_H_MM = 18.0
MAX_W_MM = 45.0
# A logo is printed a few centimetres wide: more pixels than this only make
# the PDF heavy (an upload may be a 4000-pixel photo of a sign).
MAX_PIXELS = 1200
# The decode budget. Uploads are capped at 2 MB, not in pixels, and a flat
# colour PNG of 12000 x 12000 fits in 2 MB but decodes to over half a gigabyte.
# A logo larger than this is skipped (logged) before any pixel is decoded.
MAX_DECODE_PIXELS = 25_000_000
# The document must not wait on a slow storage for its decoration.
FETCH_TIMEOUT_S = 10.0


async def load(ref: Optional[str]) -> Optional[bytes]:
    """The logo's bytes, or None. Never raises."""
    if not ref:
        return None
    from services import storage
    if not storage.is_configured():
        return None
    try:
        bucket, key = storage.parse_ref(str(ref))
        return await asyncio.wait_for(storage.download(bucket, key), FETCH_TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001 — best effort by design
        logger.info("pdf logo: %s unavailable (%s)", ref, type(exc).__name__)
        return None


def _fit(raw: Optional[bytes], max_w_mm: float,
         max_h_mm: float) -> Optional[tuple[bytes, float, float]]:
    """(PNG bytes, width_pt, height_pt) fitted into the box, or None."""
    if not raw:
        return None
    try:
        from PIL import Image as PILImage, ImageOps
        from reportlab.lib.units import mm

        im = PILImage.open(BytesIO(raw))
        iw, ih = im.size
        if iw <= 0 or ih <= 0:
            return None
        if iw * ih > MAX_DECODE_PIXELS:
            logger.info("pdf logo: not drawn (%dx%d px is over the decode budget)", iw, ih)
            return None
        # A JPEG can be decoded at a fraction of its size (1/2 .. 1/8), which
        # saves most of the memory for a large photo of a sign.
        if im.format == "JPEG":
            im.draft("RGB", (MAX_PIXELS, MAX_PIXELS))
        im.load()
        im = ImageOps.exif_transpose(im)
        # Scaled down first, so the conversions below work on the small copy.
        if max(im.size) > MAX_PIXELS:
            if im.mode == "P":
                im = im.convert("RGBA")
            im.thumbnail((MAX_PIXELS, MAX_PIXELS))
        # Transparent areas go on white paper. A plain RGB conversion turns
        # them black, and a logo on a black block is not the business's logo.
        if im.mode in ("RGBA", "LA", "P", "PA"):
            im = im.convert("RGBA")
            flat = PILImage.new("RGB", im.size, (255, 255, 255))
            flat.paste(im, mask=im.split()[-1])
            im = flat
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        iw, ih = im.size
        out = BytesIO()
        im.save(out, format="PNG", optimize=True)
        ratio = min(max_w_mm * mm / iw, max_h_mm * mm / ih)
        return out.getvalue(), iw * ratio, ih * ratio
    except Exception as exc:  # noqa: BLE001 — an unreadable logo is skipped
        logger.info("pdf logo: not drawn (%s)", type(exc).__name__)
        return None


def prepare(raw: Optional[bytes], max_w_mm: float = MAX_W_MM,
            max_h_mm: float = MAX_H_MM) -> Optional[tuple[Any, float, float]]:
    """(ImageReader, width_pt, height_pt) for drawing on a canvas, or None
    when there is no logo or it cannot be read. Never raises."""
    fitted = _fit(raw, max_w_mm, max_h_mm)
    if not fitted:
        return None
    from reportlab.lib.utils import ImageReader
    png, w, h = fitted
    return ImageReader(BytesIO(png)), w, h


def flowable(raw: Optional[bytes], max_w_mm: float = MAX_W_MM,
             max_h_mm: float = MAX_H_MM, h_align: str = "RIGHT"):
    """The logo as a platypus Image for a document flow, or None."""
    fitted = _fit(raw, max_w_mm, max_h_mm)
    if not fitted:
        return None
    from reportlab.platypus import Image
    png, w, h = fitted
    img = Image(BytesIO(png), width=w, height=h)
    img.hAlign = h_align
    return img

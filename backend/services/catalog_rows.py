"""Article rows of a wholesaler catalogue: checking what the browser sends,
and what an article costs the business.

The browser reads the DATANORM or CSV files (frontend/src/datanorm) and sends
one compact row per article. Nothing it sends is trusted here: every field is
cut, checked or refused, because a request can be written by hand.

A row has an operation:

  u  the whole article (new, or replacing what is there)
  c  a change: a field that is missing keeps its value. An article nobody
     knows is added if the row carries a name, otherwise counted not_found
  p  a price for an article that must exist (DATPREIS)
  d  delete

and a price mode `pm`: 0 the row says nothing about the price, 1 it replaces
the price (list, net, factor), 2 it sets the net price and leaves the list
price (a DATPREIS file with net prices next to a list price file).
"""
from __future__ import annotations

import math
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

# How much one business may store, over all its catalogues, and how many.
MAX_ARTICLES = 250_000
MAX_CATALOGS = 20
# One batch. The browser also keeps a batch below about 1.5 MB, well under
# what the hosting accepts per request (storage.UPLOAD_BODY_LIMIT).
MAX_BATCH = 2_000
MAX_DISCOUNTS = 10_000
MAX_LONG_TEXT = 2_000
# A purchase price of more than twice the list price is a misread file.
MAX_FACTOR = 2

OPS = ("u", "c", "p", "d")
# Control characters, and halves of a character (surrogates), which Postgres
# refuses: one such row would fail its whole batch.
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]")
_TEXT = {"n": 300, "ean": 20, "mc": 40, "mk": 60, "gn": 120, "un": 12, "dg": 20}


def text(value, limit: int) -> Optional[str]:
    if value is None:
        return None
    s = _CTRL.sub(" ", str(value)).strip()[:limit].strip()
    return s or None


def _number(value, top: float) -> Optional[float]:
    """A finite number from 0 to top, or None. Raises on anything else, so a
    broken price refuses the row instead of becoming 'no price'."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("number")
    n = float(value)
    if not math.isfinite(n) or n < 0 or n > top:
        raise ValueError("number")
    return n


def clean_row(raw) -> Optional[dict]:
    """The row as the database takes it, or None when it is not usable."""
    if not isinstance(raw, dict):
        return None
    op = raw.get("op")
    no = str(raw.get("no") if raw.get("no") is not None else "").strip()
    # A number that would have to be cut is another article's number.
    if op not in OPS or not no or len(no) > 40 or _CTRL.search(no):
        return None
    if op == "d":
        return {"op": op, "no": no}
    row = {"op": op, "no": no, **{k: text(raw.get(k), n) for k, n in _TEXT.items()}}
    row["lt"] = text(raw.get("lt"), MAX_LONG_TEXT)
    pm = raw.get("pm") or 0
    if pm not in (0, 1, 2):
        return None
    try:
        row["lp"] = _number(raw.get("lp"), 99_999_999)
        row["np"] = _number(raw.get("np"), 99_999_999)
        row["f"] = _number(raw.get("f"), MAX_FACTOR)
        pu = _number(raw.get("pu"), 1_000_000)
    except ValueError:
        return None
    if row["f"] == 0 or (pu is not None and (pu < 1 or pu != int(pu))):
        return None
    row["pu"] = int(pu) if pu is not None else None
    row["pm"] = pm
    row["rq"] = bool(raw.get("rq"))
    if op == "u" and not row["n"]:
        return None
    return row


def clean_rows(raws: list) -> tuple[list[dict], int]:
    """(usable rows, refused). An article number counts once per batch: the
    last row wins, as the same file read twice would."""
    out: dict[str, dict] = {}
    refused = 0
    for raw in raws:
        row = clean_row(raw)
        if row is None:
            refused += 1
        else:
            out.pop(row["no"], None)
            out[row["no"]] = row
    return list(out.values()), refused


_SIX = Decimal("0.000001")


def purchase_price(a: dict) -> dict:
    """What one unit of an article costs the business, and why.

    Net price from the file; otherwise list price less the article's own
    discount from the price file; otherwise less the discount the business
    entered for the group; otherwise less the group discount from the file;
    otherwise the plain list price, marked as such (`basis` 'list'), because
    a list price taken for a purchase price is a mistake somebody pays for.

    `ek` is for ONE unit, with up to six decimals (3,40 per 100 is 0,034).
    """
    unit = Decimal(int(a.get("price_unit") or 1))

    def one(v) -> float:
        return float((Decimal(v) / unit).quantize(_SIX, ROUND_HALF_UP))

    lp, net = a.get("list_price"), a.get("net_price")
    if a.get("on_request") or (lp is None and net is None):
        return {"ek": None, "basis": "request" if a.get("on_request") else "none", "discount_pct": None}
    if net is not None:
        return {"ek": one(net), "basis": "net", "discount_pct": None}
    if a.get("factor") is not None:
        f, basis = Decimal(a["factor"]), "article"
    elif a.get("own_pct") is not None:
        f, basis = 1 - Decimal(a["own_pct"]) / 100, "own"
    elif a.get("file_factor") is not None:
        f, basis = Decimal(a["file_factor"]), "group"
    else:
        return {"ek": one(lp), "basis": "list", "discount_pct": None}
    pct = float(((1 - f) * 100).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return {"ek": one(Decimal(lp) * f), "basis": basis, "discount_pct": pct}

"""Which calculators (Gewerke) a pro may use.

A business sees only the catalogue of its own trade (owner's rule, Dec
2026): a painter never sees the electrician's catalogue. Stored on
`pro_profiles.enabled_trades`:

* NULL  — not chosen yet: no catalogue at all. The business picks its
          trade once — at onboarding, or later once in Settings
          (POST /api/profile/trades/initial).
* array — exactly these, in any order; an empty array means none.

After the first choice only an admin changes it, normally by approving a
`trade_change_requests` row with the business's Gewerbeschein (migration
091, routes/profile_routes.py and routes/admin_routes.py).

Before migration 091 a NULL meant "every offered trade", and onboarding
never set the column, so every business saw every catalogue.

Folierung is not a catalogue trade (it has its own calculator in the
frontend), so it only ever appears here, and only an admin switches it on.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException

from db import pg
from services import estimator

FOLIERUNG = "folierung"
ALL_TRADES: tuple[str, ...] = (*estimator.OFFERED_TRADES, FOLIERUNG)
DEFAULT_TRADES: tuple[str, ...] = tuple(estimator.OFFERED_TRADES)
LABELS = {**estimator.TRADE_LABELS, FOLIERUNG: "Folierung"}

_JOB_TRADE: dict[str, str] = {}


# The marketplace category words `pro_profiles.service_categories` holds,
# onto catalogue trades. The onboarding step writes the first nineteen
# (routes/auth_routes.py TRADE_TO_CATEGORY, checked against this in
# tests/test_trade_order.py); the rest are older words the frontend reads the
# same way (frontend/src/utils/trade.js ALIAS). `carpentry` and `moving` were
# read as Montage until Tischler and Umzug went on the picker (Wave D).
CATEGORY_TO_TRADE = {
    "painting": "maler", "tiling": "fliesen", "electrical": "elektrik",
    "plumbing": "sanitaer", "gardening": "garten", "home_cleaning": "reinigung",
    "handyman": "montage", "flooring": "boden", "windows": "fenster",
    "roofing": "dach", "hvac": "heizung",
    "drywall": "trockenbau", "masonry": "maurer", "demolition": "abriss",
    "carpentry": "tischler", "moving": "umzug",
    "scaffolding": "geruest", "solar": "solar", "surveying": "gutachter",
    "cleaning": "reinigung", "locksmith": "montage", "appliance_repair": "montage",
}


def chosen(service_categories: Optional[list[str]]) -> list[str]:
    """The catalogue trades a profile says the business works in, in the
    order it chose them, each once. Catalogue keys are accepted as they are."""
    out: list[str] = []
    for c in service_categories or []:
        t = CATEGORY_TO_TRADE.get(c, c)
        if t in estimator.OFFERED_TRADES and t not in out:
            out.append(t)
    return out


def effective(stored: Optional[list[str]]) -> list[str]:
    """The enabled trades in display order, from the stored column value.
    NULL (not chosen yet) is none."""
    return [t for t in ALL_TRADES if t in (stored or ())]


# The marketplace word each catalogue trade is written as in
# `service_categories`: the first category that maps onto it, so the same
# words onboarding writes (routes/auth_routes.py TRADE_TO_CATEGORY, checked
# in tests/test_trade_lock.py).
TRADE_CATEGORY: dict[str, str] = {}
for _cat, _trade in CATEGORY_TO_TRADE.items():
    TRADE_CATEGORY.setdefault(_trade, _cat)


def catalogue_trade(category: str) -> Optional[str]:
    """The offered catalogue trade a `service_categories` word stands for,
    or None for a word that names no calculator ("other", old words)."""
    t = CATEGORY_TO_TRADE.get(category, category)
    return t if t in estimator.OFFERED_TRADES else None


def categories_for(enabled: list[str], existing: Optional[list[str]]) -> list[str]:
    """`service_categories` once the enabled trades are `enabled`: one word
    per enabled catalogue trade, in the order the profile already had them
    (new ones after), then the words that name no calculator, kept as they
    were."""
    out: list[str] = []
    seen: set[str] = set()
    for c in existing or []:
        t = catalogue_trade(c)
        if t and t in enabled and t not in seen:
            out.append(c)
            seen.add(t)
    for t in enabled:
        if t in estimator.OFFERED_TRADES and t not in seen:
            out.append(TRADE_CATEGORY.get(t, t))
            seen.add(t)
    out += [c for c in existing or [] if catalogue_trade(c) is None and c not in out]
    return out


def check_categories(requested: list[str], enabled: list[str]) -> None:
    """403 when a profile edit names a catalogue trade the business is not
    enabled for. Removing one, reordering and the words that name no
    calculator stay free; adding a trade is a request with a Gewerbeschein."""
    extra = sorted({t for c in requested or []
                    if (t := catalogue_trade(c)) and t not in enabled})
    if extra:
        raise HTTPException(
            403, "Ein weiteres Gewerk wird mit Gewerbeschein beantragt und vom "
                 "Admin freigegeben (Einstellungen › Gewerk). "
                 f"Nicht freigeschaltet: {', '.join(LABELS.get(t, t) for t in extra)}.")


async def stored_for(pro_id: str) -> Optional[list[str]]:
    """The raw column: None means the business has not chosen yet."""
    return await pg.fetchval("select enabled_trades from pro_profiles where id = $1", pro_id)


def clean(requested: list[str]) -> list[str]:
    """Known keys only, in display order; refuses anything unknown."""
    unknown = sorted(set(requested) - set(ALL_TRADES))
    if unknown:
        raise HTTPException(422, f"Unknown trade(s): {', '.join(unknown)}")
    return [t for t in ALL_TRADES if t in requested]


async def enabled_for(pro_id: str) -> list[str]:
    return effective(await stored_for(pro_id))


def job_allowed(job_key: Optional[str], enabled: list[str]) -> bool:
    """Whether a job may be shown to a business with these trades. Jobs filed
    under a trade that is not on offer at all are the catalogue's business."""
    if not job_key:
        return False
    t = trade_of(job_key)
    return t not in ALL_TRADES or t in enabled


def trade_of(job_key: str) -> Optional[str]:
    """The catalogue trade a job belongs to (key prefixes are not reliable)."""
    if not _JOB_TRADE:
        _JOB_TRADE.update({j["key"]: j["trade"] for j in estimator.jobs(include_hidden=True)})
    return _JOB_TRADE.get(job_key)


async def require_job(pro_id: str, job_key: str) -> None:
    """403 when the job's trade is switched off for this pro."""
    trade = trade_of(job_key)
    # Only the switchable trades are gated; a job filed under a trade that is
    # not on offer at all is the catalogue's business, not this switch's.
    if trade in ALL_TRADES and trade not in await enabled_for(pro_id):
        raise HTTPException(403, "Diese Kalkulation ist für dein Konto nicht freigeschaltet.")

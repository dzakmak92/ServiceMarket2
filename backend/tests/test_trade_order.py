"""E22 (eng-12): the estimator opens on the trades chosen at onboarding.

Onboarding stores the chosen trades as marketplace categories in
`pro_profiles.service_categories`, in the order they were picked.
`trades.chosen` turns them back into catalogue trades in that order;
GET /estimate/catalogue sends them as `chosen_trades`, and the card lists them
first and lands on the first.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import estimator, trades  # noqa: E402


def test_onboarding_mapping_reads_back():
    from routes.auth_routes import TRADE_TO_CATEGORY
    for trade, cat in TRADE_TO_CATEGORY.items():
        if trade in estimator.OFFERED_TRADES:
            assert trades.CATEGORY_TO_TRADE[cat] == trade, cat


def test_chosen_keeps_the_order_and_drops_unknowns():
    cats = ["electrical", "painting", "other", "plumbing", "electrical", "nonsense"]
    assert trades.chosen(cats) == ["elektrik", "maler", "sanitaer"]
    assert trades.chosen(None) == [] and trades.chosen([]) == []
    # Catalogue keys (an import, an older client) are read as they are.
    assert trades.chosen(["fliesen", "handyman"]) == ["fliesen", "montage"]

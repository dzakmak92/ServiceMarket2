"""The material list (services/materials.py) and its data."""
import importlib.util
from pathlib import Path

import pytest

from services import estimator, materials

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_materials", ROOT / "tools/materials/check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

ITEMS = {
    "t.glue": {"name": "Kleber", "unit": "kg", "as_of": "2027-01", "packs": [
        {"size": 15, "label": "Eimer", "gross": 119.0, "shops": 3},
        {"size": 5, "label": "Eimer", "gross": 47.6, "shops": 3}]},
    "t.floor": {"name": "Parkett", "unit": "m2"},
    "t.bar": {"name": "Leiste", "unit": "lfm", "packs": [{"size": 2.5, "label": "Stange"}]},
}


@pytest.fixture
def recipe(monkeypatch):
    def use(lines, job="boden.parkett"):
        monkeypatch.setattr(materials, "recipes", lambda: (ITEMS, {job: {"lines": lines}}))
    return use


def one(answers=None, **kw):
    return materials.material_list([estimator.estimate("boden.parkett", answers or {}, **kw)])


def packs(amount, *sizes):
    return [(p["count"], p["size"]) for p in
            materials.pack_up(amount, [{"size": s, "label": "x"} for s in sizes])]


@pytest.mark.parametrize("amount, sizes, want", [
    (37.5, (15, 5), [(2, 15), (2, 5)]),
    (30, (15, 5), [(2, 15)]),
    (43, (15, 5), [(3, 15)]),            # three small ones become a large one
    (20, (25, 5), [(1, 25)]),            # nor four small bags beside a sack
    (10, (25, 5), [(2, 5)]),
    (0.2, (15, 5), [(1, 5)]),
    (0.3, (0.1,), [(3, 0.1)]),           # not four: 0.1 + 0.1 + 0.1 is over 0.3
    (150, (100, 25), [(1, 100), (2, 25)]),
    (7, (), []), (0, (5,), []),
])
def test_packs_cover_the_amount(amount, sizes, want):
    assert packs(amount, *sizes) == want
    if want:
        assert sum(n * s for n, s in want) >= amount - 1e-6


def test_amount_follows_the_operation_and_its_answer(recipe):
    recipe([{"op": "verkleben", "item": "t.glue", "per": 1.0, "waste": 0.1, "basis": "schaetzung",
             "why": "x"}])
    row, = one({"qty": 20})["lines"]
    assert (row["amount"], row["estimated"]) == (22.0, True)
    assert [(p["count"], p["size"]) for p in row["packs"]] == [(1, 15), (2, 5)]
    assert row["cost_net"] == 180.0                    # 100 + 2 x 40, gross prices / 1.19
    assert one({"qty": 20, "pk_verlegung": "klick"})["lines"] == []   # no glue on a click floor


def test_only_factor_and_who_brings_it(recipe):
    recipe([{"item": "t.floor", "per": 1, "only": {"belag_bauseits": ["True"]}, "supply": "kunde",
             "factor": {"verlegeart": {"fischgraet": 1.2}}, "basis": "rechnung", "why": "x"},
            {"item": "t.floor", "per": 1, "only": {"belag_bauseits": ["False"]},
             "basis": "rechnung", "why": "x"}])
    got, = one({"qty": 10, "verlegeart": "fischgraet"})["lines"]
    assert (got["supply"], got["amount"], got["id"]) == ("kunde", 12.0, "kunde:t.floor")
    for no in (False, "nein", "False"):
        got, = one({"qty": 10, "belag_bauseits": no})["lines"]
        assert (got["supply"], got["amount"]) == ("betrieb", 10.0)


def test_two_positions_are_added_before_rounding(recipe):
    recipe([{"op": "verkleben", "item": "t.glue", "per": 1, "basis": "rechnung", "why": "x"}])
    est = [estimator.estimate("boden.parkett", {"qty": q}) for q in (7, 8)]
    row, = materials.material_list(est)["lines"]
    assert [(p["count"], p["size"]) for p in row["packs"]] == [(1, 15)]
    assert row["jobs"] == ["boden.parkett"]


def test_a_job_without_a_recipe_is_named(recipe):
    recipe([], job="boden.laminat")
    got = one({"qty": 7})
    assert (got["lines"], got["missing"], got["cost_net"]) == ([], ["boden.parkett"], 0)


def test_rows_for_the_job_list(recipe):
    recipe([{"op": "verkleben", "item": "t.glue", "per": 1, "basis": "rechnung", "why": "x"},
            {"item": "t.floor", "per": 1, "basis": "rechnung", "why": "x"}])
    assert materials.as_job_materials(one({"qty": 20})["lines"]) == [
        {"name": "Kleber, 15 kg", "qty": 1, "unit": "Eimer", "planned_cost": 100.0},
        {"name": "Kleber, 5 kg", "qty": 1, "unit": "Eimer", "planned_cost": 40.0},
        {"name": "Parkett", "qty": 20.0, "unit": "m2", "planned_cost": 0.0}]


def test_every_offered_trade_has_a_file():
    assert {p.stem for p in materials.DATA.glob("*.json")} == set(estimator.OFFERED_TRADES)


@pytest.mark.parametrize("trade", sorted(p.stem for p in materials.DATA.glob("*.json")))
def test_recipes_hold(trade):
    err, _ = check.check_file(trade)
    assert err == []


def test_same_name_means_same_thing():
    """Lists of several trades add up by name and unit: the packs must agree."""
    seen = {}
    for key, it in materials.recipes()[0].items():
        sizes = sorted(p["size"] for p in it.get("packs") or [])
        first = seen.setdefault((it["name"], it["unit"]), (key, sizes))
        assert first[1] == sizes, f"{key} and {first[0]}: {it['name']}"

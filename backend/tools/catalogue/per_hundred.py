"""Lines counted per 100 m².

An amount on a quote line has two decimals. Mowing costs about 6 cent a m²
and loading the clippings about 2, so a price per m² rounded to the cent was
up to a quarter off: 0.0165 printed as 0.02. The jobs below are big, cheap
areas; their m² operations are counted per 100 m² instead, with the hours,
the material and the waste times 100. The price is the same arithmetic,
only the rounding goes. The job itself stays per m²: the customer and the
form still say m².

Runs last, so every fit, band and fold before it sees the plain m² figures.
"""
from services.op_quantity import EACH, PER_100, UNIT_100

JOBS = {
    "garten.rasenmaehen", "garten.vertikutieren", "garten.laub",
    "garten.winterdienst", "garten.rasen_duengen", "garten.wiese_maehen",
    "reinigung.tiefgarage", "reinigung.unterhalt_buero", "reinigung.ordination",
}


def _x100(pair):
    return tuple(round(v * 100, 6) for v in pair)


def apply(jobs) -> None:
    by_key = {j.key: j for j in jobs}
    assert JOBS <= set(by_key), f"per_hundred: unknown jobs {JOBS - set(by_key)}"
    for key in JOBS:
        job, n = by_key[key], 0
        for op in job.operations:
            if op.unit not in ("m2", "m²") or not (
                    op.qty_from == "" or op.qty_from.startswith(EACH)):
                continue
            op.unit = UNIT_100
            op.qty_from += PER_100
            op.hours_per_unit = _x100(op.hours_per_unit)
            op.material_per_unit = _x100(op.material_per_unit)
            op.debris_kg_per_unit = _x100(op.debris_kg_per_unit)
            op.material_by_country = {c: _x100(r) for c, r in op.material_by_country.items()}
            n += 1
        assert n, f"per_hundred: {key} has no line per m²"

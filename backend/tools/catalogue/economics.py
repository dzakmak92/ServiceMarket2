"""Process economics: rate classes, travel, disposal and the Notdienst call-out.

Catalogue Wave B. Assigned here rather than inside the job files for the same
reason the axes and the answer prices are (`axes.py`, `pricing.py`): these are
decisions about whole classes of operation — every Anfahrt, every skip, every
garden job — and they are only checkable when they can be read down one
column. `apply` fails the build on a key that matches nothing, so a renamed
job or operation cannot silently fall out of its class.

What each table does to the price is in the comment above it. The values with
a source carry it there or beside the constant in `schema.py`.
"""
from schema import Operation as Op, HOURLY, DISPOSAL_PER_T, NOTDIENST_ANFAHRT_NET, op_qty

# ── Rate class ───────────────────────────────────────────────────────────
#
# Which `hourly_rates` row prices the job when it is not the trade's own
# (gar-10, rates-03). The picker still files the job under its trade; only
# the rate moves. Garden maintenance is priced at the Pflege rate (lokali.at
# Wien 30-35 EUR/h), building work in the garden at the GaLaBau rate
# (angebots-meister Geselle 45-62 net). Tree felling is GaLaBau work: rigging,
# a chainsaw crew and a chipper are not a mowing round.
RATE_TRADE = {
    "garten.rasenmaehen": "garten_pflege",
    "garten.vertikutieren": "garten_pflege",
    "garten.laub": "garten_pflege",
    "garten.hecke_schnitt": "garten_pflege",
    "garten.winterdienst": "garten_pflege",
    "garten.baumfaellung": "galabau",
    # Wave C: crown work from a ladder, a lift or a rope is not a mowing
    # round either (daibau Baumfällung 2026: Höhenarbeit 40-60 EUR/h).
    "garten.baumschnitt": "galabau",
    "garten.rasen_neu": "galabau",
    "garten.rollrasen": "galabau",
    "garten.beet_anlegen": "galabau",
    "garten.hecke_pflanzen": "galabau",
    "garten.bewaesserung": "galabau",
    "garten.pflaster": "galabau",
    "garten.terrasse_holz": "galabau",
    "garten.zaun": "galabau",
    "garten.sichtschutz": "galabau",
    "garten.mauer_gabione": "galabau",
    "garten.drainage": "galabau",
    "garten.treppe_aussen": "galabau",
    "garten.pool": "galabau",
    # AK Wien 2026 Glaser 70.00-119.50 net, Ø 88.41.
    "glaser.scheibe": "glaser",
    # svc-11: a locksmith is not the allrounder. Its own rate class, so its
    # accepted prices learn into `schluessel.stundensatz`, not the Montage
    # rate card. Same figures as montage (schema.py), so no price moves.
    "schluessel.tueroeffnung": "schluessel",
}

# ── Uplift exemption (contract §4) ───────────────────────────────────────
#
# Every `kind="travel"` operation is exempt by rule. These are the work that
# happens somewhere other than the site: an occupied Altbau up a narrow stair
# does not slow down a workshop, a desk or a lorry on the motorway (mon-14,
# svc-04). Scaffold rent is material and never carried an hours uplift; it is
# flagged so the engine also keeps the Notdienst factor off it.
UPLIFT_EXEMPT = {
    ("metallbau.gelaender", "fertigung"),      # Fertigung in der Werkstatt
    ("tischler.einbauschrank", "fertigung"),   # workshop
    ("gutachter.bauschaden", "gutachten"),     # Auswertung und Gutachten, at the desk
    ("sanitaer.kamerabefahrung", "protokoll"),
    ("sanitaer.dichtheitspruefung", "protokoll"),
    ("elektrik.e_befund", "protokoll"),        # Befund und Protokoll
    ("umzug.wohnung", "transport"),            # driving
    ("geruest.standard", "miete"),             # rent, four weeks
    ("geruest.standard", "verlaengerung"),     # further weeks
}

# ── Debris type (rates-09, geb-19) ───────────────────────────────────────
#
# Steel radiators, boilers, heat pumps, gutters and a distribution board go to
# the scrap dealer (0 EUR/t), not to the Bauschutt tip at 40-130 EUR/t. A
# bathroom strip-out is mixed construction waste (tiles, sanitaryware,
# plasterboard, pipes), which the tip prices as Baumischabfall.
DEBRIS_TYPE = {
    ("heizung.heizkoerper", "demontage"): "metall",
    ("heizung.waermepumpe", "demontage"): "metall",
    ("sanitaer.therme_tausch", "demontage"): "metall",
    ("dach.rinne", "demontage"): "metall",
    ("elektrik.verteiler", "demontage"): "metall",
    ("sanitaer.bad_komplett", "demontage"): "baumischabfall",
    ("sanitaer.bad_basis", "demontage"): "baumischabfall",
    ("sanitaer.wanne_zu_dusche", "demontage"): "baumischabfall",
}

# ── Disposal per piece (mon-18) ──────────────────────────────────────────
#
# A window or a door is disposed of as one item at a flat fee, not by weight
# at the Bauschutt rate (2.60-9 EUR per window). The removal operation keeps
# its hours and loses its tonnage; a disposal position per piece takes over.
# Sources (mon-18, recomputed by the review): aroundhome 09/2025 Entsorgung
# 20-30 EUR per window (FAQ 15-40); trustlocal pane 10-30; door 15-30.
PER_PIECE_DISPOSAL = {
    "fenster.tausch": ("ausbau", "Entsorgung Altfenster", (15, 40)),
    "glaser.scheibe": ("ausbau", "Entsorgung Altglas", (10, 30)),
    "tischler.innentuer": ("demontage", "Entsorgung Alttür und Zarge", (15, 30)),
    "montage.innentuer": ("demontage", "Entsorgung Alttür", (15, 30)),
}

# ── Container (contract §3, rates-10) ────────────────────────────────────
#
# Where the default job fills a 7 m³ skip or more (the estimator's
# `_container` names a "7 m³ Mulde" or several), the skip is priced once per
# quote. Only DE has a sourced fee (KAEV 2026); in AT the field is inert.
# Excavated soil on garden jobs is left out: it leaves on a lorry by the
# tonne, not in a skip, and no source prices that.
CONTAINER = {
    ("abriss.estrich", "abbruch"): "skip_7_10m3",
    # Bau audit: KAEV prices the skip beside the tonne, mixed waste included.
    ("abriss.entkernung", "rueckbau"): "skip_7_10m3",
    ("abriss.gebaeude", "abbruch"): "skip_7_10m3",
    ("dach.ziegel_umdecken", "abdecken"): "skip_7_10m3",
    ("umzug.entruempelung", "raeumen"): "skip_7_10m3",
    # Heizung audit: the old screed comes out as on `abriss.estrich`.
    ("heizung.fussbodenheizung", "estrich_alt"): "skip_7_10m3",
}

# ── Small disposal folded into setup (calc-12, gar-13) ───────────────────
#
# A line "Entsorgung inkl. Container 0.98 EUR" tells the customer that a
# container comes for a bucket of plaster. Where the default job's disposal
# is under 10 EUR in both countries, the tonnage is dropped and the same money
# is carried as setup time at the trade's rate (rounded up to 0.05 h); the
# setup line is where "Anfahrt, Einrichten" — and taking a bag of offcuts
# back to the yard — already sits. Jobs whose notes promise disposal
# by tonnage (`abtransport`, `gruenschnitt_entsorgung`) or whose form can
# drop the tip fee (mowing, scarifying) keep their line. `altgeraet_entsorgung`
# stays true: the money is still in the quote, in the setup line. `apply`
# re-checks that each job listed here is still under the limit, so a later
# rate change that makes the amount real fails the build instead of hiding it.
FOLD_DISPOSAL = (
    "maler.schimmelsanierung", "maler.risse_sanieren", "maler.bodenbeschichtung",
    "fliesen.fugen_sanieren", "fliesen.einzelne_ersetzen",
    "boden.parkett_schleifen",
    "sanitaer.wc_tauschen", "sanitaer.waschtisch", "sanitaer.rohrbruch",
    "sanitaer.badewanne_tausch", "sanitaer.waschmaschinenanschluss",
    # Sanitär audit: one basin, tray or sink, a tip fee of 2 to 7 EUR.
    "sanitaer.bidet", "sanitaer.kuechenanschluss", "sanitaer.duschwanne_tausch",
    "elektrik.steckdose", "elektrik.aussensteckdose",
)
FOLD_LIMIT_EUR = 10.0

# ── Notdienst-Anfahrt (contract §6, rates-04) ────────────────────────────
#
# Added to every emergency-capable job. Priced once per call-out and only when
# the Notdienst factor applies; AT only (AK Wien 2026 Installateur, 84.67 net
# at 20:00, 94.50 net on Sunday). The AK figure is the installer's; the
# Elektrik Störungssuche borrows it for want of an electrician's night figure.
NOTDIENST_ANFAHRT = Op("notdienst_anfahrt", "Notdienst-Anfahrt", "psch", (0.0, 0.0),
                       kind="travel", uplift_exempt=True,
                       fee_net={c: list(v) for c, v in NOTDIENST_ANFAHRT_NET.items()},
                       only_if="notdienst")


def _op(job, key):
    op = next((o for o in job.operations if o.key == key), None)
    assert op is not None, f"{job.key} has no operation {key!r}"
    return op


def _disposal_eur(job, country):
    """Mid disposal at the job's mid size, in EUR, as the tonnage prices it."""
    q = (job.typical_size[0] + job.typical_size[1]) / 2
    rates = DISPOSAL_PER_T[country]
    lo = hi = 0.0
    for o in job.operations:
        r = rates.get(o.debris_type, rates["bauschutt"])
        # An operation with its own quantity (`qty_from`, Wave C) at the
        # default the estimate opens with — the one `op_qty`.
        oq = op_qty(job, o, q)
        lo += oq * o.debris_kg_per_unit[0] / 1000 * r[0]
        hi += oq * o.debris_kg_per_unit[1] / 1000 * r[1]
    return lo, hi


def apply(jobs) -> None:
    by = {j.key: j for j in jobs}
    unknown = sorted(({k for k in RATE_TRADE} | {k for k, _ in UPLIFT_EXEMPT}
                      | {k for k, _ in DEBRIS_TYPE} | set(PER_PIECE_DISPOSAL)
                      | {k for k, _ in CONTAINER} | set(FOLD_DISPOSAL)) - set(by))
    assert not unknown, f"economics.py names jobs that do not exist: {unknown}"

    for key, cls in RATE_TRADE.items():
        assert all(cls in HOURLY[c] for c in HOURLY), f"{key}: no hourly rate {cls!r}"
        by[key].rate_trade = cls
    for j in jobs:
        if j.trade == "garten":
            assert j.rate_trade, f"{j.key}: every garden job names its rate class"

    for j in jobs:
        for o in j.operations:
            if o.kind == "travel":
                o.uplift_exempt = True
    for key, op in UPLIFT_EXEMPT:
        _op(by[key], op).uplift_exempt = True

    for (key, op), t in DEBRIS_TYPE.items():
        assert all(t in DISPOSAL_PER_T[c] for c in DISPOSAL_PER_T), t
        o = _op(by[key], op)
        assert any(o.debris_kg_per_unit), f"{key}/{op} carries no debris to re-type"
        o.debris_type = t

    for key, (src, label, fee) in PER_PIECE_DISPOSAL.items():
        j = by[key]
        o = _op(j, src)
        assert any(o.debris_kg_per_unit), f"{key}/{src} carries no debris"
        assert j.unit == "Stk" and o.unit == "Stk", key
        o.debris_kg_per_unit = (0.0, 0.0)
        at = j.operations.index(o) + 1
        j.operations.insert(at, Op("entsorgung", label, "Stk", (0.0, 0.0),
                                   kind="disposal", material_per_unit=fee))

    for (key, op), cont in CONTAINER.items():
        o = _op(by[key], op)
        assert any(o.debris_kg_per_unit), f"{key}/{op}: a container for no debris"
        o.container = cont

    for key in FOLD_DISPOSAL:
        j = by[key]
        eur = {c: _disposal_eur(j, c) for c in DISPOSAL_PER_T}
        assert all(0 < sum(v) / 2 < FOLD_LIMIT_EUR for v in eur.values()), (
            f"{key}: disposal {eur} is not a small amount to fold")
        rate = HOURLY["AT"][j.rate_trade or j.trade]
        add = [eur["AT"][i] / rate[i] for i in (0, 1)]
        add = [max(0.05, -(-round(a * 100) // 5) * 0.05) for a in add]
        j.setup_hours = (round(j.setup_hours[0] + add[0], 2),
                         round(j.setup_hours[1] + add[1], 2))
        for o in j.operations:
            o.debris_kg_per_unit = (0.0, 0.0)

    for j in jobs:
        if j.emergency_capable:
            assert not any(o.key == "notdienst_anfahrt" for o in j.operations), j.key
            j.operations.append(Op(**{**NOTDIENST_ANFAHRT.__dict__,
                                      "note_keys": [], "fee_net": dict(NOTDIENST_ANFAHRT.fee_net)}))

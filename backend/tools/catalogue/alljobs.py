import sys; sys.path.insert(0, '.')
import axes
import economics
import pricing
import sources
from extra_forms import EXTRA_FORMS
from schema import validate_questions
from maler_deep import MALER_DEEP
from boden_deep import BODEN_DEEP
from garten_deep import GARTEN_DEEP
from trades import ALL as CORE
from wide1 import BAUEN, TISCHLER, KUECHE
from wide2 import FENSTER, DACH
from wide3 import (HEIZUNG, UMZUG, REINIGUNG, POLSTER, SOLAR, MONTAGE,
                   GUTACHTER, REINIGUNG_FORMS, MONTAGE_FORMS, UMZUG_FORMS)
from wide4 import FAHRZEUGE
from sanitaer_deep import SANITAER_DEEP
from elektrik_deep import ELEKTRIK_DEEP
from heizung_klima import HEIZUNG_KLIMA, BOILER
import newbuild
# Wave E P06-data-maler-geruest
import maler_gold

# Groups the core file predates the group/segment fields; tag them here so the
# catalogue lines up with business_directory."group" for prospect matching.
GROUP_FIX = {
    "maler": ("Maler & Tapezierer", "Maler & Lackierer"),
    "fliesen": ("Boden & Fliesen", "Fliesenleger"),
    "sanitaer": ("Sanitär", "Sanitär- / Klempner"),
    "elektrik": ("Elektrik", "Elektriker"),
    "trockenbau": ("Trockenbau & Verputzen", "Trockenbauer"),
    "abriss": ("Abriss & Entsorgung", "Abrissunternehmen"),
}
for j in CORE:
    if not j.group:
        j.group, j.segment = GROUP_FIX.get(j.trade, ("", ""))

ALL_JOBS = (MALER_DEEP + BODEN_DEEP + GARTEN_DEEP + CORE + SANITAER_DEEP + ELEKTRIK_DEEP + BAUEN + TISCHLER + KUECHE + FENSTER +
            DACH + HEIZUNG + UMZUG + REINIGUNG + POLSTER + SOLAR + MONTAGE +
            GUTACHTER + FAHRZEUGE + HEIZUNG_KLIMA + BOILER
            # Catalogue Wave D: new jobs (cov-01); see `newbuild.py`.
            + newbuild.NEW_JOBS
            # Wave E P06-data-maler-geruest: Treppenhaus, Metall, Dachuntersicht, Mikrozement.
            + maler_gold.NEW_JOBS)
# Maler audit: ten new jobs (audit_maler.py), priced with the rest.
import audit_maler  # noqa: E402
audit_maler.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_maler.JOBS
# Elektrik audit: twelve new jobs (audit_elektrik.py), priced with the rest.
import audit_elektrik  # noqa: E402
audit_elektrik.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_elektrik.JOBS
# Garten audit: eighteen new jobs (audit_garten.py), priced with the rest.
import audit_garten  # noqa: E402
audit_garten.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_garten.JOBS
# Sanitär audit: seventeen new jobs (audit_sanitaer.py), priced with the rest.
import audit_sanitaer  # noqa: E402
audit_sanitaer.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_sanitaer.JOBS
# Heizung audit: Heizung, Solar and Rauchfangkehrer (audit_heizung.py).
import audit_heizung  # noqa: E402
audit_heizung.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_heizung.JOBS
# Dach audit: Dach, Gerüst and Metallbau (audit_dach.py).
import audit_dach  # noqa: E402
audit_dach.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_dach.JOBS
# Bau audit: Trockenbau, Maurer and Abriss (audit_bau.py).
import audit_bau  # noqa: E402
audit_bau.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_bau.JOBS
# Holz audit: Fenster, Tischler, Küche and Polster (audit_holz.py).
import audit_holz  # noqa: E402
audit_holz.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_holz.JOBS
# Montage audit: Montage and Umzug (audit_montage.py).
import audit_montage  # noqa: E402
audit_montage.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_montage.JOBS
# Fliesen/Boden audit (audit_fliesenboden.py).
import audit_fliesenboden  # noqa: E402
audit_fliesenboden.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_fliesenboden.JOBS
# Service audit: Reinigung, KFZ, Fahrrad, Gutachter (audit_service.py).
import audit_service  # noqa: E402
audit_service.check_keys(pricing.PRICING)
ALL_JOBS = ALL_JOBS + audit_service.JOBS
# Wave E P07-data-boden-fliesen: new floor jobs (boden_gold.py).
import boden_gold  # noqa: E402
ALL_JOBS = ALL_JOBS + boden_gold.NEW_JOBS

# Wave E P08-data-sanitaer: new Sanitär jobs (sanitaer_gold_a/_b.py).
import sanitaer_gold_a  # noqa: E402
import sanitaer_gold_b  # noqa: E402
sanitaer_gold_b.check_keys(sanitaer_gold_a.JOBS + sanitaer_gold_b.JOBS)
ALL_JOBS = ALL_JOBS + sanitaer_gold_a.JOBS + sanitaer_gold_b.JOBS
# The Vorwand lines on the WC swap (sanitaer-01), before `pricing.apply`.
sanitaer_gold_a.apply(ALL_JOBS)
# Wave E P09a: the heat jobs of `heizung_gold.py` (Wartung, Öltank, Pellets,
# Kamin, Fräsen, Heizungsprüfung).
from heizung_gold import HEIZUNG_GOLD  # noqa: E402
ALL_JOBS = ALL_JOBS + HEIZUNG_GOLD
# Wave E P09b: PV-Speicher, PV-Reinigung, PV-Anlagencheck, Solarthermie and
# the hidden dezentrale Lüftung (see `solar_gold.py`).
import solar_gold  # noqa: E402
ALL_JOBS = ALL_JOBS + solar_gold.NEW_JOBS

# Wave E P10-data-elektrik: new Elektrik jobs (`elektrik_gold.py`).
import elektrik_gold  # noqa: E402
ALL_JOBS = ALL_JOBS + elektrik_gold.ELEKTRIK_GOLD

# Wave E P12-data-dach-bau: new Dach, Überdachung, Dämmung, Keller, Putz,
# Beton, Abbruch, Asbest, Steinmetz and iSFP jobs, and the options on the
# roofing, Trockenbau and Maurer jobs that exist (`dach_gold.py`,
# `bau_gold.py`). `apply_after_pricing` runs after `pricing.apply` below.
import dach_gold  # noqa: E402
import bau_gold  # noqa: E402
ALL_JOBS = ALL_JOBS + dach_gold.NEW_JOBS + bau_gold.NEW_JOBS
dach_gold.apply(ALL_JOBS)
bau_gold.apply(ALL_JOBS)
# end Wave E P12-data-dach-bau
# Wave E P14-data-service: Hausmeister, Haushaltsreinigung, Wespennest,
# Klavier, Einlagerung, Umzugshelfer, Teppichwäsche and five hidden jobs
# (service_gold.py); the existing Umzug and Reinigung jobs change in wide3.py.
import service_gold  # noqa: E402
ALL_JOBS = ALL_JOBS + service_gold.NEW_JOBS

# Condition and access are not written into the job definitions. They are the
# two questions every job is asked, so they are assigned in one place — see
# `axes.py` for what an axis is and why the wording had to stop being the same
# for a lawn and a bathroom. `validate` fails the build on a typo rather than
# letting a job quietly keep the building wording.
axes.validate(ALL_JOBS)
for j in ALL_JOBS:
    j.condition_axis, j.access_axis = axes.axes_for(j)

# No job may carry its own condition or access question any more: the survey
# builds both from the axis, and a hand-written one would render twice — which
# is how `boden.parkett_schleifen` came to show two consecutive steps both
# headed "Zustand", meaning different things.
_own = [(j.key, q.key) for j in ALL_JOBS for q in j.guided_form
        if q.key in ("condition", "access") or q.affects in ("condition", "access")]
assert not _own, f"condition/access belong to the axis, not the job: {_own}"

# The Reinigung and Montage forms are attached here rather than inline, so
# that all twenty can be read in `wide3.py` as one list of what those two
# trades actually ask. One of them — the lockout — lives in `wide1.py` under
# Bauen & Renovieren, which is the other reason this loop runs over every job
# rather than over the two buckets.
_FORMS = {**REINIGUNG_FORMS, **MONTAGE_FORMS, **UMZUG_FORMS}
for j in ALL_JOBS:
    if j.key in _FORMS:
        assert not j.guided_form, f"{j.key} already has a form"
        j.guided_form = list(_FORMS[j.key])
_unplaced = sorted(set(_FORMS) - {j.key for j in ALL_JOBS})
assert not _unplaced, f"forms written for jobs that do not exist: {_unplaced}"

# The questions the thin templates were missing — appended rather than
# replacing, because what those forms had was right, there was just not enough
# of it. See `extra_forms.py` for the pattern they all shared.
for j in ALL_JOBS:
    extra = EXTRA_FORMS.get(j.key)
    if extra:
        have = {q.key for q in j.guided_form}
        clash = have & {q.key for q in extra}
        assert not clash, f"{j.key}: extra form re-asks {sorted(clash)}"
        j.guided_form = list(j.guided_form) + list(extra)
_unplaced = sorted(set(EXTRA_FORMS) - {j.key for j in ALL_JOBS})
assert not _unplaced, f"extra forms for jobs that do not exist: {_unplaced}"

# Catalogue Wave D (`newbuild.py`): the forms, operations and sources that
# put five hidden trades on the picker, and the jobs folded into others
# (mon-10). Before the answer prices, so `pricing.apply` copies these
# questions like every other; their keys are their own (asserted there).
newbuild.apply(ALL_JOBS)
# Wave E P06-data-maler-geruest: scaffold, paint systems, counts and versions on the Maler jobs.
maler_gold.apply_forms(ALL_JOBS)
# Wave E P10-data-elektrik: answers on Zählerschrank and Herdanschluss.
elektrik_gold.apply(ALL_JOBS)

# What each answer costs. Assigned centrally for the same reason the axes are:
# the tables are worth more when the whole trade can be read down one column
# than when each number sits beside the job it happens to belong to.
_unused = pricing.apply(ALL_JOBS)
assert not _unused, (
    "pricing entries that matched no question — a renamed question stops being "
    f"priced silently: {_unused}")
# Wave E P06-data-maler-geruest: what needs the answer tables above (scopes, new answers).
maler_gold.apply_priced(ALL_JOBS)
# Wave E P07-data-boden-fliesen: options on the existing floor jobs, after
# pricing.py so its bare entries cannot overwrite them (boden_gold.py).
boden_gold.apply(ALL_JOBS)

# Wave E P11-data-fenster-montage: new Fenster, Montage and barrier-free jobs
# (`fenster_gold.py`, `montage_gold.py`), added after the answer prices: they
# carry their own, and no bare `pricing.PRICING` entry may reach their
# question keys. They take their axes like every other job. Then the scopes
# and new answers on the existing Fenster and door jobs (`apply_existing`).
import fenster_gold  # noqa: E402
import montage_gold  # noqa: E402
P11_JOBS = fenster_gold.JOBS + montage_gold.JOBS
_p11_clash = sorted({q.key for j in P11_JOBS for q in j.guided_form} & set(pricing.PRICING))
assert not _p11_clash, f"P11 question keys priced by pricing.PRICING: {_p11_clash}"
ALL_JOBS = ALL_JOBS + P11_JOBS
axes.validate(ALL_JOBS)
for j in P11_JOBS:
    j.condition_axis, j.access_axis = fenster_gold.AXES.get(j.key) or axes.axes_for(j)
fenster_gold.apply_existing(ALL_JOBS)
# Wave E P12-data-dach-bau: the Statiker on `maurer.durchbruch/wand`.
bau_gold.apply_after_pricing(ALL_JOBS)
audit_service.apply_after_pricing(ALL_JOBS)

# Wave E P13-data-garten: new garden jobs (`garten_gold.py`), added after
# the answer prices: they carry their own, and no bare `pricing.PRICING`
# entry may reach their question keys. They take their axes like every other
# job, then the ones that are the growth, the dirt or the hour take theirs
# (`garten_gold.AXES`). Then the new answers on the existing garden jobs.
import garten_gold  # noqa: E402
P13_JOBS = garten_gold.JOBS
_p13_clash = sorted({q.key for j in P13_JOBS for q in j.guided_form} & set(pricing.PRICING))
assert not _p13_clash, f"P13 question keys priced by pricing.PRICING: {_p13_clash}"
ALL_JOBS = ALL_JOBS + P13_JOBS
axes.validate(ALL_JOBS)
for j in P13_JOBS:
    j.condition_axis, j.access_axis = garten_gold.AXES.get(j.key) or axes.axes_for(j)
garten_gold.apply_existing(ALL_JOBS)

# Rate classes, travel, disposal and the Notdienst call-out (Wave B). After
# the answer prices, because a folded disposal must not leave a question
# dropping a tonnage that is no longer there.
economics.apply(ALL_JOBS)

# A job with no condition (or access) axis carries no hidden default uplift
# any more; its fitted price is kept by folding that uplift into its own
# hours once, here, after every operation is in place (see `axes.py`).
NONE_AXIS_FOLDED = axes.fold_none_axis_uplift(ALL_JOBS)

# Wave D (E24, E25): optional upsell positions and recurrence, after the fold
# so their sourced hours are not folded again. See `recur.py`.
import recur  # noqa: E402
recur.apply(ALL_JOBS)
# Wave E P04: § 35a class, cross-sell and version axis per job (no prices).
import links_gold  # noqa: E402
links_gold.apply(ALL_JOBS)
# The structured sources (Wave D, E17): every job's pages, figures, dates and
# VAT, kept in one table so the whole catalogue's evidence can be read and
# checked in one place (see `sources.py`; export.py derives confidence from it).
sources.apply(ALL_JOBS)
# Wave D (int-08): German bands re-derived from German sources, where found.
# Bands and sources only; see `de_bands.py`.
import de_bands  # noqa: E402
de_bands.apply(ALL_JOBS)
# Wave E P06-data-maler-geruest: the façade bands with the scaffold, and the bands per answer.
maler_gold.apply_bands(ALL_JOBS)
# Wave E P05-data-de-fit: the German (and Austrian residual) price fits, an
# override layer over the finished build — per-country hours factors, bands
# fitted to indexed sources, sources corrected. Last, so it sees every
# package's operations; it fails the build when one it names is gone.
import de_fit  # noqa: E402
de_fit.apply(ALL_JOBS)

# Lines that cost a few cent per m², counted per 100 m² (see `per_hundred.py`).
import per_hundred  # noqa: E402
per_hundred.apply(ALL_JOBS)

# What each answer is allowed to do to the price. See `Question` in schema.py:
# the rule that matters is that the default answer costs nothing, because every
# market band in the catalogue was validated with no answers given.
validate_questions(ALL_JOBS)


"""Build-harness checks over the generated catalogue (Wave D, int-20).

The scratch integrity checker of the catalogue review found classes of fault
the export asserts did not catch: a rate key that meant two units, a form that
opened on a quantity the job is not quoted at, a "total" band validated at a
size nobody orders, a yes/no table the estimator could never read, a default
that is not one of the choices, a question that changes nothing. Each rule
below is one of those classes, run over the generator's jobs; export.py fails
the build on any of them.

Every function returns a list of human-readable problems (empty = fine).
Where a rule has known offenders that another finding owns, the allow-list
sits beside the rule with the finding id. Those lists may only shrink: a new
offender fails, and an entry that no longer offends fails too, so the list is
cleaned up as the fix lands.
"""
from schema import HOURLY
from services.op_quantity import source_question
from services import estimator as _E
import sources as SRC
import engine


def _qtables(q):
    return {"uplift": q.uplift, "material_uplift": q.material_uplift,
            "drops": q.drops, "drops_disposal": q.drops_disposal,
            "note_if": q.note_if, "adds": q.adds}


def _offered(q):
    if q.type == "choice":
        return {str(v) for v, _ in q.options}
    if q.type == "bool":
        return {"True", "False"}
    return None


def rate_key_units(jobs):
    """One rate key, one unit. Learning refuses a rate whose unit differs from
    the line's, so a key shared by two units can never learn for one of them
    (estimator.rate_key_index keeps whichever came last)."""
    seen, out = {}, []

    def put(key, unit, where):
        if key in seen and seen[key][0] != unit:
            out.append(f"rate key {key!r}: {seen[key][0]} ({seen[key][1]}) and {unit} ({where})")
        seen.setdefault(key, (unit, where))

    for j in jobs:
        rt = j.rate_trade if j.rate_trade and any(
            j.rate_trade in HOURLY[c] for c in ("AT", "DE")) else j.trade
        put(f"{rt}.stundensatz", "h", j.key)
        put(f"{rt}.entsorgung", "psch", j.key)
        keys = [o.key for o in j.operations]
        dup = sorted({k for k in keys if keys.count(k) > 1})
        if dup:
            out.append(f"{j.key}: operation keys {dup} repeat, so their rate keys collide")
        for o in j.operations:
            rk = f"{j.key}.{o.key}"
            lab, mat = any(o.hours_per_unit), any(o.material_per_unit)
            if lab:
                put(rk, o.unit, j.key)
            if mat:
                put(rk + (".material" if lab else ""), o.unit, j.key)
    return out


def qty_default_in_typical(jobs):
    """The quantity a form opens on is a size the job is quoted at (int-04)."""
    out = []
    for j in jobs:
        for q in j.guided_form:
            if (q.affects == "qty" and q.unit == j.unit
                    and isinstance(q.default, (int, float)) and not isinstance(q.default, bool)
                    and not j.typical_size[0] <= q.default <= j.typical_size[1]):
                out.append(f"{j.key}/{q.key}: default {q.default} outside typical {j.typical_size}")
    return out


# int-03 / calc-02 (rates agent and family owners): "total" bands on jobs
# whose typical size is still a range. The band is checked at one piece
# (engine.app_open_qty), which is what the app opens on, so the check is
# honest; the typical size wants narrowing by whoever re-derives the band.
TOTAL_NOT_ONE = {
    "fliesen.einzelne_ersetzen", "garten.baumschnitt", "garten.baumfaellung",
    "sanitaer.armatur", "elektrik.aussensteckdose", "tischler.innentuer",
    "fenster.tausch", "fenster.rolladen", "fenster.markise", "glaser.scheibe",
    "montage.fliegengitter", "montage.innentuer", "montage.moebel", "montage.regal",
    "montage.rollladen", "montage.schliesszylinder",
}


def total_implies_one(jobs):
    """band_basis "total" is the price of one job, so the typical size is one."""
    out = []
    for j in jobs:
        off = j.band_basis == "total" and tuple(j.typical_size) != (1, 1)
        if off and j.key not in TOTAL_NOT_ONE:
            out.append(f"{j.key}: band_basis total but typical_size {j.typical_size}")
        if not off and j.key in TOTAL_NOT_ONE:
            out.append(f"{j.key}: fixed — remove it from harness.TOTAL_NOT_ONE")
    return out


def answer_tables(jobs):
    """Every answer-keyed table names an answer the form offers, a yes/no
    table is keyed the way the estimator reads it ("True"/"False" — the
    export writes str(key)), and the default is one of the answers."""
    out = []
    for j in jobs:
        for q in j.guided_form:
            where = f"{j.key}/{q.key}"
            offered = _offered(q)
            if q.type == "bool" and not isinstance(q.default, bool):
                out.append(f"{where}: yes/no default {q.default!r} is not a bool")
            if q.type == "choice" and str(q.default) not in offered:
                out.append(f"{where}: default {q.default!r} not in options {sorted(offered)}")
            if offered is None:
                continue
            for name, table in _qtables(q).items():
                for ans in table or {}:
                    if str(ans) not in offered:
                        out.append(f"{where}: {name}[{ans!r}] is not an answer the form offers")
    return out


def _baujahr_live(j):
    """The estimator reads `baujahr` itself (a number cannot key a note_if):
    asbestos on the jobs that open a floor or wall, lead paint on stripping,
    lead pipes on Sanitär (`estimator._notes`)."""
    return (j.key in _E.ASBEST_BY_JOB or j.key in _E.ASBEST_UNLESS_NEWER
            or j.key in _E.BLEIFARBE_JOBS or j.trade == "sanitaer")


# Questions that are asked and change nothing; the family owners' to fix
# (int-12 / cov-17), listed so no new one slips in.
DEAD_KNOWN = {
    "sanitaer.therme_tausch/baujahr_anlage", "sanitaer.bad_basis/groesse",
}


def dead_questions(jobs):
    """A question that asks something must do something with the answer: move
    the price (uplift, drops, adds, quantity, derive) or print a note."""
    out = []
    for j in jobs:
        scaled = {source_question(o.qty_from) for o in j.operations}
        for q in j.guided_form:
            where = f"{j.key}/{q.key}"
            live = (q.affects in ("qty", "condition", "access")
                    or any(_qtables(q).values()) or q.derive or q.key in scaled
                    or (q.key == "baujahr" and _baujahr_live(j))
                    # the Notdienst answer: estimator.estimate prices it
                    or (q.key == "zeit" and j.emergency_capable))
            if not live and where not in DEAD_KNOWN:
                out.append(f"{where}: affects={q.affects} but no price effect and no note")
            if live and where in DEAD_KNOWN:
                out.append(f"{where}: fixed — remove it from harness.DEAD_KNOWN")
    return out


def source_shape(jobs):
    out = []
    for j in jobs:
        for i, s in enumerate(j.sources):
            for e in SRC.shape_errors(s):
                out.append(f"{j.key} source {i}: {e}")
    return out


def confidence_earned(jobs):
    """A job may claim less than its sources earn, never more (E17)."""
    out = []
    for j in jobs:
        if j.confidence not in SRC.RANK:
            out.append(f"{j.key}: confidence {j.confidence!r}")
        elif SRC.RANK[j.confidence] > SRC.RANK[SRC.max_derived(j)]:
            out.append(f"{j.key}: declares {j.confidence} but its sources earn "
                       f"AT {SRC.derived_confidence(j.sources, 'AT')}, "
                       f"DE {SRC.derived_confidence(j.sources, 'DE')}")
    return out


def band_vat_declared(jobs):
    """A band whose figured sources are all gross is either converted (the
    job declares band_vat "net", with the conversion in a comment) or
    declared "gross" so the check divides it — never left to be read as net
    by accident (E18)."""
    out = []
    for j in jobs:
        meta = SRC.band_meta(j)["band_vat"]
        for c in ("AT", "DE"):
            if meta[c] == "gross" and c not in (j.band_vat or {}):
                out.append(f"{j.key} {c}: sources quote gross; declare band_vat in "
                           "sources.BAND_VAT_DECLARED (net if converted, else gross)")
    return out


def bands_hold(jobs):
    """Every band contains the estimate at the size the app opens on, at
    default answers, with a gross band converted to net (E18, int-20)."""
    out = []
    for j in jobs:
        for c in ("AT", "DE"):
            # Wave E P03: and every band an answer selects (`band_by_answer`),
            # at that answer. No band in this country: no check (Wave D
            # newbuild: the German Zählerschrank is not offered in Austria).
            for r in engine.band_checks(j, c):
                if not r["ok"]:
                    at = "".join(f" {k}={v}" for k, v in (r.get("answers") or {}).items())
                    out.append(f"{j.key} {c}{at}: {r['value']} per {j.unit} at {r['qty']} "
                               f"outside {r['band']}")
    return out


# Wave E P03 (fenster_tueren-01): a question whose answers carry a
# material_uplift on a job with two or more material operations, without
# saying which of them it scales (Question.material_uplift_ops). Unscoped,
# "Aluminium" or "groß" multiplies the Entsorgung, the fixing material and the
# Fensterbank along with the window. These are the questions that did so when
# the scope arrived; the data packages scope them (an answer that really does
# scale every material line lists them all) and take them off this list.
UNSCOPED_MATERIAL_UPLIFT = {
    "boden.ausgleich/hoehe", "boden.laminat/verlegeart", "boden.parkett/verlegeart",
    "boden.teppich/verlegung", "boden.vinyl/verlegung", "dach.flachdach/fd_attika",
    "dach.flachdach/fd_gully", "dach.rinne/ri_material", "dach.rinne/ri_standrohr",
    "dach.ziegel_umdecken/dz_deckung", "dachfenster.einbau/df_groesse",
    "elektrik.aussensteckdose/montageort", "elektrik.datendose/patchfeld",
    "elektrik.gegensprechanlage/leitung", "elektrik.gegensprechanlage/video",
    "elektrik.herdanschluss/geraet", "elektrik.wallbox/verlegung",
    "elektrik.wohnung_neuinstallation/ausstattung", "fenster.tausch/groesse",
    "fenster.tausch/kastenfenster", "fenster.tausch/rahmen",
    "fenster.tausch/verglasung", "fliesen.abdichtung/beanspruchung",
    "fliesen.abdichtung/untergrund", "fliesen.grossformat/format",
    "fliesen.grossformat/untergrund", "fliesen.mosaik/fuge",
    "fliesen.mosaik/untergrund", "fliesen.sockelleisten/art", "fliesen.terrasse/aufbau",
    "fliesen.verlegen_boden/untergrund", "fliesen.verlegen_boden/verlegeart",
    "fliesen.verlegen_wand/untergrund", "fliesen.verlegen_wand/verlegeart",
    "garagentor.tausch/gt_bauart", "garten.beet_anlegen/bepflanzung",
    "garten.hecke_pflanzen/art", "garten.hecke_pflanzen/hoehe",
    "garten.mauer_gabione/funktion", "garten.pflaster/belastung", "garten.pool/groesse",
    "garten.pool/technik", "garten.sichtschutz/hoehe", "garten.sichtschutz/material",
    "garten.terrasse_holz/material", "garten.terrasse_holz/unterkonstruktion",
    "garten.treppe_aussen/breite", "garten.treppe_aussen/material", "garten.zaun/hoehe",
    "glaser.scheibe/glasart", "glaser.scheibe/groesse", "haustuer.tausch/ht_material",
    "heizung.fussbodenheizung/fbh_abstand", "heizung.fussbodenheizung/fbh_system",
    "heizung.kaminofen/ko_anschluss", "heizung.kaminofen/ko_rohr",
    "heizung.thermostatventile/tv_kopf", "heizung.waermepumpe/wp_abgabe",
    "heizung.waermepumpe/wp_leistung", "heizung.waermepumpe/wp_zaehler",
    "maler.fassade/untergrund_aussen", "maler.fassade_reinigen/impraegnierung",
    "maler.fassade_reinigen/verschmutzung", "maler.schimmel_putz/umfang_gross",
    "maurer.durchbruch/md_breite", "maurer.wand_mauern/mw_dicke",
    "montage.innentuer/beschlag", "montage.innentuer/mass", "montage.innentuer/zarge",
    "sanitaer.armatur/art", "sanitaer.bad_basis/leitungen",
    "sanitaer.badewanne_tausch/verkleidung", "sanitaer.badewanne_tausch/wanne_typ",
    "sanitaer.boiler/energie", "sanitaer.boiler/liter", "sanitaer.boiler/montage",
    "sanitaer.duschkabine/bauart", "sanitaer.duschkabine/glas",
    "sanitaer.steigleitung/verlegung", "sanitaer.therme_tausch/abgas",
    "sanitaer.wanne_zu_dusche/ablauf_art", "sanitaer.wanne_zu_dusche/aufbauhoehe",
    "sanitaer.waschmaschinenanschluss/abfluss", "sanitaer.waschtisch/anschluesse",
    "sanitaer.waschtisch/typ", "sanitaer.wc_tauschen/montageart",
    "sanitaer.wc_tauschen/spuelkasten", "solar.pv_dach/pv_zaehler",
    "tischler.innentuer/ti_ausfuehrung", "tischler.innentuer/ti_mass",
    "trockenbau.decke_abhaengen/tbd_hoehe", "trockenbau.staenderwand/beplankung",
    "trockenbau.vorsatzschale/tbv_feuchtraum",
}
# Wave E P09a: the heat pump's unit size and emitter answers name the unit
# line, the Zählerschrank is a line of its own, and the stove's connection
# answers name the connection line.
UNSCOPED_MATERIAL_UPLIFT = UNSCOPED_MATERIAL_UPLIFT - {
    "heizung.waermepumpe/wp_abgabe", "heizung.waermepumpe/wp_leistung",
    "heizung.waermepumpe/wp_zaehler", "heizung.kaminofen/ko_anschluss",
    "heizung.kaminofen/ko_rohr"}


def material_uplift_scoped(jobs):
    """A material uplift on a job with several material lines names the
    operations it applies to (`Question.material_uplift_ops`)."""
    found = set()
    for j in jobs:
        if sum(1 for o in j.operations if any(o.material_per_unit)) < 2:
            continue
        for q in j.guided_form:
            if q.material_uplift and not q.material_uplift_ops:
                found.add(f"{j.key}/{q.key}")
    out = [f"{k}: material_uplift without material_uplift_ops (scope it to the "
           "product operation)" for k in sorted(found - UNSCOPED_MATERIAL_UPLIFT)]
    out += [f"{k}: scoped now, take it off UNSCOPED_MATERIAL_UPLIFT"
            for k in sorted(UNSCOPED_MATERIAL_UPLIFT - found)]
    return out


RULES = {
    "rate key unit": rate_key_units,
    "qty default in typical size": qty_default_in_typical,
    "total band implies typical (1, 1)": total_implies_one,
    "answer tables, bool keys, default in options": answer_tables,
    "dead question": dead_questions,
    "source shape": source_shape,
    "derived confidence": confidence_earned,
    "band VAT declared": band_vat_declared,
    "band at app-open size": bands_hold,
    "material uplift scoped": material_uplift_scoped,
}


# Wave E P04 (maler-02, dach_fassade-19) ───────────────────────────────────
#
# Every offered job (trade in OFFERED_TRADES, not hidden) is found by at
# least one German customer word (`aliases_de_de`, words.py) and has a lead
# form of at least two buyer questions (VortexUnit). Most offered jobs have
# neither yet; the data packages add them. So this rule reports: a job that
# is NOT on the lists below and still offends fails the build (a new job
# must bring its words), and a listed job that no longer offends is printed
# by `stale_job_words` for its package to take off the list. The lists may
# only shrink.
WORDS_ALLOW_NO_DE_ALIAS = frozenset({
    "abriss.estrich", "boden.ausgleich", "dachfenster.einbau", "elektrik.leitung_verlegen",
    "elektrik.rauchmelder", "elektrik.smarthome", "elektrik.zaehlerschrank",
    "fenster.markise", "fliesen.abdichtung", "fliesen.entfernen_dickbett",
    "fliesen.entfernen_duennbett", "fliesen.fugen_sanieren", "fliesen.grossformat",
    "fliesen.mosaik", "fliesen.terrasse", "fliesen.treppe", "garagentor.tausch",
    "garten.beet_anlegen", "garten.bewaesserung", "garten.drainage",
    "garten.hecke_pflanzen", "garten.mauer_gabione", "garten.pool", "garten.rasen_neu",
    "garten.treppe_aussen", "garten.vertikutieren", "haustuer.tausch",
    "maler.bodenbeschichtung", "maler.designtapete", "maler.fassade_reinigen",
    "maler.holzschutz", "maler.schimmel_putz", "maler.spachteln_q3", "maler.spachteln_q4",
    "maler.strukturputz", "maurer.wand_mauern", "montage.innentuer",
    "montage.markise", "reinigung.graffiti", "reinigung.tiefgarage", "sanitaer.bad_basis",
    "steinmetz.fensterbank", "tischler.einbauschrank", "tischler.innentuer",
    "trockenbau.decke_abhaengen", "trockenbau.staenderwand", "trockenbau.vorsatzschale",
    "umzug.entruempelung",
})
WORDS_ALLOW_FEW_BUYER_QUESTIONS = frozenset({
    "abriss.estrich", "abriss.nichttragende_wand", "boden.ausgleich",
    "boden.belag_entfernen", "boden.parkett", "boden.teppich", "boiler.entkalken",
    "dach.flachdach", "dach.ziegel_umdecken", "dachfenster.einbau",
    "elektrik.aussensteckdose", "elektrik.datendose", "elektrik.einbauspots",
    "elektrik.gegensprechanlage", "elektrik.geraetepruefung", "elektrik.herdanschluss",
    "elektrik.leitung_verlegen", "elektrik.leuchte_montieren", "elektrik.rauchmelder",
    "elektrik.schalter_tauschen", "elektrik.smarthome", "elektrik.verteiler_klein",
    "elektrik.wohnung_neuinstallation", "elektrik.zaehlerschrank", "fenster.markise",
    "fenster.rolladen", "fliesen.abdichtung", "fliesen.einzelne_ersetzen",
    "fliesen.entfernen_dickbett", "fliesen.entfernen_duennbett", "fliesen.fugen_sanieren",
    "fliesen.grossformat", "fliesen.mosaik", "fliesen.sockelleisten", "fliesen.terrasse",
    "fliesen.treppe", "garagentor.tausch", "garten.baumfaellung", "garten.baumschnitt",
    "garten.beet_anlegen", "garten.bewaesserung", "garten.drainage",
    "garten.hecke_pflanzen", "garten.laub", "garten.mauer_gabione", "garten.pool",
    "garten.rasen_neu", "garten.rollrasen", "garten.sichtschutz", "garten.terrasse_holz",
    "garten.treppe_aussen", "garten.vertikutieren", "garten.winterdienst", "garten.zaun",
    "glaser.scheibe", "haustuer.tausch", "heizung.entlueften_check",
    "heizung.fussbodenheizung", "heizung.heizkoerper", "heizung.hydraulischer_abgleich",
    "heizung.kaminofen", "heizung.notdienst_ausfall", "heizung.thermostatventile",
    "klima.split_montage", "klima.wartung", "maler.bodenbeschichtung", "maler.decke",
    "maler.designtapete", "maler.fassade_reinigen", "maler.heizkoerper_lackieren",
    "maler.holzfenster_streichen", "maler.holzschutz", "maler.risse_sanieren",
    "maler.schimmel_putz", "maler.spachteln_q3", "maler.spachteln_q4",
    "maler.strukturputz", "maler.tapete_entfernen", "maler.tapezieren",
    "maler.tuer_lackieren", "maler.wdvs", "maurer.durchbruch", "maurer.wand_mauern",
    "montage.fliegengitter", "montage.innentuer", "montage.kueche", "montage.markise",
    "montage.moebel", "montage.regal", "montage.rollladen", "montage.schliesszylinder",
    "montage.stunde", "montage.tv_wandhalterung", "reinigung.bauendreinigung",
    "reinigung.fenster", "reinigung.graffiti", "reinigung.hausbetreuung",
    "reinigung.polster", "reinigung.polstermoebel", "reinigung.schaedlinge",
    "reinigung.tiefgarage", "reinigung.unterhalt_buero", "sanitaer.bad_basis",
    "sanitaer.badewanne_tausch", "sanitaer.dichtheitspruefung", "sanitaer.duschkabine",
    "sanitaer.kamerabefahrung", "sanitaer.notdienst_anfahrt", "sanitaer.rohrbruch",
    "sanitaer.spuelkasten", "sanitaer.steigleitung", "sanitaer.therme_tausch",
    "sanitaer.waschmaschinenanschluss", "sanitaer.waschtisch", "schluessel.tueroeffnung",
    "steinmetz.fensterbank", "tischler.einbauschrank", "tischler.innentuer",
    "trockenbau.decke_abhaengen", "trockenbau.staenderwand", "trockenbau.vorsatzschale",
    "umzug.entruempelung", "umzug.wohnung",
})
# Wave E P09a: the stove has its lead form now (words.py).
WORDS_ALLOW_FEW_BUYER_QUESTIONS = WORDS_ALLOW_FEW_BUYER_QUESTIONS - {"heizung.kaminofen"}


def _offered_jobs(jobs):
    return [j for j in jobs if j.trade in _E.OFFERED_TRADES and not j.hidden]


def job_words(jobs):
    """New offered jobs without a German alias or a two-question lead form."""
    import words
    out = []
    for j in _offered_jobs(jobs):
        if not words.aliases(j.key)[1] and j.key not in WORDS_ALLOW_NO_DE_ALIAS:
            out.append(f"{j.key}: no German customer word (words.ALIASES)")
        if (len(words.BUYER_QUESTIONS.get(j.key) or []) < 2
                and j.key not in WORDS_ALLOW_FEW_BUYER_QUESTIONS):
            out.append(f"{j.key}: fewer than 2 buyer questions (words.BUYER_QUESTIONS)")
    return out


def stale_job_words(jobs):
    """Listed jobs that no longer offend (reported, not failed)."""
    import words
    by_key = {j.key: j for j in _offered_jobs(jobs)}
    out = [f"{k}: has a German alias now, take it off WORDS_ALLOW_NO_DE_ALIAS"
           for k in sorted(WORDS_ALLOW_NO_DE_ALIAS)
           if k not in by_key or words.aliases(k)[1]]
    out += [f"{k}: has a lead form now, take it off WORDS_ALLOW_FEW_BUYER_QUESTIONS"
            for k in sorted(WORDS_ALLOW_FEW_BUYER_QUESTIONS)
            if k not in by_key or len(words.BUYER_QUESTIONS.get(k) or []) >= 2]
    return out


RULES["offered job: German alias and lead form"] = job_words


def run(jobs):
    """{rule: [problems]} for every rule that found something."""
    return {name: p for name, fn in RULES.items() if (p := fn(jobs))}

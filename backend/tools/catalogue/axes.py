"""Which words the two shared questions use, per job.

The estimator applies exactly two modifiers to every job type: how hard the
conditions are, and how hard the thing is to reach. They are worth up to +75 %
and +30 % respectively — between them the largest lever in the catalogue after
quantity itself.

For a long time both were asked in one vocabulary, the vocabulary of an
interior renovation. Every job that did not declare its own wording got
"Zustand des Objekts — Neubau, besenrein / Renovierung, leerstehend / …" and
"Zugang — Erdgeschoss oder Lift / Obergeschoss ohne Lift / Enge Treppe",
appended by the survey builder. That was 89 of 149 job types for condition and
80 for access, and it produced questions like:

  · mowing a lawn, asked whether the building is broom-clean;
  · replacing four tyres, asked whether the flat has a lift;
  · re-roofing a house, asked to choose between a lift and a narrow staircase
    for work that happens on a roof;
  · painting a facade, asked about a staircase while the same form already
    asks, correctly, whether a scaffold is needed.

A pro cannot answer those. They pick something, and the something they pick
moves the price. The garden templates show what the fix looks like — twelve of
the twenty already carried hand-written garden wording ("Zustand der Fläche —
Neuanlage, frei / Bestand, gepflegt / …") — but the other eight had been
missed, and every trade outside the five with a deep-catalogue file had no
wording of its own at all.

**The arithmetic does not change.** An axis is a relabelling. Its options are
the same uplift keys `COND_UPLIFT` and `ACCESS_UPLIFT` already contain, in the
same order, with the same default. Switching a job from one axis to another
moves no number: the estimate for an unanswered form is identical before and
after, and so is the market-band check, which runs at `renovierung_leer` and
`eg_oder_lift` in both cases.

**"none" is for where the axis is not a wording problem but an absent one.** A
sewer camera survey has no building condition to report — finding out what
state the pipe is in *is* the job. Where an axis is "none" the question is not
asked and the uplift stays at the value the job's market band was calibrated
against, which is the same value an unanswered question produces today. So
removing a question a pro could not answer does not silently reprice the work.
"""
from schema import Axis

# ── Condition ───────────────────────────────────────────────────────────
#
# Four levels, always in the same order: no uplift, +12–25 %, +30–50 %,
# +45–75 %. What separates the levels is constant across every axis — how much
# of the time goes on working around something that is in the way, and on
# protecting it. Only the something changes.

CONDITION_AXES: dict[str, Axis] = {
    "gebaeude": Axis(
        "Zustand des Objekts",
        {"neubau": "Neubau, besenrein",
         "renovierung_leer": "Renovierung, leerstehend",
         "renovierung_bewohnt": "Renovierung, bewohnt",
         "altbau_bewohnt": "Altbau, bewohnt"},
        "renovierung_leer",
        "Bewohnt kostet mehr als leerstehend: abdecken, täglich aufräumen."),

    # Kept apart from `gebaeude` because the trades that use it care about
    # occupancy for a different reason: a plumber coordinates a water shut-off
    # with the people living there, and "besenrein" says nothing about that.
    "wohnung": Axis(
        "Zustand der Wohnung",
        {"neubau": "Neubau, leer",
         "renovierung_leer": "Renovierung, Wohnung leer",
         "renovierung_bewohnt": "Renovierung, bewohnt",
         "altbau_bewohnt": "Altbau, bewohnt"},
        "renovierung_leer",
        "Bewohnt heißt: abstimmen, abdecken, Wasser nur kurz abstellen."),

    # The same four levels for electrical work. `wohnung` told an electrician
    # doing an E-Befund "Wasser nur kurz abstellen" (elek-14); what occupancy
    # costs an electrician is moving furniture to reach sockets and boxes,
    # covering, and switching circuits off only briefly.
    "elektro": Axis(
        "Zustand der Wohnung",
        {"neubau": "Neubau, leer",
         "renovierung_leer": "Renovierung, Wohnung leer",
         "renovierung_bewohnt": "Renovierung, bewohnt",
         "altbau_bewohnt": "Altbau, bewohnt"},
        "renovierung_leer",
        "Bewohnt heißt: Möbel abrücken, abdecken, Strom nur kurz abschalten."),

    # A clearance is slowed by how full the rooms are, not by whether the
    # building is broom-clean (svc-05).
    "fuellgrad": Axis(
        "Füllgrad der Räume",
        {"neubau": "Wenig Inhalt, frei zugänglich",
         "renovierung_leer": "Normal möbliert",
         "renovierung_bewohnt": "Voll, dicht gestellt",
         "altbau_bewohnt": "Überfüllt, Messie-Haushalt"},
        "renovierung_leer",
        "Je dichter gestellt, desto mehr wird einzeln getragen und sortiert."),

    "flaeche": Axis(
        "Zustand der Fläche",
        {"neubau": "Neuanlage, frei",
         "renovierung_leer": "Bestand, gepflegt",
         "renovierung_bewohnt": "Bestand, verwildert",
         "altbau_bewohnt": "Stark verwildert, Wurzelwerk"},
        "renovierung_leer",
        "Was auf der Fläche steht, muss zuerst weg — das ist die Zeit."),

    # `flaeche` above asks what has to be cleared before building something on
    # the ground. That is the right question for paving, a fence or a pool, and
    # the wrong one for the jobs that *are* the clearing: nobody mows a
    # "Neuanlage, frei", and asking a gardener to place a hedge cut on a scale
    # that starts at "newly laid" is the same category error as asking them
    # whether the building is broom-clean. The levels here are the ones that
    # actually decide how long maintenance takes — how far the growth has got
    # since somebody last did it.
    "bewuchs": Axis(
        "Zustand des Bewuchses",
        {"neubau": "Kurz, regelmäßig gepflegt",
         "renovierung_leer": "Normal aufgewachsen",
         "renovierung_bewohnt": "Hoch, länger nicht gemacht",
         "altbau_bewohnt": "Verwildert, verholzt"},
        "renovierung_leer",
        "Je länger nichts gemacht wurde, desto mehr Schnittgut und desto "
        "langsamer die Maschine."),

    # Winter service is the one garden job where nothing grows. What decides
    # the time is how much of the surface a machine can take and how much has
    # to be done by hand — steps, kerbs, gateways, parked cars.
    "raeumflaeche": Axis(
        "Zustand der Räumfläche",
        {"neubau": "Eben, frei, maschinell räumbar",
         "renovierung_leer": "Überwiegend maschinell, einzelne Hindernisse",
         "renovierung_bewohnt": "Verwinkelt, Stufen und Kanten",
         "altbau_bewohnt": "Eng, überwiegend Handarbeit"},
        "renovierung_leer",
        "Was die Maschine nicht schafft, wird geschoben und gestreut — "
        "von Hand."),

    # For work on the outside of a building. The driver is not what the flat
    # looks like but what has to be protected and worked around: plantings,
    # parked cars, balconies in use, windows that cannot be masked shut.
    "umfeld": Axis(
        "Umfeld am Gebäude",
        {"neubau": "Baustelle, frei",
         "renovierung_leer": "Bestand, frei zugänglich",
         "renovierung_bewohnt": "Bewohnt, Balkone und Fenster in Nutzung",
         "altbau_bewohnt": "Altbestand, empfindliches Umfeld"},
        "renovierung_leer",
        "Was rundherum geschützt werden muss, kostet Zeit vor und nach der Arbeit."),

    "fahrzeug": Axis(
        "Zustand des Fahrzeugs",
        {"neubau": "Neuwertig",
         "renovierung_leer": "Gepflegt, normaler Zustand",
         "renovierung_bewohnt": "Ältere Ausführung, Verschleiß sichtbar",
         "altbau_bewohnt": "Stark korrodiert oder festgefahren"},
        "renovierung_leer",
        "Festsitzende Schrauben und Korrosion sind der Zeitfresser."),

    "verschmutzung": Axis(
        "Verschmutzungsgrad",
        {"neubau": "Leicht, regelmäßig gepflegt",
         "renovierung_leer": "Normal, üblicher Gebrauch",
         "renovierung_bewohnt": "Stark verschmutzt",
         "altbau_bewohnt": "Extrem, Verkrustung, Ruß oder Fett"},
        "renovierung_leer",
        "Der größte Hebel in der Reinigung: einmal wischen oder dreimal."),

    "moebel": Axis(
        "Zustand des Möbels",
        {"neubau": "Neuwertig, nur neuer Bezug",
         "renovierung_leer": "Gebraucht, Polsterung intakt",
         "renovierung_bewohnt": "Stark abgenutzt, Polsterung ergänzen",
         "altbau_bewohnt": "Antik oder Gestell locker"},
        "renovierung_leer",
        "Was unter dem Bezug erneuert werden muss, entscheidet über die Stunden."),
}

# ── Access ──────────────────────────────────────────────────────────────
#
# Three levels: no uplift, +8–18 %, +15–30 %. What separates them is how much
# of the day goes on carrying material and tools to where the work is.

ACCESS_AXES: dict[str, Axis] = {
    "gebaeude": Axis(
        "Zugang",
        {"eg_oder_lift": "Erdgeschoss oder Lift",
         "og_ohne_lift": "Obergeschoss ohne Lift",
         "enge_treppe": "Enge Treppe"},
        "eg_oder_lift",
        "Ohne Lift kommt Tragzeit dazu — bei enger Treppe deutlich mehr."),

    "grundstueck": Axis(
        "Zugang zum Grundstück",
        {"eg_oder_lift": "Direkt befahrbar",
         "og_ohne_lift": "Nur über Gehweg oder Tor",
         "enge_treppe": "Nur über Treppe oder Durchgang"},
        "eg_oder_lift",
        "Ob die Maschine bis zur Fläche kommt, entscheidet über Stunden."),

    # Height work. The old wording offered a lift and a staircase for jobs
    # done on a roof or off a scaffold — and on the facade templates it sat
    # next to a Gerüst question that was already asking the real thing.
    "hoehe": Axis(
        "Zugang zur Arbeitsfläche",
        {"eg_oder_lift": "Vom Boden oder von der Leiter erreichbar",
         "og_ohne_lift": "Anleiterung oder Hubsteiger nötig",
         "enge_treppe": "Nur über Gerüst erreichbar"},
        "eg_oder_lift",
        "Wie die Arbeitshöhe erreicht wird. Gerüst und Bühne werden gesondert angeboten."),

    # On a roof (geb-08). `hoehe` offered "vom Boden oder von der Leiter" as
    # the default and "nur über Gerüst" as the dearest answer: the first is
    # impossible on a roof and the second is the normal case, with the
    # scaffold priced separately. What slows roof work is pitch and
    # complexity — securing every move, carrying material on the slope.
    "dach": Axis(
        "Dachneigung und Zugang",
        {"eg_oder_lift": "Normal geneigt, vom Gerüst aus begehbar",
         "og_ohne_lift": "Steil, Arbeiten mit Dachhaken und Seilsicherung",
         "enge_treppe": "Sehr steil (über 45°) oder viele Gauben und Anschlüsse"},
        "eg_oder_lift",
        "Je steiler und verwinkelter, desto langsamer. Gerüst und Fangschutz werden gesondert angeboten."),

    # Roof audit: a flat roof has no slope. Same three shares as `dach`.
    "flachdach": Axis(
        "Zugang zum Dach",
        {"eg_oder_lift": "Über Dachausstieg oder Gerüst",
         "og_ohne_lift": "Nur über die Leiter, Material mit Aufzug",
         "enge_treppe": "Nur mit Kran"},
        "eg_oder_lift",
        "Wie Leute und Material auf das Dach kommen. Kran und Gerüst werden gesondert angeboten."),

    "werkstatt": Axis(
        "Wo wird gearbeitet",
        {"eg_oder_lift": "In der Werkstatt",
         "og_ohne_lift": "Beim Kunden vor Ort",
         "enge_treppe": "Vor Ort und beengt (Tiefgarage, Hof)"},
        "eg_oder_lift",
        "Vor Ort fehlen Hebebühne und Werkzeugwand — das kostet Zeit."),
}

# ── Assignment ──────────────────────────────────────────────────────────
#
# By trade first, because within a trade the answer is nearly always the same,
# then by job for the exceptions. Every exception below is a job that happens
# somewhere other than inside the dwelling its trade normally works in.

TRADE_AXES: dict[str, tuple[str, str]] = {
    # trade: (condition axis, access axis)
    "maler":      ("gebaeude", "gebaeude"),
    "fliesen":    ("gebaeude", "gebaeude"),
    "boden":      ("gebaeude", "gebaeude"),
    "garten":     ("flaeche", "grundstueck"),
    "elektrik":   ("elektro", "gebaeude"),
    "sanitaer":   ("wohnung", "gebaeude"),
    "heizung":    ("wohnung", "gebaeude"),
    "reinigung":  ("verschmutzung", "gebaeude"),
    "montage":    ("gebaeude", "gebaeude"),
    "tischler":   ("gebaeude", "gebaeude"),
    "kueche":     ("gebaeude", "gebaeude"),
    "trockenbau": ("gebaeude", "gebaeude"),
    "maurer":     ("gebaeude", "gebaeude"),
    "abriss":     ("gebaeude", "gebaeude"),
    "metallbau":  ("gebaeude", "gebaeude"),
    "fenster":    ("gebaeude", "gebaeude"),
    "umzug":      ("gebaeude", "gebaeude"),
    # A report is not slowed by an occupied flat or a narrow stair; the
    # site visit is the only thing on site (geb-10, jobs.md §12).
    "gutachter":  ("none", "none"),
    # Whole trades that never work inside a flat.
    "dach":       ("umfeld", "dach"),
    "solar":      ("umfeld", "dach"),
    # The scaffolder builds the access; asking how the work surface is
    # reached ("Nur über Gerüst erreichbar") is the question with no answer.
    "geruest":    ("umfeld", "none"),
    # Service audit: the place is the job's own question, with the drive.
    "kfz":        ("fahrzeug", "none"),
    "fahrrad":    ("fahrzeug", "none"),
    "polster":    ("moebel", "werkstatt"),
    # A chimney sweep's tariff knows neither (geb-07): no building condition
    # and no access surcharge.
    "rauchfangkehrer": ("none", "none"),
}

JOB_AXES: dict[str, tuple[str, str]] = {
    # ── Maler: the outside of the building is not the inside of the flat ──
    # Wave C (mal-11): height was charged twice — the job's own "Gebäudehöhe"
    # (+8-32 %) and this axis's "Nur über Gerüst erreichbar" (+15-30 %) for
    # one fact. The storey question stays, because it is the one a customer
    # can answer; the Gerüst itself is asked by `geruest`.
    "maler.fassade":               ("umfeld", "none"),
    "maler.fassade_reinigen":      ("umfeld", "hoehe"),
    # The scaffold is a priced line there too, and the storeys are a question
    # of the job: "Nur über Gerüst erreichbar" charged it a second time.
    "maler.wdvs":                  ("umfeld", "none"),
    "maler.holzfenster_streichen": ("umfeld", "hoehe"),
    "maler.fensterlaeden":         ("umfeld", "hoehe"),
    "maler.regie":                 ("none", "gebaeude"),
    # "Holzfassade oder Zaun lasieren" — a fence has no storeys and is not
    # broom-clean. It is reached from the ground, which is what `hoehe` says.
    "maler.holzschutz":            ("umfeld", "hoehe"),
    # Wave E P06-data-maler-geruest: outside work reached from the ground, a ladder or a lift.
    "maler.metall_lackieren":      ("umfeld", "hoehe"),
    # Its Gerüst answer prices the scaffold, so the access axis is not asked.
    "maler.dachuntersicht":        ("umfeld", "none"),

    # ── Fliesen: one of them is outdoors on the ground ──
    "fliesen.terrasse":            ("flaeche", "grundstueck"),

    # ── Elektrik ──
    # The outside-wall jobs used the facade and garden wording ("Balkone und
    # Fenster in Nutzung", "Ob die Maschine bis zur Fläche kommt"); they are
    # electrical installations and take the trade's own wording (elek-14).
    # Service calls get none (below).

    # ── Service jobs: no renovation condition (E9; mon-08, san-12, elek-14,
    # svc-05) ──
    # A drain, a boiler service, a socket test or a TV bracket is not slowed
    # by an occupied flat the way a renovation is, and the honest answer
    # "bewohnt" added 30-50 %. Where the axis is "none" the question is not
    # asked and the condition stays at the value the market band was checked
    # at, so the unanswered price does not move. Access stays where carrying
    # still matters.
    "sanitaer.kamerabefahrung":    ("none", "gebaeude"),
    "sanitaer.rohrreinigung_waschbecken": ("none", "gebaeude"),
    "sanitaer.rohrreinigung_wc":   ("none", "gebaeude"),
    "sanitaer.therme_wartung":     ("none", "gebaeude"),
    "sanitaer.armatur":            ("none", "gebaeude"),
    "sanitaer.spuelkasten":        ("none", "gebaeude"),
    "sanitaer.notdienst_anfahrt":  ("none", "gebaeude"),
    "elektrik.e_befund":           ("none", "gebaeude"),
    "elektrik.geraetepruefung":    ("none", "gebaeude"),
    "elektrik.stoerungssuche":     ("none", "gebaeude"),
    "elektrik.herdanschluss":      ("none", "gebaeude"),
    "elektrik.schalter_tauschen":  ("none", "gebaeude"),
    "montage.stunde":              ("none", "gebaeude"),
    "montage.tv_wandhalterung":    ("none", "gebaeude"),
    "montage.schliesszylinder":    ("none", "gebaeude"),
    "montage.regal":               ("none", "gebaeude"),
    "montage.moebel":              ("none", "gebaeude"),
    "montage.fliegengitter":       ("none", "gebaeude"),
    # A lockout: nothing to carry and no renovation (svc-05).
    "schluessel.tueroeffnung":     ("none", "none"),
    # `befall` (Ausmaß) already asks what the condition axis asked again.
    "reinigung.schaedlinge":       ("none", "gebaeude"),
    # `geschosse` already asks about the floors.
    "reinigung.hausbetreuung":     ("verschmutzung", "none"),
    # A move: the flat's renovation state is not the question. Carrying is,
    # at two addresses, so the form asks the floor of each (svc-06) and the
    # one shared access question would ask it a third time.
    "umzug.wohnung":               ("none", "none"),
    "umzug.entruempelung":         ("fuellgrad", "none"),   # asks the floor itself

    # ── Reinigung: three of the nine are not a dwelling ──
    "reinigung.tiefgarage":        ("verschmutzung", "grundstueck"),
    # Both ask it themselves (`fe_zugang`, `gf_zugang`): the note about what is
    # reachable follows the answer.
    "reinigung.graffiti":          ("verschmutzung", "none"),
    "reinigung.fenster":           ("verschmutzung", "none"),

    # ── Montage: mounted on the facade, worked from a ladder ──
    "montage.markise":             ("umfeld", "hoehe"),
    "fenster.markise":             ("umfeld", "hoehe"),

    # ── Garten: maintenance is not construction ──
    # These five are the jobs where the growth *is* the work. See `bewuchs`.
    "garten.rasenmaehen":          ("bewuchs", "grundstueck"),
    "garten.vertikutieren":        ("bewuchs", "grundstueck"),
    "garten.laub":                 ("bewuchs", "grundstueck"),
    "garten.hecke_schnitt":        ("bewuchs", "grundstueck"),
    "garten.baumschnitt":          ("bewuchs", "grundstueck"),
    # And the one where nothing grows at all: asking a snow-clearing contract
    # whether the ground is "stark verwildert, Wurzelwerk" is the last of the
    # questions nobody could answer.
    "garten.winterdienst":         ("raeumflaeche", "grundstueck"),

    # ── Garten: the pool is a hole in the ground, not a planted area ──
    # Its own `aushub` and `leitungen` questions carry the ground; what the
    # condition axis measures here is what has to be cleared and reinstated.
    "garten.pool":                 ("flaeche", "grundstueck"),

    # ── Wave D, Heizung und Klima: service calls and small installs ──
    # Same rule as the service jobs above: an occupied flat does not slow a
    # boiler descale or a radiator bleed; carrying (the outdoor unit, the
    # pump) still depends on the stairs.
    "klima.split_montage":         ("none", "gebaeude"),
    "klima.wartung":               ("none", "gebaeude"),
    "heizung.notdienst_ausfall":   ("none", "gebaeude"),
    "heizung.entlueften_check":    ("none", "gebaeude"),
    "heizung.thermostatventile":   ("none", "gebaeude"),
    "heizung.hydraulischer_abgleich": ("none", "gebaeude"),
    "boiler.entkalken":            ("none", "gebaeude"),
    # Wave E P09b: the battery is set in the cellar, garage or utility room
    # (the solar trade has no building axis); the PV check is a measurement at the inverter and the
    # strings; the cleaning is the cleaning trade's dirt on the roof's
    # access; Solarthermie is roof work like the solar trade.
    "solar.speicher_nachruesten":  ("none", "none"),
    "elektrik.pv_check":           ("none", "none"),
    "solar.pv_reinigung":          ("verschmutzung", "none"),  # pr_zugang asks
    "heizung.solarthermie":        ("umfeld", "dach"),
}

# Wave E P12-data-dach-bau: outside work is slowed by what is round the
# building and by how high it is, not by an occupied flat; a grave has
# neither axis (the default uplift is folded into its hours, the price is
# the same).
JOB_AXES.update({
    "dach.rinne_reinigen":          ("umfeld", "none"),  # rr_zugang asks
    "dach.wartung":                 ("umfeld", "none"),  # dw_neigung asks
    "dach.flachdach":               ("umfeld", "flachdach"),
    "dach.begruenung":              ("umfeld", "flachdach"),
    "putz.fassade_verputzen":       ("umfeld", "hoehe"),
    "daemmung.kerndaemmung":        ("umfeld", "hoehe"),
    "vordach.montage":              ("umfeld", "hoehe"),
    "ueberdachung.terrassendach":   ("umfeld", "grundstueck"),
    "ueberdachung.carport":         ("umfeld", "grundstueck"),
    "ueberdachung.lamellenpergola": ("umfeld", "grundstueck"),
    "montage.ueberdachung_bausatz": ("umfeld", "grundstueck"),
    "maurer.kellerabdichtung_aussen": ("umfeld", "grundstueck"),
    "beton.bodenplatte":            ("umfeld", "grundstueck"),
    "abriss.gebaeude":              ("umfeld", "grundstueck"),
    "steinmetz.grabmal_neu":        ("none", "none"),
    "steinmetz.nachbeschriftung":   ("none", "none"),
    "steinmetz.grabmal_abbau":      ("none", "none"),
})
# end Wave E P12-data-dach-bau

# Jobs added after the Wave C merge were fitted to their bands with no hidden
# condition uplift in the price, so there is nothing to fold into their hours
# (`fold_none_axis_uplift` below). Wave D, Heizung und Klima.
FITTED_WITHOUT_HIDDEN_UPLIFT = {
    # Maler audit: an hour ordered is an hour billed, as on montage.stunde.
    "maler.regie",
    "klima.split_montage", "klima.wartung", "heizung.notdienst_ausfall",
    "heizung.entlueften_check", "heizung.thermostatventile",
    "heizung.hydraulischer_abgleich", "boiler.entkalken",
    # Wave E P03 (handwerker_klein-02): a Regiestunde is priced per hour
    # ordered, so its quantity is the time itself; folding the old default
    # uplift in billed 1.185 h for every hour (55.10 against a 46.50 rate).
    "montage.stunde",
    # Wave E P09b: fitted to their bands with no hidden uplift.
    "solar.speicher_nachruesten", "elektrik.pv_check",
}
# Elektrik audit: a new house is not a flat with tenants in it, and a
# lightning conductor or a dish is slowed by the roof, not by the state of the
# wiring. Their fitted prices stay (the old default uplift is folded in).
JOB_AXES.update({
    "elektrik.neubau_haus":          ("none", "none"),
    "elektrik.blitzschutz":          ("none", "dach"),
    "elektrik.blitzschutz_pruefung": ("none", "hoehe"),
    "elektrik.sat_anlage":           ("none", "hoehe"),
})
# The new jobs (audit_elektrik.py) ask what slows them in their own form; no
# hidden condition uplift was ever in their hours, so there is none to fold.
_AUDIT_ELEKTRIK = {
    "elektrik.regie": "gebaeude", "elektrik.erdung": "grundstueck",
    "elektrik.erdkabel": "grundstueck", "elektrik.badluefter": "gebaeude",
    "elektrik.baustrom": "none", "elektrik.gartenbeleuchtung": "grundstueck",
    "elektrik.notstrom": "gebaeude", "elektrik.wechselrichter": "gebaeude",
    "elektrik.pv_anschluss": "gebaeude", "elektrik.notlicht_pruefung": "gebaeude",
    "elektrik.wlan": "gebaeude", "elektrik.treppenhauslicht": "gebaeude"}
JOB_AXES.update({k: ("none", v) for k, v in _AUDIT_ELEKTRIK.items()})
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_AUDIT_ELEKTRIK)
# Garten audit: the same for the new garden jobs (audit_garten.py).
from audit_garten import ACCESS as _AUDIT_GARTEN  # noqa: E402
JOB_AXES.update({k: ("none", v) for k, v in _AUDIT_GARTEN.items()})
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_AUDIT_GARTEN)
# Sanitär audit: the same for the new plumbing jobs (audit_sanitaer.py).
from audit_sanitaer import ACCESS as _AUDIT_SANITAER  # noqa: E402
JOB_AXES.update({k: ("none", v) for k, v in _AUDIT_SANITAER.items()})
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_AUDIT_SANITAER)
# Heizung audit: the same for the three trades of audit_heizung.py.
from audit_heizung import AXES as _AUDIT_HEIZUNG  # noqa: E402
JOB_AXES.update(_AUDIT_HEIZUNG)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_AUDIT_HEIZUNG)
# Dach audit: the same for the three trades of audit_dach.py.
import audit_dach as _audit_dach  # noqa: E402
JOB_AXES.update(_audit_dach.AXES)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_audit_dach.AXES) - _audit_dach.WITH_HIDDEN_UPLIFT
# Bau audit: the same for Trockenbau, Maurer and Abriss.
import audit_bau as _audit_bau  # noqa: E402
JOB_AXES.update(_audit_bau.AXES)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_audit_bau.AXES)
# Holz audit: the same for Fenster, Tischler, Küche and Polster. Outside
# blinds are fitted from a ladder like the awning; a front door and a garage
# door stand at ground level, so the floor is not a question.
import audit_holz as _audit_holz  # noqa: E402
JOB_AXES.update(_audit_holz.AXES)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_audit_holz.AXES)
# Fliesen/Boden audit: the same.
import audit_fliesenboden as _audit_fliesenboden  # noqa: E402
JOB_AXES.update(_audit_fliesenboden.AXES)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_audit_fliesenboden.AXES)
# Montage audit: the same for Montage and Umzug.
import audit_montage as _audit_montage  # noqa: E402
JOB_AXES.update(_audit_montage.AXES)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_audit_montage.AXES)
# Service audit: Reinigung, KFZ, Fahrrad, Gutachter.
import audit_service as _audit_service  # noqa: E402
JOB_AXES.update(_audit_service.AXES)
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_audit_service.AXES)
# `fenster_gold.AXES` holds the same for the jobs that are added later.
JOB_AXES["fenster.rolladen"] = ("umfeld", "hoehe")
JOB_AXES.update({k: ("gebaeude", "none") for k in ("haustuer.tausch", "garagentor.tausch")})
# Wave E P09a (heizung_gold.py): service visits and a cellar tank have no
# flat to be occupied; fitted with no hidden uplift like the Wave D jobs.
JOB_AXES.update({
    "heizung.wartung":            ("none", "gebaeude"),
    "heizung.oeltank_entsorgen":  ("none", "gebaeude"),
    "heizung.heizungspruefung":   ("none", "gebaeude"),
})
FITTED_WITHOUT_HIDDEN_UPLIFT |= {
    "heizung.wartung", "heizung.oeltank_entsorgen", "heizung.heizungspruefung"}

# Wave E P08-data-sanitaer: the service and plant-room jobs of
# sanitaer_gold_b.py are not slowed by an occupied flat (as the drains and
# the Thermenwartung above), and their hours were fitted to their bands with
# no hidden condition uplift, so there is nothing to fold.
_P08_SERVICE = (
    "sanitaer.hebeanlage", "sanitaer.hebeanlage_wartung", "sanitaer.rueckstausicherung",
    "sanitaer.rueckstau_wartung", "sanitaer.enthaertung", "sanitaer.enthaertung_wartung",
    "sanitaer.legionellenpruefung", "sanitaer.leckortung", "sanitaer.durchlauferhitzer",
    # sanitaer_gold_a.py: a valve, a trap or a tap seal, as the tap swap above.
    "sanitaer.eckventil", "sanitaer.siphon", "sanitaer.armatur_reparatur",
)
JOB_AXES.update({k: ("none", "gebaeude") for k in _P08_SERVICE})
FITTED_WITHOUT_HIDDEN_UPLIFT |= set(_P08_SERVICE)

# ── Wave E P14-data-service (service_gold.py) ───────────────────────────
# A monthly flat rate, an hour of cleaning or carrying sold by the hour, a
# piano, a rented storage area, a wasp nest and the hidden backlog jobs: the
# building's condition does not slow any of them, and where the access
# matters (the nest's place, the piano's floors) the job asks it itself. The
# rug is washed off site: its dirt matters, the stairs do not.
JOB_AXES.update({
    "hausmeister.pauschale_we":        ("none", "none"),
    "reinigung.haushalt_regelmaessig": ("none", "none"),
    "schaedlinge.wespennest":          ("none", "none"),
    "umzug.klavier":                   ("none", "none"),
    "umzug.einlagerung":               ("none", "none"),
    "umzug.helfer_kleintransport":     ("none", "none"),
    "reinigung.teppichwaesche":        ("verschmutzung", "none"),
    "reinigung.sonderreinigung":       ("none", "none"),
    "schaedlinge.taubenabwehr":        ("none", "none"),
    "gastro.fettabscheider_wartung":   ("none", "none"),
    "brandschutz.feuerloescher_wartung": ("none", "none"),
    "reinigung.hartboden_grund":       ("none", "none"),
})
# Fitted to their bands with no hidden uplift (service_gold.py).
FITTED_WITHOUT_HIDDEN_UPLIFT |= {
    k for k, v in JOB_AXES.items() if v == ("none", "none") and k in (
        "hausmeister.pauschale_we", "reinigung.haushalt_regelmaessig",
        "schaedlinge.wespennest", "umzug.klavier", "umzug.einlagerung",
        "umzug.helfer_kleintransport", "reinigung.sonderreinigung",
        "schaedlinge.taubenabwehr", "gastro.fettabscheider_wartung",
        "brandschutz.feuerloescher_wartung", "reinigung.hartboden_grund")}
# ── end Wave E P14-data-service ──


def axes_for(job) -> tuple[str, str]:
    """The (condition, access) axis pair for one job type."""
    cond, acc = TRADE_AXES.get(job.trade, ("gebaeude", "gebaeude"))
    return JOB_AXES.get(job.key, (cond, acc))


def validate(jobs) -> None:
    """Fails loudly rather than defaulting a typo to the building wording.

    An axis name that does not exist, or an override for a job key that does
    not, would otherwise be invisible: the job would simply keep asking about
    a building and nobody would see it until a pro complained.
    """
    keys = {j.key for j in jobs}
    trades = {j.trade for j in jobs}
    unknown_job = sorted(set(JOB_AXES) - keys)
    unknown_trade = sorted(set(TRADE_AXES) - trades)
    missing_trade = sorted(trades - set(TRADE_AXES))
    assert not unknown_job, f"JOB_AXES names jobs that do not exist: {unknown_job}"
    assert not unknown_trade, f"TRADE_AXES names trades that do not exist: {unknown_trade}"
    assert not missing_trade, f"trades with no axis assignment: {missing_trade}"
    for name, (c, a) in list(JOB_AXES.items()) + [(t, v) for t, v in TRADE_AXES.items()]:
        assert c == "none" or c in CONDITION_AXES, f"{name}: unknown condition axis {c!r}"
        assert a == "none" or a in ACCESS_AXES, f"{name}: unknown access axis {a!r}"


# ── A job without an axis carries no condition or access uplift ──────────
#
# Until the Wave C merge a job whose axis is "none" — never asked about the
# building or the stairs — was still priced at the default answer of the
# axis it does not have: +12-25 % on every labour line and +0.4-0.8 h of
# setup for "renovierung_leer" (the access default "eg_oder_lift" is 0).
# A hidden surcharge nobody could see or answer. The estimator and the
# harness now apply none (services/estimator.py, engine.py).
#
# Every such job was fitted to its market band WITH that uplift in its
# price, so the default price must not move when the uplift goes. The
# uplift is folded into the job's own coefficients here, once, from the same
# constants the engine used to apply: the hours of every operation that took
# the uplift (all but `uplift_exempt`) times 1 + the mid of the default
# uplift — the line price is priced at the mid, so the positions stay to
# the cent — and the setup add of the default condition onto
# `setup_hours` for a `messy` job.
DEFAULT_CONDITION = "renovierung_leer"
DEFAULT_ACCESS = "eg_oder_lift"


def fold_none_axis_uplift(jobs) -> list[str]:
    """Folds the old hidden default uplift into the jobs without an axis.
    Returns the keys of the jobs it changed."""
    from schema import COND_UPLIFT, COND_SETUP_ADD, ACCESS_UPLIFT
    folded = []
    for j in jobs:
        if j.key in FITTED_WITHOUT_HIDDEN_UPLIFT:
            continue
        no_cond = j.condition_axis == "none"
        no_acc = j.access_axis == "none"
        up = 0.0
        if no_cond:
            up += sum(COND_UPLIFT[DEFAULT_CONDITION]) / 2
        if no_acc:
            up += sum(ACCESS_UPLIFT[DEFAULT_ACCESS]) / 2
        setup = COND_SETUP_ADD[DEFAULT_CONDITION] if no_cond and j.messy else (0.0, 0.0)
        if not up and not any(setup):
            continue
        for o in j.operations:
            if o.uplift_exempt or not any(o.hours_per_unit):
                continue
            o.hours_per_unit = tuple(round(h * (1 + up), 6) for h in o.hours_per_unit)
        j.setup_hours = (round(j.setup_hours[0] + setup[0], 4),
                         round(j.setup_hours[1] + setup[1], 4))
        folded.append(j.key)
    return folded

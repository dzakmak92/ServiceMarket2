"""How the catalogue reads on a screen.

The catalogue in `backend/data/estimation_catalogue.json` is generated from
the Python sources under `tools/catalogue/`, and it is a *pricing* document:
hours per unit, material per unit, waste factors, market bands. Everything in
it earns its place by changing a number.

This module holds the other half — the part that decides whether a
tradesperson can find and understand what the pricing produced. It is
deliberately a separate file rather than more fields in the generator:

  · Regenerating the catalogue must not silently drop this. The generator is
    run when a coefficient changes; the wording below changes when somebody
    reads a screen and does not understand it. Different clocks.

  · Nothing here touches a price. A wrong section puts a template one scroll
    away; a wrong hours_per_unit puts a wrong number on a customer's invoice.
    Keeping them apart keeps that distinction visible in the diff.

Three things live here:

**SECTIONS**, and the tables around it — how one trade's templates are
chunked, what each group is called in four languages, which coloured zone it
sits in, and which templates are shown in two groups at once. `group` in the
catalogue cannot do any of this: every one of the 19 Maler templates carries
the same group, "Maler & Tapezierer", so grouping by it produces one section
containing everything.

Thirteen of the twenty-two trades have sections — every trade with three
templates or more. The eleven with one or two do not, and that is the whole
of the remaining rule: two rows under two headings is not a grouping, it is a
label repeated, and both rows are on one screen regardless.

`test_sections.py` checks the shape of all of it: every template placed
exactly once before cross-listing, every cross-listing pointing at a section
that exists, every zone's sections contiguous, and every heading, subtitle and
zone name present in all four languages.

**FIELD_HELP** — one line under a form field saying what it is for, so the
survey does not read as an interrogation: five questions with no indication
which of them moves the money.

The wording is mine, not sourced. It describes what the estimator does with
each answer, which is checkable against the code; it does not make claims
about trade practice that a practising pro has not confirmed.

Checkable, and checked. Ten of these lines used to end "der Preis rechnet das
noch nicht mit", which was true when they were written and became the exact
opposite of the truth the moment those answers were priced. A help line that
lies about the price is worse than no help line, and no help line is the
documented fallback — so `test_estimator.py` fails if any priced question's
help still denies it, in any of the four languages.

**AXIS_HELP_I18N** — the same, for the two questions whose wording depends on
the trade. Their German lives in `tools/catalogue/axes.py` beside the option
labels it explains, so the sentence and the options cannot drift apart.
"""
from __future__ import annotations

from typing import Optional

from services import catalogue_i18n

# ── Sections, zones and cross-listings ──────────────────────────────────
#
# Four tables describe how one trade's templates are laid out:
#
#   SECTIONS        the groups, ordered, with their German heading
#   SECTION_LABELS  that heading in the other three languages
#   SECTION_SUBS    one line under the heading naming what is in the group
#   ZONES           an optional pair of coloured bands above the sections
#   CROSS_LISTED    templates that honestly belong in two groups
#
# **Grouping.** Ordered by the sequence the work happens in where a trade has
# one — a painter strips and fills before painting, a plumber quotes the
# blockage before the bathroom — and by kind where it does not. No group is
# larger than seven, because past that a group is a list again, which is the
# defect this replaced: eleven of nineteen Maler templates used to sit under
# one "Innen" heading.
#
# **Zones.** A band above the sections, given its own colour by the interface.
# Only where a trade has a real second axis that the sections do not already
# carry: indoors/outdoors for Maler and Reinigung, recurring/one-off for
# Garten, fault/planned for Sanitär, single points/whole installation for
# Elektrik. Fliesen and Montage get none — their sections already say
# everything a zone would, and a band drawn round the whole list separates
# nothing.
#
# Two colours exist, so a trade gets at most two zones. That is a constraint
# worth keeping rather than working around: a third zone would need a third
# colour, and the palette has no third colour that is not already spoken for.
#
# A zone's sections must be contiguous and are listed here in the order they
# appear in SECTIONS. Colour that alternates down a page says nothing.
#
# **Cross-listing.** A template may appear in more than one group when it
# genuinely belongs to both, rather than being filed under whichever is least
# wrong. Holzfenster streichen is lacquer work billed per piece *and* work on
# the weather side of the building; a Kanal-Kamerabefahrung is a documented
# survey *and* how a blockage gets found. Both places show the template, and
# both say where else it appears, so the duplicate reads as one template seen
# twice rather than two similar templates.
#
# It is the same template either way: one key, one price, one position in the
# quote. Ticking it in one place ticks it in the other.

SECTIONS: dict[str, list[tuple[str, str, list[str]]]] = {
    # trade: [(section key, German heading, [job keys])]

    # Maler: the order the work happens in. Headings are verbs and are not
    # numbered — the order carries the sequence on its own, and numbering it
    # would read as instructions to a tradesperson about their own job.
    "maler": [
        ("vorbereiten", "Vorbereiten", [
            "maler.tapete_entfernen", "maler.risse_sanieren",
            "maler.spachteln_q3", "maler.spachteln_q4",
        ]),
        ("streichen", "Streichen", [
            "maler.innenanstrich", "maler.decke", "maler.wohnung_komplett",
            "maler.treppenhaus",  # Wave E P06-data-maler-geruest
        ]),
        ("wandbelag", "Tapezieren und verputzen", [
            "maler.tapezieren", "maler.designtapete", "maler.strukturputz",
        ]),
        ("lackieren", "Lackieren", [
            "maler.tuer_lackieren", "maler.heizkoerper_lackieren",
            "maler.holzfenster_streichen",
            "maler.metall_lackieren",  # Wave E P06-data-maler-geruest
        ]),
        ("sanieren", "Sanieren und beschichten", [
            "maler.schimmelsanierung", "maler.schimmel_putz",
            "maler.bodenbeschichtung",
            "maler.mikrozement",  # Wave E P06-data-maler-geruest
        ]),
        ("fassade", "Fassade streichen und dämmen", [
            "maler.fassade_reinigen", "maler.fassade", "maler.holzschutz",
            "maler.wdvs",
            "maler.dachuntersicht",  # Wave E P06-data-maler-geruest
        ]),
    ],

    # Garten splits on how the work is sold, not on where it is: mowing is a
    # season, a terrace is a project, and the two are quoted, scheduled and
    # priced differently.
    "garten": [
        ("pflege_flaechen", "Rasen und Flächen pflegen", [
            "garten.rasenmaehen", "garten.vertikutieren", "garten.laub",
            "garten.winterdienst",
        ]),
        ("schneiden", "Schneiden", [
            "garten.hecke_schnitt", "garten.baumschnitt",
        ]),
        ("baeume", "Bäume und Gehölze", [
            "garten.baumfaellung", "garten.hecke_pflanzen",
        ]),
        ("anlegen", "Rasen und Beete anlegen", [
            "garten.rasen_neu", "garten.rollrasen", "garten.beet_anlegen",
        ]),
        ("wege", "Wege, Terrassen, Treppen", [
            "garten.pflaster", "garten.terrasse_holz", "garten.treppe_aussen",
        ]),
        ("grenzen", "Grenzen und Sichtschutz", [
            "garten.zaun", "garten.sichtschutz", "garten.mauer_gabione",
        ]),
        ("wasser", "Wasser im Boden", [
            "garten.drainage", "garten.bewaesserung", "garten.pool",
        ]),
    ],

    # Sanitär splits on whether something is broken now. A blocked WC and a
    # bathroom refit are not the same errand, and the customer on the phone
    # has already told you which one it is.
    "sanitaer": [
        ("verstopfung", "Verstopfung lösen", [
            "sanitaer.rohrreinigung_waschbecken", "sanitaer.rohrreinigung_wc",
        ]),
        ("leck", "Leck, Ausfall, Notdienst", [
            "sanitaer.rohrbruch", "sanitaer.spuelkasten",
            "sanitaer.notdienst_anfahrt",
        ]),
        ("geraet", "Einzelnes Gerät tauschen", [
            "sanitaer.wc_tauschen", "sanitaer.waschtisch", "sanitaer.armatur",
            "sanitaer.duschkabine", "sanitaer.badewanne_tausch",
            "sanitaer.waschmaschinenanschluss", "sanitaer.boiler",
        ]),
        ("waerme", "Wärme und Warmwasser", [
            "sanitaer.therme_tausch", "sanitaer.therme_wartung",
            # Wave D: the Austrian word for the hot-water cylinder.
            "boiler.entkalken",
        ]),
        ("bad", "Bad erneuern", [
            "sanitaer.wanne_zu_dusche", "sanitaer.bad_basis",
            "sanitaer.bad_komplett", "sanitaer.steigleitung",
        ]),
        ("pruefen", "Prüfen und dokumentieren", [
            "sanitaer.dichtheitspruefung", "sanitaer.kamerabefahrung",
        ]),
    ],

    # Elektrik splits on scale: one point on an existing installation, or the
    # installation itself. The first is an hour with a bag of tools, the
    # second wants the power off and a certificate at the end.
    "elektrik": [
        ("dosen", "Steckdosen und Schalter", [
            "elektrik.steckdose", "elektrik.schalter_tauschen",
            "elektrik.aussensteckdose", "elektrik.datendose",
        ]),
        ("licht", "Licht und Geräteanschlüsse", [
            "elektrik.leuchte_montieren", "elektrik.einbauspots",
            "elektrik.rauchmelder", "elektrik.herdanschluss", "elektrik.smarthome",
        ]),
        ("leitungen", "Leitungen und Verteiler", [
            "elektrik.leitung_verlegen", "elektrik.verteiler_klein",
            "elektrik.verteiler", "elektrik.wohnung_neuinstallation",
            # Wave D (DE only: the AT list drops it, no Austrian band).
            "elektrik.zaehlerschrank",
        ]),
        ("nachruesten", "Nachrüsten", [
            "elektrik.wallbox", "elektrik.gegensprechanlage",
        ]),
        ("pruefen", "Prüfen und Störungssuche", [
            "elektrik.stoerungssuche", "elektrik.e_befund",
            "elektrik.geraetepruefung",
            # Wave E P09b (DE only, like the Zählerschrank).
            "elektrik.pv_check",
        ]),
    ],

    # Fliesen is a sequence and nothing else: what is there comes off, the
    # substrate is sealed, tiles go on, joints get finished. No zone — the
    # sections already say everything a band round them would.
    "fliesen": [
        ("vorbereiten", "Entfernen und abdichten", [
            "fliesen.entfernen_duennbett", "fliesen.entfernen_dickbett",
            "fliesen.abdichtung",
        ]),
        ("verlegen", "Verlegen", [
            "fliesen.verlegen_boden", "fliesen.verlegen_wand",
            "fliesen.grossformat", "fliesen.mosaik",
            "fliesen.naturstein",  # Wave E P07
        ]),
        ("sonder", "Duschen, Treppen, Balkone, Terrassen, Sockel", [
            "fliesen.treppe", "fliesen.terrasse", "fliesen.sockelleisten",
            "fliesen.balkon_sanierung",  # Wave E P07
        ]),
        ("reparatur", "Fugen und Reparatur", [
            "fliesen.fugen_sanieren", "fliesen.silikonfugen",
            "fliesen.einzelne_ersetzen",
        ]),
    ],

    # Montage is grouped by what is being fitted. There is no sequence to
    # follow and no second axis, so no zone.
    "montage": [
        ("moebel", "Möbel und Einrichtung", [
            "montage.kueche", "montage.moebel", "montage.regal",
            "montage.tv_wandhalterung",
        ]),
        ("tueren", "Türen und Schlösser", [
            "montage.innentuer", "montage.schliesszylinder",
            # Not `montage.tueroeffnung`. Three templates carry a key from a
            # neighbouring trade — this one, `steinmetz.fensterbank` under
            # maurer and `glaser.scheibe` under fenster — so the key prefix
            # cannot be assumed to be the trade. Placing it by the name it
            # looks like it should have is how it goes missing from the screen.
            "schluessel.tueroeffnung",
        ]),
        ("fenster", "Fenster und Beschattung", [
            "montage.fliegengitter", "montage.markise", "montage.rollladen",
        ]),
        ("regie", "Nach Aufwand", [
            "montage.stunde",
        ]),
    ],

    # Reinigung is indoors or it is the building. Nine templates is few enough
    # that one group per zone is the whole layout.
    "reinigung": [
        ("innen", "Wohnung, Büro, Innenräume", [
            "reinigung.grundreinigung", "reinigung.bauendreinigung",
            "reinigung.unterhalt_buero", "reinigung.polster",
            "reinigung.polstermoebel", "reinigung.schaedlinge",
        ]),
        ("gebaeude", "Gebäude und Außenflächen", [
            "reinigung.fenster", "reinigung.hausbetreuung",
            "reinigung.graffiti", "reinigung.tiefgarage",
        ]),
    ],

    # ── Trades below the "about ten templates" line ──────────────────────
    #
    # The rule this module documents is that a short list reads faster without
    # headings, and it still holds for the eleven trades of one or two
    # templates below: two rows under two headings is not a grouping, it is a
    # label repeated, and both rows are on screen together anyway.
    #
    # From three templates up there is something to separate, so these get
    # sections. Some groups hold a single template. That is not an accident —
    # it is what says the one is not one of the others.

    "boden": [
        ("untergrund", "Untergrund vorbereiten", [
            "boden.belag_entfernen", "boden.ausgleich",
            "estrich.verlegen",  # Wave E P07
        ]),
        ("verlegen", "Neuen Belag verlegen", [
            "boden.laminat", "boden.vinyl", "boden.parkett", "boden.teppich",
            "boden.linoleum", "boden.sockelleisten",  # Wave E P07
        ]),
        ("aufarbeiten", "Vorhandenen Boden aufarbeiten", [
            "boden.parkett_schleifen",
            "boden.parkett_auffrischen", "boden.treppe_renovieren",  # Wave E P07
        ]),
    ],

    "fenster": [
        ("tauschen", "Fenster und Glas tauschen", [
            "fenster.tausch", "glaser.scheibe",
        ]),
        ("beschattung", "Rollladen und Beschattung", [
            "fenster.rolladen", "fenster.markise",
        ]),
        # Wave D: the two doors of the house the Fensterbauer fits.
        ("tueren", "Haustür und Garagentor", [
            "haustuer.tausch", "garagentor.tausch",
        ]),
    ],

    "dach": [
        ("flaeche", "Dachfläche", [
            "dach.ziegel_umdecken", "dach.flachdach",
        ]),
        # The chimney sweep left Dach for a trade of its own (geb-07).
        ("anschluesse", "Dachrinne", [
            "dach.rinne",
        ]),
        # Wave D: a window in the roof, not the roof surface.
        ("fenster", "Dachfenster", [
            "dachfenster.einbau",
        ]),
    ],

    # Wave D: the winter and autumn calls first (the heating is off, the
    # radiators gurgle), then the source, then the room; the hydraulic
    # balance and the valves together, because one is usually quoted with
    # the other; Klima last, a second kind of work the same firm does.
    "heizung": [
        ("stoerung", "Störung und Service", [
            "heizung.notdienst_ausfall", "heizung.entlueften_check",
        ]),
        ("erzeugen", "Wärme erzeugen", [
            "heizung.waermepumpe", "heizung.kaminofen",
            # Wave E P09b
            "heizung.solarthermie",
        ]),
        ("abgeben", "Wärme abgeben", [
            "heizung.heizkoerper", "heizung.fussbodenheizung",
        ]),
        ("optimieren", "Anlage optimieren", [
            "heizung.hydraulischer_abgleich", "heizung.thermostatventile",
        ]),
        ("klima", "Klimaanlage", [
            "klima.split_montage", "klima.wartung",
        ]),
    ],

    "maurer": [
        ("wand", "Wand öffnen und schließen", [
            "maurer.durchbruch", "maurer.wand_mauern",
        ]),
        # `steinmetz.fensterbank`, not `maurer.fensterbank`: one of the three
        # templates whose key comes from a neighbouring trade.
        ("naturstein", "Naturstein", [
            "steinmetz.fensterbank",
        ]),
    ],

    # Tischler has no sections since Wave D: `tischler.moebelmontage` went
    # into `montage.stunde` (mon-10), and two templates are a flat list.

    # Wave D: Trockenbau goes on the picker with three templates.
    "trockenbau": [
        ("wand", "Wände", [
            "trockenbau.staenderwand", "trockenbau.vorsatzschale",
        ]),
        ("decke", "Decken", [
            "trockenbau.decke_abhaengen",
        ]),
    ],
}

# Wave E P09a (tools/catalogue/heizung_gold.py): the new heat jobs, in the
# sections that already exist.
for _sid, _keys in (
        ("stoerung", ["heizung.wartung"]),
        ("erzeugen", ["heizung.pelletheizung", "heizung.oeltank_entsorgen",
                      "heizung.kamin_sanieren"]),
        ("abgeben", ["heizung.fbh_fraesen"]),
        ("optimieren", ["heizung.heizungspruefung"])):
    next(sec for sec in SECTIONS["heizung"] if sec[0] == _sid)[2].extend(_keys)

# The heading each section gets in the other three languages. German is in
# SECTIONS above because that is the catalogue's own language; these are the
# translations the interface needs. Keyed by section key, which is unique
# only within a trade — hence the trade prefix.
SECTION_LABELS: dict[str, dict[str, str]] = {
    "maler.vorbereiten": {"en": "Preparing", "tr": "Hazırlamak", "es": "Preparar"},
    "maler.streichen": {"en": "Painting", "tr": "Boyamak", "es": "Pintar"},
    "maler.wandbelag": {"en": "Wallpapering and plastering",
                        "tr": "Duvar kağıdı ve sıva", "es": "Empapelar y revocar"},
    "maler.lackieren": {"en": "Lacquering", "tr": "Lake boyamak", "es": "Lacar"},
    "maler.sanieren": {"en": "Remediating and coating",
                       "tr": "Onarmak ve kaplamak", "es": "Sanear y revestir"},
    "maler.fassade": {"en": "Painting and insulating the façade",
                      "tr": "Cepheyi boyamak ve yalıtmak",
                      "es": "Pintar y aislar la fachada"},

    "garten.pflege_flaechen": {"en": "Mowing and clearing",
                               "tr": "Biçme ve temizleme", "es": "Segar y despejar"},
    "garten.schneiden": {"en": "Cutting back", "tr": "Budama", "es": "Podar"},
    "garten.baeume": {"en": "Trees and shrubs", "tr": "Ağaç ve çalılar",
                      "es": "Árboles y arbustos"},
    "garten.anlegen": {"en": "New lawn and beds", "tr": "Yeni çim ve tarhlar",
                       "es": "Césped y parterres nuevos"},
    "garten.wege": {"en": "Paths, terraces, steps", "tr": "Yol, teras, merdiven",
                    "es": "Caminos, terrazas, escaleras"},
    "garten.grenzen": {"en": "Boundaries and screening",
                       "tr": "Sınır ve perde", "es": "Límites y protección visual"},
    "garten.wasser": {"en": "Water below ground", "tr": "Yer altı suyu işleri",
                      "es": "Agua bajo tierra"},

    "sanitaer.verstopfung": {"en": "Clearing a blockage", "tr": "Tıkanıklık açma",
                             "es": "Desatascar"},
    "sanitaer.leck": {"en": "Leaks, failures, callouts",
                      "tr": "Sızıntı, arıza, acil çağrı",
                      "es": "Fugas, averías, urgencias"},
    "sanitaer.geraet": {"en": "Replacing one fixture", "tr": "Tek cihaz değişimi",
                        "es": "Sustituir un aparato"},
    "sanitaer.waerme": {"en": "Heat and hot water", "tr": "Isı ve sıcak su",
                        "es": "Calefacción y agua caliente"},
    "sanitaer.bad": {"en": "Renewing a bathroom",
                     "tr": "Banyo yenileme",
                     "es": "Renovar el baño"},
    "sanitaer.pruefen": {"en": "Testing and certifying",
                         "tr": "Kontrol ve belgeleme",
                         "es": "Comprobar y certificar"},

    "elektrik.dosen": {"en": "Sockets and switches", "tr": "Priz ve anahtarlar",
                       "es": "Enchufes e interruptores"},
    "elektrik.licht": {"en": "Lights and appliance points",
                       "tr": "Aydınlatma ve cihaz bağlantıları",
                       "es": "Luces y tomas de aparatos"},
    "elektrik.leitungen": {"en": "Cabling and boards", "tr": "Tesisat ve panolar",
                           "es": "Cableado y cuadros"},
    "elektrik.nachruesten": {"en": "Retrofitting", "tr": "Sonradan ekleme",
                             "es": "Instalar después"},
    "elektrik.pruefen": {"en": "Testing and fault-finding",
                         "tr": "Test ve arıza arama", "es": "Pruebas y averías"},

    "fliesen.vorbereiten": {"en": "Removing and sealing",
                            "tr": "Sökme ve su yalıtımı", "es": "Retirar e impermeabilizar"},
    "fliesen.verlegen": {"en": "Laying", "tr": "Döşeme", "es": "Colocación"},
    "fliesen.sonder": {"en": "Showers, stairs, balconies, terraces, skirting",
                       "tr": "Duş, merdiven, balkon, teras, süpürgelik",
                       "es": "Duchas, escaleras, balcones, terrazas, rodapiés"},
    "fliesen.reparatur": {"en": "Grout and repairs", "tr": "Derz ve onarım",
                          "es": "Juntas y reparación"},

    "montage.moebel": {"en": "Furniture and fittings", "tr": "Mobilya ve donanım",
                       "es": "Muebles y equipamiento"},
    "montage.tueren": {"en": "Doors and locks", "tr": "Kapı ve kilitler",
                       "es": "Puertas y cerraduras"},
    "montage.fenster": {"en": "Windows and shading", "tr": "Pencere ve gölgeleme",
                        "es": "Ventanas y protección solar"},
    "montage.regie": {"en": "By the hour", "tr": "Saat başı", "es": "Por horas"},

    "reinigung.innen": {"en": "Homes, offices, interiors",
                        "tr": "Ev, ofis, iç mekanlar",
                        "es": "Viviendas, oficinas, interiores"},
    "reinigung.gebaeude": {"en": "Buildings and outdoor areas",
                           "tr": "Bina ve dış alanlar", "es": "Edificios y exteriores"},

    "boden.untergrund": {"en": "Preparing the substrate", "tr": "Zemin hazırlığı",
                         "es": "Preparar el soporte"},
    "boden.verlegen": {"en": "Laying a new floor", "tr": "Yeni kaplama döşeme",
                       "es": "Colocar el suelo nuevo"},
    "boden.aufarbeiten": {"en": "Refinishing what is there",
                          "tr": "Mevcut zemini yenileme",
                          "es": "Renovar el suelo existente"},

    "fenster.tauschen": {"en": "Replacing windows and glass",
                         "tr": "Pencere ve cam değişimi",
                         "es": "Cambiar ventanas y vidrio"},
    "fenster.beschattung": {"en": "Shutters and shading",
                            "tr": "Panjur ve gölgeleme",
                            "es": "Persianas y protección solar"},

    "dach.flaeche": {"en": "The roof surface", "tr": "Çatı yüzeyi",
                     "es": "La superficie de cubierta"},
    "dach.anschluesse": {"en": "Gutters", "tr": "Yağmur oluğu",
                         "es": "Canalones"},

    "heizung.erzeugen": {"en": "Producing heat", "tr": "Isı üretmek",
                         "es": "Producir calor"},
    "heizung.abgeben": {"en": "Emitting heat", "tr": "Isı vermek",
                        "es": "Emitir calor"},
    # Wave D, Heizung und Klima.
    "heizung.stoerung": {"en": "Faults and servicing", "tr": "Arıza ve servis",
                         "es": "Averías y mantenimiento"},
    "heizung.optimieren": {"en": "Optimising the system", "tr": "Tesisatı iyileştirmek",
                           "es": "Optimizar la instalación"},
    "heizung.klima": {"en": "Air conditioning", "tr": "Klima", "es": "Aire acondicionado"},

    "maurer.wand": {"en": "Opening and closing walls", "tr": "Duvar açmak ve örmek",
                    "es": "Abrir y cerrar muros"},
    "maurer.naturstein": {"en": "Natural stone", "tr": "Doğal taş",
                          "es": "Piedra natural"},


    # Wave D new jobs.
    "fenster.tueren": {"en": "Front door and garage door",
                       "tr": "Dış kapı ve garaj kapısı",
                       "es": "Puerta de entrada y puerta de garaje"},
    "dach.fenster": {"en": "Roof windows", "tr": "Çatı pencereleri",
                     "es": "Ventanas de tejado"},
    "trockenbau.wand": {"en": "Walls", "tr": "Duvarlar", "es": "Paredes"},
    "trockenbau.decke": {"en": "Ceilings", "tr": "Tavanlar", "es": "Techos"},
}

# One line under a section heading naming what is in it, because a heading on
# its own ("Sanieren und beschichten") does not say which two templates that
# is. German included here rather than in SECTIONS: SECTIONS is the placement,
# this is prose, and keeping all four languages of one sentence together is
# what stops three of them being updated and the fourth not.
#
# A section without an entry renders without a subtitle.
SECTION_SUBS: dict[str, dict[str, str]] = {
    "maler.vorbereiten": {
        "de": "Entfernen, spachteln, Risse schließen",
        "en": "Stripping, filling, closing cracks",
        "tr": "Sökme, macunlama, çatlak kapatma",
        "es": "Retirar, alisar, sellar fisuras"},
    "maler.streichen": {
        "de": "Wände und Decken", "en": "Walls and ceilings",
        "tr": "Duvar ve tavan", "es": "Paredes y techos"},
    "maler.wandbelag": {
        "de": "Wandbeläge innen", "en": "Indoor wall coverings",
        "tr": "İç mekan duvar kaplamaları", "es": "Revestimientos interiores"},
    "maler.lackieren": {
        "de": "Türen, Heizkörper, Fenster", "en": "Doors, radiators, windows",
        "tr": "Kapı, radyatör, pencere", "es": "Puertas, radiadores, ventanas"},
    "maler.sanieren": {
        "de": "Schimmel, Boden", "en": "Mould, floors",
        "tr": "Küf, zemin", "es": "Moho, suelos"},
    "maler.fassade": {
        "de": "Alles an der Außenhülle", "en": "Everything on the building envelope",
        "tr": "Bina kabuğundaki her şey", "es": "Todo en la envolvente del edificio"},

    "garten.pflege_flaechen": {
        "de": "Pro Einsatz oder pro Saison", "en": "Per visit or per season",
        "tr": "Sefer başına veya sezonluk", "es": "Por visita o por temporada"},
    "garten.schneiden": {
        "de": "Hecke und Baumkrone", "en": "Hedges and tree crowns",
        "tr": "Çit ve ağaç tacı", "es": "Setos y copas"},
    "garten.baeume": {
        "de": "Fällen, pflanzen, Krone", "en": "Felling, planting, crown work",
        "tr": "Kesme, dikme, taç bakımı", "es": "Talar, plantar, copa"},
    "garten.anlegen": {
        "de": "Saat, Rollrasen, Bepflanzung", "en": "Seed, turf, planting",
        "tr": "Tohum, hazır çim, bitkilendirme", "es": "Siembra, tepe, plantación"},
    "garten.wege": {
        "de": "Befestigte Flächen", "en": "Hard landscaping",
        "tr": "Sert zeminler", "es": "Superficies pavimentadas"},
    "garten.grenzen": {
        "de": "Zaun, Wand, Sichtschutz", "en": "Fences, walls, screens",
        "tr": "Çit, duvar, perde", "es": "Vallas, muros, pantallas"},
    "garten.wasser": {
        "de": "Was unter der Oberfläche liegt", "en": "What sits below the surface",
        "tr": "Yüzeyin altında kalanlar", "es": "Lo que va bajo la superficie"},

    "sanitaer.verstopfung": {
        "de": "Abfluss läuft nicht ab", "en": "The drain will not run",
        "tr": "Gider akmıyor", "es": "El desagüe no evacua"},
    "sanitaer.leck": {
        "de": "Wasser, wo keines sein soll", "en": "Water where none should be",
        "tr": "Olmaması gereken yerde su", "es": "Agua donde no debe haberla"},
    "sanitaer.geraet": {
        "de": "Ein Stück raus, eines rein", "en": "One out, one in",
        "tr": "Biri çıkar, biri girer", "es": "Uno fuera, otro dentro"},
    "sanitaer.waerme": {
        "de": "Therme und Speicher", "en": "Boilers and cylinders",
        "tr": "Kombi ve boyler", "es": "Calderas y acumuladores"},
    "sanitaer.bad": {
        "de": "Mehrere Tage Baustelle", "en": "Several days on site",
        "tr": "Birkaç günlük şantiye", "es": "Varios días de obra"},
    "sanitaer.pruefen": {
        "de": "Mit Protokoll", "en": "With a written report",
        "tr": "Raporlu", "es": "Con acta escrita"},

    "elektrik.dosen": {
        "de": "Am Bestand, pro Stück", "en": "On an existing installation, per piece",
        "tr": "Mevcut tesisatta, adet başına", "es": "Sobre instalación existente, por pieza"},
    "elektrik.licht": {
        "de": "Anschließen und montieren", "en": "Connecting and mounting",
        "tr": "Bağlama ve montaj", "es": "Conectar y montar"},
    "elektrik.leitungen": {
        "de": "Strom aus, Wand auf", "en": "Power off, wall open",
        "tr": "Elektrik kesik, duvar açık", "es": "Sin corriente, pared abierta"},
    "elektrik.nachruesten": {
        "de": "Was vorher nicht da war", "en": "What was not there before",
        "tr": "Önceden olmayanlar", "es": "Lo que antes no estaba"},
    "elektrik.pruefen": {
        "de": "Messen, suchen, befunden", "en": "Measuring, tracing, certifying",
        "tr": "Ölçme, arama, belgeleme", "es": "Medir, localizar, certificar"},

    "fliesen.vorbereiten": {
        "de": "Bevor die erste Fliese liegt", "en": "Before the first tile goes down",
        "tr": "İlk karo döşenmeden önce", "es": "Antes de la primera baldosa"},
    "fliesen.verlegen": {
        "de": "Boden und Wand", "en": "Floor and wall",
        "tr": "Zemin ve duvar", "es": "Suelo y pared"},
    "fliesen.sonder": {
        "de": "Zuschnitt und Detailarbeit", "en": "Cutting and detail work",
        "tr": "Kesim ve detay işi", "es": "Corte y trabajo de detalle"},
    "fliesen.reparatur": {
        "de": "Am bestehenden Belag", "en": "On tiling that is already there",
        "tr": "Mevcut kaplamada", "es": "Sobre el alicatado existente"},

    "montage.moebel": {
        "de": "Möbel werden beigestellt", "en": "Furniture supplied by the customer",
        "tr": "Mobilya müşteri tarafından sağlanır",
        "es": "Los muebles los aporta el cliente"},
    "montage.tueren": {
        "de": "Montieren, tauschen, öffnen", "en": "Fitting, swapping, opening",
        "tr": "Montaj, değişim, açma", "es": "Montar, cambiar, abrir"},
    "montage.fenster": {
        "de": "Am und ums Fenster", "en": "On and around the window",
        "tr": "Pencerede ve çevresinde", "es": "En la ventana y su entorno"},
    "montage.regie": {
        "de": "Wenn keine Vorlage passt", "en": "When no template fits",
        "tr": "Hiçbir şablon uymadığında", "es": "Cuando ninguna plantilla encaja"},

    "reinigung.innen": {
        "de": "Bewohnte und genutzte Räume", "en": "Lived-in and working rooms",
        "tr": "Oturulan ve kullanılan mekanlar", "es": "Espacios habitados y en uso"},
    "reinigung.gebaeude": {
        "de": "Außenhaut und Gemeinschaftsflächen",
        "en": "Building envelope and common areas",
        "tr": "Bina kabuğu ve ortak alanlar",
        "es": "Envolvente y zonas comunes"},

    "boden.untergrund": {
        "de": "Alter Belag raus, Estrich, Fläche eben",
        "en": "Old covering out, screed, surface level",
        "tr": "Eski kaplama çıkar, şap, zemin düzlenir",
        "es": "Fuera lo viejo, solera, superficie a nivel"},
    "boden.verlegen": {
        "de": "Laminat, Vinyl, Parkett, Kork, Teppich, Linoleum, Steinteppich",
        "en": "Laminate, vinyl, parquet, cork, carpet, linoleum, stone carpet",
        "tr": "Laminat, vinil, parke, mantar, halı, linolyum, taş halı",
        "es": "Laminado, vinilo, parqué, corcho, moqueta, linóleo, alfombra de piedra"},
    "boden.aufarbeiten": {
        "de": "Aufarbeiten statt tauschen", "en": "Refinishing instead of replacing",
        "tr": "Değiştirmek yerine yenilemek",
        "es": "Renovar en lugar de sustituir"},

    "fenster.tauschen": {
        "de": "Der Rahmen oder nur die Scheibe", "en": "The frame, or just the pane",
        "tr": "Kasa veya sadece cam", "es": "El marco, o solo el vidrio"},
    "fenster.beschattung": {
        "de": "Nachgerüstet am fertigen Fenster",
        "en": "Retrofitted to a finished window",
        "tr": "Mevcut pencereye sonradan eklenir",
        "es": "Añadido a una ventana ya instalada"},

    "dach.flaeche": {
        "de": "Eindeckung und Abdichtung", "en": "Covering and waterproofing",
        "tr": "Kaplama ve su yalıtımı", "es": "Cubrición e impermeabilización"},
    "dach.anschluesse": {
        "de": "Was das Regenwasser ableitet",
        "en": "What carries the rainwater away",
        "tr": "Yağmur suyunu uzaklaştıranlar", "es": "Lo que evacua el agua de lluvia"},

    "heizung.erzeugen": {
        "de": "Die Quelle im Haus", "en": "The source in the building",
        "tr": "Binadaki kaynak", "es": "La fuente en la vivienda"},
    "heizung.abgeben": {
        "de": "Was im Raum warm wird", "en": "What gets warm in the room",
        "tr": "Odada ısınan kısım", "es": "Lo que se calienta en la estancia"},
    # Wave D, Heizung und Klima.
    "heizung.stoerung": {
        "de": "Heizung aus, Heizkörper bleiben kalt",
        "en": "Heating off, radiators stay cold",
        "tr": "Kalorifer kapalı, radyatörler soğuk",
        "es": "Calefacción apagada, radiadores fríos"},
    "heizung.optimieren": {
        "de": "Gleichmäßig warm mit weniger Energie",
        "en": "Even warmth with less energy",
        "tr": "Daha az enerjiyle eşit ısınma",
        "es": "Calor uniforme con menos energía"},
    "heizung.klima": {
        "de": "Split-Geräte einbauen und warten",
        "en": "Fitting and servicing split units",
        "tr": "Split klima montajı ve bakımı",
        "es": "Instalar y mantener equipos split"},

    "maurer.wand": {
        "de": "Tragend oder nicht — immer Besichtigung",
        "en": "Load-bearing or not, always a site visit",
        "tr": "Taşıyıcı olsun olmasın, her zaman keşif",
        "es": "Portante o no, siempre visita previa"},
    "maurer.naturstein": {
        "de": "Zuschnitt und Versatz", "en": "Cut and set",
        "tr": "Kesim ve yerine koyma", "es": "Corte y colocación"},


    # Wave D new jobs.
    "fenster.tueren": {
        "de": "Mit Tür oder Tor, Ausbau inklusive",
        "en": "Door or gate supplied, removal included",
        "tr": "Kapı dahil, eskisinin sökümü dahil",
        "es": "Con puerta, desmontaje incluido"},
    "dach.fenster": {
        "de": "Tausch oder neue Öffnung", "en": "Swap or a new opening",
        "tr": "Değişim veya yeni açıklık", "es": "Cambio o nueva abertura"},
    "trockenbau.wand": {
        "de": "Neue Wand oder Vorsatzschale", "en": "A new wall or a lining",
        "tr": "Yeni duvar veya giydirme", "es": "Tabique nuevo o trasdosado"},
    "trockenbau.decke": {
        "de": "Abgehängt in Gipskarton", "en": "Suspended plasterboard",
        "tr": "Asma alçıpan tavan", "es": "Falso techo de pladur"},
}

# ── Wave E P12-data-dach-bau ─────────────────────────────────────────
# The new Dach, Überdachung, Dämmung, Keller, Beton, Putz and Grabmal
# templates, each in a group of its own kind of work; the groups that exist
# keep their place and their templates.
def _p12_sections():
    def _sec(trade, key):
        return next(s for s in SECTIONS[trade] if s[0] == key)
    _sec("dach", "flaeche")[2].extend(["dach.reparatur", "dach.begruenung"])
    _sec("dach", "anschluesse")[2].append("dach.rinne_reinigen")
    dach = SECTIONS["dach"]
    dach.insert(1, ("pflege", "Wartung und Reinigung", ["dach.wartung", "dach.reinigung"]))
    dach.insert(dach.index(_sec("dach", "anschluesse")) + 1,
                ("aufbauten", "Gaube und Schneefang", ["dach.gaube", "dach.schneefang"]))
    dach.append(("ueberdachung", "Überdachung und Carport", [
        "ueberdachung.terrassendach", "ueberdachung.carport",
        "ueberdachung.lamellenpergola"]))
    SECTIONS["montage"].insert(len(SECTIONS["montage"]) - 1, (
        "aussen", "Vordach und Überdachung", ["vordach.montage",
                                              "montage.ueberdachung_bausatz"]))
    maurer = SECTIONS["maurer"]
    maurer.insert(1, ("keller", "Feuchte und Abdichtung", [
        "maurer.horizontalsperre", "maurer.kellerabdichtung_innen",
        "maurer.kellerabdichtung_aussen"]))
    maurer.insert(2, ("beton", "Bohren, betonieren, verputzen", [
        "beton.kernbohrung", "beton.bodenplatte", "putz.fassade_verputzen"]))
    maurer.append(("grabmal", "Grabmal", [
        "steinmetz.grabmal_neu", "steinmetz.nachbeschriftung", "steinmetz.grabmal_abbau"]))
    SECTIONS["trockenbau"].extend([
        ("daemmung", "Dämmen", [
            "daemmung.oberste_geschossdecke", "daemmung.kellerdecke",
            "daemmung.zwischensparren", "daemmung.kerndaemmung"]),
        ("putz", "Verputzen", ["putz.innenputz"]),
    ])


_p12_sections()
_P12_LABELS = {
    "dach.pflege": {"en": "Servicing and cleaning", "tr": "Bakım ve temizlik",
                    "es": "Mantenimiento y limpieza"},
    "dach.aufbauten": {"en": "Dormer and snow guards", "tr": "Çatı penceresi ve kar tutucu",
                       "es": "Buhardilla y paranieves"},
    "dach.ueberdachung": {"en": "Patio roof and carport", "tr": "Teras çatısı ve carport",
                          "es": "Techo de terraza y carport"},
    "montage.aussen": {"en": "Door canopy and patio roof", "tr": "Saçak ve teras çatısı",
                       "es": "Marquesina y techo de terraza"},
    "maurer.keller": {"en": "Damp and waterproofing", "tr": "Nem ve su yalıtımı",
                      "es": "Humedad e impermeabilización"},
    "maurer.grabmal": {"en": "Grave monuments", "tr": "Mezar anıtı", "es": "Monumentos funerarios"},
    "trockenbau.daemmung": {"en": "Insulating", "tr": "Yalıtım", "es": "Aislar"},
    "trockenbau.putz": {"en": "Plastering", "tr": "Sıva", "es": "Enlucir"},
}
_P12_SUBS = {
    "dach.pflege": {"de": "Prüfen, reinigen, beschichten", "en": "Inspect, clean, coat",
                    "tr": "Kontrol, temizlik, kaplama", "es": "Revisar, limpiar, recubrir"},
    "dach.aufbauten": {"de": "Was auf das Dach dazukommt", "en": "What is added to the roof",
                       "tr": "Çatıya eklenenler", "es": "Lo que se añade al tejado"},
    "dach.ueberdachung": {"de": "Terrasse, Stellplatz, Pergola", "en": "Patio, parking space, pergola",
                          "tr": "Teras, park yeri, pergola", "es": "Terraza, plaza de aparcamiento, pérgola"},
    "montage.aussen": {"de": "Am Haus und im Garten", "en": "On the house and in the garden",
                       "tr": "Evde ve bahçede", "es": "En la casa y en el jardín"},
    "maurer.keller": {"de": "Ursache klären, dann abdichten", "en": "Find the cause, then seal",
                      "tr": "Önce nedeni bul, sonra yalıt", "es": "Aclarar la causa y luego impermeabilizar"},
    "maurer.grabmal": {"de": "Aufstellen, beschriften, abbauen", "en": "Set, inscribe, remove",
                       "tr": "Dikme, yazı, sökme", "es": "Colocar, inscribir, desmontar"},
    "trockenbau.daemmung": {"de": "Decke, Dachschräge, Hohlwand",
                            "en": "Ceiling, sloping roof, cavity wall",
                            "tr": "Tavan, eğimli çatı, boşluklu duvar",
                            "es": "Techo, buhardilla, muro de cámara"},
    "trockenbau.putz": {"de": "Innenwände", "en": "Interior walls", "tr": "İç duvarlar",
                        "es": "Paredes interiores"},
}
assert not set(_P12_LABELS) & set(SECTION_LABELS) and not set(_P12_SUBS) & set(SECTION_SUBS)
SECTION_LABELS.update(_P12_LABELS)
SECTION_SUBS.update(_P12_SUBS)
# ── end Wave E P12-data-dach-bau ──


# ── Zones ───────────────────────────────────────────────────────────────
#
# Wave E P11-data-fenster-montage: the new Fenster, Montage and barrier-
# free jobs (tools/catalogue/fenster_gold.py, montage_gold.py) placed into
# the sections above, and three new sections with their headings.
def _p11_place(trade: str, section: str, keys: list[str], title: str = "") -> None:
    rows = SECTIONS[trade]
    for i, (k, t, have) in enumerate(rows):
        if k == section:
            rows[i] = (k, t, [*have, *keys])
            return
    assert title, f"{trade}.{section}: a new section needs its heading"
    rows.append((section, title, list(keys)))


_p11_place("fenster", "tauschen", ["fenster.hebeschiebetuer"])
_p11_place("fenster", "beschattung", ["fenster.raffstore", "fenster.rollladen_motorisieren",
                                      "fenster.markise_bespannen"])
_p11_place("fenster", "tueren", ["fenster.sicherheitstuer"])
_p11_place("fenster", "wartung", ["fenster.wartung", "garagentor.service"],
           "Wartung und Einstellen")
_p11_place("montage", "tueren", ["montage.einbruchschutz"])
_p11_place("montage", "fenster", ["montage.gardinen_sonnenschutz", "montage.katzennetz"])
_p11_place("montage", "kueche", ["montage.arbeitsplatte_tauschen",
                                 "montage.kuechenfronten_tauschen"], "Küche erneuern")
_p11_place("montage", "barrierefrei", ["barrierefrei.treppenlift", "barrierefrei.haltegriffe",
                                       "barrierefrei.rampe"], "Barrierefrei wohnen")
_p11_place("maurer", "wand", ["barrierefrei.tuerverbreiterung"])
SECTION_LABELS.update({
    "fenster.wartung": {"en": "Servicing and adjusting", "tr": "Bakım ve ayar",
                        "es": "Mantenimiento y ajuste"},
    "montage.kueche": {"en": "Renewing the kitchen", "tr": "Mutfağı yenilemek",
                       "es": "Renovar la cocina"},
    "montage.barrierefrei": {"en": "Accessible living", "tr": "Engelsiz yaşam",
                             "es": "Vivienda accesible"},
})
SECTION_SUBS.update({
    "fenster.wartung": {
        "de": "Fenster, Türen und Tore in Schuss halten",
        "en": "Keeping windows, doors and gates in order",
        "tr": "Pencere, kapı ve kapıları bakımlı tutmak",
        "es": "Mantener ventanas, puertas y portones en buen estado"},
    "montage.kueche": {
        "de": "Arbeitsplatte, Fronten, Rückwand, inklusive Material",
        "en": "Worktop, fronts, splashback, material included",
        "tr": "Tezgâh, kapaklar, tezgâh arası panel, malzeme dahil",
        "es": "Encimera, frentes, panel de pared, material incluido"},
    "montage.barrierefrei": {
        "de": "Treppenlift, Haltegriffe, Rampen",
        "en": "Stairlifts, grab bars, ramps",
        "tr": "Merdiven asansörü, tutunma barları, rampalar",
        "es": "Salvaescaleras, asideros, rampas"},
})


# The band above the sections, one colour each. Listed in the order the zones
# appear, with the section keys they contain — which must be contiguous in
# SECTIONS, because a zone drawn twice down the page is two bands of one
# colour and colour that repeats says nothing about where you are.
#
# A trade absent from here returns `zone: None` on every section and renders
# as a plain list of headings.
ZONES: dict[str, list[tuple[str, dict[str, str], list[str]]]] = {
    # Where the work happens. Note what is *not* here: a third zone for
    # Sanierung. Schimmelsanierung Innenwand and Bodenbeschichtung Garage oder
    # Keller are both indoor work, so they sit in Innen — a colour of their own
    # would have invented a place that does not exist.
    "maler": [
        ("innen", {"de": "Innen", "en": "Indoors",
                   "tr": "İç mekan", "es": "Interior"},
         ["vorbereiten", "streichen", "wandbelag", "lackieren", "sanieren"]),
        ("aussen", {"de": "Außen", "en": "Outdoors",
                    "tr": "Dış mekan", "es": "Exterior"},
         ["fassade"]),
    ],
    # How the work is sold. Everything a gardener does is outdoors, so
    # indoors/outdoors would be one band round the whole list; recurring
    # against one-off is the split that actually changes the quote.
    "garten": [
        ("pflege", {"de": "Regelmäßige Pflege", "en": "Regular upkeep",
                    "tr": "Düzenli bakım", "es": "Mantenimiento periódico"},
         ["pflege_flaechen", "schneiden"]),
        ("projekt", {"de": "Anlegen und bauen", "en": "Landscaping and building",
                     "tr": "Peyzaj ve yapım", "es": "Crear y construir"},
         ["baeume", "anlegen", "wege", "grenzen", "wasser"]),
    ],
    # Whether something is broken now. Störung comes first because that is the
    # call you are on the phone to when you open this.
    "sanitaer": [
        ("stoerung", {"de": "Störung", "en": "Something is broken",
                      "tr": "Arıza", "es": "Avería"},
         ["verstopfung", "leck"]),
        ("geplant", {"de": "Geplante Arbeiten", "en": "Planned work",
                     "tr": "Planlı işler", "es": "Trabajos planificados"},
         ["geraet", "waerme", "bad", "pruefen"]),
    ],
    # Scale. One point on an existing installation is a different job from
    # opening up the installation itself.
    "elektrik": [
        ("punkte", {"de": "Einzelne Punkte", "en": "Single points",
                    "tr": "Tekil noktalar", "es": "Puntos sueltos"},
         ["dosen", "licht"]),
        ("anlage", {"de": "Anlage und Prüfung", "en": "Installation and testing",
                    "tr": "Tesisat ve kontrol", "es": "Instalación y pruebas"},
         ["leitungen", "nachruesten", "pruefen"]),
    ],
    "reinigung": [
        ("innen", {"de": "Innen", "en": "Indoors",
                   "tr": "İç mekan", "es": "Interior"}, ["innen"]),
        ("aussen", {"de": "Gebäude und Außen", "en": "Building and outdoors",
                    "tr": "Bina ve dış mekan", "es": "Edificio y exterior"},
         ["gebaeude"]),
    ],
}

# Wave E P10-data-elektrik: the new Elektrik jobs (tools/catalogue/
# elektrik_gold.py), each in the existing section it is looked for in.
_P10_SECTIONS = {
    "dosen": ["elektrik.balkonkraftwerk"],
    "licht": ["elektrik.geraete_zuleitung", "elektrik.infrarotheizung"],
    "leitungen": ["elektrik.raum_neu_verkabeln", "elektrik.neubau_haus"],
    "nachruesten": ["elektrik.ueberspannungsschutz", "elektrik.blitzschutz",
                    "elektrik.nachtspeicher_demontage"],
    "pruefen": ["elektrik.rauchmelder_wartung", "elektrik.blitzschutz_pruefung"],
}
for _key, _label, _jobs in SECTIONS["elektrik"]:
    _jobs.extend(_P10_SECTIONS.pop(_key, []))
assert not _P10_SECTIONS, "Wave E P10: a section key is not in SECTIONS"
# Alarm, cameras and the dish: a section of their own, after Nachrüsten.
_at = [k for k, _l, _j in SECTIONS["elektrik"]].index("nachruesten") + 1
SECTIONS["elektrik"].insert(_at, ("sicherheit", "Sicherheit und Empfang", [
    "elektrik.alarmanlage", "elektrik.videoueberwachung", "elektrik.sat_anlage"]))
SECTION_LABELS["elektrik.sicherheit"] = {"en": "Security and reception",
                                         "tr": "Güvenlik ve uydu yayını",
                                         "es": "Seguridad y recepción"}
SECTION_SUBS["elektrik.sicherheit"] = {
    "de": "Alarm, Kameras und Schüssel", "en": "Alarm, cameras and dish",
    "tr": "Alarm, kameralar ve çanak", "es": "Alarma, cámaras y antena"}
_anlage = next(z for z in ZONES["elektrik"] if z[0] == "anlage")[2]
_anlage.insert(_anlage.index("nachruesten") + 1, "sicherheit")
# ── end Wave E P10-data-elektrik ──

# Templates that honestly belong in two groups, and are shown in both.
#
# The bar for an entry here is that filing it in one place only would make it
# hard to find from the other, *and* that both readings describe the same work
# — not that two headings could each be argued for. Six entries across seven
# trades; if this list grows much past that, the grouping above is wrong and
# duplicating templates is hiding it.
#
# `{job key: [extra section keys]}`. The job stays in its SECTIONS home and is
# additionally shown in each section named here.
CROSS_LISTED: dict[str, dict[str, list[str]]] = {
    "maler": {
        # Lacquer work billed per piece, and the weather side of the building.
        "maler.holzfenster_streichen": ["fassade"],
        # Remediation in its own right, and the thing that has to happen
        # before a wall can be painted at all.
        "maler.schimmelsanierung": ["vorbereiten"],
    },
    "garten": {
        # Crown work is routine care on a maintained garden and part of the
        # decision when a tree is coming out.
        "garten.baumschnitt": ["baeume"],
    },
    "sanitaer": {
        # A cylinder is one more fixture to swap, and it is what makes the hot
        # water — somebody quoting a heating job looks for it there.
        "sanitaer.boiler": ["waerme"],
        # A service visit is planned maintenance and a documented one.
        "sanitaer.therme_wartung": ["pruefen"],
        # A camera survey is a report with a protocol, and it is how a
        # blockage that will not clear gets found.
        "sanitaer.kamerabefahrung": ["verstopfung"],
    },
    "elektrik": {
        # Smart switches are a point on the wall and a retrofit.
        "elektrik.smarthome": ["nachruesten"],
    },
    "reinigung": {
        # A window has two sides and is cleaned from both.
        "reinigung.fenster": ["innen"],
    },
    "boden": {
        # Levelling is a job in its own right and the step somebody quoting a
        # new floor must not leave out.
        "boden.ausgleich": ["verlegen"],
    },
}

# Wave E P08-data-sanitaer: the new Sanitär jobs (tools/catalogue/
# sanitaer_gold_a.py, sanitaer_gold_b.py) in the sections they belong to. A
# leak search and the small repairs are the first call about a leak; the
# plant in the basement and the fixtures fitted beside the bathroom get a
# section each, because "Einzelnes Gerät tauschen" would hold thirteen; a
# water test is a documented check.
_P08_SECTIONS = {
    "leck": ["sanitaer.leckortung", "sanitaer.armatur_reparatur", "sanitaer.eckventil",
             "sanitaer.siphon"],
    "waerme": ["sanitaer.durchlauferhitzer"],
    "bad": ["sanitaer.gaeste_wc"],
    "pruefen": ["sanitaer.legionellenpruefung"],
}
for _sec, _keys in _P08_SECTIONS.items():
    _row = next(r for r in SECTIONS["sanitaer"] if r[0] == _sec)
    assert not set(_keys) & set(_row[2]), _sec
    _row[2].extend(_keys)
_P08_NEW_SECTIONS = [
    ("anschliessen", "Spüle, Geräte und Dusche", [
        "sanitaer.kuechenanschluss", "sanitaer.bidet", "sanitaer.duschwanne_tausch"]),
    ("haustechnik", "Hebeanlage, Rückstau und Enthärtung", [
        "sanitaer.hebeanlage", "sanitaer.hebeanlage_wartung", "sanitaer.rueckstausicherung",
        "sanitaer.rueckstau_wartung", "sanitaer.enthaertung", "sanitaer.enthaertung_wartung"]),
]
_at = [r[0] for r in SECTIONS["sanitaer"]].index("geraet") + 1
SECTIONS["sanitaer"][_at:_at] = _P08_NEW_SECTIONS
SECTION_LABELS.update({
    "sanitaer.anschliessen": {"en": "Sink, bidet and shower tray",
                              "tr": "Evye, bide ve duş teknesi",
                              "es": "Fregadero, bidé y plato de ducha"},
    "sanitaer.haustechnik": {"en": "Lifting unit, backflow and water softening",
                             "tr": "Pompa istasyonu, geri akış ve su yumuşatma",
                             "es": "Estación elevadora, reflujo y descalcificación"},
})
SECTION_SUBS.update({
    "sanitaer.anschliessen": {
        "de": "Küchenspüle, Bidet, Duschwanne",
        "en": "Kitchen sink, bidet, shower tray",
        "tr": "Mutfak evyesi, bide, duş teknesi",
        "es": "Fregadero, bidé, plato de ducha"},
    "sanitaer.haustechnik": {
        "de": "Einbauen und warten, im Keller",
        "en": "Installing and servicing, in the basement",
        "tr": "Montaj ve bakım, bodrumda",
        "es": "Instalar y mantener, en el sótano"},
})
_geplant = next(z for z in ZONES["sanitaer"] if z[0] == "geplant")[2]
_geplant[_geplant.index("geraet") + 1:_geplant.index("geraet") + 1] = ["anschliessen",
                                                                       "haustechnik"]


# Wave E P13-data-garten: the new garden jobs (tools/catalogue/garten_gold.py)
# placed into the garden sections, and two new project sections with their
# headings, at the end of the "Anlegen und bauen" zone.
def _p13_place(section: str, keys: list[str], title: str = "") -> None:
    rows = SECTIONS["garten"]
    for i, (k, t, have) in enumerate(rows):
        if k == section:
            rows[i] = (k, t, [*have, *keys])
            return
    assert title, f"garten.{section}: a new section needs its heading"
    rows.append((section, title, list(keys)))
    zone = next(z for z in ZONES["garten"] if z[0] == "projekt")
    zone[2].append(section)


_p13_place("pflege_flaechen", ["garten.beetpflege", "garten.pflaster_reinigung"])
_p13_place("schneiden", ["garten.strauchschnitt"])
_p13_place("baeume", ["garten.stubbenfraesen", "garten.baum_pflanzen"])
_p13_place("anlegen", ["garten.kunstrasen", "garten.teich", "garten.maehroboter_installation"])
_p13_place("wege", ["garten.kiesweg"])
_p13_place("grenzen", ["garten.stuetzmauer"])
_p13_place("wasser", ["garten.zisterne"])
_p13_place("raeumen", ["garten.garten_roden", "garten.hecke_roden",
                       "garten.gruenschnitt_abholung", "garten.erdarbeiten_regie"],
           "Roden, Erdarbeiten, Abtransport")
_p13_place("bauen", ["garten.gartenhaus"], "Gartenhaus")
SECTION_LABELS.update({
    "garten.raeumen": {"en": "Clearing, earthworks, removal", "tr": "Temizleme, hafriyat, nakliye",
                       "es": "Desbroce, movimiento de tierras, retirada"},
    "garten.bauen": {"en": "Garden shed", "tr": "Bahçe kulübesi", "es": "Caseta de jardín"},
})
SECTION_SUBS.update({
    "garten.raeumen": {
        "de": "Verwildertes weg, Boden bewegen",
        "en": "Clearing overgrowth, moving soil",
        "tr": "Yabani bitkileri temizlemek, toprak taşımak",
        "es": "Quitar maleza, mover tierra"},
    "garten.bauen": {
        "de": "Fundament und Aufbau",
        "en": "Base and assembly",
        "tr": "Temel ve montaj",
        "es": "Cimentación y montaje"},
})

# ── Maler audit (tools/catalogue/audit_maler.py) ─────────────────────────
# Ten new jobs. Doors, stairs and furniture would put nine under "Lackieren",
# so the joinery gets a group of its own; the hour and the small repair open
# the page, because they are what a caller asks for first.
def _audit_maler_sections() -> None:
    have = {k: list(jobs) for k, _t, jobs in SECTIONS["maler"]}
    title = {k: t for k, t, _jobs in SECTIONS["maler"]}
    have["streichen"].append("maler.holzdecke")
    have["wandbelag"].append("maler.stuckleisten")
    have["lackieren"] += ["maler.fliesen_lackieren", "maler.kuechenfronten"]
    have["sanieren"].append("maler.klimaplatten")
    have["fassade"].append("maler.fensterlaeden")
    have["klein"] = ["maler.kleinreparatur", "maler.regie"]
    have["tueren"] = ["maler.haustuer_lackieren", "maler.tuer_lackieren",
                      "maler.treppe_lackieren"]
    have["lackieren"].remove("maler.tuer_lackieren")
    title["klein"] = "Kleinauftrag und Regie"
    title["tueren"] = "Türen und Treppen"
    order = ["klein", "vorbereiten", "streichen", "wandbelag", "tueren", "lackieren",
             "sanieren", "fassade"]
    SECTIONS["maler"] = [(k, title[k], have[k]) for k in order]
    ZONES["maler"] = [(k, t, order[:-1] if k == "innen" else secs)
                      for k, t, secs in ZONES["maler"]]


_audit_maler_sections()
SECTION_LABELS.update({
    "maler.klein": {"en": "Small jobs and hourly work", "tr": "Küçük işler ve saatlik çalışma",
                    "es": "Trabajos pequeños y por horas"},
    "maler.tueren": {"en": "Doors and stairs", "tr": "Kapılar ve merdivenler",
                     "es": "Puertas y escaleras"},
})
SECTION_SUBS.update({
    "maler.klein": {"de": "Flecken, Löcher, Arbeit nach Stunden",
                    "en": "Stains, holes, work by the hour",
                    "tr": "Lekeler, delikler, saatlik iş",
                    "es": "Manchas, agujeros, trabajo por horas"},
    "maler.tueren": {"de": "Haustür, Zimmertüren, Holztreppe",
                     "en": "Entrance door, interior doors, wooden stairs",
                     "tr": "Dış kapı, iç kapılar, ahşap merdiven",
                     "es": "Puerta de entrada, puertas interiores, escalera de madera"},
})

# ── Elektrik audit (tools/catalogue/audit_elektrik.py) ───────────────────
# Twelve new jobs. What lies in the garden or on a site, and what belongs to
# the PV system, get groups of their own; the electrician's hour opens the
# page, because it is what a caller asks for first.
def _audit_elektrik_sections() -> None:
    have = {k: jobs for k, _t, jobs in SECTIONS["elektrik"]}
    devices = ["elektrik.herdanschluss", "elektrik.geraete_zuleitung",
               "elektrik.infrarotheizung"]
    for key in devices:
        have["licht"].remove(key)
    have["licht"].append("elektrik.treppenhauslicht")
    have["dosen"].append("elektrik.wlan")
    have["nachruesten"] += ["elektrik.erdung", "elektrik.notstrom"]
    have["pruefen"].append("elektrik.notlicht_pruefung")
    have["pruefen"].remove("elektrik.pv_check")
    have["dosen"].remove("elektrik.balkonkraftwerk")
    rows = SECTIONS["elektrik"]
    at = [k for k, _t, _j in rows].index("licht")
    rows[at] = ("licht", "Licht und Melder", have["licht"])
    rows.insert(at + 1, ("geraete", "Geräte anschließen", [*devices, "elektrik.badluefter"]))
    rows.insert(0, ("klein", "Arbeit nach Stunden", ["elektrik.regie"]))
    at = [k for k, _t, _j in rows].index("leitungen") + 1
    rows.insert(at, ("aussen", "Garten und Baustelle", [
        "elektrik.erdkabel", "elektrik.gartenbeleuchtung", "elektrik.baustrom"]))
    at = [k for k, _t, _j in rows].index("sicherheit")
    rows.insert(at, ("pv", "Photovoltaik", [
        "elektrik.pv_anschluss", "elektrik.wechselrichter", "elektrik.balkonkraftwerk",
        "elektrik.pv_check"]))
    zones = {k: secs for k, _t, secs in ZONES["elektrik"]}
    zones["punkte"].insert(0, "klein")
    zones["punkte"].append("geraete")
    zones["anlage"].insert(zones["anlage"].index("leitungen") + 1, "aussen")
    zones["anlage"].insert(zones["anlage"].index("sicherheit"), "pv")


_audit_elektrik_sections()
SECTION_LABELS.update({
    "elektrik.licht": {"en": "Lights and detectors", "tr": "Işık ve dedektörler",
                       "es": "Luz y detectores"},
    "elektrik.geraete": {"en": "Connecting devices", "tr": "Cihaz bağlantıları",
                         "es": "Conectar aparatos"},
    "elektrik.klein": {"en": "Work by the hour", "tr": "Saatlik çalışma",
                       "es": "Trabajo por horas"},
    "elektrik.aussen": {"en": "Garden and building site", "tr": "Bahçe ve şantiye",
                        "es": "Jardín y obra"},
    "elektrik.pv": {"en": "Photovoltaics", "tr": "Fotovoltaik", "es": "Fotovoltaica"},
})
SECTION_SUBS.update({
    "elektrik.licht": {"de": "Leuchten, Spots, Rauchmelder, Smart Home",
                       "en": "Lights, spots, smoke detectors, smart home",
                       "tr": "Armatür, spot, duman dedektörü, akıllı ev",
                       "es": "Luminarias, focos, detectores de humo, domótica"},
    "elektrik.geraete": {"de": "Herd, Lüfter, Heizpaneel, eigene Zuleitung",
                         "en": "Cooker, fan, heating panel, own supply cable",
                         "tr": "Ocak, fan, ısıtma paneli, ayrı hat",
                         "es": "Cocina, extractor, panel calefactor, línea propia"},
    "elektrik.klein": {"de": "Reparatur, Mängel, kleine Umbauten",
                       "en": "Repairs, defects, small changes",
                       "tr": "Onarım, kusurlar, küçük değişiklikler",
                       "es": "Reparaciones, defectos, pequeños cambios"},
    "elektrik.aussen": {"de": "Erdkabel, Wegleuchten, Baustrom",
                        "en": "Underground cable, path lights, site power",
                        "tr": "Yeraltı kablosu, yol ışıkları, şantiye elektriği",
                        "es": "Cable enterrado, luces de camino, electricidad de obra"},
    "elektrik.pv": {"de": "Anschluss, Wechselrichter, Balkonkraftwerk",
                    "en": "Connection, inverter, balcony solar",
                    "tr": "Bağlantı, invertör, balkon güneş sistemi",
                    "es": "Conexión, inversor, kit solar de balcón"},
})

# ── Garten audit (tools/catalogue/audit_garten.py) ───────────────────────
# Eighteen new jobs. The gardener's hour opens the page, like the other
# trades' hourly jobs; planning gets a group of its own before building.
def _audit_garten_sections() -> None:
    rows = SECTIONS["garten"]
    season = ["garten.laub", "garten.winterfest", "garten.winterdienst"]
    add = {
        "pflege_flaechen": ["garten.rasen_duengen", "garten.wiese_maehen"],
        "baeume": ["garten.baumkontrolle"],
        "anlegen": ["garten.straeucher_pflanzen"],
        "wege": ["garten.platten_verlegen", "garten.randsteine", "garten.pflaster_reparatur"],
        "grenzen": ["garten.gartentor", "garten.zaun_reparatur", "garten.natursteinmauer"],
        "wasser": ["garten.bewaesserung_wartung", "garten.teich_pflege"],
        "raeumen": ["garten.strauch_roden", "garten.gelaende_modellieren"],
    }
    for i, (key, title, have) in enumerate(rows):
        # Leaves and snow share a season, not a lawn, and nine in one group
        # is more than a list should hold.
        rows[i] = (key, title, [k for k in [*have, *add.pop(key, [])] if k not in season])
    assert not add, f"Garten audit: unknown sections {sorted(add)}"
    rows.insert(1, ("saison", "Herbst und Winter", season))
    at = [k for k, _t, _j in rows].index("anlegen")
    rows.insert(at, ("planen", "Garten planen", ["garten.gartenplanung"]))
    rows.insert(0, ("klein", "Arbeit nach Stunden und Grabpflege", [
        "garten.stunde", "garten.grabpflege"]))
    zones = {k: secs for k, _t, secs in ZONES["garten"]}
    zones["pflege"].insert(0, "klein")
    zones["pflege"].insert(2, "saison")
    zones["projekt"].insert(zones["projekt"].index("anlegen"), "planen")


_audit_garten_sections()
SECTION_LABELS.update({
    "garten.klein": {"en": "Hourly work and grave care",
                     "tr": "Saatlik çalışma ve mezar bakımı",
                     "es": "Trabajo por horas y cuidado de tumbas"},
    "garten.saison": {"en": "Autumn and winter", "tr": "Sonbahar ve kış",
                      "es": "Otoño e invierno"},
    "garten.planen": {"en": "Garden planning", "tr": "Bahçe planlama",
                      "es": "Planificar el jardín"},
})
SECTION_SUBS.update({
    "garten.klein": {"de": "Jäten, aufräumen, Grab bepflanzen",
                     "en": "Weeding, tidying, planting a grave",
                     "tr": "Ot temizliği, toplama, mezar çiçeklendirme",
                     "es": "Desherbar, ordenar, plantar una tumba"},
    "garten.saison": {"de": "Laub, winterfest machen, Winterdienst",
                      "en": "Leaves, winter preparation, snow clearing",
                      "tr": "Yaprak, kışa hazırlık, kar temizliği",
                      "es": "Hojas, preparar para el invierno, retirar nieve"},
    "garten.planen": {"de": "Entwurf, 3D-Ansicht, Pflanzplan",
                      "en": "Draft, 3D view, planting plan",
                      "tr": "Taslak, 3D görünüm, bitki planı",
                      "es": "Boceto, vista 3D, plan de plantación"},
})

# ── Sanitär audit (tools/catalogue/audit_sanitaer.py) ────────────────────
# Seventeen new jobs. The plumber's hour opens the page; gas, the house water
# supply, toilets, water damage and the pipes get groups of their own, so that
# none grows past seven (tests/test_sections.py).
def _audit_sanitaer_sections() -> None:
    rows = SECTIONS["sanitaer"]
    add = {
        "verstopfung": ["sanitaer.kanalreinigung"],
        "anschliessen": ["sanitaer.geraet_anschliessen", "sanitaer.wandpaneele"],
        "waerme": ["sanitaer.gas_durchlauferhitzer"],
    }
    moved = {"sanitaer.leckortung", "sanitaer.wc_tauschen", "sanitaer.steigleitung"}
    for key, _title, have in rows:
        have[:] = [j for j in have if j not in moved]
        have.extend(add.pop(key, []))
    assert not add, f"Sanitär audit: unknown sections {sorted(add)}"

    def after(key: str) -> int:
        return [k for k, _t, _j in rows].index(key) + 1

    rows.insert(after("leck"), ("wasserschaden", "Leck suchen und trocknen", [
        "sanitaer.leckortung", "sanitaer.trocknung"]))
    rows.insert(after("geraet"), ("wc", "WC und Spülkasten", [
        "sanitaer.wc_tauschen", "sanitaer.aufputz_spuelkasten", "sanitaer.dusch_wc"]))
    rows.insert(after("bad"), ("leitungen", "Leitungen und Anschlüsse", [
        "sanitaer.steigleitung", "sanitaer.fallstrang", "sanitaer.rohinstallation",
        "sanitaer.anschluss_versetzen"]))
    at = after("haustechnik")
    rows[at:at] = [
        ("wasser", "Wasserzähler, Filter und Außenhahn", [
            "sanitaer.druckminderer", "sanitaer.wasserfilter_wartung", "sanitaer.wasserzaehler",
            "sanitaer.aussenhahn"]),
        ("gas", "Gas", ["sanitaer.gaspruefung", "sanitaer.gasherd"])]
    rows.insert(0, ("stunde", "Arbeit nach Stunden", ["sanitaer.regie"]))
    zones = {k: secs for k, _t, secs in ZONES["sanitaer"]}
    zones["stoerung"][:] = ["stunde", *zones["stoerung"], "wasserschaden"]
    for key, new in (("geraet", ["wc"]), ("haustechnik", ["wasser", "gas"]),
                     ("bad", ["leitungen"])):
        i = zones["geplant"].index(key) + 1
        zones["geplant"][i:i] = new


_audit_sanitaer_sections()
SECTION_LABELS.update({
    "sanitaer.stunde": {"en": "Hourly work", "tr": "Saatlik çalışma", "es": "Trabajo por horas"},
    "sanitaer.wasser": {"en": "Water meter, filter and outside tap",
                        "tr": "Su sayacı, filtre ve dış musluk",
                        "es": "Contador de agua, filtro y grifo exterior"},
    "sanitaer.gas": {"en": "Gas", "tr": "Gaz", "es": "Gas"},
    "sanitaer.wasserschaden": {"en": "Find a leak and dry out",
                               "tr": "Kaçak bulma ve kurutma",
                               "es": "Buscar fugas y secar"},
    "sanitaer.wc": {"en": "Toilet and cistern", "tr": "Klozet ve rezervuar",
                    "es": "Inodoro y cisterna"},
    "sanitaer.leitungen": {"en": "Pipes and connections", "tr": "Borular ve bağlantılar",
                           "es": "Tuberías y conexiones"},
    "sanitaer.anschliessen": {"en": "Sink, appliances and shower",
                              "tr": "Evye, cihazlar ve duş",
                              "es": "Fregadero, aparatos y ducha"},
})
SECTION_SUBS.update({
    "sanitaer.stunde": {"de": "Kleine Arbeiten und Fehlersuche",
                        "en": "Small jobs and fault finding",
                        "tr": "Küçük işler ve arıza arama",
                        "es": "Trabajos pequeños y búsqueda de averías"},
    "sanitaer.wasser": {"de": "Druckminderer, Filter, Zähler, Gartenwasser",
                        "en": "Pressure reducer, filter, meter, garden water",
                        "tr": "Basınç düşürücü, filtre, sayaç, bahçe suyu",
                        "es": "Reductor de presión, filtro, contador, agua del jardín"},
    "sanitaer.wasserschaden": {"de": "Ortung, Trocknung nach Wasserschaden",
                               "en": "Leak detection, drying after water damage",
                               "tr": "Kaçak tespiti, su hasarından sonra kurutma",
                               "es": "Localización, secado tras daños por agua"},
    "sanitaer.wc": {"de": "WC tauschen, Spülkasten, Dusch-WC",
                    "en": "Replace a toilet, cistern, shower toilet",
                    "tr": "Klozet değişimi, rezervuar, duşlu klozet",
                    "es": "Cambiar inodoro, cisterna, inodoro con ducha"},
    "sanitaer.leitungen": {"de": "Steigleitung, Fallstrang, Rohinstallation",
                           "en": "Riser, soil stack, first fix",
                           "tr": "Kolon hattı, pis su kolonu, kaba tesisat",
                           "es": "Montante, bajante, preinstalación"},
    "sanitaer.gas": {"de": "Anlage prüfen, Herd anschließen",
                     "en": "Check the system, connect a cooker",
                     "tr": "Tesisatı kontrol et, ocak bağla",
                     "es": "Revisar la instalación, conectar la cocina"},
    "sanitaer.anschliessen": {"de": "Küchenspüle, Waschmaschine, Bidet, Dusche",
                              "en": "Kitchen sink, washing machine, bidet, shower",
                              "tr": "Mutfak evyesi, çamaşır makinesi, bide, duş",
                              "es": "Fregadero, lavadora, bidé, ducha"},
})

# ── Dach audit (tools/catalogue/audit_dach.py) ───────────────────────────
def _audit_dach_sections() -> None:
    dach = SECTIONS["dach"]
    by_key = {k: jobs for k, _t, jobs in dach}
    by_key["flaeche"][:] = ["dach.ziegel_umdecken", "dach.blechdach", "dach.flachdach",
                            "dach.dachstuhl", "dach.begruenung"]
    by_key["anschluesse"] += ["dach.kamin_verblechen", "dach.verblechung", "dach.windbrett"]
    by_key["aufbauten"].append("dach.pv_ab_auf")
    titles = {"anschluesse": "Dachrinne und Bleche",
              "aufbauten": "Gaube, Schneefang, Photovoltaik"}
    dach[:] = [(k, titles.get(k, t), jobs) for k, t, jobs in dach]
    dach.insert(0, ("reparatur", "Reparatur und Notdienst", [
        "dach.reparatur", "dach.flachdach_reparatur", "dach.rinne_reparatur",
        "dach.notabdeckung"]))
    SECTIONS["geruest"] = [
        ("stellen", "Gerüst stellen", [
            "geruest.standard", "geruest.dachfang", "geruest.klein", "geruest.raum",
            "geruest.schutzdach"]),
        ("aendern", "Verlängern und umbauen", ["geruest.verlaengerung", "geruest.umbau"]),
        ("miete", "Vermieten", ["geruest.fahrgeruest"])]
    SECTIONS["metallbau"] = [
        ("reparatur", "Reparatur", ["metallbau.reparatur"]),
        ("tor", "Tor und Zaun", ["metallbau.tor", "metallbau.torantrieb", "metallbau.zaun"]),
        ("gelaender", "Geländer und Gitter", [
            "metallbau.gelaender", "metallbau.handlauf", "metallbau.glasgelaender",
            "metallbau.franz_balkon", "metallbau.fenstergitter"]),
        ("bau", "Treppe, Balkon, Stahlbau", [
            "metallbau.stahltreppe", "metallbau.balkon", "metallbau.stahltraeger",
            "metallbau.vordach"])]


_audit_dach_sections()
SECTION_LABELS.update({
    "dach.reparatur": {"en": "Repairs and emergencies", "tr": "Onarım ve acil servis",
                       "es": "Reparaciones y urgencias"},
    "dach.anschluesse": {"en": "Gutters and flashing", "tr": "Yağmur oluğu ve saclar",
                         "es": "Canalones y remates de chapa"},
    "dach.aufbauten": {"en": "Dormer, snow guards, solar panels",
                       "tr": "Çatı penceresi, kar tutucu, güneş paneli",
                       "es": "Buhardilla, paranieves, placas solares"},
    "geruest.stellen": {"en": "Put up scaffolding", "tr": "İskele kur", "es": "Montar andamios"},
    "geruest.aendern": {"en": "Extend and alter", "tr": "Uzat ve değiştir",
                        "es": "Prolongar y modificar"},
    "geruest.miete": {"en": "Hire out", "tr": "Kiraya ver", "es": "Alquilar"},
    "metallbau.reparatur": {"en": "Repairs", "tr": "Onarım", "es": "Reparaciones"},
    "metallbau.tor": {"en": "Gate and fence", "tr": "Kapı ve çit", "es": "Puerta y valla"},
    "metallbau.gelaender": {"en": "Railings and grilles", "tr": "Korkuluk ve parmaklık",
                            "es": "Barandillas y rejas"},
    "metallbau.bau": {"en": "Stairs, balcony, structural steel",
                      "tr": "Merdiven, balkon, çelik yapı",
                      "es": "Escalera, balcón, estructura de acero"},
})
SECTION_SUBS.update({
    "dach.reparatur": {"de": "Ziegel, Flachdach, Rinne, Sturmschaden",
                       "en": "Tiles, flat roof, gutter, storm damage",
                       "tr": "Kiremit, düz çatı, oluk, fırtına hasarı",
                       "es": "Tejas, cubierta plana, canalón, daños de tormenta"},
    "dach.anschluesse": {"de": "Rinne, Kamin, Mauer, Windbrett",
                         "en": "Gutter, chimney, wall, bargeboard",
                         "tr": "Oluk, baca, duvar, rüzgâr tahtası",
                         "es": "Canalón, chimenea, muro, tabla de alero"},
    "geruest.stellen": {"de": "Fassade, Dach, Kamin, Innenraum, Gehweg",
                        "en": "Facade, roof, chimney, indoors, pavement",
                        "tr": "Cephe, çatı, baca, iç mekân, kaldırım",
                        "es": "Fachada, tejado, chimenea, interior, acera"},
    "geruest.aendern": {"de": "Ein Gerüst, das schon steht",
                        "en": "Scaffolding that is already up",
                        "tr": "Kurulu duran iskele", "es": "Un andamio ya montado"},
    "geruest.miete": {"de": "Rollgerüst je Woche", "en": "Mobile tower by the week",
                      "tr": "Haftalık tekerlekli iskele", "es": "Andamio móvil por semana"},
    "metallbau.reparatur": {"de": "Tor, Tür, Geländer, Schweißen",
                            "en": "Gate, door, railing, welding",
                            "tr": "Kapı, korkuluk, kaynak",
                            "es": "Portón, puerta, barandilla, soldadura"},
    "metallbau.tor": {"de": "Tor, Antrieb, Zaun", "en": "Gate, drive, fence",
                      "tr": "Kapı, motor, çit", "es": "Puerta, motor, valla"},
    "metallbau.gelaender": {"de": "Balkon, Stiege, Fenster", "en": "Balcony, stairs, windows",
                            "tr": "Balkon, merdiven, pencere", "es": "Balcón, escalera, ventanas"},
    "metallbau.bau": {"de": "Mit Aufmaß vor Ort", "en": "With measuring on site",
                      "tr": "Yerinde ölçüm ile", "es": "Con medición en obra"},
})
# ── end Dach audit ──

# ── Bau audit (tools/catalogue/audit_bau.py) ─────────────────────────────
# Trockenbau and Maurer get hourly work, repairs and garden walls; Abriss was
# one flat list and is grouped for the first time.
def _audit_bau_sections() -> None:
    rows = SECTIONS["trockenbau"]
    by_key = {k: jobs for k, _t, jobs in rows}
    by_key["wand"] += ["trockenbau.brandschutzwand", "trockenbau.rohrverkleidung"]
    by_key["decke"].append("trockenbau.rasterdecke")
    at = [k for k, _t, _j in rows].index("decke") + 1
    rows.insert(at, ("boden", "Boden", ["trockenbau.trockenestrich"]))
    rows.insert(0, ("reparatur", "Reparatur und Stundenarbeit", [
        "trockenbau.reparatur", "trockenbau.regie"]))

    rows = SECTIONS["maurer"]
    by_key = {k: jobs for k, _t, jobs in rows}
    by_key["wand"][:] = ["maurer.durchbruch", "barrierefrei.tuerverbreiterung",
                         "maurer.oeffnung_zumauern", "maurer.wand_mauern",
                         "maurer.aussenwand_mauern"]
    by_key["beton"][:] = ["beton.kernbohrung", "maurer.beton_saegen", "beton.bodenplatte",
                          "maurer.streifenfundament", "maurer.punktfundament"]
    titles = {"beton": "Beton und Fundament"}
    rows[:] = [(k, titles.get(k, t), jobs) for k, t, jobs in rows]
    at = [k for k, _t, _j in rows].index("beton") + 1
    rows.insert(at, ("fassade", "Putz, Fassade und Gartenmauer", [
        "putz.fassade_verputzen", "maurer.fassade_verfugen", "maurer.gartenmauer"]))
    rows.insert(0, ("reparatur", "Reparatur und Stundenarbeit", [
        "maurer.putz_ausbessern", "maurer.riss_sanieren", "maurer.regie"]))

    SECTIONS["abriss"] = [
        ("innen", "Innen abbrechen", [
            "abriss.nichttragende_wand", "abriss.decke", "abriss.putz", "abriss.estrich",
            "abriss.bad", "abriss.entkernung"]),
        ("aussen", "Außen und Gebäude", [
            "abriss.betonplatte", "abriss.gartenmauer", "abriss.gebaeude", "abriss.haus"]),
        ("asbest", "Asbest", ["asbest.sanierung_boden", "abriss.faserzement"])]


_audit_bau_sections()
SECTION_LABELS.update({
    "trockenbau.reparatur": {"en": "Repairs and hourly work", "tr": "Onarım ve saatlik iş",
                             "es": "Reparaciones y trabajo por horas"},
    "trockenbau.boden": {"en": "Floor", "tr": "Zemin", "es": "Suelo"},
    "maurer.reparatur": {"en": "Repairs and hourly work", "tr": "Onarım ve saatlik iş",
                         "es": "Reparaciones y trabajo por horas"},
    "maurer.beton": {"en": "Concrete and foundations", "tr": "Beton ve temel",
                     "es": "Hormigón y cimientos"},
    "maurer.fassade": {"en": "Render, facade and garden wall",
                       "tr": "Sıva, cephe ve bahçe duvarı",
                       "es": "Revoco, fachada y muro de jardín"},
    "abriss.innen": {"en": "Indoor demolition", "tr": "İç mekân söküm",
                     "es": "Demolición interior"},
    "abriss.aussen": {"en": "Outdoors and buildings", "tr": "Dış mekân ve binalar",
                      "es": "Exterior y edificios"},
    "abriss.asbest": {"en": "Asbestos", "tr": "Asbest", "es": "Amianto"},
})
SECTION_SUBS.update({
    "trockenbau.reparatur": {"de": "Löcher, Wasserschaden, kleine Arbeiten",
                             "en": "Holes, water damage, small jobs",
                             "tr": "Delikler, su hasarı, küçük işler",
                             "es": "Agujeros, daños por agua, trabajos pequeños"},
    "trockenbau.boden": {"de": "Trockenestrich", "en": "Dry screed", "tr": "Kuru şap",
                         "es": "Solado seco"},
    "maurer.reparatur": {"de": "Putz, Schlitze, Mauerrisse", "en": "Plaster, chases, wall cracks",
                         "tr": "Sıva, kanallar, duvar çatlakları",
                         "es": "Enlucido, rozas, grietas"},
    "maurer.beton": {"de": "Bohren, sägen, betonieren", "en": "Drill, saw, pour",
                     "tr": "Delme, kesme, beton dökme",
                     "es": "Perforar, cortar, hormigonar"},
    "maurer.fassade": {"de": "Verputzen, verfugen, mauern", "en": "Render, repoint, build",
                       "tr": "Sıva, derz, örme", "es": "Enfoscar, rejuntar, levantar"},
    "abriss.innen": {"de": "Wand, Decke, Putz, Estrich, Bad", "en": "Wall, ceiling, plaster, screed, bathroom",
                     "tr": "Duvar, tavan, sıva, şap, banyo",
                     "es": "Pared, techo, enlucido, solado, baño"},
    "abriss.aussen": {"de": "Beton, Mauer, Garage, Haus", "en": "Concrete, wall, garage, house",
                      "tr": "Beton, duvar, garaj, ev", "es": "Hormigón, muro, garaje, casa"},
    "abriss.asbest": {"de": "Nur mit Fachbetrieb", "en": "Licensed firms only",
                      "tr": "Sadece yetkili firma", "es": "Solo empresa autorizada"},
})
# ── end Bau audit ──

# ── Holz audit (tools/catalogue/audit_holz.py) ───────────────────────────
# Windows get repairs and inside shading; Tischler, Küche and Polster were too
# short to group before.
def _audit_holz_sections() -> None:
    SECTIONS["fenster"] = [
        ("reparatur", "Reparatur und Wartung", [
            "fenster.reparatur", "fenster.wartung", "fenster.sonnenschutz_reparatur",
            "fenster.kastenfenster_sanieren", "garagentor.service"]),
        ("tauschen", "Fenster und Türen tauschen", [
            "fenster.tausch", "fenster.balkontuer_tauschen", "fenster.hebeschiebetuer"]),
        ("glas", "Glas", [
            "glaser.notverglasung", "glaser.scheibe", "glaser.duschwand",
            "glaser.spiegel_nach_mass"]),
        ("beschattung", "Rollladen und Beschattung", [
            "fenster.rolladen", "fenster.rollladen_motorisieren", "fenster.raffstore",
            "fenster.markise", "fenster.markise_bespannen", "fenster.innensonnenschutz",
            "fenster.insektenschutz"]),
        ("tueren", "Haustür und Garagentor", [
            "haustuer.tausch", "garagentor.tausch", "fenster.sicherheitstuer"])]
    SECTIONS["tischler"] = [
        ("reparatur", "Reparieren und auffrischen", [
            "tischler.moebel_reparatur", "tischler.massivholz_aufarbeiten",
            "tischler.innentuer_richten"]),
        ("tueren", "Türen innen", [
            "tischler.innentuer", "tischler.tuerblatt_tauschen", "tischler.schiebetuer_innen"]),
        ("moebel", "Möbel nach Maß", [
            "tischler.einbauschrank", "tischler.moebel_nach_mass", "tischler.kueche_nach_mass"]),
        ("treppe", "Treppe und Fensterbank", [
            "tischler.stufen_belegen", "tischler.holztreppe_neu", "tischler.fensterbank_holz"])]
    # The other Küche jobs are in Montage (audit_holz.TO_MONTAGE).
    SECTIONS["kueche"] = [("erneuern", "Küche erneuern", ["kueche.auffrischen"])]
    SECTIONS["polster"] = [
        ("beziehen", "Neu beziehen", ["polster.sofa", "polster.sessel", "polster.stuhl"]),
        ("reparatur", "Reparieren und auffrischen", [
            "polster.reparatur", "polster.auffrischen"]),
        ("naehen", "Nach Maß nähen", ["polster.kissen", "polster.vorhaenge"])]


_audit_holz_sections()
SECTION_LABELS.update({
    "fenster.reparatur": {"en": "Repairs and servicing", "tr": "Onarım ve bakım",
                          "es": "Reparación y mantenimiento"},
    "fenster.tauschen": {"en": "Replacing windows and doors", "tr": "Pencere ve kapı değişimi",
                         "es": "Cambiar ventanas y puertas"},
    "fenster.glas": {"en": "Glass", "tr": "Cam", "es": "Vidrio"},
    "tischler.reparatur": {"en": "Repair and refresh", "tr": "Onarım ve yenileme",
                           "es": "Reparar y renovar"},
    "tischler.tueren": {"en": "Interior doors", "tr": "İç kapılar", "es": "Puertas interiores"},
    "tischler.moebel": {"en": "Made-to-measure furniture", "tr": "Ölçüye göre mobilya",
                        "es": "Muebles a medida"},
    "tischler.treppe": {"en": "Stairs and window sills", "tr": "Merdiven ve pencere denizliği",
                        "es": "Escaleras y repisas de ventana"},
    "kueche.erneuern": {"en": "Renewing the kitchen", "tr": "Mutfağı yenileme",
                        "es": "Renovar la cocina"},
    "polster.beziehen": {"en": "Re-covering", "tr": "Yeniden kaplama", "es": "Retapizar"},
    "polster.reparatur": {"en": "Repair and refresh", "tr": "Onarım ve yenileme",
                          "es": "Reparar y renovar"},
    "polster.naehen": {"en": "Sewn to measure", "tr": "Ölçüye göre dikim",
                       "es": "Costura a medida"},
})
SECTION_SUBS.update({
    "fenster.reparatur": {"de": "Einstellen, Beschlag, Rollladen, Kastenfenster",
                          "en": "Adjusting, hardware, shutters, box windows",
                          "tr": "Ayar, donanım, panjur, çift kasalı pencere",
                          "es": "Ajuste, herrajes, persianas, ventanas dobles"},
    "fenster.tauschen": {"de": "Fenster, Balkontür, Hebeschiebetür",
                         "en": "Windows, balcony doors, lift-and-slide doors",
                         "tr": "Pencere, balkon kapısı, kaldır-sür kapı",
                         "es": "Ventanas, puertas de balcón, correderas elevables"},
    "fenster.glas": {"de": "Scheibe, Dusche, Spiegel", "en": "Pane, shower, mirror",
                     "tr": "Cam, duş, ayna", "es": "Cristal, ducha, espejo"},
    "tischler.reparatur": {"de": "Möbel, Tischplatte, Innentür",
                           "en": "Furniture, table top, interior door",
                           "tr": "Mobilya, masa tablası, iç kapı",
                           "es": "Muebles, tablero, puerta interior"},
    "tischler.tueren": {"de": "Neue Tür, Türblatt, Schiebetür",
                        "en": "New door, door leaf, sliding door",
                        "tr": "Yeni kapı, kapı kanadı, sürgülü kapı",
                        "es": "Puerta nueva, hoja, corredera"},
    "tischler.moebel": {"de": "Schrank, Kommode, Küche", "en": "Wardrobe, chest, kitchen",
                        "tr": "Dolap, komodin, mutfak", "es": "Armario, cómoda, cocina"},
    "tischler.treppe": {"de": "Neu bauen oder belegen", "en": "Build new or clad",
                        "tr": "Yeni yapım veya kaplama", "es": "Construir o revestir"},
    "kueche.erneuern": {"de": "Fronten, Griffe, Arbeitsplatte",
                        "en": "Fronts, handles, worktop",
                        "tr": "Kapaklar, kulplar, tezgâh",
                        "es": "Frentes, tiradores, encimera"},
    "polster.beziehen": {"de": "Sofa, Sessel, Stühle", "en": "Sofa, armchair, chairs",
                         "tr": "Kanepe, koltuk, sandalye", "es": "Sofá, sillón, sillas"},
    "polster.reparatur": {"de": "Naht, Federn, Schaumstoff", "en": "Seam, springs, foam",
                          "tr": "Dikiş, yay, sünger", "es": "Costura, muelles, espuma"},
    "polster.naehen": {"de": "Kissen und Vorhänge", "en": "Cushions and curtains",
                       "tr": "Minder ve perde", "es": "Cojines y cortinas"},
})
# ── end Holz audit ──

# ── Fliesen/Boden audit (tools/catalogue/audit_fliesenboden.py) ──────────
def _audit_fliesenboden_sections() -> None:
    fl = {k: jobs for k, _, jobs in SECTIONS["fliesen"]}
    fl["sonder"].insert(0, "fliesen.dusche_bodengleich")
    fl["reparatur"] += ["fliesen.stein_schleifen", "fliesen.regie"]
    bo = {k: jobs for k, _, jobs in SECTIONS["boden"]}
    bo["untergrund"] += ["estrich.trocken", "estrich.sanieren", "boden.belegreife"]
    bo["verlegen"].remove("boden.sockelleisten")
    bo["verlegen"] += ["boden.kork", "boden.steinteppich"]
    bo["aufarbeiten"].remove("boden.treppe_renovieren")
    bo["aufarbeiten"] += ["boden.parkett_reparieren", "boden.regie"]
    rows = SECTIONS["boden"]
    at = [k for k, _t, _j in rows].index("aufarbeiten")
    rows.insert(at, ("treppen", "Treppen, Leisten und Türen", [
        "boden.treppe_teppich", "boden.treppe_renovieren", "boden.sockelleisten",
        "boden.tueren_kuerzen"]))


_audit_fliesenboden_sections()
SECTION_LABELS["boden.treppen"] = {
    "en": "Stairs, skirting and doors", "tr": "Merdiven, süpürgelik ve kapılar",
    "es": "Escaleras, rodapiés y puertas"}
SECTION_SUBS["boden.treppen"] = {
    "de": "Was zum Boden dazugehört", "en": "What goes with the floor",
    "tr": "Zeminle birlikte yapılanlar", "es": "Lo que acompaña al suelo"}
# ── end Fliesen/Boden audit ──

# ── Montage audit (tools/catalogue/audit_montage.py) ─────────────────────
def _audit_montage_sections() -> None:
    by_key = {k: jobs for k, _, jobs in SECTIONS["montage"]}
    by_key["moebel"] += ["montage.bilder_spiegel", "montage.badmoebel", "montage.hausgeraet"]
    by_key["tueren"] += ["montage.tuer_reparatur"]
    by_key["fenster"] += ["montage.plissee_rollo"]
    # Kitchens are three sections: fit one, renew parts of one, repair one.
    by_key["moebel"].remove("montage.kueche")
    by_key["kueche"] += ["kueche.arbeitsplatte_stein", "kueche.rueckwand"]
    at = [k for k, _, _ in SECTIONS["montage"]].index("kueche")
    SECTIONS["montage"].insert(at, ("kueche_neu", "Küche montieren und planen", [
        "montage.kueche", "kueche.planung", "montage.kueche_abbau", "kueche.uebersiedeln"]))
    SECTIONS["montage"].insert(at + 2, ("kueche_rep", "Küche reparieren", [
        "kueche.reparatur", "kueche.geraet_tauschen", "kueche.spuele_tauschen"]))
    at = [k for k, _, _ in SECTIONS["montage"]].index("aussen") + 1
    SECTIONS["montage"].insert(at, ("garten", "Garten und Balkon", [
        "montage.gartenbausatz", "montage.garten_klein", "montage.balkonkraftwerk"]))
    SECTIONS["umzug"] = [
        ("umzug", "Umziehen", ["umzug.wohnung", "umzug.team_stunde", "umzug.buero",
                               "umzug.helfer_kleintransport"]),
        ("einzeln", "Einzelne Stücke", [
            "umzug.einzeltransport", "umzug.klavier", "umzug.moebel_ab_aufbau", "umzug.kueche"]),
        ("dazu", "Rund um den Umzug", [
            "umzug.einpackservice", "umzug.halteverbot", "umzug.moebellift",
            "umzug.einlagerung"]),
        ("raeumen", "Räumen", ["umzug.entruempelung"])]


_audit_montage_sections()
SECTION_LABELS.update({
    "montage.kueche_neu": {"en": "Fit and plan a kitchen", "tr": "Mutfak montajı ve planlama",
                           "es": "Montar y planificar la cocina"},
    "montage.kueche_rep": {"en": "Repair a kitchen", "tr": "Mutfak onarımı",
                           "es": "Reparar la cocina"},
    "montage.garten": {"en": "Garden and balcony", "tr": "Bahçe ve balkon",
                       "es": "Jardín y balcón"},
    "umzug.umzug": {"en": "Moving", "tr": "Taşınma", "es": "Mudanza"},
    "umzug.einzeln": {"en": "Single pieces", "tr": "Tek parçalar", "es": "Piezas sueltas"},
    "umzug.dazu": {"en": "Around the move", "tr": "Taşınmanın yanında",
                   "es": "En torno a la mudanza"},
    "umzug.raeumen": {"en": "Clearing", "tr": "Boşaltma", "es": "Vaciado"},
})
SECTION_SUBS.update({
    "montage.kueche_neu": {"de": "Aufmaß, Einbau, Abbau, Übersiedlung",
                           "en": "Measuring, fitting, taking out, moving",
                           "tr": "Ölçü, montaj, söküm, taşıma",
                           "es": "Medición, montaje, desmontaje, traslado"},
    "montage.kueche_rep": {"de": "Scharniere, Geräte, Spüle", "en": "Hinges, appliances, sink",
                           "tr": "Menteşe, cihaz, evye", "es": "Bisagras, aparatos, fregadero"},
    "montage.garten": {"de": "Gartenhaus, Grill, Balkonkraftwerk",
                       "en": "Shed, barbecue, balcony solar unit",
                       "tr": "Bahçe evi, mangal, balkon güneş paneli",
                       "es": "Caseta, barbacoa, kit solar"},
    "umzug.umzug": {"de": "Wohnung, Büro, Team nach Stunden",
                    "en": "Home, office, team by the hour",
                    "tr": "Ev, ofis, saat başı ekip", "es": "Vivienda, oficina, equipo por horas"},
    "umzug.einzeln": {"de": "Möbel, Klavier, Küche", "en": "Furniture, piano, kitchen",
                      "tr": "Mobilya, piyano, mutfak", "es": "Muebles, piano, cocina"},
    "umzug.dazu": {"de": "Einpacken, Halteverbot, Möbellift, Lager",
                   "en": "Packing, no-parking zone, furniture lift, storage",
                   "tr": "Paketleme, park yasağı, mobilya asansörü, depo",
                   "es": "Embalaje, zona reservada, montamuebles, almacén"},
    "umzug.raeumen": {"de": "Wohnung, Keller, Dachboden", "en": "Home, cellar, attic",
                      "tr": "Ev, bodrum, çatı katı", "es": "Vivienda, sótano, desván"},
})
# ── end Montage audit ──

# ── Heizung audit (tools/catalogue/audit_heizung.py) ─────────────────────
# Heating gets "check and clean" and "stove and chimney" of their own; solar
# and the chimney sweep were one flat list and are grouped for the first time.
def _audit_heizung_sections() -> None:
    rows = SECTIONS["heizung"]
    by_key = {k: jobs for k, _t, jobs in rows}
    ofen = ["heizung.kaminofen", "heizung.kamin_sanieren"]
    by_key["erzeugen"][:] = [j for j in by_key["erzeugen"] if j not in ofen]
    by_key["stoerung"] += ["heizung.pumpe", "heizung.heizungswasser"]
    by_key["erzeugen"] += ["heizung.kessel_tausch", "heizung.fernwaerme"]
    by_key["abgeben"] += ["heizung.heizkoerper_umbau", "heizung.fbh_spuelen",
                          "heizung.einzelraum"]
    at = [k for k, _t, _j in rows].index("erzeugen")
    rows.insert(at + 1, ("ofen", "Kaminofen und Kamin", [
        "heizung.kaminofen", "heizung.edelstahlkamin", "heizung.kamin_sanieren"]))
    rows.insert(at, ("pruefen", "Prüfen und reinigen", [
        "heizung.abgasmessung", "heizung.gaspruefung", "heizung.ofen_reinigen",
        "heizung.solarthermie_wartung", "heizung.lueftung_reinigen"]))
    SECTIONS["solar"] = [
        ("stoerung", "Störung und Service", [
            "solar.pv_stoerung", "solar.anlagencheck", "solar.pv_reinigung",
            "solar.wechselrichter"]),
        ("anlage", "Neue Anlage und Umbau", [
            "solar.pv_dach", "solar.pv_flachdach", "solar.pv_umbau"]),
        ("speicher", "Speicher und Notstrom", [
            "solar.speicher_nachruesten", "solar.notstrom"])]
    SECTIONS["rauchfangkehrer"] = [
        ("stoerung", "Störung", ["rauchfangkehrer.stoerung"]),
        ("kehren", "Kehren und reinigen", [
            "dach.kaminkehren", "rauchfangkehrer.kehrung_tarif", "rauchfangkehrer.ofen_reinigen",
            "rauchfangkehrer.kessel_reinigen", "rauchfangkehrer.ausschlagen",
            "rauchfangkehrer.lueftung_reinigen"]),
        ("pruefen", "Prüfen und abnehmen", [
            "rauchfangkehrer.abnahme", "rauchfangkehrer.abgasmessung", "rauchfangkehrer.kamera",
            "rauchfangkehrer.feuerstaettenschau", "rauchfangkehrer.stilllegen"])]


_audit_heizung_sections()
SECTION_LABELS.update({
    "heizung.pruefen": {"en": "Check and clean", "tr": "Kontrol ve temizlik",
                        "es": "Revisar y limpiar"},
    "heizung.ofen": {"en": "Stove and chimney", "tr": "Soba ve baca",
                     "es": "Estufa y chimenea"},
    "solar.stoerung": {"en": "Faults and servicing", "tr": "Arıza ve servis",
                       "es": "Averías y servicio"},
    "solar.anlage": {"en": "New system and changes", "tr": "Yeni sistem ve değişiklik",
                     "es": "Instalación nueva y cambios"},
    "solar.speicher": {"en": "Battery and backup power", "tr": "Batarya ve yedek güç",
                       "es": "Batería y respaldo"},
    "rauchfangkehrer.stoerung": {"en": "Faults", "tr": "Arıza", "es": "Averías"},
    "rauchfangkehrer.kehren": {"en": "Sweep and clean", "tr": "Baca ve cihaz temizliği",
                               "es": "Deshollinar y limpiar"},
    "rauchfangkehrer.pruefen": {"en": "Check and approve", "tr": "Kontrol ve kabul",
                                "es": "Revisar y certificar"},
})
SECTION_SUBS.update({
    "heizung.pruefen": {"de": "Abgas, Gas, Ofen, Solaranlage, Lüftung",
                        "en": "Flue gas, gas, stove, solar heating, ventilation",
                        "tr": "Baca gazı, gaz, soba, güneş enerjisi, havalandırma",
                        "es": "Gases, gas, estufa, solar térmica, ventilación"},
    "heizung.ofen": {"de": "Ofen anschließen, Kamin bauen oder sanieren",
                     "en": "Connect a stove, build or repair a chimney",
                     "tr": "Soba bağla, baca yap veya onar",
                     "es": "Conectar una estufa, construir o reparar una chimenea"},
    "solar.stoerung": {"de": "Fehler, Prüfung, Reinigung, Wechselrichter",
                       "en": "Faults, inspection, cleaning, inverter",
                       "tr": "Arıza, kontrol, temizlik, invertör",
                       "es": "Averías, revisión, limpieza, inversor"},
    "solar.anlage": {"de": "Schrägdach, Flachdach, Abbau und Wiederaufbau",
                     "en": "Pitched roof, flat roof, removal and refitting",
                     "tr": "Eğimli çatı, düz çatı, söküm ve yeniden montaj",
                     "es": "Tejado inclinado, cubierta plana, desmontaje y montaje"},
    "solar.speicher": {"de": "Stromspeicher, Umschaltung bei Stromausfall",
                       "en": "Battery, switching over in a power cut",
                       "tr": "Batarya, elektrik kesintisinde geçiş",
                       "es": "Batería, conmutación en caso de apagón"},
    "rauchfangkehrer.stoerung": {"de": "Rauch im Raum, Kamin verstopft",
                                 "en": "Smoke in the room, blocked chimney",
                                 "tr": "Odada duman, tıkalı baca",
                                 "es": "Humo en la habitación, chimenea obstruida"},
    "rauchfangkehrer.kehren": {"de": "Kamin, Ofen, Kessel, Lüftung",
                               "en": "Chimney, stove, boiler, ventilation",
                               "tr": "Baca, soba, kazan, havalandırma",
                               "es": "Chimenea, estufa, caldera, ventilación"},
    "rauchfangkehrer.pruefen": {"de": "Abnahme, Messung, Kamera, Stilllegung",
                                "en": "Approval, measurement, camera, taking out of use",
                                "tr": "Kabul, ölçüm, kamera, devre dışı bırakma",
                                "es": "Certificación, medición, cámara, puesta fuera de uso"},
})
# ── end Heizung audit ──

# ── Wave E P14-data-service ─────────────────────────────────────────────
# Four new Reinigung templates would put nine in "Innen". The textiles and
# the pests get their own groups inside the same zone; the Hausmeister
# contract sits with the staircase it usually comes with.
SECTIONS["reinigung"] = [
    ("innen", "Wohnung und Innenräume", [
        "reinigung.grundreinigung", "reinigung.haushalt_regelmaessig",
        "reinigung.ferienwohnung", "reinigung.hartboden_grund",
        "reinigung.bauendreinigung",
    ]),
    ("betrieb", "Büro, Praxis und Gastronomie", [
        "reinigung.unterhalt_buero", "reinigung.ordination", "reinigung.gastrokueche",
    ]),
    ("textil", "Teppiche und Polster", [
        "reinigung.polster", "reinigung.teppichwaesche", "reinigung.polstermoebel",
        "reinigung.matratze",
    ]),
    ("schaedlinge", "Schädlinge", [
        "reinigung.schaedlinge", "schaedlinge.wespennest",
    ]),
    ("gebaeude", "Gebäude und Außenflächen", [
        "reinigung.fenster", "reinigung.glasflaechen", "reinigung.hausbetreuung",
        "hausmeister.pauschale_we", "reinigung.graffiti", "reinigung.tiefgarage",
        "reinigung.muelltonnen",
    ]),
]
SECTION_LABELS.update({
    "reinigung.textil": {"en": "Rugs and upholstery", "tr": "Halı ve döşeme",
                         "es": "Alfombras y tapicería"},
    "reinigung.schaedlinge": {"en": "Pests", "tr": "Haşereler", "es": "Plagas"},
})
SECTION_SUBS.update({
    "reinigung.textil": {
        "de": "Teppichboden vor Ort, Teppich in die Wäsche, Sofa und Matratze",
        "en": "Fitted carpet on site, rugs to the wash, sofas and mattresses",
        "tr": "Yerinde halıfleks, yıkamaya halı, kanepe ve yatak",
        "es": "Moqueta in situ, alfombras al lavado, sofás y colchones"},
    "reinigung.schaedlinge": {
        "de": "Befall in der Wohnung, Wespen am Haus",
        "en": "Infestations indoors, wasps on the building",
        "tr": "Evde haşere, binada eşek arısı",
        "es": "Plagas en la vivienda, avispas en el edificio"},
})
ZONES["reinigung"] = [
    (ZONES["reinigung"][0][0], ZONES["reinigung"][0][1], ["innen", "betrieb", "textil", "schaedlinge"]),
    *ZONES["reinigung"][1:],
]
# ── end Wave E P14-data-service ──

# ── Cleaning, car, bicycle and surveyor audit ──
# Cars, bicycles and surveyors had one to three templates and a flat list.
SECTIONS["kfz"] = [
    ("pruefung", "Prüfung und Fehlersuche", [
        "kfz.pickerl", "kfz.hu_au", "kfz.fehlersuche", "kfz.gebrauchtwagencheck",
    ]),
    ("service", "Service und Verschleiß", [
        "kfz.service_klein", "kfz.jahresservice", "kfz.bremsen", "kfz.bremsfluessigkeit",
        "kfz.zahnriemen", "kfz.klimaservice", "kfz.autobatterie",
    ]),
    ("raeder", "Räder und Reifen", [
        "kfz.reifenwechsel", "kfz.raeder_einlagern", "kfz.achsvermessung",
    ]),
    ("aussen", "Glas, Lack und Pflege", [
        "kfz.scheibe", "kfz.smart_repair", "kfz.aufbereitung",
    ]),
]
SECTIONS["fahrrad"] = [
    ("service", "Inspektion und Diagnose", [
        "fahrrad.service", "fahrrad.komplettueberholung", "fahrrad.ebike_diagnose",
    ]),
    ("reparatur", "Reparatur", [
        "fahrrad.platten", "fahrrad.bremsen", "fahrrad.antrieb", "fahrrad.schaltung",
        "fahrrad.laufrad",
    ]),
]
SECTIONS["gutachter"] = [
    ("schaden", "Schäden und Schadstoffe", [
        "gutachter.bauschaden", "gutachter.schimmel", "asbest.probe_analyse",
    ]),
    ("kauf", "Kauf und Bewertung", [
        "gutachter.hauskaufberatung", "gutachter.immobilienbewertung",
    ]),
    ("bau", "Neubau und Abnahme", [
        "gutachter.baukontrolle", "gutachter.bauabnahme", "gutachter.blower_door",
    ]),
    ("energie", "Energie", [
        "gutachter.energieausweis", "gutachter.energieberatung_isfp",
    ]),
]
SECTION_LABELS.update({
    "reinigung.innen": {"en": "Homes and interiors", "tr": "Ev ve iç mekanlar",
                        "es": "Viviendas e interiores"},
    "reinigung.betrieb": {"en": "Office, practice and restaurant",
                          "tr": "Ofis, muayenehane ve restoran",
                          "es": "Oficina, consulta y hostelería"},
    "kfz.pruefung": {"en": "Inspection and troubleshooting", "tr": "Muayene ve arıza arama",
                     "es": "Inspección y averías"},
    "kfz.service": {"en": "Service and wear parts", "tr": "Bakım ve aşınan parçalar",
                    "es": "Mantenimiento y desgaste"},
    "kfz.raeder": {"en": "Wheels and tyres", "tr": "Tekerlek ve lastik",
                   "es": "Ruedas y neumáticos"},
    "kfz.aussen": {"en": "Glass, paint and care", "tr": "Cam, boya ve bakım",
                   "es": "Cristal, pintura y cuidado"},
    "fahrrad.service": {"en": "Service and diagnosis", "tr": "Bakım ve arıza tespiti",
                        "es": "Revisión y diagnóstico"},
    "fahrrad.reparatur": {"en": "Repair", "tr": "Onarım", "es": "Reparación"},
    "gutachter.schaden": {"en": "Damage and pollutants", "tr": "Hasar ve zararlı maddeler",
                          "es": "Daños y contaminantes"},
    "gutachter.kauf": {"en": "Purchase and valuation", "tr": "Satın alma ve değerleme",
                       "es": "Compra y tasación"},
    "gutachter.bau": {"en": "New build and acceptance", "tr": "Yeni yapı ve kabul",
                      "es": "Obra nueva y recepción"},
    "gutachter.energie": {"en": "Energy", "tr": "Enerji", "es": "Energía"},
})
SECTION_SUBS.update({
    "reinigung.innen": {"de": "Wohnung, Ferienwohnung, Böden, nach dem Umbau",
                        "en": "Home, holiday flat, floors, after building work",
                        "tr": "Ev, tatil dairesi, zeminler, tadilat sonrası",
                        "es": "Vivienda, piso turístico, suelos, tras la obra"},
    "reinigung.betrieb": {"de": "Laufende Reinigung und Küche",
                          "en": "Regular cleaning and kitchen",
                          "tr": "Düzenli temizlik ve mutfak",
                          "es": "Limpieza regular y cocina"},
    "kfz.pruefung": {"de": "Plakette, Diagnose, Check vor dem Kauf",
                     "en": "Sticker, diagnosis, check before buying",
                     "tr": "Etiket, arıza tespiti, alım öncesi kontrol",
                     "es": "Distintivo, diagnóstico, revisión antes de comprar"},
    "kfz.service": {"de": "Öl, Bremsen, Klima, Batterie, Zahnriemen",
                    "en": "Oil, brakes, air conditioning, battery, timing belt",
                    "tr": "Yağ, fren, klima, akü, triger kayışı",
                    "es": "Aceite, frenos, clima, batería, correa"},
    "kfz.raeder": {"de": "Wechseln, einlagern, vermessen",
                   "en": "Change, store, align", "tr": "Değişim, depolama, rot ölçümü",
                   "es": "Cambiar, guardar, alinear"},
    "kfz.aussen": {"de": "Scheibe, kleine Schäden, Aufbereitung",
                   "en": "Glass, small damage, detailing",
                   "tr": "Cam, küçük hasarlar, detaylı temizlik",
                   "es": "Cristal, daños pequeños, limpieza a fondo"},
    "fahrrad.service": {"de": "Das ganze Rad, Motor und Akku",
                        "en": "The whole bicycle, motor and battery",
                        "tr": "Bisikletin tamamı, motor ve batarya",
                        "es": "La bicicleta entera, motor y batería"},
    "fahrrad.reparatur": {"de": "Reifen, Bremse, Kette, Schaltung, Laufrad",
                          "en": "Tyre, brake, chain, gears, wheel",
                          "tr": "Lastik, fren, zincir, vites, jant",
                          "es": "Cubierta, freno, cadena, cambio, rueda"},
    "gutachter.schaden": {"de": "Bauschaden, Schimmel, Asbestprobe",
                          "en": "Building damage, mould, asbestos sample",
                          "tr": "Yapı hasarı, küf, asbest numunesi",
                          "es": "Daños, moho, muestra de amianto"},
    "gutachter.kauf": {"de": "Hauskauf, Wert der Immobilie",
                       "en": "House purchase, property value",
                       "tr": "Ev alımı, gayrimenkul değeri",
                       "es": "Compra de casa, valor del inmueble"},
    "gutachter.bau": {"de": "Kontrolle, Übergabe, Luftdichtheit",
                      "en": "Checks, handover, airtightness",
                      "tr": "Kontrol, teslim, hava sızdırmazlık",
                      "es": "Control, entrega, estanqueidad"},
    "gutachter.energie": {"de": "Ausweis und Sanierungsfahrplan",
                          "en": "Certificate and renovation roadmap",
                          "tr": "Enerji belgesi ve yenileme planı",
                          "es": "Certificado y plan de reforma"},
})
# ── end cleaning, car, bicycle and surveyor audit ──


def sections_for(trade: str, job_keys: list[str]) -> list[dict] | None:
    """The section layout for one trade, or None when a flat list is right.

    `job_keys` is what the catalogue actually holds for this trade. Anything
    listed here but absent from the catalogue is dropped silently — a
    template can be retired. Anything in the catalogue but *not* placed in a
    section lands in a trailing "Weitere" bucket rather than disappearing,
    because a template nobody can reach is worse than an untidy heading.

    A key may appear in more than one section, via CROSS_LISTED. Each section
    that shows a cross-listed key also carries, in `cross`, the keys of the
    *other* sections it appears in, so the interface can say so on the card.
    Only section keys are returned, not labels: the caller already has every
    section's label in all four languages and resolving it there is what keeps
    the notice translated without this function knowing about languages.

    `total` is the number of distinct templates, which is not the number of
    rows once anything is cross-listed. A heading that counted placements
    would tell a painter there are twenty-one templates when there are
    nineteen.
    """
    scheme = SECTIONS.get(trade)
    if not scheme:
        return None

    # Which zone each section belongs to, flattened from ZONES so the lookup
    # below is a dict access rather than a scan.
    zone_of = {sec: (zkey, labels)
               for zkey, labels, secs in ZONES.get(trade, [])
               for sec in secs}

    cross = CROSS_LISTED.get(trade, {})
    have = set(job_keys)
    home = {k: skey for skey, _, keys in scheme for k in keys}

    # Every section a cross-listed key ends up in: its home plus its extras.
    # Built before the loop because a section needs to name the *other* places
    # a key appears, including ones later in the list.
    appears: dict[str, list[str]] = {}
    for k, extra in cross.items():
        if k in have and k in home:
            appears[k] = [home[k], *extra]

    # Where a section has to show keys that are not its own.
    extra_in: dict[str, list[str]] = {}
    for k, secs in appears.items():
        for skey in secs[1:]:
            extra_in.setdefault(skey, []).append(k)

    out: list[dict] = []
    placed: set[str] = set()
    for key, heading, keys in scheme:
        present = [k for k in keys if k in have]
        placed.update(present)
        # Cross-listed arrivals go last in the section, after what lives there.
        borrowed = [k for k in extra_in.get(key, []) if k in have]
        rows = present + borrowed
        if not rows:
            continue
        zkey, zlabels = zone_of.get(key, (None, {}))
        subs = SECTION_SUBS.get(f"{trade}.{key}", {})
        out.append({"key": key, "label_de": heading,
                    "labels": SECTION_LABELS.get(f"{trade}.{key}", {}),
                    "sub_de": subs.get("de", ""),
                    "subs": {k: v for k, v in subs.items() if k != "de"},
                    "zone": zkey,
                    "zone_label_de": zlabels.get("de", ""),
                    "zone_labels": {k: v for k, v in zlabels.items() if k != "de"},
                    "cross": {k: [s for s in appears[k] if s != key]
                              for k in rows if k in appears},
                    "job_keys": rows})

    leftover = [k for k in job_keys if k not in placed]
    if leftover:
        # No zone: a template nobody placed cannot be claimed to be indoors.
        out.append({"key": "weitere", "label_de": "Weitere",
                    "labels": {"en": "More", "tr": "Diğer", "es": "Otros"},
                    "sub_de": "", "subs": {},
                    "zone": None, "zone_label_de": "", "zone_labels": {},
                    "cross": {}, "job_keys": leftover})
    return out


# ── Field help ──────────────────────────────────────────────────────────
#
# One sentence per question key, in the catalogue's own language. Shown under
# the field.
#
# A line here must describe what the estimator *does*, not what the question
# sounds like it should do. Only `qty`, `condition`, `access` and the Notdienst
# flag reach the total; every `affects="variant"` question is recorded and may
# attach a note, and the arithmetic does not read it — the estimator's own
# docstring says so. Measured on maler.innenanstrich: all five Untergrund
# options move the price by € 0 while Zustand moves it by up to €307. Wording
# that implies otherwise is how a pro ends up quoting a crumbling wall at the
# intact-wall price.
#
# Only the keys that appear often enough to be worth the words. `access` and
# `condition` alone account for 129 of the 417 questions in the catalogue —
# and they are the two that actually move the price, which is exactly what
# nobody can tell from looking at the form.
#
# A key with no entry renders no help line. That is the intended fallback,
# not a gap to be filled with something vague.

FIELD_HELP: dict[str, str] = {
    # `condition` and `access` are not here. They carry their own German help
    # from the axis that supplies their labels, so the sentence and the options
    # it explains cannot drift apart — see AXIS_HELP_I18N below.

    # Quantity, the largest lever of all.
    "flaeche": "Der größte Hebel im Preis. Grob geschätzt ist besser als leer.",
    "anzahl": "Der größte Hebel im Preis.",
    "laenge": "Der größte Hebel im Preis.",
    "wohnflaeche": "Der größte Hebel im Preis.",
    "stufen": "Der größte Hebel im Preis.",
    "parteien": "Der größte Hebel im Preis.",
    "stromkreise": "Bestimmt, wie viel Verteilerplatz und Leitung nötig ist.",
    "entfernung": "Je weiter, desto mehr Leitung und Grabarbeit.",

    # Common variant questions: they pick different work, not a surcharge.
    "untergrund": "Der größte Hebel nach der Menge. Leimfarbe, altes Holz oder Bestandsfliesen kosten eine Vorarbeit, die jetzt im Preis steht.",
    "untergrund_boden": "Alter Beton braucht einen Schleifgang mehr, eine Altbeschichtung muss ganz herunter — beides ist eingerechnet.",
    "untergrund_aussen": "Kreidender Putz braucht eine festigende Grundierung. Der Aufschlag steckt im Preis.",
    "verlegung": "Vollflächig verklebt ist deutlich mehr Arbeit und mehr Material als lose verlegt. Beides ist eingerechnet.",
    "verlegeart": "Diagonal und Muster heißen mehr Schnitte und mehr Verschnitt. Beides ist eingerechnet.",
    "material": "Ändert den Materialanteil der Schätzung — Naturstein und Glas liegen deutlich über der Standardausführung.",
    "typ": "Ändert die Arbeitszeit: ein Rippenheizkörper hat ein Vielfaches der Fläche eines Flachheizkörpers.",
    "umfang": "Bestimmt, wie viel der Fläche wirklich angefasst wird.",
    "groesse": "Der größte Hebel im Preis.",
    "hoehe": "Mehr Höhe heißt mehr Material, mehr Zeit und ein anderer Zugang. Eingerechnet.",
    "raum": "Bad und Außenbereich brauchen Abdichtung bzw. Frostsicherheit und mehr Zuschnitt um Einbauten.",
    "zeit": "Abends, nachts und am Wochenende gilt der Notdiensttarif.",
    "leitungen": "Unbekannte Erdleitungen heißen vorsichtiger graben. Der Zuschlag ist enthalten; Stemmen und Verputzen sind es nicht.",

    # Recorded only: these produce a note on the quote, not a surcharge.
    "baujahr": "Bei älteren Häusern (Österreich vor 1990, Deutschland vor November 1993) kann Asbest im Spiel sein. Dann kommt ein Hinweis ins Angebot.",
    "belag_bauseits": "Beigestelltes Material wird nicht berechnet, aber auch nicht gewährleistet.",
    "moebel": "Voll möbliert heißt räumen, abdecken und täglich wieder aufräumen — jetzt im Preis, und im Angebot vermerkt.",
    "fussbodenheizung": "Erzeugt einen Hinweis im Angebot — der Preis ändert sich nicht.",
    "geruest": "Wird vermerkt. Ein Gerüst wird gesondert angeboten.",
    "altanlage": "Eine klassische Nullung ohne Schutzleiter bedeutet Mehrarbeit an jedem Punkt. Eingerechnet.",
    # Wave E P07: the door is a priced line now (boden_gold.py).
    "tueren_kuerzen": "Mit Ja kommt das Kürzen der Türblätter als eigene Position ins Angebot.",
    "absperrventil": "Ohne funktionierendes Ventil kommt das Abstellen des Strangs dazu.",
    "feuchte": "Aufsteigende Feuchte verlangt eine Sperrgrundierung — Arbeit und Material sind enthalten.",
    # Elektrik, Wave C: the FI and the extra board are priced positions now.
    "fi_vorhanden": "Ohne FI entspricht die Anlage nicht dem Stand der Technik. Fehlt er, ist die Nachrüstung im Preis.",
    "platz": "Ohne Platz im Verteiler wird ein größerer nötig — das wird gesondert angeboten.",
    "verteiler_platz": "Ohne Platz im Verteiler kommt ein Unterverteiler dazu. Eingerechnet.",
    "deckenhoehe": "Über 3 m braucht es ein Gerüst oder eine Arbeitsbühne. Kommt als Hinweis ins Angebot.",
}

# The same lines in the other three languages. Keyed identically.
FIELD_HELP_I18N: dict[str, dict[str, str]] = {
    "flaeche": {
        "en": "The biggest lever on the price. A rough figure beats an empty field.",
        "tr": "Fiyattaki en büyük etken. Kaba bir tahmin boş bırakmaktan iyidir.",
        "es": "La mayor palanca del precio. Una cifra aproximada es mejor que dejarlo vacío.",
    },
    "anzahl": {"en": "The biggest lever on the price.", "tr": "Fiyattaki en büyük etken.",
               "es": "La mayor palanca del precio."},
    "laenge": {"en": "The biggest lever on the price.", "tr": "Fiyattaki en büyük etken.",
               "es": "La mayor palanca del precio."},
    "wohnflaeche": {"en": "The biggest lever on the price.", "tr": "Fiyattaki en büyük etken.",
                    "es": "La mayor palanca del precio."},
    "stufen": {"en": "The biggest lever on the price.", "tr": "Fiyattaki en büyük etken.",
               "es": "La mayor palanca del precio."},
    "parteien": {"en": "The biggest lever on the price.", "tr": "Fiyattaki en büyük etken.",
                 "es": "La mayor palanca del precio."},
    "stromkreise": {"en": "Sets how much board space and cable is needed.",
                    "tr": "Ne kadar pano yeri ve kablo gerektiğini belirler.",
                    "es": "Determina cuánto espacio de cuadro y cable hace falta."},
    "entfernung": {"en": "The further it runs, the more cable and digging.",
                   "tr": "Mesafe arttıkça kablo ve kazı artar.",
                   "es": "Cuanto más lejos, más cable y más zanja."},
    "untergrund": {
        "en": "The biggest lever after quantity. Distemper, old timber or existing tiles each cost preparation, and that is now in the price.",
        "tr": "Miktardan sonraki en büyük etken. Tutkal boya, eski ahşap veya mevcut fayans hazırlık gerektirir; artık fiyatta.",
        "es": "La mayor palanca tras la cantidad. La pintura al temple, la madera vieja o el alicatado existente exigen preparación, y ahora está en el precio.",
    },
    "untergrund_boden": {
        "en": "Old concrete needs another grinding pass and an existing coating has to come off entirely. Both are priced.",
        "tr": "Eski beton bir tur daha zımpara, mevcut kaplama ise tamamen sökülmek ister. İkisi de hesapta.",
        "es": "El hormigón viejo pide otra pasada de lijado y un revestimiento existente hay que retirarlo entero. Ambos están calculados.",
    },
    "untergrund_aussen": {
        "en": "Chalking render needs a consolidating primer. The surcharge is in the price.",
        "tr": "Tebeşirlenen sıva sağlamlaştırıcı astar ister. Farkı fiyatta.",
        "es": "El revoco pulverulento necesita una imprimación consolidante. El recargo está en el precio.",
    },
    "verlegung": {
        "en": "Fully bonded is considerably more work and more material than loose-laid. Both are priced.",
        "tr": "Tam yapıştırma, serbest sermeye göre belirgin biçimde daha fazla işçilik ve malzeme. İkisi de hesapta.",
        "es": "Encolado a toda superficie es bastante más trabajo y material que colocado suelto. Ambos están calculados.",
    },
    "verlegeart": {
        "en": "Diagonal and patterned laying mean more cuts and more waste. Both are priced.",
        "tr": "Diyagonal ve desenli döşeme daha çok kesim ve fire demek. İkisi de hesapta.",
        "es": "En diagonal y con dibujo hay más cortes y más merma. Ambos están calculados.",
    },
    "material": {"en": "Changes the material share — natural stone and glass sit well above the standard option.",
                "tr": "Malzeme payını değiştirir — doğal taş ve cam standardın belirgin üstünde.",
                "es": "Cambia la parte de material: la piedra natural y el vidrio están muy por encima del estándar."},
    "typ": {"en": "Changes the labour: a ribbed radiator has several times the surface of a flat panel.",
           "tr": "İşçiliği değiştirir: dilimli radyatörün yüzeyi panelin kat kat fazlası.",
           "es": "Cambia la mano de obra: un radiador de elementos tiene varias veces la superficie de uno de panel."},
    "umfang": {"en": "Decides how much of the area is actually touched.",
              "tr": "Alanın ne kadarına gerçekten dokunulduğunu belirler.",
              "es": "Decide cuánta superficie se toca realmente."},
    "groesse": {"en": "The biggest lever on the price.", "tr": "Fiyattaki en büyük etken.",
                "es": "La mayor palanca del precio."},
    "hoehe": {"en": "More height means more material, more time and a different way up. Priced.",
             "tr": "Daha fazla yükseklik: daha çok malzeme, daha çok süre, farklı erişim. Hesapta.",
             "es": "Más altura significa más material, más tiempo y otro acceso. Calculado."},
    "raum": {"en": "Bathrooms and outdoor areas need sealing or frost detailing and more cutting around fittings.",
            "tr": "Banyo ve dış alan yalıtım ya da dona dayanıklılık ve daha çok kesim ister.",
            "es": "Baños y exteriores exigen impermeabilización o resistencia a heladas y más cortes alrededor de los aparatos."},
    "zeit": {"en": "Evenings, nights and weekends are charged at the callout rate.",
             "tr": "Akşam, gece ve hafta sonu acil tarifesi geçerlidir.",
             "es": "Tardes, noches y fines de semana van a tarifa de urgencia."},
    "leitungen": {"en": "Unknown buried services mean digging carefully. That is priced; chasing and making good are not.",
                 "tr": "Bilinmeyen yeraltı hatları dikkatli kazı demek. Bu hesapta; kırım ve sıva değil.",
                 "es": "Conducciones enterradas desconocidas obligan a excavar con cuidado. Eso está calculado; rozar y repasar no."},
    "baujahr": {"en": "In older houses (Austria before 1990, Germany before November 1993) asbestos is possible. That puts a note on the quote.",
                "tr": "Eski evlerde (Avusturya 1990 öncesi, Almanya Kasım 1993 öncesi) asbest olabilir. Teklife bir not eklenir.",
                "es": "En casas antiguas (Austria antes de 1990, Alemania antes de noviembre de 1993) puede haber amianto. Se añade un aviso al presupuesto."},
    "belag_bauseits": {"en": "Supplied material is not charged — and not warranted either.",
                       "tr": "Müşterinin verdiği malzeme ücretlendirilmez, garanti de edilmez.",
                       "es": "El material aportado no se cobra — ni se garantiza."},
    "moebel": {"en": "Fully furnished means clearing, covering and tidying again every day — now in the price, and noted on the quote.",
              "tr": "Tam eşyalı: boşaltma, örtme ve her gün yeniden toplama — artık fiyatta ve teklifte belirtiliyor.",
              "es": "Totalmente amueblado significa despejar, cubrir y volver a recoger cada día: ahora en el precio y anotado en la oferta."},
    "fussbodenheizung": {"en": "Adds a note to the quote — the price does not change.",
                         "tr": "Teklife not ekler — fiyat değişmez.",
                         "es": "Añade un aviso al presupuesto; el precio no cambia."},
    "geruest": {"en": "Noted. Scaffolding is quoted separately.",
                "tr": "Not edilir. İskele ayrıca teklif edilir.",
                "es": "Se anota. El andamio se presupuesta aparte."},
    "altanlage": {"en": "A classic unearthed installation means extra work at every point. Priced.",
                 "tr": "Topraklamasız klasik tesisat her noktada ek iş demek. Hesapta.",
                 "es": "Una instalación clásica sin toma de tierra da trabajo extra en cada punto. Calculado."},
    "tueren_kuerzen": {"en": "Yes adds shortening the door leaves to the quote as a line of its own.",
                       "tr": "Evet seçilirse kapı kanatlarının kısaltılması teklife ayrı kalem olarak eklenir.",
                       "es": "Con «sí», el recorte de las hojas de puerta se añade al presupuesto como partida propia."},
    "absperrventil": {"en": "Without a working valve, shutting off the riser is added.",
                      "tr": "Çalışan vana yoksa kolonun kapatılması eklenir.",
                      "es": "Sin llave de corte funcional se añade cerrar el montante."},
    "feuchte": {"en": "Rising damp calls for a barrier primer — labour and material are included.",
               "tr": "Yükselen nem bariyer astarı ister — işçilik ve malzeme dahil.",
               "es": "La humedad por capilaridad exige una imprimación barrera: mano de obra y material incluidos."},
    "fi_vorhanden": {"en": "Without an RCD the installation is not to current standard. If there is none, fitting one is in the price.",
                     "tr": "Kaçak akım rölesi yoksa tesisat güncel standarda uygun değildir. Yoksa, takılması fiyata dahildir.",
                     "es": "Sin diferencial la instalación no cumple la norma actual. Si falta, su instalación está incluida en el precio."},
    "platz": {"en": "Without room in the board a larger one is needed — quoted separately.",
              "tr": "Panoda yer yoksa daha büyüğü gerekir — ayrıca teklif edilir.",
              "es": "Sin espacio en el cuadro hace falta uno mayor: se presupuesta aparte."},
    "verteiler_platz": {"en": "Without room in the board a sub-distribution board is added. Priced.",
                        "tr": "Panoda yer yoksa bir ara dağıtım panosu eklenir. Fiyata dahil.",
                        "es": "Sin espacio en el cuadro se añade un subcuadro. Incluido en el precio."},
    "deckenhoehe": {"en": "Above 3 m a scaffold or work platform is needed. Noted on the quote.",
                    "tr": "3 m üzerinde iskele veya çalışma platformu gerekir. Teklife not edilir.",
                    "es": "Por encima de 3 m hace falta un andamio o una plataforma. Se anota en el presupuesto."},
    # Wave C, Maler. The German is the catalogue's own `help_de` on these
    # questions (tools/catalogue/maler_deep.py, extra_forms.py).
    "wandflaeche": {"en": "Wall area, not floor area: room perimeter × room height. How windows and doors are counted is set by DIN 18363 (DE), ÖNORM B 2230-1 (AT) or your contract.",
                    "tr": "Zemin değil duvar alanı: oda çevresi × oda yüksekliği. Pencere ve kapıların nasıl sayılacağını DIN 18363 (DE), ÖNORM B 2230-1 (AT) veya sözleşmeniz belirler.",
                    "es": "Superficie de pared, no de suelo: perímetro × altura de la habitación. Cómo se cuentan ventanas y puertas lo fijan la DIN 18363 (DE), la ÖNORM B 2230-1 (AT) o su contrato."},
    "baulaenge": {"en": "From 1 m in length there is considerably more surface to lacquer.",
                  "tr": "1 m uzunluktan itibaren boyanacak yüzey belirgin biçimde artar.",
                  "es": "A partir de 1 m de largo hay bastante más superficie que lacar."},
    "bauteil": {"en": "For a fence, count the visible area of one side (length × height).",
                "tr": "Çitte bir yüzün görünen alanı sayılır (uzunluk × yükseklik).",
                "es": "En una valla cuenta la superficie vista de una cara (largo × alto)."},
}

# Help lines of the Maler audit, by question key.
FIELD_HELP_I18N.update({
    "deckenflaeche": {
        "en": "Length × width of the room. Sloping ceilings are extra.",
        "tr": "Odanın boyu × eni. Eğimli tavanlar ayrıca sayılır.",
        "es": "Largo × ancho de la habitación. Los techos inclinados se suman aparte."},
    "hs_system": {
        "en": "For façade, fence and carport. Decking is always sanded and oiled; leave “Lasur” selected there.",
        "tr": "Cephe, çit ve araç sundurması için. Teras tahtaları her zaman zımparalanıp yağlanır; orada “Lasur” seçili kalsın.",
        "es": "Para fachada, valla y cochera. La tarima siempre se lija y aceita; deje allí «Lasur»."},
    "kr_ganze_flaeche": {
        "en": "0 means: only the spot is painted.",
        "tr": "0: yalnızca hasarlı yer boyanır.",
        "es": "0 significa: solo se pinta la zona."},
    "kf_flaeche": {
        "en": "Doors, drawers and panels together. A kitchen usually has 6 to 8 m².",
        "tr": "Kapak, çekmece ve panellerin toplamı. Bir mutfakta genelde 6-8 m² olur.",
        "es": "Puertas, cajones y paneles juntos. Una cocina suele tener de 6 a 8 m²."},
    "kf_griffe": {
        "en": "Fitting only. The customer supplies the handles.",
        "tr": "Yalnızca montaj. Kulpları müşteri sağlar.",
        "es": "Solo el montaje. Los tiradores los aporta el cliente."},
    "hd_flaeche": {
        "en": "Length × width. Sloping ceilings and wall panelling count too.",
        "tr": "Boy × en. Eğimli tavan ve duvar lambrisi de dahildir.",
        "es": "Largo × ancho. Cuentan también techos inclinados y paneles de pared."},
    "sl_laenge": {
        "en": "Room perimeter: 2 × (length + width).",
        "tr": "Oda çevresi: 2 × (boy + en).",
        "es": "Perímetro de la habitación: 2 × (largo + ancho)."},
    "fd_anzahl": {
        "en": "Count each leaf: a window usually has two.",
        "tr": "Her kanadı ayrı sayın: bir pencerede genelde iki kanat olur.",
        "es": "Cuente cada hoja: una ventana suele tener dos."},
})

# Help lines of the Elektrik audit, by question key.
# Garten audit.
FIELD_HELP_I18N.update({
    "buehne_tage": {
        "en": "Only for tall trees: one day is enough for about two trees.",
        "tr": "Yalnızca büyük ağaçlar için: bir gün yaklaşık iki ağaca yeter.",
        "es": "Solo para árboles altos: un día basta para unos dos árboles."},
    "wd_einsaetze": {
        "en": "Expected number with daily clearing. The season price counts every visit with travel and area.",
        "tr": "Her gün temizlikte beklenen sayı. Sezon fiyatı her ziyareti yol ve alanla hesaplar.",
        "es": "Número previsto con limpieza diaria. El precio de temporada cuenta cada visita con desplazamiento y superficie."},
    "dr_schaechte": {
        "en": "One at every change of direction; two are usual for 20 m.",
        "tr": "Her yön değişiminde bir tane; 20 m için iki adet olağandır.",
        "es": "Una en cada cambio de dirección; para 20 m son habituales dos."},
})
FIELD_HELP_I18N.update({
    "sd_laenge": {
        "en": "From the nearest junction box or the distribution board to the new socket.",
        "tr": "En yakın buattan veya panodan yeni prize kadar.",
        "es": "Desde la caja de derivación más cercana o el cuadro hasta el nuevo enchufe."},
    "dd_schlitz": {
        "en": "Only for cables in the wall. The rest of the cable runs in pipes, shafts or cavities.",
        "tr": "Yalnızca sıva altı için. Hattın kalanı boru, baca veya boşluklardan geçer.",
        "es": "Solo si va empotrado. El resto del cable va por tubos, conductos o huecos."},
    "gs_laenge": {
        "en": "Only if the old cable cannot be used: from the outdoor station to all indoor stations together.",
        "tr": "Yalnızca eski hat kullanılamıyorsa: dış üniteden tüm iç ünitelere kadar toplam.",
        "es": "Solo si el cable viejo no sirve: de la placa exterior a todos los interfonos en total."},
    "er_erder": {
        "en": "Two 1.5 m rods per earth electrode. The measurement shows how many are needed.",
        "tr": "Her topraklayıcı için iki adet 1,5 m çubuk. Kaç tane gerektiğini ölçüm gösterir.",
        "es": "Dos varillas de 1,5 m por pica. La medición muestra cuántas hacen falta."},
    "er_anschluesse": {
        "en": "Water, heating, gas, antenna and other conductive parts.",
        "tr": "Su, ısıtma, gaz, anten ve diğer iletken parçalar.",
        "es": "Agua, calefacción, gas, antena y otras piezas conductoras."},
    "no_kreise": {
        "en": "For example fridge, heating, lights, router.",
        "tr": "Örneğin buzdolabı, ısıtma, ışık, yönlendirici.",
        "es": "Por ejemplo nevera, calefacción, luz, router."},
    "nl_akkus": {
        "en": "Labour only. Batteries are charged in addition, by use.",
        "tr": "Yalnızca işçilik. Aküler kullanıma göre eklenir.",
        "es": "Solo mano de obra. Las baterías se suman según consumo."},
    "ap_laenge": {
        "en": "In pipes, shafts or cavities. Chases are not priced here.",
        "tr": "Boru, baca veya boşluklarda. Duvar kanalı burada hesaplanmaz.",
        "es": "Por tubos, conductos o huecos. Aquí no se calculan rozas."},
    "rn_laenge": {
        "en": "All new cables of one room together.",
        "tr": "Bir odanın tüm yeni hatları toplam.",
        "es": "Todos los cables nuevos de una habitación juntos."},
    "rn_flaeche": {
        "en": "Only for removing the old cables.",
        "tr": "Yalnızca eski hatların sökümü için.",
        "es": "Solo para retirar los cables viejos."},
    "vu_laenge": {
        "en": "PoE network cable from the recorder or switch.",
        "tr": "Kayıt cihazından veya switch'ten PoE ağ kablosu.",
        "es": "Cable de red PoE desde el grabador o switch."},
    "al_melder": {
        "en": "Motion detectors plus door and window contacts.",
        "tr": "Hareket dedektörleri ile kapı ve pencere kontakları.",
        "es": "Detectores de movimiento y contactos de puertas y ventanas."},
    "bk_entfernung": {
        "en": "From the distribution board or the nearest junction box.",
        "tr": "Panodan veya en yakın buattan.",
        "es": "Desde el cuadro o la caja de derivación más cercana."},
    "bk_module": {
        "en": "0 if you mount the modules yourself.",
        "tr": "Modülleri kendiniz takıyorsanız 0.",
        "es": "0 si monta usted los módulos."},
})
# Heizung audit.
FIELD_HELP_I18N.update({
    "wp_abgabe": {
        "en": "Radiators need hotter water and usually a larger unit.",
        "tr": "Radyatörler daha sıcak su ve genellikle daha büyük cihaz ister.",
        "es": "Los radiadores necesitan agua más caliente y casi siempre un equipo mayor."},
    "wp_leistung": {
        "en": "Guide value until the heat load is calculated.",
        "tr": "Isı yükü hesaplanana kadar yaklaşık değer.",
        "es": "Valor orientativo hasta calcular la carga térmica."},
    "wp_quelle": {
        "en": "Boreholes and wells usually need a permit.",
        "tr": "Sondaj ve kuyu için genellikle resmî izin gerekir.",
        "es": "Las perforaciones y los pozos suelen necesitar un permiso."},
    "wp_bohrtiefe": {
        "en": "Guide value 15 m per kW of heat output, more or less depending on the ground.",
        "tr": "Isı gücü kW başına yaklaşık 15 m, zemine göre daha az veya çok.",
        "es": "Valor orientativo: 15 m por kW de potencia, más o menos según el suelo."},
    "er_kreise": {
        "en": "Count them at the manifold. Usually one circuit per 12 to 15 m².",
        "tr": "Dağıtıcıda sayın. Genellikle 12–15 m² başına bir devre.",
        "es": "Cuéntelos en el colector. Normalmente un circuito por cada 12 a 15 m²."},
    "pe_leistung": {
        "en": "Guide value until the heat load is calculated.",
        "tr": "Isı yükü hesaplanana kadar yaklaşık değer.",
        "es": "Valor orientativo hasta calcular la carga térmica."},
    "st_m2": {
        "en": "Guide value per person: 1.5 m² of flat collector or 1 m² of vacuum tubes.",
        "tr": "Kişi başına yaklaşık 1,5 m² düz kolektör veya 1 m² vakum tüp.",
        "es": "Valor por persona: 1,5 m² de colector plano o 1 m² de tubos de vacío."},
})


# What `affects` means, in words. The estimator already classifies every
# answer this way; the screen has never said so, which is why a form with two
# priced answers and three recorded ones looks like five priced ones.
#
# `qty`, `condition` and `access` reach the total. `variant` selects which
# operations are priced — it changes the work, so it changes the money too,
# but through a different door. `note` reaches only the wording of the quote.
PRICE_EFFECT = {
    "qty": "amount",
    "condition": "surcharge",
    "access": "surcharge",
    "variant": "scope",
    "note": "note",
}

# `affects="qty"` on a question does not mean that question is the quantity.
# A cable run in lfm on a job priced per Stk is declared `qty` and measured at
# a € 0 effect — the estimator has one quantity axis and `survey()` flags which
# question owns it. These lines are used for the others, whose default help
# (`laenge`: "der größte Hebel im Preis") would be the same overclaim the
# variant fields made before.
FIELD_HELP_NOT_QTY: dict[str, str] = {
    "de": "Wird vermerkt. Bei dieser Vorlage ist das nicht die Menge — der Preis ändert sich dadurch nicht.",
    "en": "Noted. On this template this is not the quantity — it does not change the price.",
    "tr": "Not edilir. Bu şablonda miktar bu değildir — fiyatı değiştirmez.",
    "es": "Se anota. En esta plantilla no es la cantidad: no cambia el precio.",
}

# The help under the quantity field that `survey()` builds itself. It carries
# the job's unit and typical size, so it cannot live in the key-based table
# above; the estimator hands over the pieces and the sentence is assembled per
# language here, rather than shipping a German line to an English screen.
QTY_HELP: dict[str, dict[str, str]] = {
    "typical": {
        "de": "Typisch {lo}–{hi} {unit}",
        # E21: these three were a field-help sentence about buried services,
        # pasted into the wrong row — every English, Turkish and Spanish
        # quantity field said it instead of the typical size. The parity test
        # in tests/test_catalogue_data_fixes.py keeps the placeholders in step.
        "en": "Typically {lo}–{hi} {unit}",
        "tr": "Genellikle {lo}–{hi} {unit}",
        "es": "Normalmente {lo}–{hi} {unit}",
    },
    "whole": {
        "de": "Preis gilt je {unit}",
        "en": "The price is per {unit}",
        "tr": "Fiyat her {unit} için geçerlidir",
        "es": "El precio es por {unit}",
    },
    "whole_range": {
        "de": "Preis gilt je {unit}, typisch {lo}–{hi}",
        "en": "The price is per {unit}, typically {lo}–{hi}",
        "tr": "Fiyat her {unit} için geçerlidir, tipik olarak {lo}–{hi}",
        "es": "El precio es por {unit}, normalmente {lo}–{hi}",
    },
}


FIELD_HELP_I18N.update({  # Dach audit
    "dz_deckung": {
        "en": "Plain tiles and slate are small: more pieces per m² and dearer material.",
        "tr": "Kuyruklu kiremit ve arduvaz küçüktür: m² başına daha çok parça ve daha pahalı malzeme.",
        "es": "La teja plana y la pizarra son pequeñas: más piezas por m² y material más caro."},
    "dz_dachform": {
        "en": "Every hip and every valley is fitted by hand.",
        "tr": "Her sırt ve her dere elle uydurulur.",
        "es": "Cada limatesa y cada limahoya se ajusta a mano."},
    "dz_unterdach": {
        "en": "Boarding and a watertight secondary roof then go under the covering.",
        "tr": "O zaman örtünün altına tahta kaplama ve su geçirmez bir alt çatı gelir.",
        "es": "Entonces se colocan un entablado y un bajo cubierta estanco debajo."},
    "dz_schneefang_lfm": {
        "en": "Running metres of snow guard fitted at the same time.",
        "tr": "Birlikte takılacak kar tutucunun metre uzunluğu.",
        "es": "Metros lineales de paranieves que se montan a la vez."},
    "ri_fallrohr_lfm": {
        "en": "One downpipe on a two-storey house is about 5 to 7 metres.",
        "tr": "İki katlı bir evde bir iniş borusu yaklaşık 5 ile 7 metredir.",
        "es": "Una bajante en una casa de dos plantas mide unos 5 a 7 metros."},
    "fd_umfang": {
        "en": "On top of the existing roof means: the old build-up is dry and sound.",
        "tr": "Mevcut çatının üzerine demek: eski katmanlar kuru ve sağlam.",
        "es": "Sobre lo existente significa: las capas viejas están secas y firmes."},
    "sr_stuetzen": {
        "en": "0 if the props are already in place or done by others.",
        "tr": "Destekler başkaları tarafından yapılıyorsa 0.",
        "es": "0 si el apuntalamiento lo hacen otros."},
    "tu_fundamente": {
        "en": "Number of posts that get a cast foundation.",
        "tr": "Temel dökülecek direk sayısı.",
        "es": "Número de postes que llevan cimiento."},
    "cp_streifen": {
        "en": "Single carport about 16 m, double carport about 22 m.",
        "tr": "Tekli carport yaklaşık 16 m, ikili yaklaşık 22 m.",
        "es": "Carport simple unos 16 m, doble unos 22 m."},
    "cp_platte": {
        "en": "Single carport about 15 m², double carport about 30 m².",
        "tr": "Tekli carport yaklaşık 15 m², ikili yaklaşık 30 m².",
        "es": "Carport simple unos 15 m², doble unos 30 m²."},
})


# ── Axis help ───────────────────────────────────────────────────────────
#
FIELD_HELP_I18N.update({  # Bau audit
    "ag_flaeche": {
        "en": "Length times width, measured outside. A single garage is about 18 m².",
        "tr": "Uzunluk çarpı genişlik, dıştan ölçülür. Tek garaj yaklaşık 18 m²'dir.",
        "es": "Largo por ancho, medido por fuera. Un garaje individual tiene unos 18 m²."},
    "ag_asbest": {
        "en": "Corrugated fibre cement sheets laid up to the end of October 1993 can contain asbestos.",
        "tr": "Ekim 1993 sonuna kadar döşenen fibercement oluklu levhalar asbest içerebilir.",
        "es": "Las placas onduladas de fibrocemento colocadas hasta finales de octubre de 1993 pueden contener amianto."},
    "ab_kleber": {
        "en": "Bituminous adhesive is milled off in addition.",
        "tr": "Bitümlü yapıştırıcı ayrıca frezelenir.",
        "es": "Los adhesivos bituminosos se fresan aparte."},
})

FIELD_HELP_I18N.update({  # Holz audit
    "kn_laenge": {
        "en": "Measured along the wall, all sides together.",
        "tr": "Duvar boyunca, tüm kenarlar toplam.",
        "es": "Medida en la pared, todos los lados juntos."},
    "vh_stoff": {
        "en": "For nice folds about twice the window width, plus hem and pattern allowance.",
        "tr": "Güzel kıvrımlar için pencere genişliğinin yaklaşık iki katı, artı etek ve desen payı.",
        "es": "Para unos buenos pliegues, unas dos veces el ancho de la ventana, más dobladillo y dibujo."},
})

# Montage audit. Keyed by the German line: one question key has different help
# lines in different trades (`wand`), and three keys share the distance line.
FIELD_HELP_I18N.update({  # Cleaning, car, bicycle and surveyor audit
    "Länge mal Breite; mehrere Teppiche zusammenzählen.": {
        "en": "Length times width; add several rugs together.",
        "tr": "Boy çarpı en; birden fazla halıyı toplayın.",
        "es": "Largo por ancho; sume varias alfombras."},
    "Wohnungen und Gewerbeeinheiten im Haus.": {
        "en": "Flats and commercial units in the building.",
        "tr": "Binadaki daireler ve ticari birimler.",
        "es": "Viviendas y locales del edificio."},
    "Glasfläche in m², zusätzlich zu den Fensterflügeln.": {
        "en": "Glass area in m², in addition to the window sashes.",
        "tr": "m² olarak cam alanı, pencere kanatlarına ek.",
        "es": "Superficie de vidrio en m², además de las hojas de ventana."},
    "Vor Ort fehlen Hebebühne und Werkzeugwand, und die Fahrt kommt dazu.": {
        "en": "On site there is no lift or tool wall, and the travel is added.",
        "tr": "Yerinde lift ve takım duvarı yoktur, yol da eklenir.",
        "es": "En el lugar no hay elevador ni panel de herramientas, y se suma el desplazamiento."},
    "Steht auf dem Aufkleber im Motorraum.": {
        "en": "It is on the label in the engine bay.",
        "tr": "Motor bölmesindeki etikette yazar.",
        "es": "Está en la etiqueta del compartimento del motor."},
    "Nur wenn das Auslesen allein nicht reicht, zum Beispiel 1 Stunde.": {
        "en": "Only if reading the fault memory is not enough, for example 1 hour.",
        "tr": "Yalnız hata kodlarını okumak yetmezse, örneğin 1 saat.",
        "es": "Solo si no basta con leer la memoria de fallos, por ejemplo 1 hora."},
    "Ist die Garage voll belegt, wird in Etappen gereinigt. Das braucht weitere Anfahrten.": {
        "en": "If the garage is full, it is cleaned in stages. That needs further trips.",
        "tr": "Garaj doluysa etap etap temizlenir. Bu, ek gidişler gerektirir.",
        "es": "Si el garaje está lleno, se limpia por etapas. Eso exige más viajes."},
})
FIELD_HELP_I18N.update({  # Catalogue audit: help texts of older jobs
    "Dunkel auf hell braucht einen dritten Anstrich": {
        "en": "Going from dark to light needs a third coat",
        "tr": "Koyudan açığa geçiş üçüncü bir kat gerektirir",
        "es": "De oscuro a claro hace falta una tercera mano"},
    "Kräftige Farbtöne decken schlechter und brauchen oft einen Zwischenanstrich.": {
        "en": "Strong colours cover less well and often need an intermediate coat.",
        "tr": "Canlı renkler daha az örter ve çoğu zaman bir ara kat gerektirir.",
        "es": "Los colores intensos cubren peor y suelen necesitar una mano intermedia."},
    "Nur bei einzelnen Putzabplatzungen: die Fläche, die neu verputzt werden muss.": {
        "en": "Only for single patches of loose render: the area that has to be rendered again.",
        "tr": "Yalnızca tekil sıva dökülmelerinde: yeniden sıvanacak alan.",
        "es": "Solo con desprendimientos puntuales del revoco: la superficie que hay que revocar de nuevo."},
    "Unterputz heißt Wand öffnen — das ist eine andere Arbeit als ein Wechsel am Waschtisch.": {
        "en": "Concealed means opening the wall: a different job from changing a tap at the basin.",
        "tr": "Ankastre, duvarın açılması demektir: lavabodaki batarya değişiminden farklı bir iştir.",
        "es": "Empotrado significa abrir la pared: no es lo mismo que cambiar el grifo del lavabo."},
    "Abwaschbarer Sockel entlang der Stufen, Fläche in m².": {
        "en": "Washable dado along the stairs, area in m².",
        "tr": "Basamaklar boyunca silinebilir süpürgelik bandı, alan m² olarak.",
        "es": "Zócalo lavable a lo largo de los escalones, superficie en m²."},
    "Nur wenn ein Gerüst benötigt wird: Länge × Höhe der eingerüsteten Fassade.": {
        "en": "Only if scaffolding is needed: length × height of the scaffolded façade.",
        "tr": "Yalnızca iskele gerekiyorsa: iskele kurulan cephenin uzunluğu × yüksekliği.",
        "es": "Solo si hace falta andamio: longitud × altura de la fachada con andamio."},
    "Welches Verfahren passt, entscheidet der Fachbetrieb vor Ort.": {
        "en": "The specialist decides on site which method fits.",
        "tr": "Hangi yöntemin uygun olduğuna uzman firma yerinde karar verir.",
        "es": "El especialista decide en el lugar qué método conviene."},
})
FIELD_HELP_I18N.update({  # Fliesen/Boden audit
    "An einer Fliesenkante ablesbar: dünner Kleber oder mehrere Zentimeter Mörtel.": {
        "en": "You can see it at a tile edge: thin adhesive or several centimetres of mortar.",
        "tr": "Karo kenarından anlaşılır: ince yapıştırıcı veya birkaç santimetre harç.",
        "es": "Se ve en el canto de una baldosa: adhesivo fino o varios centímetros de mortero."},
})
FIELD_HELP_I18N.update({
    "Die ersten 30 km sind im Preis. Bei 100 km zwischen den Wohnungen bitte 70 eintragen.": {
        "en": "The first 30 km are in the price. For 100 km between the homes, enter 70.",
        "tr": "İlk 30 km fiyata dahildir. Evler arası 100 km ise 70 yazın.",
        "es": "Los primeros 30 km están en el precio. Si hay 100 km entre las viviendas, ponga 70."},
    "Entscheidet über Dübel und Bohrzeit. Hohlwand und Altbauputz brauchen besondere Dübel.": {
        "en": "Decides the plugs and the drilling time. Hollow walls and old plaster need special plugs.",
        "tr": "Dübeli ve delme süresini belirler. Boşluklu duvar ve eski sıva özel dübel ister.",
        "es": "Decide los tacos y el tiempo de taladro. Las paredes huecas y el revoque viejo piden tacos especiales."},
    "Ein zugeputzter Kasten wird geöffnet und wieder geschlossen; das dauert oft länger als die Reparatur.": {
        "en": "A plastered-over box is opened and closed again; that often takes longer than the repair.",
        "tr": "Sıvanmış kutu açılıp yeniden kapatılır; bu çoğu zaman onarımdan uzun sürer.",
        "es": "Un cajón revocado se abre y se vuelve a cerrar; suele llevar más que la reparación."},
    "Faustregel: rund 0,4 m³ je m² Wohnfläche, eine 60-m²-Wohnung hat etwa 24 m³.": {
        "en": "Rule of thumb: about 0.4 m³ per m² of floor area; a 60 m² flat has about 24 m³.",
        "tr": "Genel kural: m² başına yaklaşık 0,4 m³; 60 m²'lik daire yaklaşık 24 m³ eder.",
        "es": "Regla general: unos 0,4 m³ por m²; un piso de 60 m² tiene unos 24 m³."},
    "Einpacken durch die Firma kostet Arbeitszeit und Kartons zusätzlich.": {
        "en": "Packing by the firm costs extra working time and boxes.",
        "tr": "Firmanın paketlemesi ek iş süresi ve koli demektir.",
        "es": "Si embala la empresa, se suman horas de trabajo y cajas."},
    "Damit der Lkw direkt vor dem Haus parken darf.": {
        "en": "So that the truck may park right in front of the house.",
        "tr": "Kamyonun evin hemen önüne park edebilmesi için.",
        "es": "Para que el camión pueda aparcar justo ante la casa."},
    "Schränke, Betten und Regale, die die Firma zerlegt und wieder aufbaut.": {
        "en": "Wardrobes, beds and shelves that the firm takes apart and rebuilds.",
        "tr": "Firmanın söküp yeniden kurduğu dolap, yatak ve raflar.",
        "es": "Armarios, camas y estanterías que la empresa desmonta y vuelve a montar."},
    "Für wertvolle Möbel, Antiquitäten oder empfindliche Elektronik.": {
        "en": "For valuable furniture, antiques or delicate electronics.",
        "tr": "Değerli mobilya, antika veya hassas elektronik için.",
        "es": "Para muebles valiosos, antigüedades o electrónica delicada."},
    "Ohne Angabe in m³ wird die Menge aus Wohnfläche und Füllgrad geschätzt.": {
        "en": "Without a figure in m³, the volume is estimated from floor area and fill level.",
        "tr": "m³ verilmezse miktar, alan ve doluluktan tahmin edilir.",
        "es": "Sin dato en m³, la cantidad se estima por superficie y grado de ocupación."},
    "Ohne Angabe der Lagerfläche wird sie mit 20 % der Wohnfläche geschätzt.": {
        "en": "Without a storage area, it is estimated at 20 % of the floor area.",
        "tr": "Depo alanı verilmezse konut alanının %20'si alınır.",
        "es": "Sin superficie de almacén, se estima en un 20 % de la vivienda."},
    "Helfer mal Stunden: zwei Helfer für fünf Stunden sind zehn Helferstunden.": {
        "en": "Helpers times hours: two helpers for five hours are ten helper hours.",
        "tr": "Yardımcı çarpı saat: beş saat iki yardımcı on yardımcı saati eder.",
        "es": "Ayudantes por horas: dos ayudantes durante cinco horas son diez horas."},
    "Zugefallen ist eine Minutensache. Abgesperrt ist eine andere Arbeit.": {
        "en": "A door that fell shut takes minutes. A locked one is a different job.",
        "tr": "Çekilip kapanan kapı dakikalar sürer. Kilitli kapı başka bir iştir.",
        "es": "Una puerta cerrada de golpe es cosa de minutos. Cerrada con llave es otro trabajo."},
    "Darf der Zylinder aufgebohrt werden, kommt ein neuer Zylinder dazu.": {
        "en": "If the cylinder may be drilled out, a new cylinder is added.",
        "tr": "Silindir delinebilirse yeni silindir eklenir.",
        "es": "Si se puede taladrar el bombín, se añade uno nuevo."},
})

# `condition` and `access` no longer have one help line between them. They are
# asked in whichever vocabulary the job's trade uses — see
# `tools/catalogue/axes.py` — and the sentence under the field has to describe
# that vocabulary, not the building one. Keyed `question.axis`, which is what
# `survey()` stamps on the question.
#
# German lives in the axis itself, next to the option labels it explains, so
# the two cannot drift apart. Only the translations are here.

AXIS_HELP_I18N: dict[str, dict[str, str]] = {
    "access.flachdach": {
        "en": "How people and material get onto the roof. Crane and scaffolding are quoted "
              "separately.",
        "tr": "İnsanların ve malzemenin çatıya nasıl çıktığı. Vinç ve iskele ayrıca teklif "
              "edilir.",
        "es": "Cómo suben las personas y el material a la cubierta. La grúa y el andamio se "
              "ofertan aparte.",
    },
    "condition.bewuchs": {
        "en": "The longer it has been left, the more cuttings there are and the "
              "slower the machine goes.",
        "tr": "Ne kadar uzun süre yapılmadıysa, o kadar çok kesim atığı olur ve "
              "makine o kadar yavaşlar.",
        "es": "Cuanto más tiempo lleve sin hacerse, más restos de corte hay y "
              "más despacio va la máquina.",
    },
    "condition.raeumflaeche": {
        "en": "Whatever the machine cannot reach is shovelled and gritted by hand.",
        "tr": "Makinenin ulaşamadığı yerler elle küreklenir ve tuzlanır.",
        "es": "Lo que no alcanza la máquina se palea y se esparce a mano.",
    },
    "condition.gebaeude": {
        "en": "Occupied costs more than empty: covering up, tidying every day.",
        "tr": "Oturulan yer boş olandan pahalıdır: örtme, her gün toplama.",
        "es": "Ocupado cuesta más que vacío: cubrir y recoger cada día.",
    },
    "condition.wohnung": {
        "en": "Occupied means coordinating, covering up, and shutting the water off only briefly.",
        "tr": "Oturulan yer: koordinasyon, örtme ve suyu yalnızca kısa süre kapatma.",
        "es": "Ocupado implica coordinar, cubrir y cortar el agua solo un momento.",
    },
    "condition.flaeche": {
        "en": "Whatever is standing on the ground has to come off first — that is the time.",
        "tr": "Zeminde ne varsa önce kaldırılmalı — zaman oradan gider.",
        "es": "Lo que haya sobre el terreno hay que quitarlo primero: ahí está el tiempo.",
    },
    "condition.umfeld": {
        "en": "What has to be protected around the work costs time before and after it.",
        "tr": "Çevrede korunması gerekenler, işten önce ve sonra zaman ister.",
        "es": "Lo que hay que proteger alrededor cuesta tiempo antes y después.",
    },
    "condition.fahrzeug": {
        "en": "Seized bolts and corrosion are what eat the hours.",
        "tr": "Sıkışmış cıvatalar ve korozyon saatleri yer.",
        "es": "Los tornillos agarrotados y la corrosión son los que comen horas.",
    },
    "condition.verschmutzung": {
        "en": "The biggest lever in cleaning: one pass or three.",
        "tr": "Temizlikteki en büyük etken: bir kez mi, üç kez mi.",
        "es": "La mayor palanca en limpieza: una pasada o tres.",
    },
    "condition.moebel": {
        "en": "What has to be renewed under the cover decides the hours.",
        "tr": "Kılıfın altında nelerin yenileneceği saatleri belirler.",
        "es": "Lo que haya que renovar bajo la tapicería decide las horas.",
    },
    "access.gebaeude": {
        "en": "Without a lift, carrying time is added — a narrow staircase, considerably more.",
        "tr": "Asansör yoksa taşıma süresi eklenir — dar merdivende çok daha fazla.",
        "es": "Sin ascensor se añade tiempo de acarreo; por escalera estrecha, bastante más.",
    },
    "access.grundstueck": {
        "en": "Whether the machine reaches the area decides the hours.",
        "tr": "Makinenin alana ulaşıp ulaşmaması saatleri belirler.",
        "es": "Que la máquina llegue a la zona decide las horas.",
    },
    "access.hoehe": {
        "en": "How the working height is reached. Scaffold and platform are quoted separately.",
        "tr": "Çalışma yüksekliğine nasıl çıkılacağı. İskele ve platform ayrı teklif edilir.",
        "es": "Cómo se alcanza la altura de trabajo. Andamio y plataforma se ofertan aparte.",
    },
    "access.werkstatt": {
        "en": "On site there is no lift and no tool wall — that costs time.",
        "tr": "Sahada lift ve alet duvarı yoktur — bu zaman demektir.",
        "es": "A domicilio no hay elevador ni panel de herramientas: eso cuesta tiempo.",
    },
    "condition.elektro": {
        "en": "Occupied means moving furniture, covering up, and switching the power off only briefly.",
        "tr": "Oturuluyor demek: mobilyaları çekmek, örtmek, elektriği yalnızca kısa süre kesmek.",
        "es": "Ocupado significa apartar muebles, cubrir y cortar la corriente solo brevemente.",
    },
    "condition.fuellgrad": {
        "en": "The more tightly packed, the more is carried and sorted piece by piece.",
        "tr": "Ne kadar sıkışık doluysa, o kadar çok şey tek tek taşınır ve ayrılır.",
        "es": "Cuanto más abarrotado, más se carga y se clasifica pieza a pieza.",
    },
    "access.dach": {
        "en": "The steeper and more complex the roof, the slower the work. Scaffolding and fall protection are quoted separately.",
        "tr": "Çatı ne kadar dik ve girift olursa iş o kadar yavaşlar. İskele ve düşme koruması ayrıca teklif edilir.",
        "es": "Cuanto más empinado y complejo es el tejado, más lento es el trabajo. El andamio y la protección anticaídas se presupuestan aparte.",
    },
}


def decorate_question(q: dict, lang: str = "de") -> dict:
    """Add the help line, the price-effect class and the label in `lang`.

    `label_de` and the option labels stay on the response untouched. The
    translated forms are added beside them as `label` and `options_labels`,
    because a quote already sent quotes the German and a screen re-rendering it
    in another language must still be able to show what was agreed.
    """
    out = dict(q)
    key = q.get("key")
    if q.get("axis"):
        key = f"{key}.{q['axis']}"
    out["label"] = catalogue_i18n.translate(q.get("label_de") or "", lang)
    out["options"] = [[v, catalogue_i18n.translate(lbl, lang)]
                      for v, lbl in (q.get("options") or [])]
    fmt = q.get("help_fmt")
    if fmt and fmt.get("id") in QTY_HELP:
        table = QTY_HELP[fmt["id"]]
        out["help"] = (table.get(lang) or table["de"]).format(**fmt.get("args", {}))
        out["help_de"] = table["de"].format(**fmt.get("args", {}))
    elif q.get("affects") == "qty" and not q.get("is_quantity"):
        out["help"] = FIELD_HELP_NOT_QTY.get(lang) or FIELD_HELP_NOT_QTY["de"]
        out["help_de"] = FIELD_HELP_NOT_QTY["de"]
    else:
        if not out.get("help_de"):
            out["help_de"] = FIELD_HELP.get(key, "")
        if lang != "de":
            table = (AXIS_HELP_I18N.get(key) or FIELD_HELP_I18N.get(key)
                     or FIELD_HELP_I18N.get(out["help_de"]) or {})
            out["help"] = table.get(lang) or out.get("help_de") or ""
        else:
            out["help"] = out.get("help_de") or ""
    # Derived from what the question *does*, not from what it is declared to
    # be. `affects` says which kind of thing an answer is — a quantity, a
    # variant of the work, a note — and for a long time "variant" and "note"
    # both meant "changes nothing". Now most of them carry an uplift or remove
    # an operation, and a screen that went on labelling those as notes would
    # be making exactly the old promise in reverse: telling a pro that the tap
    # which just added 40 % to the quote was only for the record.
    effect = PRICE_EFFECT.get(q.get("affects"), "note")
    if effect in ("note", "scope") and (q.get("uplift") or q.get("material_uplift")
                                        or q.get("drops") or q.get("drops_disposal")
                                        or q.get("notdienst")
                                        # Wave C: an answer that adds a line, or a
                                        # number that sets a line's quantity.
                                        or q.get("adds") or q.get("scales")
                                        # Wave D (gar-12): the tonnage.
                                        or q.get("debris_uplift")):
        effect = "scope"
    elif effect == "scope":
        effect = "note"
    out["price_effect"] = effect
    return out


# The bullet that opens each assumption on a quote. German uses "•" and so does
# every other language here; it is punctuation, not a word.
_BULLET = "• "

# When an operation is split into labour and material, the estimator writes the
# material half as "<operation> — Material". That composite string is in no
# table and never will be: it is one per operation, and the half that varies is
# already translated. Split it, translate both ends, rejoin.
_MATERIAL_SUFFIX = " — Material"


def _line_text(description: str, lang: str) -> str:
    t = catalogue_i18n.translate
    if description.endswith(_MATERIAL_SUFFIX):
        base = description[: -len(_MATERIAL_SUFFIX)]
        return f"{t(base, lang)} — {t('Material', lang)}"
    return t(description, lang)


def localise_estimate(est: dict, lang: str = "de") -> dict:
    """The same estimate with its German surfaces rendered in `lang`.

    The estimator works in one language on purpose: it is the language the
    catalogue is written in, and an arithmetic layer that had to pick a
    language would be a layer that could get the price wrong by getting the
    locale wrong. Translation belongs here, at the edge, where nothing is
    computed from the text.

    German is never thrown away. Every translated field is added *beside* the
    German one — `description` next to `description_de`, `text` next to
    `text_de` — because a quote is a document about what was agreed, and the
    words that were agreed were German. A screen showing an English rendering
    of a sent quote still has to be able to produce the original.

    Returns a new dict. `est` is often the row that gets stored, and mutating
    it here would persist a translation into the record of a German quote.
    """
    if lang == "de" or lang not in catalogue_i18n.LANGS:
        return est
    t = catalogue_i18n.translate

    out = dict(est)
    job = est.get("job")
    if job:
        out["job"] = {**job, "label": t(job.get("label_de") or "", lang)}

    out["lines"] = [{**ln,
                     "description_de": ln.get("description"),
                     "description": _line_text(ln.get("description") or "", lang)}
                    for ln in est.get("lines") or []]
    # Wave D (E24): the optional positions, translated the same way.
    out["optional_lines"] = [{**ln, "description_de": ln.get("description"),
                              "description": _line_text(ln.get("description") or "", lang)}
                             for ln in est.get("optional_lines") or []]

    # Not a line — a sentence on the debris panel. Translated all the same:
    # "3 m³ Mulde" sitting under an English heading is the kind of half-language
    # screen the whole exercise is meant to remove.
    if est.get("container"):
        out["container_de"] = est["container"]
        out["container"] = t(est["container"], lang)

    notes = [{**n, "text": t(n.get("text_de") or "", lang)}
             for n in est.get("notes") or []]
    out["notes"] = notes
    # Rebuilt rather than translated as a block: `assumptions` is the notes
    # joined, and translating the joined string would look for a table entry
    # that is six paragraphs long and find nothing.
    out["assumptions"] = "\n".join(_BULLET + n["text"] for n in notes)
    return out


# ── Sources on the card (catalogue Wave D, eng-16) ───────────────────────
def card_sources(job: dict, country: str | None = None) -> list[dict]:
    """The pages behind this job's band, as the card lists them under
    "Quellen": the pro's own country first, then the other country's, then
    pages cited without a figure for this job. Each keeps its URL, the figure
    as the page gives it (net, gross or unstated: `vat`), the unit, the date
    and the country.

    The figure stays in German whatever the interface language: it is a
    quotation from a German-language page, not catalogue wording."""
    def rank(s):
        if not s.get("figure"):
            return 2
        return 0 if s.get("country") in (country, "AT+DE") else 1

    return [{k: s.get(k, "") for k in ("url", "figure", "unit", "as_of", "vat", "country")}
            for s in sorted(job.get("sources") or [], key=rank)
            if isinstance(s, dict) and s.get("url")]


# ── Wave D words: the customer's words (cov-12, cov-17) ─────────────────
#
# The search the picker and `/api/estimate/jobs?q=` share, and the lead
# form a buyer-facing page can render. The JavaScript twin of `fold` and
# `search_match` is `searchJobs` in frontend/src/pages/pro/estimateCardLogic.js;
# both fold the same way so a query finds the same jobs on either side.

_FOLD_MAP = str.maketrans({"ß": "ss", "ä": "a", "ö": "o", "ü": "u"})


def fold(text: str) -> str:
    """Lower case without accents or umlauts, and with the typed-out umlaut
    ("ae", "oe", "ue") read as the letter: "Kueche", "Küche" and "kuche" are
    one word. Applied to both sides of a match, so the odd false fold
    ("Dauer" -> "daur") folds identically and still matches itself."""
    import unicodedata
    s = (text or "").lower().translate(_FOLD_MAP)
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    for a, b in (("ae", "a"), ("oe", "o"), ("ue", "u")):
        s = s.replace(a, b)
    return s


def search_match(query: str, words: list[str]) -> bool:
    """Every word of `query` appears in at least one of `words`, folded."""
    hay = " | ".join(fold(w) for w in words if w)
    needles = [w for w in fold(query).replace(",", " ").split() if w]
    return bool(needles) and all(n in hay for n in needles)


def search_rank(query: str, job: dict, lang: str = "de") -> Optional[int]:
    """Where `job` ranks for `query`, or None when it does not match (Wave E
    P04, innenausbau-11): 0 a label starts with the query; 1 a query of two
    or more words stands as one phrase in a label or an alias ("Wand
    entfernen" -> the Wand-abbrechen job, not the mould job that happens to
    hold both words); 2 every word in a label; 3 the rest. `searchJobs` in
    estimateCardLogic.js ranks the same way."""
    if not search_match(query, search_words(job, lang)):
        return None
    needles = [w for w in fold(query).replace(",", " ").split() if w]
    whole = " ".join(needles)
    raw = [job["label_de"], *(job.get("label_de_country") or {}).values()]
    labels = [fold(x) for x in [*raw, *(catalogue_i18n.translate(x, lang) for x in raw)] if x]
    aliases = [fold(x) for x in [*(job.get("aliases_de_at") or []),
                                 *(job.get("aliases_de_de") or [])] if x]
    if any(lbl.startswith(whole) for lbl in labels):
        return 0
    if len(needles) > 1 and any(whole in w for w in [*labels, *aliases]):
        return 1
    if all(any(n in lbl for lbl in labels) for n in needles):
        return 2
    return 3


def job_aliases(job: dict, country: str) -> list[str]:
    """What else a job is called: the customer's words for `country` first,
    then the other country's words and its labels."""
    other = "DE" if country == "AT" else "AT"
    own = job.get(f"aliases_de_{country.lower()}") or []
    theirs = job.get(f"aliases_de_{other.lower()}") or []
    labels = [job["label_de"], *(job.get("label_de_country") or {}).values()]
    out: list[str] = []
    for w in [*own, *theirs, *labels]:
        if w and w not in out:
            out.append(w)
    return out


def search_words(job: dict, lang: str = "de") -> list[str]:
    """Every word a pro or a customer could find this job by."""
    labels = [job["label_de"], *(job.get("label_de_country") or {}).values()]
    return [*labels, job["key"],
            *(catalogue_i18n.translate(lbl, lang) for lbl in labels),
            *(job.get("aliases_de_at") or []), *(job.get("aliases_de_de") or [])]


# Wave E P04 (buyer_vu-05): two questions every lead form asks first, about
# the customer rather than the job. Who orders decides gross or net, § 35a
# and § 35c, the KfW bonuses (only for the owner who lives there) and the
# Austrian Kesseltausch (private households); the building's age decides
# asbestos and lead notes. The answers go to the customer record, not to
# the estimate: `maps_to` "customer.type" (the `customer_type` enum,
# private / business) and "customer.baujahr"; on a job that asks the
# year itself the second goes straight to its "baujahr" answer.
Q_AUFTRAGGEBER = "Für wen ist der Auftrag?"
Q_BAUJAHR_GEBAEUDE = "Wann wurde das Gebäude ungefähr gebaut?"
AUFTRAGGEBER = [
    # value, label, customer.type, lives there itself (KfW bonuses, § 35c)
    ("eigentuemer_selbst", "Ich bin Eigentümer und wohne selbst dort", "private", True),
    ("mieter", "Ich wohne dort zur Miete", "private", False),
    ("vermieter", "Ich vermiete die Wohnung oder das Haus", "private", False),
    ("hausverwaltung", "Hausverwaltung oder Eigentümergemeinschaft", "business", False),
    ("gewerbe", "Firma, Büro oder Geschäft", "business", False),
    ("gastro", "Gastronomie oder Hotel", "business", False),
]


def global_questions(job: dict, lang: str = "de") -> list[dict]:
    """The customer questions that open every lead form, in `lang`. The
    year is left out where the job's own form already asks it."""
    t = catalogue_i18n.translate
    out = [{
        "key": "auftraggeber", "maps_to": "customer.type", "scope": "customer",
        "label_de": Q_AUFTRAGGEBER, "label": t(Q_AUFTRAGGEBER, lang),
        "type": "choice", "unit": "",
        "options": [{"value": v, "label_de": lbl, "label": t(lbl, lang),
                     "customer_type": ctype, "selbstnutzer": own}
                    for v, lbl, ctype, own in AUFTRAGGEBER],
    }]
    if not any(q.get("maps_to") == "baujahr" for q in job.get("buyer_questions") or []):
        has_own = any(q["key"] == "baujahr" for q in job.get("guided_form") or [])
        out.append({
            "key": "baujahr_gebaeude", "scope": "customer",
            "maps_to": "baujahr" if has_own else "customer.baujahr",
            "label_de": Q_BAUJAHR_GEBAEUDE, "label": t(Q_BAUJAHR_GEBAEUDE, lang),
            "type": "number", "unit": "Jahr"})
    return out


def customer_from_answers(answers: dict) -> dict:
    """What the two global answers say about the customer: `type` for the
    customer record (private / business), `auftraggeber`, `selbstnutzer`
    and `baujahr` where given. Unknown answers are left out."""
    out: dict = {}
    row = next((r for r in AUFTRAGGEBER if r[0] == (answers or {}).get("auftraggeber")), None)
    if row:
        out.update({"auftraggeber": row[0], "type": row[2], "selbstnutzer": row[3]})
    try:
        year = int(float((answers or {}).get("baujahr_gebaeude")))
    except (TypeError, ValueError):
        year = None
    if year and 1000 <= year <= 2100:
        out["baujahr"] = year
    return out


def lead_form(job: dict, lang: str = "de", country: str = "AT") -> dict:
    """The buyer questions and photo requests of one job, in `lang`.

    German stays beside every translation (`label_de`), as on the estimate:
    the answers are what a quote is later written from. Wave E P04: the
    customer questions (`global_questions`) come first."""
    t = catalogue_i18n.translate
    label = (job.get("label_de_country") or {}).get(country) or job["label_de"]
    return {
        "label_de": label,
        "label": t(label, lang),
        "buyer_questions": [*global_questions(job, lang), *[{
            **q,
            "label": t(q["label_de"], lang),
            **({"options": [{"value": v, "label_de": lbl, "label": t(lbl, lang)}
                            for v, lbl in q["options"]]} if q.get("options") else {}),
        } for q in job.get("buyer_questions") or []]],
        "photo_requests": [{"label_de": p, "label": t(p, lang)}
                           for p in job.get("photo_requests") or []],
    }

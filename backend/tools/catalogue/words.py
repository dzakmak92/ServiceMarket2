"""Catalogue Wave D, "words": the customer's and the country's words.

Four tables, read by `export.py` and written onto the jobs only where they
say something:

  · LABELS — a job, operation or question label that differs between Austria
    and Germany (E16: eng-15, calc-08, elek-17, san-15, inn-15). The catalogue
    keeps one `label_de`, the default for a quote whose country is not known;
    `label_de_country` holds the AT and/or DE wording, which the estimator
    prints when it knows the country (`estimator.label_for`). Only where the
    word really differs: "Sockelleisten" is "Sesselleisten" on an Austrian
    floor (daibau.at, parkett project "Sesselleisten, ca. 50 lfm", cited in
    inn-15), "Abstützung" is "Pölzung", the inner sill is "Fensterbrett", the
    roller shutter is "Rollbalken" and the stair well "Stiegenhaus".
  · ALIASES — what a customer types or says rather than what the trade calls
    it (cov-12): "Wasserhahn tropft" for an Armatur, "E-Check" for the
    E-Befund, "Sicherungskasten" for the Verteiler, "Klo verstopft". Exported
    as `aliases_de_at` / `aliases_de_de`; the picker search and
    `/api/estimate/jobs?q=` match them. Search words, never printed on a
    quote, so they are not translated.
  · BUYER_QUESTIONS and PHOTO_REQUESTS — for 30 offered jobs, two to four
    questions a customer can answer without a tradesperson beside them, each
    mapped onto an existing question key (`maps_to`) so the answer feeds the
    estimate unchanged, and what to photograph (cov-17). Which 30: there is no
    per-job request count anywhere in the review; the demand lists it cites
    are per trade (daibau.at Baukostenrechner "gefragteste Leistungen",
    Check24 "Beliebteste Dienstleistungen", Aroundhome "Beliebte Services",
    all fetched 2026-12, coverage/detail.json). The 30 are the everyday jobs
    of the trades on those lists that the picker offers: Maler, Fliesen,
    Boden, Elektriker, Sanitär/Bad, Heizung, Dach, Fenster, Garten and
    Reinigung.

Prices: nothing here touches an operation, a quantity or an answer's effect.
A buyer question only rewords a question the job already asks, and the
validation below fails the build if it names a question, an answer or an
operation that is not there.
"""
from schema import COND_UPLIFT, ACCESS_UPLIFT

# ── Per-country labels ───────────────────────────────────────────────────
#
# (job key, "job" | "op:<key>" | "q:<key>") -> {"AT": ..., "DE": ...}
LABELS = {
    # Floors (inn-15): AT "Sesselleisten".
    ("boden.belag_entfernen", "op:leisten"): {"AT": "Sesselleisten demontieren"},
    ("boden.laminat", "op:leisten"): {"AT": "Sesselleisten montieren"},
    ("boden.vinyl", "op:leisten"): {"AT": "Sesselleisten montieren"},
    ("boden.parkett", "op:leisten"): {"AT": "Sesselleisten montieren"},
    ("boden.teppich", "op:leisten"): {"AT": "Sesselleisten montieren"},
    ("boden.parkett_schleifen", "op:leisten"): {"AT": "Sesselleisten ab- und wieder anbauen"},
    ("boden.parkett_schleifen", "q:sockelleisten"): {"AT": "Sesselleisten ab- und wieder anbauen"},
    # Masonry (inn-15): AT "Pölzung" for the temporary propping.
    ("maurer.durchbruch", "op:statik"): {"AT": "Pölzung stellen"},
    # Sills (inn-15): the inner sill is the "Fensterbrett" in Austria; the
    # outer one stays "Fensterbank".
    ("steinmetz.fensterbank", "job"): {"AT": "Fensterbrett Naturstein tauschen"},
    ("steinmetz.fensterbank", "op:demontage"): {"AT": "Altes Fensterbrett entfernen"},
    ("fenster.tausch", "op:fensterbank"): {"AT": "Fensterbrett innen und Fensterbank außen"},
    ("fenster.tausch", "q:fensterbank"): {"AT": "Neues Fensterbrett innen und Fensterbank außen"},
    # Roller shutters: "Rollbalken" in Austria, "Rollladen" in Germany. The
    # default label carries both words; each country gets its own.
    ("fenster.rolladen", "job"): {"AT": "Vorbau-Rollbalken nachrüsten, elektrisch",
                                  "DE": "Vorbaurollladen nachrüsten, elektrisch"},
    ("fenster.rolladen", "op:element"): {"AT": "Vorbau-Rollbalken (Kasten, Panzer, Antrieb)"},
    ("montage.rollladen", "job"): {"AT": "Rollbalken reparieren oder Gurt tauschen",
                                   "DE": "Rollladen reparieren oder Gurt tauschen"},
    ("montage.rollladen", "q:zugang_kasten"): {"AT": "Rollbalkenkasten"},
    # Stair well: "Stiegenhaus" in Austria, "Treppenhaus" in Germany.
    ("reinigung.hausbetreuung", "job"): {"AT": "Stiegenhausreinigung (pro Besuch)",
                                         "DE": "Treppenhausreinigung (pro Besuch)"},
    ("reinigung.hausbetreuung", "op:reinigung"): {"AT": "Stiegenhaus reinigen"},
    # "Das Service" is Austrian; a German workshop sells an "Inspektion".
    ("kfz.service_klein", "job"): {"DE": "Kleine Inspektion (Öl und Filter)"},
    # Boiler: what an Austrian customer calls the Warmwasserspeicher (cov-12).
    ("sanitaer.boiler", "job"): {"AT": "Boiler tauschen (Warmwasserspeicher)"},
    ("sanitaer.boiler", "op:geraet"): {"AT": "Boiler (Warmwasserspeicher)"},
    # cov-12: "Thermenwartung" is the Austrian word; in Germany the job is
    # the Wartung of the Gastherme or the Heizung.
    ("sanitaer.therme_wartung", "job"): {"DE": "Wartung Gastherme (jährlich)"},
    # san-15: no ÖNORM on a German quote. DE names no standard rather than an
    # unchecked one.
    ("sanitaer.steigleitung", "op:daemmung"): {"DE": "Rohrdämmung"},
    # DIN 18040-2 "Barrierefreies Bauen – Planungsgrundlagen – Teil 2:
    # Wohnungen" (din.de, wdc-beuth:din21:142706210, opened 24.12.2026) is
    # the German counterpart of ÖNORM B 1600 for a flat.
    ("sanitaer.wanne_zu_dusche", "q:barrierefrei"): {"DE": "Barrierefrei nach DIN 18040-2?"},
    # elek-17. DE: the periodic test is DIN VDE 0105-100 — weka.de
    # "Wiederholungsprüfung neu geregelt: Die DIN VDE 0105-100/A1:2017-06"
    # (updated 16.06.2026, opened 24.12.2026): "Grundlage für die
    # wiederkehrende Prüfung elektrischer Anlagen"; DIN VDE 0100-600 is the
    # Erstprüfung. Sold in Germany as "E-Check".
    # AT: WKO "Prüfung elektrischer Anlagen und Dokumentation" (09.12.2023,
    # opened 24.12.2026) names "jedenfalls OVE E 8101" for testing, recurring
    # tests included. ÖVE/ÖNORM E 8001-6-62 (recurring tests) was withdrawn
    # on 01.01.2019 (austrian-standards.at shop entry), so the old label's
    # "ÖVE/ÖNORM E 8001" is not used any more.
    ("elektrik.e_befund", "job"): {"DE": "E-Check / Wiederholungsprüfung"},
    ("elektrik.e_befund", "op:messung"): {"AT": "Messungen nach OVE E 8101",
                                          "DE": "Messungen nach DIN VDE 0105-100"},
    ("elektrik.e_befund", "op:protokoll"): {"DE": "Prüfprotokoll"},
    ("elektrik.wohnung_neuinstallation", "op:pruefung"): {"DE": "Messung, Prüfprotokoll, Übergabe"},
    ("reinigung.schaedlinge", "op:befund"): {"DE": "Befallsermittlung und Ortung"},
    ("dach.kaminkehren", "job"): {"DE": "Schornstein kehren und messen"},
}

# ── Customer words ───────────────────────────────────────────────────────
#
# job key -> {"both": [...], "AT": [...], "DE": [...]}
ALIASES = {
    "sanitaer.armatur": {"both": ["Wasserhahn tauschen", "Wasserhahn tropft",
                                  "Mischbatterie tauschen"]},
    "sanitaer.rohrreinigung_waschbecken": {"both": ["Abfluss verstopft", "Waschbecken verstopft",
                                                    "Dusche läuft nicht ab", "Rohrreinigung"]},
    "sanitaer.rohrreinigung_wc": {"both": ["Klo verstopft", "WC verstopft", "Toilette verstopft"]},
    "sanitaer.wc_tauschen": {"both": ["Klo tauschen", "Toilette tauschen", "Hänge-WC"]},
    "sanitaer.spuelkasten": {"both": ["Klospülung kaputt", "Spülung läuft", "WC-Spülung reparieren"]},
    "sanitaer.boiler": {"both": ["Boiler tauschen", "kein Warmwasser"],
                        "AT": ["Boiler tropft", "Boiler kaputt"],
                        "DE": ["Warmwasserspeicher tauschen", "kein warmes Wasser"]},
    "sanitaer.therme_tausch": {"both": ["Therme tauschen", "Gastherme kaputt"],
                               "DE": ["Gasheizung erneuern", "Heizung tauschen"]},
    "sanitaer.therme_wartung": {"both": ["Thermenwartung"],
                                "AT": ["Thermenservice"],
                                "DE": ["Heizungswartung", "Gastherme warten"]},
    "sanitaer.rohrbruch": {"both": ["Wasserrohrbruch", "Wasserschaden", "Leitung undicht"]},
    "sanitaer.notdienst_anfahrt": {"both": ["Sanitär Notdienst"],
                                   "AT": ["Installateur Notdienst"],
                                   "DE": ["Klempner Notdienst"]},
    "sanitaer.waschtisch": {"both": ["Waschbecken tauschen"], "AT": ["Lavoir tauschen"]},
    "sanitaer.badewanne_tausch": {"both": ["Wanne tauschen"]},
    "sanitaer.wanne_zu_dusche": {"both": ["Dusche statt Wanne", "ebenerdige Dusche",
                                          "barrierefreie Dusche"]},
    "sanitaer.bad_komplett": {"both": ["Bad renovieren", "Badsanierung", "Badezimmer sanieren"]},
    "sanitaer.duschkabine": {"both": ["Duschwand", "Duschtrennwand"]},
    "sanitaer.waschmaschinenanschluss": {"both": ["Waschmaschine anschließen"]},
    "sanitaer.kamerabefahrung": {"both": ["Kanal-TV", "Rohrkamera"]},
    "sanitaer.steigleitung": {"both": ["Steigleitung erneuern", "Wasserleitung tauschen"],
                              "DE": ["Strangsanierung"]},
    "elektrik.e_befund": {"both": ["Elektroprüfung"],
                          "AT": ["Elektrobefund", "E-Befund"],
                          "DE": ["E-Check", "Elektro-Check"]},
    "elektrik.verteiler": {"both": ["Sicherungskasten erneuern"],
                           "AT": ["Verteilerkasten tauschen"],
                           "DE": ["Unterverteilung erneuern"]},
    "elektrik.verteiler_klein": {"both": ["Sicherungskasten erweitern", "Stromkreis nachrüsten"]},
    "elektrik.steckdose": {"both": ["Steckdose nachrüsten", "neue Steckdose"]},
    "elektrik.schalter_tauschen": {"both": ["Lichtschalter tauschen", "Steckdose kaputt"]},
    "elektrik.leuchte_montieren": {"both": ["Lampe aufhängen", "Lampe montieren",
                                            "Deckenlampe anschließen"]},
    "elektrik.stoerungssuche": {"both": ["Strom weg", "Sicherung fliegt raus", "FI löst aus",
                                         "Kurzschluss"]},
    "elektrik.herdanschluss": {"both": ["Herd anschließen", "Ceranfeld anschließen",
                                        "Induktionsfeld anschließen"]},
    "elektrik.wallbox": {"both": ["Ladestation E-Auto", "Ladestation"]},
    "elektrik.einbauspots": {"both": ["LED-Spots", "Deckenspots"]},
    "elektrik.gegensprechanlage": {"both": ["Klingel tauschen", "Türsprechanlage",
                                            "Videosprechanlage"]},
    "elektrik.datendose": {"both": ["LAN-Dose", "Netzwerkanschluss"]},
    "elektrik.aussensteckdose": {"both": ["Steckdose außen", "Steckdose Terrasse"]},
    "elektrik.wohnung_neuinstallation": {"both": ["Elektrik erneuern", "Leitungen erneuern",
                                                  "Wohnung neu verkabeln"]},
    "elektrik.geraetepruefung": {"DE": ["DGUV V3 Prüfung"]},
    "maler.innenanstrich": {"both": ["Wände streichen"],
                            "AT": ["Zimmer ausmalen", "ausmalen"],
                            "DE": ["Zimmer streichen"]},
    "maler.wohnung_komplett": {"AT": ["Wohnung ausmalen"],
                               "DE": ["Wohnung streichen", "Wohnung renovieren"]},
    "maler.decke": {"both": ["Decke streichen"]},
    "maler.fassade": {"both": ["Haus streichen", "Fassade streichen", "Außenanstrich"]},
    "maler.tapezieren": {"both": ["Tapezieren"]},
    "maler.tapete_entfernen": {"both": ["Tapete abreißen"]},
    "maler.schimmelsanierung": {"both": ["Schimmel entfernen", "Schimmel an der Wand"]},
    "maler.heizkoerper_lackieren": {"both": ["Heizkörper streichen"]},
    "maler.tuer_lackieren": {"both": ["Tür streichen"]},
    "maler.holzfenster_streichen": {"both": ["Fenster streichen"]},
    "maler.risse_sanieren": {"both": ["Risse in der Wand"]},
    "fliesen.verlegen_boden": {"both": ["Fliesen legen", "Boden fliesen", "Fliesenleger"]},
    "fliesen.verlegen_wand": {"both": ["Wand fliesen", "Bad fliesen"]},
    "fliesen.silikonfugen": {"both": ["Silikon erneuern", "Silikonfuge schimmelt"]},
    "fliesen.einzelne_ersetzen": {"both": ["Fliese kaputt", "Fliese gesprungen"]},
    "fliesen.sockelleisten": {"both": ["Sockelfliesen"]},
    "boden.laminat": {"both": ["Laminat legen", "Laminatboden"]},
    "boden.parkett": {"both": ["Parkett legen", "Holzboden"]},
    "boden.parkett_schleifen": {"both": ["Parkett schleifen", "Boden abschleifen",
                                         "Dielen schleifen"]},
    "boden.vinyl": {"both": ["Vinylboden", "Klickvinyl"]},
    "boden.teppich": {"both": ["Teppich verlegen"]},
    "boden.belag_entfernen": {"both": ["Boden rausreißen", "Teppich entfernen",
                                       "Laminat entfernen"]},
    "garten.rasenmaehen": {"both": ["Rasenmähen"]},
    "garten.hecke_schnitt": {"both": ["Heckenschnitt"]},
    "garten.baumfaellung": {"both": ["Baumfällung"]},
    "garten.baumschnitt": {"both": ["Baum schneiden", "Baumpflege"]},
    "garten.pflaster": {"both": ["Pflastern", "Einfahrt pflastern", "Hof pflastern"]},
    "garten.zaun": {"both": ["Zaun bauen", "Gartenzaun", "Doppelstabmattenzaun"]},
    "garten.laub": {"both": ["Laub entfernen", "Laub rechen"]},
    "garten.winterdienst": {"both": ["Schneeräumung", "Schnee räumen"]},
    "garten.rollrasen": {"both": ["Fertigrasen"]},
    "garten.terrasse_holz": {"both": ["Holzterrasse", "WPC-Terrasse"]},
    "dach.rinne": {"both": ["Regenrinne erneuern", "Dachrinne undicht"],
                   "AT": ["Spengler Dachrinne"],
                   "DE": ["Klempner Dachrinne"]},
    "dach.ziegel_umdecken": {"both": ["Dach neu decken"]},
    "dach.flachdach": {"both": ["Flachdach undicht", "Flachdach abdichten"]},
    "fenster.tausch": {"both": ["Fenster erneuern", "neue Fenster", "Kunststofffenster"]},
    "fenster.rolladen": {"AT": ["Rollbalken nachrüsten"],
                         "DE": ["Rollladen nachrüsten", "Rolladen"]},
    "montage.rollladen": {"AT": ["Rollbalken kaputt", "Rollbalkengurt"],
                          "DE": ["Rollladen kaputt", "Rollladengurt gerissen", "Rolladen"]},
    "heizung.heizkoerper": {"both": ["Radiator tauschen"]},
    "heizung.waermepumpe": {"both": ["Wärmepumpe", "Luftwärmepumpe"]},
    "heizung.fussbodenheizung": {"both": ["Fußbodenheizung nachrüsten"]},
    "heizung.kaminofen": {"both": ["Schwedenofen anschließen", "Ofen anschließen"]},
    "montage.moebel": {"both": ["Schrank aufbauen", "Möbel aufbauen"]},
    "montage.kueche": {"both": ["Küche aufbauen"]},
    "montage.tv_wandhalterung": {"both": ["Fernseher aufhängen", "TV an die Wand"]},
    "montage.schliesszylinder": {"both": ["Schloss tauschen", "Zylinder tauschen"]},
    "montage.regal": {"both": ["Regal aufhängen", "Hängeschrank aufhängen"]},
    "montage.stunde": {"both": ["Kleinreparaturen", "Handwerker Stunde"]},
    "montage.fliegengitter": {"both": ["Insektenschutz", "Insektengitter"]},
    "schluessel.tueroeffnung": {"both": ["Schlüsseldienst", "Tür zugefallen", "ausgesperrt"]},
    "reinigung.grundreinigung": {"both": ["Wohnungsreinigung", "Endreinigung Wohnung"]},
    "reinigung.fenster": {"both": ["Fenster putzen"]},
    "reinigung.bauendreinigung": {"both": ["Baureinigung", "Reinigung nach Renovierung"]},
    "reinigung.hausbetreuung": {"AT": ["Hausbetreuung", "Stiegenhaus putzen"],
                                "DE": ["Treppenhaus putzen"]},
    "reinigung.unterhalt_buero": {"both": ["Büroreinigung"]},
    "reinigung.schaedlinge": {"both": ["Kammerjäger", "Ungeziefer"]},
    "reinigung.polster": {"both": ["Teppich reinigen"]},
    "reinigung.polstermoebel": {"both": ["Sofa reinigen", "Couch reinigen"]},
    "sanitaer.dichtheitspruefung": {"both": ["Druckprobe"]},
    "glaser.scheibe": {"both": ["Glas tauschen", "Scheibe kaputt", "Fensterscheibe tauschen"]},
    # Heizung und Klima (Wave D newheat): held in a separate pending table
    # until those jobs existed; moved here in the Wave D merge.
    "klima.split_montage": {"both": ["Klimaanlage einbauen", "Klimaanlage montieren",
                                     "Klimagerät einbauen", "Split-Klima installieren",
                                     "Klima nachrüsten"]},
    "klima.wartung": {"both": ["Klimaanlage warten", "Klimaanlage reinigen", "Klimaservice",
                               "Klima desinfizieren"]},
    "heizung.notdienst_ausfall": {"both": ["Heizung geht nicht", "Heizung ausgefallen",
                                           "Heizung kalt", "Therme geht nicht", "Therme Störung",
                                           "Heizungsnotdienst",
                                           "kein Warmwasser und keine Heizung"]},
    "heizung.entlueften_check": {"both": ["Heizkörper entlüften", "Heizung entlüften",
                                          "Heizung gluckert", "Heizkörper wird nicht warm",
                                          "Heizungsdruck zu niedrig", "Heizungscheck"]},
    "heizung.thermostatventile": {"both": ["Thermostat tauschen", "Thermostatkopf wechseln",
                                           "Heizungsventil tauschen",
                                           "smarte Thermostate einbauen"]},
    "heizung.hydraulischer_abgleich": {"both": ["hydraulischer Abgleich",
                                                "Heizung einregulieren",
                                                "Heizkörper ungleich warm",
                                                "Abgleich für Förderung"]},
    "boiler.entkalken": {"AT": ["Boiler entkalken", "Boilerservice", "Boiler verkalkt",
                                "Warmwasserspeicher entkalken"],
                         "DE": ["Warmwasserspeicher entkalken", "Speicher entkalken",
                                "Opferanode tauschen"]},
}

# Wave E P04 (innenausbau-11, dach_fassade-19): words customers search for
# that found nothing, or found the wrong job ("Wand entfernen" found the mould
# job). Only words that failed `search_match` before; AT/DE wording from the
# measured search demand (DEMAND.md: "Rauchfangkehrer" AT, "Schornsteinfeger"
# DE). Merged onto rows that already exist, never replacing them.
_P04_ALIASES = {
    "abriss.nichttragende_wand": {"both": ["Wand entfernen", "Zwischenwand entfernen",
                                           "Wand abreißen"]},
    "maurer.durchbruch": {"both": ["Wand durchbrechen", "Türdurchbruch"]},
    "solar.pv_dach": {"both": ["Photovoltaik", "Solaranlage Strom"]},
    "dach.kaminkehren": {"both": ["Kaminkehrer"], "AT": ["Rauchfangkehrer"],
                         "DE": ["Schornsteinfeger"]},
    "maler.wdvs": {"both": ["Vollwärmeschutz", "Fassadendämmung", "Fassade dämmen"]},
    "garten.sichtschutz": {"both": ["Sichtschutzzaun"]},
    "umzug.wohnung": {"both": ["Umzugsfirma", "Umzugsunternehmen", "Umzugshelfer"],
                      "AT": ["Übersiedlung"]},
}
for _k, _row in _P04_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]

# ── What a customer is asked ─────────────────────────────────────────────
#
# Shared wording, so a sentence asked on eight jobs is translated once.
Q_WALL_M2 = "Wie viele Quadratmeter Wand sind es ungefähr? (Raumumfang mal Raumhöhe)"
Q_FLAT_M2 = "Wie groß ist die Wohnung (m² Wohnfläche)?"
Q_FLOOR_M2 = "Wie viele Quadratmeter Boden sind es ungefähr?"
Q_OCCUPIED = "Wohnt während der Arbeiten jemand in der Wohnung?"
Q_FLOOR = "In welchem Stock ist es, und gibt es einen Lift?"
Q_FURNITURE = "Stehen noch Möbel im Raum?"
Q_SUPPLY_FLOOR = "Besorgen Sie das Material (Fliesen oder Bodenbelag) selbst?"
Q_SUPPLY_PRODUCT = "Besorgen Sie das neue Produkt selbst?"
Q_UNDERFLOOR = "Was liegt jetzt am Boden?"
Q_ROOM = "In welchem Raum?"
Q_BUILT = "In welchem Jahr wurde das Haus ungefähr gebaut?"
Q_WHEN = "Wann soll jemand kommen?"
Q_PANEL_FUSES = "Wie viele Sicherungen hat der Sicherungskasten ungefähr?"

O_OCCUPIED = [("neubau", "Neubau, noch nicht bezogen"),
              ("renovierung_leer", "Nein, die Wohnung ist leer"),
              ("renovierung_bewohnt", "Ja, sie ist bewohnt"),
              ("altbau_bewohnt", "Ja, ein bewohnter Altbau")]
O_FLOOR = [("eg_oder_lift", "Erdgeschoss oder mit Lift"),
           ("og_ohne_lift", "Obergeschoss ohne Lift"),
           ("enge_treppe", "Ohne Lift, über eine enge Treppe")]
O_FURNITURE = [("leer", "Nein, der Raum ist leer"),
               ("teilweise", "Teilweise"),
               ("voll", "Ja, voll eingerichtet")]
O_UNDERFLOOR = [("estrich_alt", "Estrich oder Beton, eben"),
                ("fliesen_bestand", "Alte Fliesen"),
                ("holzdielen", "Holzdielen"),
                ("unbekannt", "Weiß ich nicht")]
O_WALL = [("putz_gestrichen", "Gestrichen und intakt"),
          ("raufaser", "Raufasertapete"),
          ("schadhaft", "Risse oder abblätternde Farbe"),
          ("altbau_leimfarbe", "Alte Farbe, die beim Darüberwischen abfärbt"),
          ("gipskarton_neu", "Neue Gipskartonwand")]
O_SUPPLY_PRODUCT = [("kunde", "Ja, ich besorge es selbst"),
                    ("installateur", "Nein, bitte mitbringen")]

P_ROOM = "Den ganzen Raum, von der Tür aus fotografiert"
P_ROOMS = "Jeden Raum einmal, von der Tür aus fotografiert"
P_DAMAGE = "Schäden aus der Nähe (Risse, Flecken, abblätternde Farbe)"
P_FLOOR = "Den Boden, ganzer Raum"
P_THRESHOLD = "Türschwellen und Übergänge zu anderen Räumen"
P_PANEL = "Den geöffneten Sicherungskasten"
P_PLATE = "Das Typenschild des Geräts"
P_DEVICE = "Das ganze Gerät mit den Anschlüssen"
P_BATH = "Das ganze Bad, von der Tür aus fotografiert"
P_GARDEN_WAY = "Den Weg von der Straße oder vom Tor zum Garten"

# A question: (maps_to, label_de, [(value, label_de or None)] or None).
# `maps_to` is a key of the job's own form, "qty" on a job whose quantity
# is the survey's own field, or "condition"/"access" (the shared axes). A
# None option label reuses the label the pro's form already shows.
BUYER_QUESTIONS = {
    "maler.innenanstrich": [
        ("wandflaeche", Q_WALL_M2, None),
        ("untergrund", "Wie sehen die Wände jetzt aus?", O_WALL),
        ("moebel", Q_FURNITURE, O_FURNITURE),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
    ],
    "maler.wohnung_komplett": [
        ("wohnflaeche", Q_FLAT_M2, None),
        ("raumhoehe", "Wie hoch sind die Räume?", [("bis_2_60", None), ("bis_3_20", None),
                                                   ("ueber_3_20", None)]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
        ("farbwechsel", "Soll eine deutlich andere Farbe als bisher an die Wände?", None),
    ],
    "maler.fassade": [
        ("qty", "Wie viele Quadratmeter Fassade sind es ungefähr?", None),
        ("hoehe", "Wie viele Geschosse hat das Haus?", [("bis_2", None), ("bis_4", None),
                                                        ("ueber_4", None)]),
        ("untergrund_aussen", "Färbt die Fassade ab, wenn Sie mit der Hand darüberstreichen?",
         [("putz_kreidend", "Ja, sie färbt ab"), ("putz_intakt", "Nein")]),
    ],
    "maler.schimmelsanierung": [
        ("flaeche", "Wie groß ist die befallene Fläche ungefähr (m²)?", None),
        ("ursache", "Gab es einen Wasserschaden?",
         [("wasserschaden", "Ja, einen Wasserschaden"), ("unbekannt", "Nein oder weiß ich nicht")]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "reinigung.grundreinigung": [
        ("flaeche", Q_FLAT_M2, None),
        ("umfang", "Was soll gereinigt werden?", [("standard", None), ("mit_fenster", None),
                                                  ("komplett", None)]),
        ("condition", "Wie stark ist die Wohnung verschmutzt?",
         [("neubau", None), ("renovierung_leer", None), ("renovierung_bewohnt", None),
          ("altbau_bewohnt", None)]),
    ],
    "fliesen.verlegen_boden": [
        ("qty", Q_FLOOR_M2, None),
        ("untergrund", Q_UNDERFLOOR, O_UNDERFLOOR),
        ("raum", Q_ROOM, [("wohnraum", None), ("kueche", None), ("bad", None), ("aussen", None)]),
        ("belag_bauseits", Q_SUPPLY_FLOOR, None),
    ],
    "fliesen.verlegen_wand": [
        ("qty", "Wie viele Quadratmeter Wand sollen gefliest werden?", None),
        ("raum", Q_ROOM, [("wohnraum", None), ("kueche", None), ("bad", None)]),
        ("belag_bauseits", Q_SUPPLY_FLOOR, None),
    ],
    "fliesen.silikonfugen": [
        ("laenge", "Wie viele Meter Silikonfuge sind es ungefähr?", None),
        ("schimmel", "Ist die Fuge schwarz oder schimmelig?", None),
        ("raum", Q_ROOM, [("bad", None), ("kueche", None), ("wohnraum", None), ("aussen", None)]),
    ],
    "boden.laminat": [
        ("qty", Q_FLOOR_M2, None),
        ("untergrund", Q_UNDERFLOOR, O_UNDERFLOOR),
        ("fussbodenheizung", "Gibt es eine Fußbodenheizung?", None),
        ("belag_bauseits", Q_SUPPLY_FLOOR, None),
    ],
    "boden.vinyl": [
        ("qty", Q_FLOOR_M2, None),
        ("untergrund", Q_UNDERFLOOR, O_UNDERFLOOR),
        ("fussbodenheizung", "Gibt es eine Fußbodenheizung?", None),
        ("belag_bauseits", Q_SUPPLY_FLOOR, None),
    ],
    "boden.parkett_schleifen": [
        ("qty", Q_FLOOR_M2, None),
        ("zustand_belag", "Wie stark ist der Boden abgenutzt?",
         [("leicht", None), ("stark", None), ("lack_alt", None)]),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
    ],
    "elektrik.steckdose": [
        ("anzahl", "Wie viele Steckdosen sollen dazukommen?", None),
        ("wand", "Woraus ist die Wand?",
         [("hohlwand", "Gipskarton, klingt hohl"), ("ziegel", None), ("beton", None)]),
        ("baujahr", Q_BUILT, None),
    ],
    "elektrik.stoerungssuche": [
        ("symptom", "Was ist passiert?",
         [("fi_faellt", "Der FI-Schalter springt heraus"),
          ("kein_strom", "Ein Raum hat keinen Strom"),
          ("teilausfall", "Mehrere Steckdosen oder Lampen gehen nicht"),
          ("flackern", "Das Licht flackert")]),
        ("zeit", Q_WHEN, [("regulaer", "An einem Werktag"),
                          ("nacht_sonntag", "Sofort, auch nachts oder am Sonntag")]),
    ],
    "elektrik.e_befund": [
        ("objekt", "Um welches Objekt geht es?", [("wohnung", None), ("haus", None),
                                                  ("gewerbe", None)]),
        ("anlass", "Wofür brauchen Sie die Prüfung?", [("verkauf", None), ("periodisch", None),
                                                       ("schaden", None)]),
        ("stromkreise", Q_PANEL_FUSES, [("bis_12", None), ("13_24", None), ("ueber_24", None)]),
    ],
    "elektrik.wallbox": [
        ("entfernung", "Wie viele Meter sind es vom Sicherungskasten bis zum Stellplatz?", None),
        ("verlegung", "Wo soll das Kabel laufen?",
         [("aufputz", "Sichtbar an der Wand"), ("unterputz", "In der Wand"),
          ("erdverlegt", "Unter der Erde, zu einer getrennten Garage")]),
        ("liefern", "Sollen wir die Wallbox mitbringen?", None),
    ],
    "elektrik.verteiler": [
        ("stromkreise", Q_PANEL_FUSES, None),
        ("altanlage", "Wie alt ist die Elektrik?",
         [("modern", "Neuer, mit FI-Schalter"),
          ("mit_pe", "Älter, Steckdosen mit Schutzkontakt"),
          ("klassisch_null", "Sehr alt, Steckdosen ohne Schutzkontakt"),
          ("unbekannt", "Weiß ich nicht")]),
    ],
    "sanitaer.armatur": [
        ("qty", "Wie viele Armaturen sollen getauscht werden?", None),
        ("art", "Welche Armatur?",
         [("waschtisch", "Am Waschbecken"), ("kueche", "In der Küche"),
          ("dusche_ap", "Dusche oder Wanne, sichtbar an der Wand"),
          ("dusche_up", "Dusche oder Wanne, in die Wand eingebaut")]),
        ("liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT),
    ],
    "sanitaer.rohrreinigung_waschbecken": [
        ("art", "Was ist verstopft?", [("waschbecken", None), ("dusche", None), ("kueche", None)]),
        ("dauer", "Seit wann?", [("akut", None), ("wiederkehrend", None)]),
    ],
    "sanitaer.rohrreinigung_wc": [
        ("umfang", "Laufen auch andere Abflüsse schlecht ab?",
         [("einzeln", "Nein, nur das WC"), ("mehrere", "Ja, auch andere Abflüsse")]),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)]),
    ],
    "sanitaer.wc_tauschen": [
        ("montageart", "Was für ein WC haben Sie jetzt?",
         [("wandhaengend_bestand", "Es hängt an der Wand"),
          ("stand", "Es steht am Boden"),
          ("umbau_wandhaengend", "Es steht am Boden und soll an die Wand")]),
        ("spuelkasten", "Wo ist der Spülkasten?",
         [("unterputz_bleibt", "In der Wand"), ("aufputz", "Sichtbar über dem WC")]),
        ("liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT),
    ],
    "sanitaer.boiler": [
        ("liter", "Wie viele Liter fasst der Speicher? (steht am Typenschild)",
         [("bis_30", None), ("80_120", None), ("150_200", None)]),
        ("energie", "Wie wird das Wasser erwärmt?",
         [("elektro", None), ("indirekt", None), ("waermepumpe", None)]),
        ("montage", "Hängt der Speicher an der Wand oder steht er am Boden?",
         [("wand", "An der Wand"), ("stand", "Am Boden")]),
    ],
    "sanitaer.therme_wartung": [
        ("typ", "Was für ein Gerät haben Sie?", [("gas", None), ("brennwert", None)]),
        ("letzte", "Wann war die letzte Wartung?", [("unter_2j", None), ("ueber_2j", None)]),
    ],
    "sanitaer.wanne_zu_dusche": [
        ("baujahr", Q_BUILT, None),
        ("barrierefrei", "Soll die Dusche barrierefrei sein?", None),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "sanitaer.bad_komplett": [
        ("groesse", "Wie groß ist das Bad (m²)?", None),
        ("baujahr", Q_BUILT, None),
        ("zweitbad", "Gibt es ein zweites Bad oder WC?", None),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "garten.rasenmaehen": [
        ("flaeche", "Wie groß ist die Rasenfläche ungefähr (m²)?", None),
        ("haeufigkeit", "Wie oft soll gemäht werden?",
         [("einmalig", None), ("14_taegig", None), ("woechentlich", None)]),
        ("condition", "Wie hoch ist das Gras jetzt?",
         [("neubau", None), ("renovierung_leer", None), ("renovierung_bewohnt", None),
          ("altbau_bewohnt", None)]),
    ],
    "garten.hecke_schnitt": [
        ("laenge", "Wie lang ist die Hecke (Meter)?", None),
        ("hoehe", "Wie hoch ist die Hecke?", [("bis_150", None), ("bis_250", None),
                                              ("ueber_250", None)]),
        ("gruenschnitt", "Sollen wir den Schnitt mitnehmen?",
         [("abtransport", "Ja, bitte mitnehmen"), ("verbleibt", "Nein, er bleibt bei mir")]),
    ],
    "garten.pflaster": [
        ("flaeche", "Wie viele Quadratmeter sollen gepflastert werden?", None),
        ("belastung", "Wofür wird die Fläche genutzt?",
         [("fussweg", None), ("pkw", None), ("lkw", None)]),
        ("altbelag", "Was ist jetzt dort?", [("keiner", None), ("pflaster", None),
                                             ("asphalt_beton", None)]),
    ],
    "dach.rinne": [
        ("qty", "Wie viele Meter Dachrinne sind es ungefähr?", None),
        ("ri_material", "Aus welchem Material soll die neue Rinne sein?",
         [("zink", None), ("kupfer", None), ("kunststoff", None)]),
        ("ri_fallrohr", "Sollen auch die Fallrohre erneuert werden?",
         [("mit", "Ja"), ("ohne", "Nein, nur die Rinne")]),
    ],
    "fenster.tausch": [
        ("anzahl", "Wie viele Fenster sollen getauscht werden?", None),
        ("groesse", "Wie groß sind die Fenster?", [("klein", None), ("standard", None),
                                                   ("gross", None)]),
        ("rahmen", "Welches Material soll der neue Rahmen haben?",
         [("kunststoff", None), ("holz", None), ("holz_alu", None), ("alu", None)]),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "heizung.waermepumpe": [
        ("wp_abgabe", "Heizen Sie jetzt mit Heizkörpern oder mit Fußbodenheizung?",
         [("heizkoerper", None), ("fbh", None)]),
        ("wp_altanlage", "Was für eine Heizung haben Sie jetzt?",
         [("kessel", None), ("oeltank", None), ("keine", None)]),
    ],
}

PHOTO_REQUESTS = {
    "maler.innenanstrich": [P_ROOM, P_DAMAGE],
    "maler.wohnung_komplett": [P_ROOMS, P_DAMAGE],
    "maler.fassade": ["Jede Hausseite ganz, aus etwas Abstand",
                      "Die Oberfläche aus der Nähe, mit Schäden"],
    "maler.schimmelsanierung": ["Den Schimmel aus der Nähe",
                                "Die ganze Wand mit dem Befall, mit Fenster oder Ecke"],
    "reinigung.grundreinigung": [P_ROOMS, "Küche und Bad, je ein Foto"],
    "fliesen.verlegen_boden": [P_FLOOR, P_THRESHOLD],
    "fliesen.verlegen_wand": ["Die Wände, die gefliest werden sollen",
                              "Armaturen und Anschlüsse an diesen Wänden"],
    "fliesen.silikonfugen": ["Die Fugen aus der Nähe",
                             "Den ganzen Bereich (Dusche, Wanne oder Küche)"],
    "boden.laminat": [P_FLOOR, P_THRESHOLD],
    "boden.vinyl": [P_FLOOR, P_THRESHOLD],
    "boden.parkett_schleifen": [P_FLOOR, "Abgenutzte Stellen aus der Nähe"],
    "elektrik.steckdose": ["Die Stelle, an die die Steckdose kommen soll", P_PANEL],
    "elektrik.stoerungssuche": [P_PANEL],
    "elektrik.e_befund": [P_PANEL],
    "elektrik.wallbox": [P_PANEL, "Den Stellplatz und die Wand, an die die Wallbox soll"],
    "elektrik.verteiler": [P_PANEL, "Die Wand rund um den Sicherungskasten"],
    "sanitaer.armatur": ["Die Armatur und die Anschlüsse darunter"],
    "sanitaer.rohrreinigung_waschbecken": ["Den Abfluss und den Siphon darunter"],
    "sanitaer.rohrreinigung_wc": ["Das WC und den Raum"],
    "sanitaer.wc_tauschen": ["Das WC und den Raum", "Den Spülkasten oder die Drückerplatte"],
    "sanitaer.boiler": [P_PLATE, P_DEVICE],
    "sanitaer.therme_wartung": [P_PLATE, P_DEVICE],
    "sanitaer.wanne_zu_dusche": [P_BATH, "Die Wanne mit der Wand dahinter"],
    "sanitaer.bad_komplett": [P_BATH, "Jede Wand des Bads einzeln"],
    "garten.rasenmaehen": ["Den Rasen im Ganzen", P_GARDEN_WAY],
    "garten.hecke_schnitt": ["Die ganze Hecke von beiden Seiten", P_GARDEN_WAY],
    "garten.pflaster": ["Die ganze Fläche", P_GARDEN_WAY],
    "dach.rinne": ["Die Rinne und die Fallrohre von unten",
                   "Die Hausseite mit der Rinne, ganz im Bild"],
    "fenster.tausch": ["Jedes Fenster von innen, ganz im Bild", "Ein Fenster von außen"],
    "heizung.waermepumpe": ["Den Heizraum mit der alten Heizung",
                            "Die Außenwand, an der das Außengerät stehen könnte"],
}

# Wave E P12-data-dach-bau: the words, lead-form questions and photos of
# the new Dach, Überdachung, Dämmung, Keller, Putz, Beton, Abbruch, Asbest,
# Steinmetz and iSFP jobs. AT/DE wording from the measured search demand
# (DEMAND.md: "Terrassenüberdachung", "Vordach", "Pergola", "Carport",
# "Dachgaube", "Dachbegrünung"; AT "Spengler", "Rauchfang", DE "Klempner").
_P12_ALIASES = {
    "dach.rinne_reinigen": {"both": ["Dachrinne reinigen", "Rinne reinigen",
                                     "Dachrinnenreinigung", "Regenrinne reinigen"],
                            "AT": ["Spengler Rinne reinigen"]},
    "dach.reparatur": {"both": ["Dach undicht", "Dachziegel kaputt", "Sturmschaden Dach",
                                "Dachreparatur", "Dach reparieren"]},
    "dach.wartung": {"both": ["Dachwartung", "Dach kontrollieren", "Dachinspektion"]},
    "dach.reinigung": {"both": ["Dach reinigen", "Dachreinigung", "Moos vom Dach entfernen",
                                "Dach beschichten"]},
    "dach.schneefang": {"both": ["Schneefanggitter", "Schneefang nachrüsten"],
                        "AT": ["Schneerechen", "Schneestopper"]},
    "dach.begruenung": {"both": ["Dachbegrünung", "Gründach", "Flachdach begrünen",
                                 "Garagendach begrünen"]},
    "ueberdachung.terrassendach": {"both": ["Terrassenüberdachung", "Terrassendach",
                                            "Überdachung Terrasse", "Glasdach Terrasse"]},
    "ueberdachung.carport": {"both": ["Carport", "Carport bauen", "Doppelcarport",
                                      "Autounterstand"]},
    "ueberdachung.lamellenpergola": {"both": ["Pergola", "Lamellendach", "Lamellenpergola",
                                              "bioklimatische Pergola"]},
    "montage.ueberdachung_bausatz": {"both": ["Carport Bausatz aufbauen",
                                              "Terrassenüberdachung montieren lassen",
                                              "Pergola aufbauen"]},
    "vordach.montage": {"both": ["Vordach", "Vordach Haustür", "Glasvordach",
                                 "Vordach montieren"]},
    "dach.gaube": {"both": ["Dachgaube", "Gaube einbauen", "Schleppgaube"]},
    "daemmung.oberste_geschossdecke": {"both": ["oberste Geschossdecke dämmen",
                                                "Dachboden dämmen", "Speicher dämmen"],
                                       "AT": ["Dachboden isolieren"]},
    "daemmung.kellerdecke": {"both": ["Kellerdecke dämmen", "Kellerdeckendämmung"],
                             "AT": ["Kellerdecke isolieren"]},
    "daemmung.kerndaemmung": {"both": ["Kerndämmung", "Einblasdämmung", "Hohlwand dämmen"]},
    "daemmung.zwischensparren": {"both": ["Zwischensparrendämmung", "Dachschräge dämmen",
                                          "Dach von innen dämmen", "Dachgeschoss ausbauen"],
                                 "AT": ["Dachschräge isolieren"]},
    "maurer.horizontalsperre": {"both": ["Horizontalsperre", "aufsteigende Feuchtigkeit",
                                         "feuchte Wände", "nasse Mauer"]},
    "maurer.kellerabdichtung_innen": {"both": ["Keller abdichten", "feuchter Keller",
                                               "Kellerwand abdichten innen"]},
    "maurer.kellerabdichtung_aussen": {"both": ["Keller von außen abdichten",
                                                "Kellerabdichtung außen", "Keller aufgraben"]},
    "putz.innenputz": {"both": ["Wand verputzen", "Innenputz", "Wände verputzen",
                                "Gipsputz"]},
    "putz.fassade_verputzen": {"both": ["Fassade verputzen", "Außenputz", "Hausputz erneuern"],
                               "AT": ["Fassade neu verputzen"]},
    "beton.kernbohrung": {"both": ["Kernbohrung", "Loch in Betonwand bohren",
                                   "Wanddurchbruch Dunstabzug"]},
    "beton.bodenplatte": {"both": ["Bodenplatte", "Fundament Gartenhaus", "Betonplatte gießen"]},
    "abriss.entkernung": {"both": ["Entkernung", "Wohnung entkernen", "Haus entkernen"]},
    "abriss.gebaeude": {"both": ["Garage abreißen", "Gartenhaus abreißen",
                                 "Nebengebäude abreißen"]},
    "asbest.probe_analyse": {"both": ["Asbest Probe", "Asbesttest", "Asbest prüfen lassen"]},
    "asbest.sanierung_boden": {"both": ["Asbest entfernen", "Floor-Flex-Platten entfernen",
                                        "Asbestsanierung"]},
    "steinmetz.grabmal_neu": {"both": ["Grabstein", "Grabstein kaufen", "Grabmal"]},
    "steinmetz.nachbeschriftung": {"both": ["Grabstein nachbeschriften", "Nachbeschriftung",
                                            "Grabinschrift"]},
    "steinmetz.grabmal_abbau": {"both": ["Grabstein entfernen", "Grabauflösung",
                                         "Grabmal abbauen"]},
    "gutachter.energieberatung_isfp": {"both": ["Energieberatung", "Sanierungsfahrplan"],
                                       "DE": ["iSFP"]},
}
for _k, _row in _P12_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row

_P12_OPTS_DACHNEIGUNG = [("eg_oder_lift", None), ("og_ohne_lift", None), ("enge_treppe", None)]
_P12_BUYER = {
    "dach.rinne_reinigen": [
        ("qty", "Wie viele Meter Dachrinne sind es ungefähr?", None),
        ("rr_verschmutzung", "Wie stark ist die Rinne verschmutzt?",
         [("leicht", None), ("mittel", None), ("stark", None)]),
        ("rr_fallrohre", "Wie viele Fallrohre sollen mitgereinigt werden?", None),
    ],
    "dach.reparatur": [
        ("dr_art", "Was ist am Dach kaputt?",
         [("ziegel", None), ("undicht", None), ("sturm", None)]),
        ("zeit", Q_WHEN, [("regulaer", "An einem Werktag"),
                          ("nacht_sonntag", "Sofort, auch nachts oder am Sonntag")]),
    ],
    "dach.wartung": [
        ("dw_dachart", "Ist es ein Steildach oder ein Flachdach?",
         [("steildach", None), ("flachdach", None)]),
        ("dw_umfang", "Sollen kleine Schäden gleich behoben werden?",
         [("sicht", "Nein, nur prüfen"), ("kleinreparatur", "Ja, gleich mit reparieren")]),
    ],
    "dach.reinigung": [
        ("qty", "Wie groß ist die Dachfläche ungefähr (m²)?", None),
        ("dre_art", "Was soll gemacht werden?",
         [("einfach", None), ("moos", None), ("impraegnierung", None),
          ("beschichtung", None)]),
        ("access", "Wie steil ist das Dach?", _P12_OPTS_DACHNEIGUNG),
    ],
    "dach.schneefang": [
        ("sf_laenge", "Wie viele Meter Schneefanggitter brauchen Sie?", None),
        ("access", "Wie steil ist das Dach?", _P12_OPTS_DACHNEIGUNG),
    ],
    "dach.begruenung": [
        ("gb_flaeche", "Wie groß ist die Dachfläche (m²)?", None),
        ("gb_art", "Welche Begrünung wünschen Sie?", [("extensiv", None), ("intensiv", None)]),
    ],
    "ueberdachung.terrassendach": [
        ("tu_flaeche", "Wie groß soll die Überdachung werden (m²)?", None),
        ("tu_material", "Welche Ausführung wünschen Sie?",
         [("alu_glas", None), ("alu_stegplatte", None), ("holz_stegplatte", None),
          ("holz_glas", None), ("alu_lamelle", None)]),
        ("tu_bauart", "Wird die Überdachung an der Hauswand befestigt?",
         [("wand", "Ja, an der Hauswand"), ("freistehend", "Nein, freistehend")]),
    ],
    "ueberdachung.carport": [
        ("cp_typ", "Welchen Carport wünschen Sie?",
         [("einzel_holz", None), ("einzel_alu", None), ("doppel_holz", None),
          ("doppel_alu", None), ("abstellraum", None)]),
        ("cp_fundament", "Gibt es schon ein Fundament?",
         [("vorhanden", "Ja, oder ich lasse es selbst machen"),
          ("punkt", "Nein, bitte Punktfundamente"), ("platte", "Nein, bitte eine Bodenplatte")]),
    ],
    "ueberdachung.lamellenpergola": [
        ("lp_groesse", "Wie groß soll die Pergola werden?", [("3x3", None), ("3x4", None)]),
        ("lp_motor", "Sollen sich die Lamellen per Motor drehen?", None),
    ],
    "montage.ueberdachung_bausatz": [
        ("mb_art", "Was soll aufgebaut werden?",
         [("terrassendach", None), ("carport", None), ("pergola", None)]),
        ("access", "Wie kommt man mit dem Material zum Aufstellort?",
         [("eg_oder_lift", None), ("og_ohne_lift", None), ("enge_treppe", None)]),
    ],
    "vordach.montage": [
        ("vd_material", "Welches Vordach wünschen Sie?",
         [("glas", None), ("edelstahl_glas", None), ("holz", None), ("alu", None)]),
        ("vd_wdvs", "Ist die Fassade gedämmt (Vollwärmeschutz)?", None),
    ],
    "dach.gaube": [
        ("dg_art", "Welche Gaube wünschen Sie?",
         [("schlepp", None), ("satteldach", None), ("fertig", None)]),
        ("access", "Wie steil ist das Dach?", _P12_OPTS_DACHNEIGUNG),
    ],
    "daemmung.oberste_geschossdecke": [
        ("og_flaeche", "Wie groß ist der Dachboden (m²)?", None),
        ("og_ausfuehrung", "Soll der Dachboden danach begehbar sein?",
         [("nicht_begehbar", "Nein"), ("begehbar", "Ja, als Abstellfläche"),
          ("einblasen", "Bitte einblasen (Holzbalkendecke)")]),
    ],
    "daemmung.kellerdecke": [
        ("kd_flaeche", "Wie groß ist die Kellerdecke (m²)?", None),
        ("kd_material", "Haben Sie einen Wunsch beim Dämmstoff?",
         [("eps", None), ("mineralwolle", None), ("holzfaser", None)]),
    ],
    "daemmung.kerndaemmung": [
        ("kdm_flaeche", "Wie groß ist die Außenwandfläche ungefähr (m²)?", None),
        ("access", "Kommt man an die Fassade vom Boden aus heran?",
         [("eg_oder_lift", None), ("og_ohne_lift", None), ("enge_treppe", None)]),
    ],
    "daemmung.zwischensparren": [
        ("zs_flaeche", "Wie viele Quadratmeter Dachschräge sind es ungefähr?", None),
        ("zs_verfahren", "Ist die Dachschräge innen schon verkleidet und soll das bleiben?",
         [("matten", "Nein, bitte neu verkleiden"), ("einblasen", "Ja, bitte einblasen")]),
    ],
    "maurer.horizontalsperre": [
        ("hs_laenge", "Wie viele Meter Wand sind feucht?", None),
        ("hs_wand", "Woraus ist die Mauer?", [("ziegel", None), ("bruchstein", None)]),
    ],
    "maurer.kellerabdichtung_innen": [
        ("ki_flaeche", "Wie viele Quadratmeter Kellerwand sind feucht?", None),
        ("ki_altputz", "Ist auf der Wand alter Putz, der abbröckelt?", None),
    ],
    "maurer.kellerabdichtung_aussen": [
        ("ka_laenge", "Wie viele Meter Kellerwand sollen außen abgedichtet werden?", None),
        ("access", "Kommt ein Bagger bis an die Hauswand?",
         [("eg_oder_lift", None), ("og_ohne_lift", None), ("enge_treppe", None)]),
    ],
    "putz.innenputz": [
        ("ip_flaeche", Q_WALL_M2, None),
        ("ip_putzart", "Welchen Putz wünschen Sie?",
         [("gips", None), ("kalkzement", None), ("lehm", None)]),
        ("ip_altputz", "Muss alter Putz vorher abgeschlagen werden?", None),
    ],
    "putz.fassade_verputzen": [
        ("fp_flaeche", "Wie groß ist die Fassadenfläche ungefähr (m²)?", None),
        ("fp_umfang", "Was soll gemacht werden?",
         [("komplett", None), ("nur_oberputz", None), ("abschlagen", None)]),
    ],
    "beton.kernbohrung": [
        ("kb_durchmesser", "Wie groß soll das Loch sein?",
         [("d100", None), ("d150", None), ("d200", None)]),
        ("kb_ueberkopf", "Soll in die Decke gebohrt werden?", None),
    ],
    "beton.bodenplatte": [
        ("bp_flaeche", "Wie groß soll die Bodenplatte werden (m²)?", None),
        ("bp_daemmung", "Soll die Platte gedämmt werden (z. B. für ein beheiztes Gartenhaus)?",
         [("unbedaemmt", "Nein"), ("gedaemmt", "Ja")]),
    ],
    "abriss.entkernung": [
        ("en_flaeche", Q_FLAT_M2, None),
        ("en_umfang", "Soll auch der Putz runter?",
         [("ausbau", "Nein, nur Einbauten und Beläge"), ("mit_putz", "Ja, bis aufs Mauerwerk")]),
    ],
    "abriss.gebaeude": [
        ("ag_fundament", "Wie viele Quadratmeter Boden- oder Fundamentplatte sollen mit weg?",
         None),
        ("ag_asbest", "Wie viele Quadratmeter des Dachs sind aus Wellplatten (vor 1990)?", None),
    ],
    "asbest.probe_analyse": [
        ("qty", "Wie viele Stellen sollen geprüft werden?", None),
        ("ap_material", "Was soll auf Asbest geprüft werden?",
         [("boden", None), ("bauteil", None)]),
    ],
    "asbest.sanierung_boden": [
        ("ab_flaeche", "Wie viele Quadratmeter Boden sind es?", None),
        ("ab_kleber", "Ist unter dem Belag schwarzer Kleber?", None),
    ],
    "steinmetz.grabmal_neu": [
        ("gm_art", "Für welches Grab ist der Stein?",
         [("einzel", None), ("doppel", None), ("urne", None)]),
        ("gm_buchstaben", "Wie viele Buchstaben soll die Inschrift ungefähr haben?", None),
        ("gm_einfassung", "Wünschen Sie auch eine Grabeinfassung?", None),
    ],
    "steinmetz.nachbeschriftung": [
        ("nb_buchstaben", "Wie viele Buchstaben und Zahlen kommen dazu?", None),
        ("nb_aufarbeitung", "Soll der Stein dabei gereinigt und aufgearbeitet werden?", None),
    ],
    "steinmetz.grabmal_abbau": [
        ("qty", "Wie viele Grabsteine sollen abgebaut werden?", None),
        ("ga_einfassung", "Gibt es eine Einfassung oder Abdeckplatten?", None),
    ],
    "gutachter.energieberatung_isfp": [
        ("qty", "Für wie viele Gebäude?", None),
        ("is_objekt", "Um welches Gebäude geht es?",
         [("efh_einfach", None), ("efh_standard", None), ("efh_komplex", None),
          ("mfh_klein", None)]),
    ],
}
_P12_PHOTOS = {
    "dach.rinne_reinigen": ["Die Rinne vom Boden aus, mit Fallrohr",
                            "Die Bäume in der Nähe des Daches"],
    "dach.reparatur": ["Die Schadstelle, so nah wie möglich",
                       "Das ganze Dach von unten", "Feuchte Stellen innen, falls vorhanden"],
    "dach.wartung": ["Das ganze Dach von unten, jede Seite"],
    "dach.reinigung": ["Das ganze Dach von unten, jede Seite",
                       "Den Bewuchs aus der Nähe"],
    "dach.schneefang": ["Die Dachseite über dem Eingang oder Gehweg"],
    "dach.begruenung": ["Das Flachdach von oben", "Den Dachrand und den Abfluss"],
    "ueberdachung.terrassendach": ["Die Terrasse mit der Hauswand dahinter",
                                   "Die Hauswand dort, wo das Dach befestigt wird"],
    "ueberdachung.carport": ["Den Stellplatz, ganz im Bild",
                             "Den Boden am Stellplatz aus der Nähe"],
    "ueberdachung.lamellenpergola": ["Den geplanten Platz, ganz im Bild",
                                     "Den Boden am Aufstellort"],
    "montage.ueberdachung_bausatz": ["Den Bausatz bzw. das Datenblatt",
                                     "Den Aufstellort, ganz im Bild"],
    "vordach.montage": ["Die Haustür mit der Wand darüber",
                        "Die Fassade über der Tür aus der Nähe"],
    "dach.gaube": ["Die Dachseite, auf der die Gaube entstehen soll",
                   "Den Dachraum innen an dieser Stelle"],
    "daemmung.oberste_geschossdecke": ["Den Dachboden, ganz im Bild",
                                       "Den Boden des Dachbodens aus der Nähe"],
    "daemmung.kellerdecke": ["Die Kellerdecke mit Leitungen und Lampen"],
    "daemmung.kerndaemmung": ["Jede Hausseite ganz, aus etwas Abstand",
                              "Die Fassade aus der Nähe"],
    "daemmung.zwischensparren": ["Die Dachschräge innen, ganz im Bild",
                                 "Einen offenen Sparren, falls sichtbar"],
    "maurer.horizontalsperre": ["Die feuchte Wand mit dem Feuchterand",
                                "Den Sockel außen an derselben Stelle"],
    "maurer.kellerabdichtung_innen": ["Die feuchte Kellerwand, ganz im Bild",
                                      "Die feuchten Stellen aus der Nähe"],
    "maurer.kellerabdichtung_aussen": ["Die Hausseite mit dem feuchten Keller, außen",
                                       "Was am Boden vor der Wand liegt (Pflaster, Beet)"],
    "putz.innenputz": [P_ROOM, "Die Wand aus der Nähe"],
    "putz.fassade_verputzen": ["Jede Hausseite ganz, aus etwas Abstand",
                               "Den alten Putz aus der Nähe, mit Schäden"],
    "beton.kernbohrung": ["Die Stelle, an der gebohrt wird", "Die Wand oder Decke im Ganzen"],
    "beton.bodenplatte": ["Den Platz für die Bodenplatte, ganz im Bild",
                          "Den Weg von der Straße zum Platz"],
    "abriss.entkernung": [P_ROOMS, "Bad und Küche, je ein Foto"],
    "abriss.gebaeude": ["Das Gebäude von allen Seiten", "Das Dach aus der Nähe",
                        "Die Zufahrt zum Gebäude"],
    "asbest.probe_analyse": ["Das Verdachtsmaterial aus der Nähe"],
    "asbest.sanierung_boden": ["Den Boden im ganzen Raum",
                               "Eine Ecke, an der der Belag lose ist"],
    "steinmetz.grabmal_neu": ["Die Grabstelle, ganz im Bild"],
    "steinmetz.nachbeschriftung": ["Den ganzen Grabstein mit der Inschrift",
                                   "Die Schrift aus der Nähe"],
    "steinmetz.grabmal_abbau": ["Das ganze Grab mit Stein und Einfassung"],
    "gutachter.energieberatung_isfp": ["Das Haus von außen, jede Seite",
                                       "Den Heizraum mit der Heizung"],
}
for _k in _P12_BUYER:
    assert _k not in BUYER_QUESTIONS and _k not in PHOTO_REQUESTS, _k
BUYER_QUESTIONS.update(_P12_BUYER)
PHOTO_REQUESTS.update(_P12_PHOTOS)
# end Wave E P12-data-dach-bau

COUNTRIES = ("AT", "DE")


def label_country(job_key: str, where: str) -> dict:
    """The per-country labels for one job, operation or question, or {}."""
    return dict(LABELS.get((job_key, where)) or {})


def aliases(job_key: str) -> tuple[list, list]:
    """(aliases_de_at, aliases_de_de) for one job."""
    row = ALIASES.get(job_key) or {}
    both = list(row.get("both") or [])
    return both + list(row.get("AT") or []), both + list(row.get("DE") or [])


def _qty_key(job) -> str:
    """The job's own quantity question, as `estimator.qty_question` finds it:
    a number question on the job's unit that sets the quantity."""
    for q in job.guided_form:
        if q.affects == "qty" and q.type == "number" and q.unit == job.unit:
            return q.key
    return ""


def buyer_questions(job) -> list:
    """The exported buyer questions of one job (validated in `validate`)."""
    out = []
    by_key = {q.key: q for q in job.guided_form}
    for maps_to, label, options in BUYER_QUESTIONS.get(job.key) or []:
        q = by_key.get(maps_to)
        if q is not None:
            qtype, unit, offered = q.type, q.unit, dict(q.options)
        elif maps_to == "qty":
            qtype, unit, offered = "number", job.unit, {}
        else:  # condition / access: the shared axis
            qtype, unit, offered = "choice", "", None
        row = {"key": maps_to, "maps_to": maps_to, "label_de": label,
               "type": qtype, "unit": unit}
        if options is not None:
            if offered is None:
                import axes
                axis = (axes.CONDITION_AXES if maps_to == "condition"
                        else axes.ACCESS_AXES)[getattr(job, f"{maps_to}_axis")]
                offered = axis.options
            row["options"] = [[v, lbl if lbl is not None else offered[v]] for v, lbl in options]
        out.append(row)
    return out


def validate(jobs) -> None:
    """Every row names something the catalogue has, so a typo fails the
    build instead of silently printing the default label or asking a
    question whose answer the estimator ignores."""
    by_key = {j.key: j for j in jobs}
    problems = []
    for (jk, where), row in LABELS.items():
        j = by_key.get(jk)
        if j is None:
            problems.append(f"LABELS: no job {jk}")
            continue
        if set(row) - set(COUNTRIES) or not row:
            problems.append(f"LABELS {jk}/{where}: countries {sorted(row)}")
        kind, _, key = where.partition(":")
        if kind == "op" and not any(o.key == key for o in j.operations):
            problems.append(f"LABELS {jk}: no operation {key}")
        elif kind == "q" and not any(q.key == key for q in j.guided_form):
            problems.append(f"LABELS {jk}: no question {key}")
        elif kind not in ("job", "op", "q"):
            problems.append(f"LABELS {jk}: unknown target {where}")
    for jk in ALIASES:
        if jk not in by_key:
            problems.append(f"ALIASES: no job {jk}")
    for jk, rows in BUYER_QUESTIONS.items():
        j = by_key.get(jk)
        if j is None:
            problems.append(f"BUYER_QUESTIONS: no job {jk}")
            continue
        if not 2 <= len(rows) <= 4:
            problems.append(f"BUYER_QUESTIONS {jk}: {len(rows)} questions, want 2-4")
        own = {q.key: q for q in j.guided_form}
        seen = set()
        for maps_to, _label, options in rows:
            if maps_to in seen:
                problems.append(f"BUYER_QUESTIONS {jk}: {maps_to} asked twice")
            seen.add(maps_to)
            if maps_to in own:
                q = own[maps_to]
                offered = {v for v, _ in q.options}
                if q.type == "choice" and options is None:
                    problems.append(f"BUYER_QUESTIONS {jk}/{maps_to}: a choice needs its options")
                if q.type != "choice" and options is not None:
                    problems.append(f"BUYER_QUESTIONS {jk}/{maps_to}: options on a {q.type}")
            elif maps_to == "qty":
                if _qty_key(j):
                    problems.append(f"BUYER_QUESTIONS {jk}: 'qty' on a job whose quantity "
                                    f"is {_qty_key(j)!r}")
                offered = set()
            elif maps_to in ("condition", "access"):
                if getattr(j, f"{maps_to}_axis") == "none":
                    problems.append(f"BUYER_QUESTIONS {jk}: {maps_to} is not asked on this job")
                offered = set(COND_UPLIFT if maps_to == "condition" else ACCESS_UPLIFT)
            else:
                problems.append(f"BUYER_QUESTIONS {jk}: no question {maps_to}")
                continue
            for v, _lbl in options or []:
                if v not in offered:
                    problems.append(f"BUYER_QUESTIONS {jk}/{maps_to}: {v!r} is not an answer")
    for jk, photos in PHOTO_REQUESTS.items():
        if jk not in by_key:
            problems.append(f"PHOTO_REQUESTS: no job {jk}")
        if not photos:
            problems.append(f"PHOTO_REQUESTS {jk}: empty")
    if set(BUYER_QUESTIONS) != set(PHOTO_REQUESTS):
        problems.append("BUYER_QUESTIONS and PHOTO_REQUESTS cover different jobs: "
                        f"{sorted(set(BUYER_QUESTIONS) ^ set(PHOTO_REQUESTS))}")
    assert not problems, "words.py:\n  " + "\n  ".join(problems)

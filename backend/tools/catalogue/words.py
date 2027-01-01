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
    "sanitaer.waschmaschinenanschluss": {"both": ["Waschmaschinenanschluss herstellen",
                                                  "Waschmaschinenanschluss verlegen"]},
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
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)]),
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
         [("elektro", None), ("indirekt", None),
          ("waermepumpe", "Mit einer eigenen Wärmepumpe")]),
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
         [("zink", None), ("alu", None), ("kupfer", None), ("kunststoff", None)]),
        ("ri_fallrohr", "Sollen auch die Fallrohre erneuert werden?",
         [("mit", "Ja"), ("ohne", "Nein, nur die Rinne")]),
        ("ri_fallrohr_lfm", "Wie viele Meter Fallrohr sind es zusammen?", None),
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

# Wave E P06-data-maler-geruest (maler-19, maler-03/-04/-11, DEMAND.md):
# customer words for the Maler jobs that had none, the lead form of every
# Maler job, and the Austrian "Stiegenhaus". Search words follow the
# measured demand (cat-e/search/volumes.tsv: "Fassadenreinigung",
# "Garagenboden beschichten", "Epoxidharzboden", "Holzschutz", "Zaun
# lasieren", "Wände spachteln", "Geländer", "Mikrozement").
LABELS[("maler.treppenhaus", "job")] = {"AT": "Stiegenhaus streichen"}
LABELS[("maler.treppenhaus", "q:th_tueren")] = {"AT": "Wohnungstüren stiegenhausseitig lackieren"}
_P06_ALIASES = {
    "maler.fassade_reinigen": {"both": ["Fassadenreinigung", "Algen an der Fassade"]},
    "maler.bodenbeschichtung": {"both": ["Garagenboden beschichten", "Epoxidharzboden",
                                         "Kellerboden streichen"]},
    "maler.holzschutz": {"both": ["Holzschutz", "Zaun lasieren", "Gartenzaun streichen",
                                  "Holzfassade streichen", "Terrasse ölen"]},
    "maler.spachteln_q3": {"both": ["Wände spachteln", "Wand glatt spachteln"]},
    "maler.spachteln_q4": {"both": ["Streiflicht spachteln", "Wände spachteln Q4"]},
    "maler.designtapete": {"both": ["Vliestapete", "Fototapete", "Mustertapete"]},
    "maler.schimmel_putz": {"both": ["Schimmel im Putz", "Putz erneuern Schimmel"]},
    "maler.strukturputz": {"both": ["Reibeputz innen", "Dekorputz", "Spachteltechnik"]},
    "maler.treppenhaus": {"AT": ["Stiegenhaus streichen", "Stiegenhaus ausmalen"],
                          "DE": ["Treppenhaus renovieren", "Hausflur streichen"]},
    "maler.metall_lackieren": {"both": ["Geländer streichen", "Geländer lackieren",
                                        "Metallzaun streichen", "Garagentor streichen"]},
    "maler.dachuntersicht": {"both": ["Dachvorsprung streichen", "Dachüberstand streichen"]},
    "maler.mikrozement": {"both": ["Microzement", "Fugenlose Wand", "Fugenloser Boden",
                                   "Betonoptik Boden"]},
}
for _k, _row in _P06_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]

Q_CEILING_M2 = "Wie viele Quadratmeter Decke sind es ungefähr?"
Q_AREA_M2 = "Wie viele Quadratmeter sind es ungefähr?"
Q_COUNT_DOORS = "Wie viele Türen sind es?"
Q_SCAFFOLD = "Braucht es ein Gerüst?"
O_SCAFFOLD = [("noetig", "Ja, bitte mitbringen"), ("bauseits", "Ist schon vorhanden"),
              ("nicht_noetig", "Nein, eine Leiter reicht")]
P_FACADE = "Jede Hausseite ganz, aus etwas Abstand"
P_SURFACE = "Die Oberfläche aus der Nähe"
P_WOOD = "Das Holz aus der Nähe, mit verwitterten Stellen"
BUYER_QUESTIONS.update({
    "maler.decke": [
        ("qty", Q_CEILING_M2, None),
        ("untergrund", "Wie sieht die Decke jetzt aus?",
         [("putz_gestrichen", None), ("raufaser", None), ("schadhaft", None),
          ("altbau_leimfarbe", None)]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
        ("stuck", "Gibt es Stuck an der Decke?", None),
    ],
    "maler.spachteln_q3": [
        ("qty", Q_WALL_M2, None),
        ("untergrund", "Wie sehen die Wände jetzt aus?", O_WALL),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.spachteln_q4": [
        ("qty", Q_WALL_M2, None),
        ("untergrund", "Wie sehen die Wände jetzt aus?", O_WALL),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.tapete_entfernen": [
        ("qty", Q_WALL_M2, None),
        ("tapetenart", "Welche Tapete ist an der Wand?",
         [("raufaser_1x", None), ("raufaser_mehrfach", None), ("vlies", None),
          ("papier_alt", None)]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.tapezieren": [
        ("qty", Q_WALL_M2, None),
        ("tapete_typ", "Welche Tapete soll an die Wand?",
         [("raufaser", None), ("raufaser_vlies", None), ("glasfaser", None)]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.designtapete": [
        ("qty", Q_WALL_M2, None),
        ("tapete_typ", "Welche Tapete soll an die Wand?",
         [("vlies_uni", None), ("muster", None), ("design_foto", None)]),
        ("material_bauseits", "Haben Sie die Tapete schon gekauft?", None),
    ],
    "maler.tuer_lackieren": [
        ("anzahl", Q_COUNT_DOORS, None),
        ("altlack", "Wie sieht der Lack jetzt aus?",
         [("intakt", None), ("abblaetternd", None), ("furnier_roh", None)]),
        ("tuerart", "Wie sieht das Türblatt aus?", [("glatt", None), ("kassette_glas", None)]),
    ],
    "maler.heizkoerper_lackieren": [
        ("anzahl", "Wie viele Heizkörper sind es?", None),
        ("typ", "Was für Heizkörper sind es?",
         [("flach", None), ("rippen", None), ("guss_alt", None)]),
    ],
    "maler.holzfenster_streichen": [
        ("anzahl", "Wie viele Fenster sind es?", None),
        ("zustand_holz", "Wie sieht das Holz jetzt aus?",
         [("gut", None), ("verwittert", None), ("schaeden", None)]),
        ("seiten", "Sollen die Fenster innen, außen oder beidseitig gestrichen werden?",
         [("beidseitig", None), ("nur_aussen", None), ("nur_innen", None)]),
    ],
    "maler.schimmel_putz": [
        ("flaeche", "Wie groß ist die befallene Fläche ungefähr (m²)?", None),
        ("ursache", "Gab es einen Wasserschaden?",
         [("wasserschaden", "Ja, einen Wasserschaden"), ("unbekannt", "Nein oder weiß ich nicht")]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.strukturputz": [
        ("qty", Q_WALL_M2, None),
        ("art", "Welche Oberfläche wünschen Sie?",
         [("rollputz", None), ("reibeputz", None), ("spachtel_dekor", None)]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.risse_sanieren": [
        ("laenge", "Wie viele Meter Risse sind es zusammen ungefähr?", None),
        ("breite", "Wie breit sind die Risse?", [("bis_1", None), ("bis_3", None),
                                                 ("ueber_3", None)]),
    ],
    "maler.fassade_reinigen": [
        ("qty", "Wie viele Quadratmeter Fassade sind es ungefähr?", None),
        ("verschmutzung", "Was ist auf der Fassade?",
         [("staub", None), ("algen", None), ("graffiti", None)]),
        ("geruest", Q_SCAFFOLD, [("noetig", None), ("bauseits", None), ("nicht_noetig", None)]),
    ],
    "maler.wdvs": [
        ("qty", "Wie viele Quadratmeter Fassade sollen gedämmt werden?", None),
        ("daemmstoff", "Welcher Dämmstoff soll es sein?",
         [("eps", None), ("mineralwolle", None), ("holzfaser", None)]),
        ("geruest", Q_SCAFFOLD, O_SCAFFOLD),
    ],
    "maler.holzschutz": [
        ("qty", Q_AREA_M2, None),
        ("bauteil", "Was soll behandelt werden?",
         [("zaun", None), ("fassade", None), ("carport", None), ("terrassendielen", None)]),
        ("zustand_holz", "Wie sieht das Holz jetzt aus?",
         [("neu", None), ("lasiert_intakt", None), ("vergraut", None)]),
    ],
    "maler.bodenbeschichtung": [
        ("qty", Q_FLOOR_M2, None),
        ("untergrund_boden", "Was ist jetzt am Boden?",
         [("beton_neu", None), ("beton_alt", None), ("estrich", None), ("beschichtet", None)]),
        ("bb_system", "Welche Beschichtung soll es sein?",
         [("epoxid", None), ("betonfarbe", None)]),
    ],
    "maler.treppenhaus": [
        ("th_flaeche", "Wie viele Quadratmeter Wand und Decke sind es ungefähr?", None),
        ("untergrund", "Wie sehen die Wände jetzt aus?", O_WALL),
        ("th_handlauf", "Wie viele Meter Handlauf sollen lackiert werden?", None),
    ],
    "maler.metall_lackieren": [
        ("ml_flaeche", Q_AREA_M2, None),
        ("ml_bauteil", "Was soll lackiert werden?", [("gelaender", None), ("zaun", None)]),
        ("ml_zustand", "Wie sieht das Metall jetzt aus?", [("leicht", None), ("stark", None)]),
    ],
    "maler.dachuntersicht": [
        ("du_flaeche", "Wie viele Quadratmeter Untersicht sind es ungefähr?", None),
        ("du_material", "Woraus ist die Untersicht?", [("holz_lasur", None), ("putz_beton", None)]),
        ("geruest", Q_SCAFFOLD, O_SCAFFOLD),
    ],
    "maler.mikrozement": [
        ("mz_flaeche", Q_AREA_M2, None),
        ("mz_bereich", "Wo soll der Mikrozement hin?",
         [("boden", None), ("wand", None), ("nassbereich", None)]),
        ("mz_untergrund", "Was ist jetzt dort?",
         [("estrich_putz", None), ("fliesen", None), ("gipskarton", None)]),
    ],
})
# The façade now prices the scaffold it needs: the customer says which.
BUYER_QUESTIONS["maler.fassade"] = BUYER_QUESTIONS["maler.fassade"] + [
    ("geruest", Q_SCAFFOLD, O_SCAFFOLD)]
PHOTO_REQUESTS.update({
    "maler.decke": [P_ROOM, "Die Decke im Ganzen, mit Schäden aus der Nähe"],
    "maler.spachteln_q3": [P_ROOM, P_DAMAGE],
    "maler.spachteln_q4": [P_ROOM, P_DAMAGE],
    "maler.tapete_entfernen": [P_ROOM, "Die Tapete aus der Nähe, an einer Ecke angehoben"],
    "maler.tapezieren": [P_ROOM, P_DAMAGE],
    "maler.designtapete": [P_ROOM, "Die Wand, die tapeziert werden soll"],
    "maler.tuer_lackieren": ["Jede Tür ganz, von beiden Seiten", P_SURFACE],
    "maler.heizkoerper_lackieren": ["Jeden Heizkörper ganz", P_SURFACE],
    "maler.holzfenster_streichen": ["Jedes Fenster von innen, ganz im Bild", P_WOOD],
    "maler.schimmel_putz": ["Den Schimmel aus der Nähe",
                            "Die ganze Wand mit dem Befall, mit Fenster oder Ecke"],
    "maler.strukturputz": [P_ROOM, P_DAMAGE],
    "maler.risse_sanieren": ["Die Risse aus der Nähe, mit einem Maßstab daneben",
                             "Die ganze Wand mit den Rissen"],
    "maler.fassade_reinigen": [P_FACADE, P_SURFACE],
    "maler.wdvs": [P_FACADE, "Sockel, Fenster und Dachrand aus der Nähe"],
    "maler.holzschutz": ["Die ganze Fläche", P_WOOD],
    "maler.bodenbeschichtung": [P_FLOOR, P_SURFACE],
    "maler.treppenhaus": ["Das Treppenhaus von unten und von oben",
                          "Handlauf und Wände aus der Nähe"],
    "maler.metall_lackieren": ["Das ganze Bauteil", "Rostige Stellen aus der Nähe"],
    "maler.dachuntersicht": ["Die Untersicht von unten, ganz im Bild", P_FACADE],
    "maler.mikrozement": ["Die ganze Fläche", P_SURFACE],
})

# Wave E P07-data-boden-fliesen (fliesen_boden-16, the new floor jobs) ──
#
# Words customers search for (DEMAND.md: "Estrich verlegen", "Treppe
# renovieren", "Balkon sanieren", "Balkonabdichtung", "Parkett ölen",
# "Dusche abdichten", "Fliesen entfernen", "Fliesen auf Fliesen" ...), merged
# onto existing rows like the P04 block; the lead form and photos of the new
# jobs; the Austrian "Sesselleisten" on the new skirting job.
_P07_ALIASES = {
    "fliesen.verlegen_wand": {"both": ["Küchenrückwand fliesen", "Fliesenspiegel"]},
    "fliesen.verlegen_boden": {"both": ["Fliesen auf Fliesen"]},
    "fliesen.abdichtung": {"both": ["Dusche abdichten", "Bad abdichten"]},
    "fliesen.entfernen_duennbett": {"both": ["Fliesen entfernen", "Fliesen abschlagen"]},
    "fliesen.einzelne_ersetzen": {"both": ["Fliesen austauschen"]},
    "fliesen.treppe": {"both": ["Treppenstufen fliesen"]},
    "fliesen.terrasse": {"both": ["Terrassenfliesen verlegen", "Terrassenplatten verlegen"]},
    "fliesen.grossformat": {"both": ["Großformatfliesen", "XXL-Fliesen"]},
    "fliesen.mosaik": {"both": ["Mosaikfliesen"]},
    "fliesen.fugen_sanieren": {"both": ["Fugen erneuern", "Fliesenfugen sanieren"]},
    "abriss.estrich": {"both": ["Estrich raus", "Estrich entfernen", "Estrich herausreißen"]},
    "boden.parkett": {"both": ["Klickparkett", "Fischgrätparkett", "Massivholzdielen"]},
    "estrich.verlegen": {"both": ["Estrich legen", "Estrichleger", "Fließestrich"]},
    "boden.treppe_renovieren": {"both": ["Treppe renovieren", "Holztreppe abschleifen",
                                         "Treppe abschleifen", "Treppenstufen erneuern"]},
    "fliesen.balkon_sanierung": {"both": ["Balkonsanierung", "Balkonabdichtung",
                                          "Balkon abdichten"]},
    "fliesen.naturstein": {"both": ["Natursteinfliesen", "Marmorboden verlegen",
                                    "Granitfliesen"]},
    "boden.linoleum": {"both": ["Linoleumboden", "Linoleum legen"]},
    "boden.parkett_auffrischen": {"both": ["Parkett ölen", "Parkett nachölen", "Parkettpflege"]},
    "boden.sockelleisten": {"both": ["Fußleisten montieren"], "AT": ["Sesselleisten"]},
}
for _k, _row in _P07_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]
_P07_BUYER = {
    "estrich.verlegen": [
        ("qty", "Wie viele Quadratmeter Estrich sind es ungefähr?", None),
        ("es_fbh", "Kommt der Estrich auf eine Fußbodenheizung?", None),
        ("es_daemmung", "Soll darunter gedämmt werden?",
         [("keine", None), ("trittschall", None), ("waerme", None)]),
    ],
    "boden.treppe_renovieren": [
        ("tr_stufen", "Wie viele Stufen hat die Treppe?", None),
        ("tr_methode", "Was soll mit der Treppe passieren?",
         [("schleifen", None), ("renovierungsstufen", None), ("massivholz", None)]),
        ("tr_form", "Ist die Treppe gerade oder gewendelt?", [("gerade", None), ("gewendelt", None)]),
    ],
    "fliesen.balkon_sanierung": [
        ("qty", "Wie groß ist der Balkon (m²)?", None),
        ("bs_belag", "Welcher Belag soll auf den Balkon?",
         [("fliesen", None), ("wpc", None), ("beschichtung", None)]),
        ("bs_beton", "Ist der Beton unter dem Belag beschädigt?", None),
    ],
    "fliesen.naturstein": [
        ("qty", Q_FLOOR_M2, None),
        ("ns_abdichtung", "Ist es im Bad oder in der Dusche?", None),
        ("belag_bauseits", Q_SUPPLY_FLOOR, None),
    ],
    "boden.linoleum": [
        ("qty", Q_FLOOR_M2, None),
        ("ln_art", "Bahnenware oder Klick-Linoleum?", [("bahnen", None), ("klick", None)]),
        ("belag_bauseits", Q_SUPPLY_FLOOR, None),
    ],
    "boden.parkett_auffrischen": [
        ("qty", Q_FLOOR_M2, None),
        ("pa_oberflaeche", "Ist das Parkett geölt oder lackiert?",
         [("geoelt", None), ("lackiert", None)]),
        ("bo_moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "boden.sockelleisten": [
        ("qty", "Wie viele Meter Sockelleiste sind es ungefähr?", None),
        ("sl_alt", "Müssen alte Leisten entfernt werden?", None),
        ("sl_bauseits", "Besorgen Sie die Leisten selbst?", None),
    ],
}
_P07_PHOTOS = {
    "estrich.verlegen": [P_FLOOR, "Den Rohboden mit Leitungen oder Fußbodenheizung"],
    "boden.treppe_renovieren": ["Die ganze Treppe von unten", "Eine Stufe aus der Nähe"],
    "fliesen.balkon_sanierung": ["Den ganzen Balkon", "Schäden am Belag oder an der Unterseite"],
    "fliesen.naturstein": [P_FLOOR, P_THRESHOLD],
    "boden.linoleum": [P_FLOOR, P_THRESHOLD],
    "boden.parkett_auffrischen": [P_FLOOR, "Abgenutzte Stellen aus der Nähe"],
    "boden.sockelleisten": [P_FLOOR, "Eine Ecke mit den alten Leisten"],
}
assert not (set(_P07_BUYER) | set(_P07_PHOTOS)) & (set(BUYER_QUESTIONS) | set(PHOTO_REQUESTS))
BUYER_QUESTIONS.update(_P07_BUYER)
PHOTO_REQUESTS.update(_P07_PHOTOS)
_P07_LABELS = {
    ("boden.sockelleisten", "job"): {"AT": "Sesselleisten montieren (Holz oder MDF)"},
    ("boden.sockelleisten", "op:montage"): {"AT": "Sesselleisten zuschneiden und montieren"},
    ("boden.sockelleisten", "op:leiste"): {"AT": "Sesselleiste mit Ecken und Befestigung"},
    ("boden.sockelleisten", "op:demontage"): {"AT": "Alte Sesselleisten demontieren"},
    ("boden.linoleum", "op:leisten"): {"AT": "Sesselleisten montieren"},
}
assert not set(_P07_LABELS) & set(LABELS)
LABELS.update(_P07_LABELS)

# Wave E P08-data-sanitaer: words, buyer questions and photos of the new
# Sanitär jobs (sanitaer_gold_a.py, sanitaer_gold_b.py). AT/DE wording from
# the measured search demand (DEMAND.md: "Installateur" AT, "Klempner" DE).
# "Wasserhahn tropft" moves from the tap swap to the tap repair.
_P08_ALIASES = {
    "sanitaer.hebeanlage": {"both": ["Hebeanlage", "Hebeanlage einbauen", "Fäkalienhebeanlage",
                                     "Abwasserhebeanlage", "Hebeanlage tauschen"]},
    "sanitaer.hebeanlage_wartung": {"both": ["Hebeanlage warten", "Hebeanlage Wartung",
                                             "Wartung Fäkalienhebeanlage"]},
    "sanitaer.rueckstausicherung": {"both": ["Rückstauklappe", "Rückstausicherung",
                                             "Rückstauklappe einbauen", "Rückstauverschluss",
                                             "Kellerablauf Rückstauklappe"]},
    "sanitaer.rueckstau_wartung": {"both": ["Rückstauklappe warten", "Rückstausicherung Wartung",
                                            "Rückstauklappe reinigen"]},
    "sanitaer.enthaertung": {"both": ["Enthärtungsanlage", "Wasserenthärtungsanlage",
                                      "Entkalkungsanlage", "Enthärtungsanlage einbauen",
                                      "Wasser enthärten"]},
    "sanitaer.enthaertung_wartung": {"both": ["Enthärtungsanlage warten",
                                              "Enthärtungsanlage Wartung",
                                              "Wartung Entkalkungsanlage"]},
    "sanitaer.legionellenpruefung": {"both": ["Legionellenprüfung", "Legionellen", "Legionellentest",
                                              "Trinkwasseruntersuchung", "Trinkwasseranalyse"]},
    "sanitaer.leckortung": {"both": ["Leckortung", "Leckage finden", "Leck orten",
                                     "Wasserleck finden", "Rohrbruch orten", "Leckageortung"]},
    "sanitaer.durchlauferhitzer": {"both": ["Durchlauferhitzer", "Durchlauferhitzer tauschen",
                                            "Durchlauferhitzer installieren",
                                            "Durchlauferhitzer einbauen"]},
    "sanitaer.eckventil": {"both": ["Eckventil tauschen", "Eckventil undicht", "Eckventil tropft"]},
    "sanitaer.siphon": {"both": ["Siphon tauschen", "Siphon undicht", "Geruchsverschluss tauschen"]},
    "sanitaer.armatur_reparatur": {"both": ["Wasserhahn tropft", "Armatur reparieren",
                                            "Wasserhahn reparieren", "Armatur undicht"]},
    "sanitaer.bidet": {"both": ["Bidet montieren", "Bidet tauschen", "Bidet einbauen"]},
    "sanitaer.kuechenanschluss": {"both": ["Spüle anschließen", "Küchenspüle tauschen",
                                           "Spülbecken anschließen"]},
    "sanitaer.duschwanne_tausch": {"both": ["Duschwanne tauschen", "Duschtasse tauschen",
                                            "Duschwanne erneuern"],
                                   "AT": ["Duschtasse erneuern"]},
    "sanitaer.gaeste_wc": {"both": ["Gäste-WC renovieren", "Gäste-WC sanieren",
                                    "Gästetoilette renovieren", "Gäste WC erneuern"]},
}
for _k, _row in _P08_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row
# The tap repair has its own job now; the tap swap keeps "Wasserhahn tauschen".
ALIASES["sanitaer.armatur"]["both"].remove("Wasserhahn tropft")
# Sanitär audit: a kitchen tap is this job, not the sink's connection.
ALIASES["sanitaer.armatur"]["both"].append("Küchenarmatur tauschen")
# sanitaer-09 (DE): the lead ban makes the Strang renewal a search of its own.
ALIASES["sanitaer.steigleitung"]["DE"] = [*ALIASES["sanitaer.steigleitung"]["DE"],
                                          "Bleileitung austauschen", "Bleirohre tauschen"]
# heizung-20: a Brauchwasserwärmepumpe is one of the boiler's answers
# (`energie` = "waermepumpe"); the customer's words for it lead there.
ALIASES["sanitaer.boiler"]["both"] = [*ALIASES["sanitaer.boiler"]["both"],
                                      "Brauchwasserwärmepumpe", "Warmwasser-Wärmepumpe"]

_P08_BUYER = {
    "sanitaer.hebeanlage": [
        ("hb_typ", "Was soll die Anlage abpumpen?",
         [("faekalien", "Auch das Abwasser eines WCs"),
          ("schmutzwasser", "Nur Waschmaschine, Dusche oder Waschbecken")]),
        ("hb_alt", "Ist schon eine alte Hebeanlage da, die raus muss?", None),
        ("hb_schacht", "Soll die Anlage außen in einen Schacht?", None),
    ],
    "sanitaer.hebeanlage_wartung": [
        ("hw_objekt", "In welchem Gebäude steht die Anlage?",
         [("efh", None), ("mfh", None), ("gewerbe", None)]),
        ("hw_letzte", "Wann wurde die Anlage zuletzt gewartet?",
         [("unter_2j", None), ("ueber_2j", None)]),
        ("qty", "Wie viele Hebeanlagen sollen gewartet werden?", None),
    ],
    "sanitaer.rueckstausicherung": [
        ("rs_art", "Kommt im Keller auch das Abwasser eines WCs an?",
         [("mechanisch", "Nein, nur Bodenablauf, Dusche oder Waschmaschine"),
          ("elektrisch", "Ja, auch von einem WC")]),
        ("rs_boden", "Fehlt ein Kellerablauf, sodass der Boden geöffnet werden muss?", None),
        ("qty", "Wie viele Abläufe sollen gesichert werden?", None),
    ],
    "sanitaer.rueckstau_wartung": [
        ("rw_letzte", "Wann wurde die Rückstausicherung zuletzt gewartet?",
         [("unter_2j", None), ("ueber_2j", None)]),
        ("qty", "Wie viele Rückstausicherungen sollen gewartet werden?", None),
    ],
    "sanitaer.enthaertung": [
        ("en_liefert", "Haben Sie die Anlage schon gekauft?",
         [("kunde", "Ja, sie ist schon da"), ("installateur", "Nein, bitte mitbringen")]),
        ("access", "Wo soll die Anlage hin, und wie kommt man hin?", O_FLOOR),
    ],
    "sanitaer.enthaertung_wartung": [
        ("ew_letzte", "Wann wurde die Anlage zuletzt gewartet?",
         [("unter_2j", None), ("ueber_2j", None)]),
        ("qty", "Wie viele Anlagen sollen gewartet werden?", None),
    ],
    "sanitaer.legionellenpruefung": [
        ("lg_objekt", "Wie wird das Gebäude genutzt?",
         [("wohnen", None), ("gewerbe", None)]),
        ("lg_stellen", "Wie viele Proben sind vorgesehen (Anzahl Probenahmestellen)?", None),
        ("lg_befund", "Wurde bei der letzten Prüfung der Maßnahmenwert überschritten?", None),
    ],
    "sanitaer.leckortung": [
        ("lo_bericht", "Brauchen Sie einen schriftlichen Bericht für die Versicherung?", None),
        ("lo_verfahren", "Wissen Sie schon, welches Verfahren eingesetzt werden soll?",
         [("waermebild", None), ("tracergas", None), ("akustik", None)]),
    ],
    "sanitaer.durchlauferhitzer": [
        ("dh_leistung", "Wofür ist das Gerät?",
         [("klein", "Nur für ein Waschbecken"), ("kompakt", "Kleines Gerät, etwa 11 kW"),
          ("komfort", "Für Dusche oder Bad, 21 bis 27 kW")]),
        ("dh_neu", "Hängt dort heute noch kein Durchlauferhitzer?", None),
        ("dh_liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT),
    ],
    "sanitaer.eckventil": [
        ("qty", "Wie viele Eckventile sollen getauscht werden?", None),
        ("ev_absperr", "Lässt sich das Wasser in der Wohnung absperren?", None),
    ],
    "sanitaer.siphon": [
        ("qty", "Wie viele Siphons sollen getauscht werden?", None),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "sanitaer.armatur_reparatur": [
        ("qty", "Wie viele Armaturen tropfen oder sind undicht?", None),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "sanitaer.bidet": [
        ("bi_liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "sanitaer.kuechenanschluss": [
        ("ka_liefert", "Besorgen Sie Spüle und Armatur selbst?", O_SUPPLY_PRODUCT),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "sanitaer.duschwanne_tausch": [
        ("dw_liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "sanitaer.gaeste_wc": [
        ("gw_umfang", "Was soll erneuert werden?",
         [("teil", "WC, Waschbecken und die Fliesen am Waschbecken"),
          ("komplett", "Alles, auch alle Fliesen und ein Wand-WC")]),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
        ("access", Q_FLOOR, O_FLOOR),
    ],
}
_P08_PHOTOS = {
    "sanitaer.hebeanlage": ["Den Aufstellort im Keller mit Zulauf und Abfluss", P_PLATE],
    "sanitaer.hebeanlage_wartung": [P_DEVICE, P_PLATE],
    "sanitaer.rueckstausicherung": ["Den Kellerablauf bzw. den Bodenablauf von oben",
                                    "Den Raum, in dem der Ablauf liegt"],
    "sanitaer.rueckstau_wartung": ["Die Rückstausicherung mit geöffnetem Deckel"],
    "sanitaer.enthaertung": ["Die Wasserleitung beim Wasserzähler bzw. Hauswasseranschluss"],
    "sanitaer.enthaertung_wartung": [P_DEVICE, P_PLATE],
    "sanitaer.legionellenpruefung": ["Den Warmwasserspeicher mit Typenschild (Literangabe)"],
    "sanitaer.leckortung": ["Die feuchte Stelle bzw. den Wasserfleck",
                            "Den Wasserzähler, wenn er sich bei geschlossenen Hähnen dreht"],
    "sanitaer.durchlauferhitzer": [P_DEVICE, P_PLATE],
    "sanitaer.eckventil": ["Das Eckventil unter dem Waschbecken bzw. hinter dem WC"],
    "sanitaer.siphon": ["Den Siphon unter dem Becken"],
    "sanitaer.armatur_reparatur": ["Die Armatur von vorne, mit dem Markennamen falls sichtbar"],
    "sanitaer.bidet": ["Den Platz für das Bidet mit den Anschlüssen"],
    "sanitaer.kuechenanschluss": ["Den Unterschrank der Spüle mit den Anschlüssen geöffnet"],
    "sanitaer.duschwanne_tausch": ["Die Dusche mit der Wanne und den Fliesen ringsum"],
    "sanitaer.gaeste_wc": [P_ROOM],
}
for _k in _P08_BUYER:
    assert _k not in BUYER_QUESTIONS and _k not in PHOTO_REQUESTS, _k
BUYER_QUESTIONS.update(_P08_BUYER)
PHOTO_REQUESTS.update(_P08_PHOTOS)


# Wave E P09a (heizung_gold.py, heizung-18): the new heat jobs, the heat
# pump's source and meter, and the stove's lead form. Words from the
# measured demand (DEMAND.md: "Pelletsheizung", "Öltank entsorgen",
# "Wärmepumpe Wartung", "Schornstein sanieren"; AT "Rauchfang", DE
# "Schornstein").
_P09A_ALIASES = {
    "heizung.wartung": {"both": ["Wärmepumpe Wartung", "Wartung Wärmepumpe",
                                 "Ölheizung Wartung", "Pelletheizung Wartung"],
                        "AT": ["Wärmepumpe Service", "Pelletskessel Service",
                               "Ölkessel Service"],
                        "DE": ["Heizungswartung Öl", "Pelletkessel Wartung"]},
    "heizung.oeltank_entsorgen": {"both": ["Öltank entsorgen", "Öltank ausbauen",
                                           "Heizöltank entfernen", "Öltank reinigen"]},
    "heizung.pelletheizung": {"both": ["Pelletsheizung", "Pelletheizung",
                                       "Pelletkessel einbauen"],
                              "AT": ["Pelletskessel"]},
    "heizung.kamin_sanieren": {"both": ["Kamin sanieren", "Schornstein sanieren",
                                        "Edelstahlrohr in Kamin einziehen"],
                               "AT": ["Rauchfang sanieren"],
                               "DE": ["Abgasleitung einziehen"]},
    "heizung.fbh_fraesen": {"both": ["Fußbodenheizung fräsen", "Fußbodenheizung einfräsen",
                                     "Fußbodenheizung ohne neuen Estrich"]},
    "heizung.heizungspruefung": {"both": ["Heizungscheck", "Heizungsprüfung",
                                          "Heizungsoptimierung"],
                                 "DE": ["Heizungsprüfung 60b"]},
    "heizung.waermepumpe": {"both": ["Erdwärmepumpe", "Sole-Wasser-Wärmepumpe",
                                     "Grundwasserwärmepumpe"]},
}
for _k, _row in _P09A_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]
BUYER_QUESTIONS.update({
    "heizung.wartung": [
        ("hw_typ", "Was für eine Heizung haben Sie?",
         [("waermepumpe", None), ("gas", None), ("oel", None), ("pellet", None)]),
        ("hw_letzte", "Wann war die letzte Wartung?",
         [("unter_2j", None), ("ueber_2j", None)]),
    ],
    "heizung.oeltank_entsorgen": [
        ("ot_typ", "Was für ein Tank ist es?",
         [("kunststoff", None), ("stahl", None), ("erdtank", None)]),
        ("ot_groesse", "Wie groß ist der Tank?",
         [("bis_1500", None), ("bis_6000", None), ("bis_10000", None)]),
        ("ot_rest", "Wie viel Heizöl ist noch im Tank?",
         [("leer", "Keines mehr"), ("bis_1000", None), ("bis_2000", None), ("bis_3000", None),
          ("mehr", None)]),
    ],
    "heizung.pelletheizung": [
        ("pe_altanlage", "Was für eine Heizung haben Sie jetzt?",
         [("kessel", None), ("oeltank", None), ("keine", None)]),
        ("pe_leistung", "Wie groß ist das Haus?",
         [("bis_15", "Einfamilienhaus"), ("bis_25", "Großes Haus oder Zweifamilienhaus")]),
    ],
    "heizung.kamin_sanieren": [
        ("ks_laenge", "Wie hoch ist der Kamin ungefähr (Meter vom Heizraum bis über das Dach)?",
         None),
        ("ks_material", "Was soll an den Kamin angeschlossen werden?",
         [("edelstahl", "Holz-, Pellet- oder Ölheizung"),
          ("kunststoff", "Gas- oder Öl-Brennwertgerät")]),
    ],
    "heizung.fbh_fraesen": [
        ("ff_flaeche", "Wie viele Quadratmeter sollen beheizt werden?", None),
        ("ff_belag", "Muss der jetzige Bodenbelag vorher entfernt werden?", None),
    ],
    "heizung.heizungspruefung": [
        ("hp_anlage", "Wie groß ist die Heizungsanlage?",
         [("klein", None), ("gross", None)]),
        ("hp_optimierung", "Sollen die Einstellungen gleich beim Termin optimiert werden?",
         None),
    ],
    "heizung.kaminofen": [
        ("ko_boden", "Was für ein Boden ist vor dem Ofen?",
         [("brennbar", None), ("fest", None)]),
        ("ko_anschluss", "Gibt es am Kamin schon eine Anschlussöffnung?",
         [("vorhanden", "Ja"), ("neu", "Nein, der Kamin muss angebohrt werden")]),
        ("ko_aufstellort", "Steht der Ofen schon an seinem Platz?",
         [("tragen", "Nein, er muss hingetragen werden"), ("vorort", "Ja")]),
    ],
})
BUYER_QUESTIONS["heizung.waermepumpe"] = BUYER_QUESTIONS["heizung.waermepumpe"] + [
    ("wp_quelle", "Welche Wärmequelle ist geplant?",
     [("luft", None), ("sole_bohrung", None), ("sole_kollektor", None), ("wasser", None)]),
    ("wp_zaehler", "Muss der Zählerschrank erweitert werden (kein Platz für einen weiteren "
                   "Zähler)?", None),
]
PHOTO_REQUESTS.update({
    "heizung.wartung": [P_PLATE, P_DEVICE],
    "heizung.oeltank_entsorgen": ["Den Tank und den Raum, in dem er steht",
                                  "Den Weg vom Tank nach draußen"],
    "heizung.pelletheizung": ["Den Heizraum mit der alten Heizung",
                              "Den Raum, in dem die Pellets lagern sollen"],
    "heizung.kamin_sanieren": ["Den Kaminanschluss im Heizraum",
                               "Den Kamin über dem Dach"],
    "heizung.fbh_fraesen": [P_FLOOR, "Den Heizkreisverteiler oder die Heizung"],
    "heizung.heizungspruefung": ["Den Heizraum mit Kessel und Pumpe", P_PLATE],
    "heizung.kaminofen": ["Den Platz für den Ofen mit dem Kamin",
                          "Den Boden vor dem Ofenplatz"],
})

# ── Wave E P09b ──────────────────────────────────────────────────────────
# Solar, Solarthermie, PV service and Klima (solar_gold.py, heizung_klima.py).
# Words from the measured demand (DEMAND.md): "Stromspeicher" and
# "Batteriespeicher" in both countries, "Solarthermie", "Photovoltaik
# reinigen", "Wohnraumlüftung dezentral". Merged onto existing rows.
_P09B_ALIASES = {
    "solar.speicher_nachruesten": {"both": ["Stromspeicher", "Batteriespeicher", "PV-Speicher",
                                            "Solarspeicher", "Speicher nachrüsten",
                                            "Stromspeicher nachrüsten"]},
    "solar.pv_reinigung": {"both": ["Photovoltaik reinigen", "PV-Anlage reinigen",
                                    "Solaranlage reinigen", "Solarmodule reinigen",
                                    "Taubenschutz PV"]},
    "elektrik.pv_check": {"both": ["PV-Wartung", "Photovoltaik Wartung", "PV-Anlage prüfen",
                                   "PV Anlagencheck"]},
    "heizung.solarthermie": {"both": ["Solarthermie", "Solaranlage für Warmwasser",
                                      "Solarkollektoren", "thermische Solaranlage"]},
    "lueftung.dezentral": {"both": ["dezentrale Lüftung", "Wohnraumlüftung", "Lüftungsanlage",
                                    "Pendellüfter"]},
    "klima.split_montage": {"both": ["Multisplit Klimaanlage", "Klimaanlage für mehrere Räume"]},
    "klima.wartung": {"both": ["Kältemittel nachfüllen", "Klimaanlage nachfüllen"]},
    "solar.pv_dach": {"both": ["PV-Anlage mit Speicher", "Photovoltaik mit Speicher"]},
}
for _k, _row in _P09B_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]

BUYER_QUESTIONS.update({
    "klima.split_montage": [
        ("kl_weitere", "Wie viele Räume sollen zusätzlich ein Innengerät bekommen? "
                       "(0, wenn es nur ein Raum ist)", None),
        ("kl_geraet", "Sollen wir das Klimagerät mitbringen? (Nein, wenn Sie es selbst kaufen)",
         None),
        ("kl_aussen", "Wo soll das Außengerät hin?",
         [("boden", "Auf den Boden, z. B. Terrasse oder Garten"), ("wand", "An die Hauswand")]),
        ("kl_heizen", "Soll die Anlage im Winter auch heizen?", None),
    ],
    "klima.wartung": [
        ("qty", "Wie viele Innengeräte sollen gewartet werden?", None),
        ("kw_tief", "Soll das Innengerät gründlich tiefengereinigt werden (z. B. weil es muffig riecht)?",
         None),
    ],
    "solar.speicher_nachruesten": [
        ("qty", "Wie groß soll der Speicher werden (kWh)?", None),
        ("sp_wr", "Hat Ihre Anlage schon einen speicherfähigen Hybridwechselrichter?",
         [("neu", "Nein oder weiß ich nicht"), ("vorhanden", "Ja")]),
        ("sp_volleinspeiser", "Speist Ihre Anlage bisher den ganzen Strom ins Netz ein?", None),
        ("sp_notstrom", "Möchten Sie bei einem Stromausfall Strom aus dem Speicher nutzen?",
         [("ohne", None), ("notstrom", None), ("ersatzstrom", None)]),
    ],
    "solar.pv_reinigung": [
        ("qty", "Wie groß ist Ihre PV-Anlage (kWp)? Das steht auf dem Datenblatt oder der Rechnung.",
         None),
        ("pr_lage", "Wo liegt die Anlage?", [("schraeg", None), ("flach", None), ("belastet", None)]),
        ("pr_zugang", "Wie kommt man an die Module?",
         [("stange", None), ("dach", None), ("buehne", None)]),
    ],
    "elektrik.pv_check": [
        ("pc_anlass", "Warum soll die Anlage geprüft werden?",
         [("regelmaessig", None), ("ertrag", None), ("sturm", None)]),
        ("pc_speicher", "Gehört ein Batteriespeicher zur Anlage?", None),
    ],
    "heizung.solarthermie": [
        ("st_zweck", "Soll die Anlage nur Warmwasser liefern oder auch die Heizung unterstützen?",
         [("warmwasser", None), ("heizung", None)]),
        ("access", "Wie steil ist das Dach?",
         [("eg_oder_lift", "Normal geneigt"), ("og_ohne_lift", "Steil"),
          ("enge_treppe", "Sehr steil oder mit vielen Gauben")]),
    ],
})
PHOTO_REQUESTS.update({
    "klima.split_montage": ["Die Wand innen, an die das Innengerät soll",
                            "Den Platz für das Außengerät von außen"],
    "klima.wartung": ["Das Innengerät", "Das Außengerät mit dem Typenschild"],
    "solar.speicher_nachruesten": ["Den Wechselrichter mit dem Typenschild",
                                   "Den geöffneten Zählerschrank",
                                   "Den Raum, in dem der Speicher stehen soll"],
    "solar.pv_reinigung": ["Die Module auf dem Dach, vom Boden aus",
                           "Eine verschmutzte Stelle aus der Nähe, falls möglich"],
    "elektrik.pv_check": ["Den Wechselrichter mit Typenschild und Anzeige",
                          "Die Module auf dem Dach, vom Boden aus"],
    "heizung.solarthermie": ["Die Dachfläche, auf die die Kollektoren sollen",
                             "Den Heizraum mit dem Warmwasserspeicher"],
})
# ── end Wave E P09b ──

# Wave E P10-data-elektrik ────────────────────────────────────────────────
# Words customers search for (DEMAND.md: Infrarotheizung DE 90,500 / AT
# 8,100, FI nachrüsten 33,100 / 2,900, Alarmanlage 8,100 / 1,000,
# Einbruchschutz 9,100 / 910, Videoüberwachung 6,600 / 720, Blitzschutz
# 4,400 / 880, SAT-Anlage 2,900 / 320, Elektro-Notdienst AT 1,550) and the
# lead forms of the new Elektrik jobs (elektrik_gold.py). Merged onto rows
# that exist, never replacing them.
_P10_ALIASES = {
    "elektrik.geraete_zuleitung": {"both": ["Starkstromanschluss", "Stromanschluss Klimaanlage",
                                            "Elektroanschluss Wärmepumpe"]},
    "elektrik.raum_neu_verkabeln": {"both": ["Zimmer neu verkabeln", "Raum neu verkabeln",
                                             "Elektrik Zimmer erneuern"]},
    "elektrik.blitzschutz": {"both": ["Blitzschutz", "Blitzableiter", "Blitzschutzanlage"]},
    "elektrik.blitzschutz_pruefung": {"both": ["Blitzschutzprüfung", "Blitzschutz prüfen"]},
    "elektrik.videoueberwachung": {"both": ["Videoüberwachung", "Überwachungskamera",
                                            "Kamera montieren"]},
    "elektrik.alarmanlage": {"both": ["Alarmanlage", "Alarmanlage installieren",
                                      "Einbruchschutz"]},
    "elektrik.sat_anlage": {"both": ["SAT-Anlage", "Satellitenschüssel montieren",
                                     "Satschüssel"]},
    "elektrik.neubau_haus": {"both": ["Elektroinstallation Neubau", "Elektrik Neubau",
                                      "Hausinstallation Neubau"]},
    "elektrik.nachtspeicher_demontage": {"both": ["Nachtspeicher entsorgen",
                                                  "Nachtspeicherofen ausbauen",
                                                  "Nachtspeicherheizung entfernen"]},
    "elektrik.infrarotheizung": {"both": ["Infrarotheizung", "Infrarotheizung montieren",
                                          "Infrarotpaneel"]},
    "elektrik.ueberspannungsschutz": {"both": ["Überspannungsschutz",
                                               "Überspannungsschutz nachrüsten"]},
    "elektrik.rauchmelder_wartung": {"both": ["Rauchmelder Wartung", "Rauchmelder prüfen"]},
    "elektrik.balkonkraftwerk": {"both": ["Balkonkraftwerk anschließen", "Wieland-Steckdose",
                                          "Einspeisesteckdose", "Steckdose Balkonkraftwerk"]},
    "elektrik.verteiler_klein": {"both": ["FI nachrüsten", "FI-Schalter nachrüsten"]},
    "elektrik.herdanschluss": {"both": ["Geschirrspüler anschließen", "Backofen anschließen"]},
    "elektrik.rauchmelder": {"both": ["Rauchmelder montieren", "Rauchmelder installieren"]},
    "elektrik.stoerungssuche": {"both": ["Elektro-Notdienst", "Elektriker Notdienst"]},
    "elektrik.leuchte_montieren": {"both": ["Außenleuchte montieren"]},
}
for _k, _row in _P10_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]
_P10_BUYER = {
    "elektrik.geraete_zuleitung": [
        ("gz_laenge", "Wie viele Meter sind es vom Sicherungskasten bis zum Gerät?", None),
        ("gz_durchbruch", "Muss die Leitung durch eine Außenwand?", None),
    ],
    "elektrik.raum_neu_verkabeln": [
        ("rn_dosen", "Wie viele Steckdosen, Schalter und Lampenauslässe soll der Raum haben?",
         None),
        ("rn_flaeche", "Wie groß ist der Raum (m²)?", None),
        ("rn_rueckbau", "Sollen die alten Leitungen entfernt werden?", None),
    ],
    "elektrik.blitzschutz": [
        ("bs_anlass", "Steht das Haus schon, oder ist es ein Neubau?",
         [("nachruestung", "Das Haus steht schon"), ("neubau", "Neubau")]),
        ("bs_innen", "Gibt es im Sicherungskasten schon einen Überspannungsschutz?",
         [("ja", "Nein oder weiß nicht"), ("vorhanden", "Ja")]),
    ],
    "elektrik.blitzschutz_pruefung": [
        ("qty", "Wie viele Gebäude haben eine Blitzschutzanlage?", None),
        ("bp_art", "Welche Prüfung brauchen Sie?",
         [("detailliert", "Prüfung mit Messung"), ("sicht", "Nur eine Sichtprüfung")]),
    ],
    "elektrik.videoueberwachung": [
        ("anzahl", "Wie viele Kameras sollen es sein?", None),
        ("vu_ort", "Wo sollen die Kameras hängen?",
         [("aussen", "Außen am Haus"), ("innen", "Innen")]),
        ("vu_liefern", "Sollen wir die Kameras mitbringen?", None),
    ],
    "elektrik.alarmanlage": [
        ("al_system", "Soll die Anlage per Funk arbeiten oder verkabelt werden?",
         [("funk", None), ("kabel", None)]),
        ("al_melder", "Wie viele Türen, Fenster und Räume sollen gesichert werden?", None),
        ("al_aussensirene", "Soll außen eine Sirene hängen?", None),
    ],
    "elektrik.sat_anlage": [
        ("sat_ort", "Wo soll die Schüssel hin?", [("dach", None), ("wand", None)]),
        ("sat_teilnehmer", "An wie viele Fernseher soll sie angeschlossen werden?",
         [("bis_4", "Bis zu 4"), ("mehr", "Mehr als 4")]),
    ],
    "elektrik.neubau_haus": [
        ("wohnflaeche", "Wie groß wird die Wohnfläche (m²)?", None),
        ("nb_ausstattung", "Welche Ausstattung planen Sie?",
         [("basic", None), ("standard", None), ("premium", None)]),
        ("nb_wallbox", "Soll eine Wallbox vorbereitet werden?", None),
    ],
    "elektrik.nachtspeicher_demontage": [
        ("anzahl", "Wie viele Nachtspeicheröfen sollen raus?", None),
        ("ns_asbest", "Steht auf dem Typenschild, dass das Gerät asbestfrei ist?",
         [("nein", "Ja, asbestfrei"), ("ja", "Nein, es ist asbesthaltig"),
          ("unbekannt", "Weiß nicht")]),
    ],
    "elektrik.infrarotheizung": [
        ("anzahl", "Wie viele Heizpaneele sollen montiert werden?", None),
        ("ir_anschluss", "Gibt es dort Steckdosen, oder soll fest angeschlossen werden?",
         [("stecker", "Steckdose vorhanden"), ("fest", "Fest anschließen")]),
        ("ir_geraet", "Welche Paneele sollen es sein, oder haben Sie schon welche?",
         [("wand", None), ("decke", None), ("spiegel", None), ("bauseits", None)]),
    ],
    "elektrik.ueberspannungsschutz": [
        ("qty", "Wie viele Sicherungskästen sollen einen Überspannungsschutz bekommen?", None),
        ("ue_platz", "Ist im Sicherungskasten noch Platz frei?", None),
    ],
    "elektrik.rauchmelder_wartung": [
        ("anzahl", "Wie viele Rauchmelder sind es?", None),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
    ],
    "elektrik.balkonkraftwerk": [
        ("bk_stecker", "Wie soll das Balkonkraftwerk angeschlossen werden?",
         [("wieland", None), ("fest", None), ("schuko", None)]),
        ("bk_entfernung", "Wie viele Meter sind es vom Sicherungskasten bis zum Balkon?", None),
        ("bk_module", "Wie viele Module sollen wir je Balkon mitmontieren?", None),
    ],
    "elektrik.rauchmelder": [
        ("anzahl", "In wie vielen Räumen sollen Melder hängen?", None),
        ("rm_versorgung", "Mit Batterie oder fest angeschlossen?",
         [("batterie", "Mit Batterie"), ("230v", "Fest an 230 V")]),
        ("vernetzt", "Sollen die Melder per Funk vernetzt sein?", None),
    ],
}
_P10_PHOTOS = {
    "elektrik.geraete_zuleitung": [P_PANEL, "Die Stelle, an der das Gerät angeschlossen wird"],
    "elektrik.raum_neu_verkabeln": [P_ROOM, P_PANEL],
    "elektrik.blitzschutz": ["Das ganze Haus mit Dach, von außen", P_PANEL],
    "elektrik.blitzschutz_pruefung": ["Die Blitzschutzanlage am Dach",
                                      "Den letzten Prüfbericht, falls vorhanden"],
    "elektrik.videoueberwachung": ["Die Hausseiten bzw. Räume, die überwacht werden sollen",
                                   "Die Stelle, an der Router oder Rekorder stehen"],
    "elektrik.alarmanlage": ["Eingangstür und gut erreichbare Fenster",
                             "Den Grundriss, falls vorhanden"],
    "elektrik.sat_anlage": ["Dach oder Wand, an die die Schüssel soll",
                            "Die Stelle, an der die Leitungen ins Haus gehen"],
    "elektrik.neubau_haus": ["Den Grundriss bzw. Einreichplan", "Den Rohbau, falls er schon steht"],
    "elektrik.nachtspeicher_demontage": [P_PLATE, P_DEVICE],
    "elektrik.infrarotheizung": [P_ROOMS, P_PANEL],
    "elektrik.ueberspannungsschutz": [P_PANEL, "Den Zählerschrank"],
    "elektrik.rauchmelder_wartung": ["Einen der Melder aus der Nähe, mit Typenschild"],
    "elektrik.balkonkraftwerk": ["Den Balkon bzw. die Wand, an die die Steckdose soll", P_PANEL],
    "elektrik.rauchmelder": ["Die Decken der Räume, in die Melder sollen"],
}
assert not (set(_P10_BUYER) | set(_P10_PHOTOS)) & (set(BUYER_QUESTIONS) | set(PHOTO_REQUESTS))
BUYER_QUESTIONS.update(_P10_BUYER)
PHOTO_REQUESTS.update(_P10_PHOTOS)
# elektrik-05: the evening slot on the Notdienst lead form.
_zeit = next(r for r in BUYER_QUESTIONS["elektrik.stoerungssuche"] if r[0] == "zeit")
_zeit[2].insert(1, ("abend", "Am Abend oder am Samstag"))
# ── end Wave E P10-data-elektrik ──


# Wave E P11-data-fenster-montage ─────────────────────────────────────────
# The new Fenster and Montage jobs (fenster_gold.py, montage_gold.py) and
# the words customers use for the existing door and gate jobs. DEMAND.md:
# Germans write "Rolladen" with one l more often than "Rollladen", and
# "Rollbalken" is searched in Austria only; "Türstock" is the Austrian
# "Zarge". Merged onto existing rows, never replacing them.
_P11_LABELS = {
    ("fenster.rollladen_motorisieren", "job"): {"AT": "Rollbalken auf Motor umrüsten"},
    ("fenster.rollladen_motorisieren", "q:anzahl"): {"AT": "Anzahl Rollbalken"},
}
_P11_ALIASES = {
    "fenster.raffstore": {"both": ["Raffstore", "Außenjalousie", "Raffstore nachrüsten"],
                          "AT": ["Raffstores"], "DE": ["Außenjalousien", "Raffstoren"]},
    "fenster.hebeschiebetuer": {"both": ["Hebeschiebetür", "Schiebetür Terrasse",
                                         "Terrassentür Schiebetür"]},
    "fenster.wartung": {"both": ["Fenster einstellen", "Fensterservice", "Fenster warten",
                                 "Fenster schließt nicht", "Balkontür einstellen",
                                 "Fensterdichtung tauschen"]},
    "fenster.rollladen_motorisieren": {"AT": ["Rollbalken Motor", "Rollbalken elektrisch"],
                                       "DE": ["Rolladen Motor", "Rollladenmotor nachrüsten",
                                              "Rolladen elektrisch"]},
    "garagentor.service": {"both": ["Garagentor Wartung", "Garagentor Feder",
                                    "Garagentor reparieren"]},
    "fenster.sicherheitstuer": {"both": ["Sicherheitstür", "Wohnungstür einbruchsicher"],
                                "AT": ["Sicherheitstüre", "Panzertür"]},
    "fenster.markise_bespannen": {"both": ["Markise bespannen", "Markisenstoff tauschen",
                                           "Markisentuch"]},
    "barrierefrei.treppenlift": {"both": ["Treppenlift", "Sitzlift", "Plattformlift"]},
    "barrierefrei.haltegriffe": {"both": ["Haltegriff", "Haltegriffe Bad", "Stützgriff WC"]},
    "barrierefrei.rampe": {"both": ["Rollstuhlrampe", "Rampe Rollator", "Schwellenrampe"]},
    "barrierefrei.tuerverbreiterung": {"both": ["Tür verbreitern", "Türöffnung vergrößern",
                                                "Tür barrierefrei"]},
    "montage.einbruchschutz": {"both": ["Einbruchschutz", "Einbruchschutz nachrüsten",
                                        "Pilzkopfverriegelung", "Fenstersicherung",
                                        "Panzerriegel"]},
    "montage.arbeitsplatte_tauschen": {"both": ["Arbeitsplatte tauschen", "Küchenarbeitsplatte",
                                                "Arbeitsplatte montieren"]},
    "montage.kuechenfronten_tauschen": {"both": ["Küchenfronten tauschen", "Küchentüren tauschen",
                                                 "neue Küchenfronten"]},
    "montage.gardinen_sonnenschutz": {"both": ["Gardinenstange montieren", "Vorhangschiene",
                                               "Gardinen aufhängen"]},
    "montage.katzennetz": {"both": ["Katzennetz", "Katzennetz Balkon", "Katzenschutznetz"]},
    "haustuer.tausch": {"both": ["Haustür tauschen", "neue Haustür", "Eingangstür"],
                        "AT": ["Haustür mit Türstock tauschen"]},
    "garagentor.tausch": {"both": ["Garagentor tauschen", "neues Garagentor", "Sektionaltor"]},
    "montage.innentuer": {"AT": ["Türstock tauschen"], "DE": ["Türzarge tauschen"]},
    "tischler.innentuer": {"both": ["Innentür tauschen"], "DE": ["Schreiner Innentür"]},
    "glaser.scheibe": {"both": ["Glaserei", "Sicherheitsglas", "Scheibe eingeschlagen"]},
    "fenster.rolladen": {"DE": ["Rolladen nachrüsten"]},
    "montage.rollladen": {"DE": ["Rolladen reparieren", "Rolladengurt gerissen"]},
}
_P11_BUYER_QUESTIONS = {
    "fenster.raffstore": [
        ("anzahl", "Für wie viele Fenster?", None),
        ("rs_antrieb", "Wie soll der Raffstore bedient werden?",
         [("motor", None), ("kurbel", None), ("sensor", None), ("smart", None)]),
        ("rs_groesse", "Wie groß sind die Fenster?", [("standard", None), ("gross", None)]),
    ],
    "fenster.hebeschiebetuer": [
        ("hs_material", "Aus welchem Material soll die Tür sein?",
         [("kunststoff", None), ("alu", None), ("holz", None), ("holz_alu", None)]),
        ("hs_breite", "Wie breit ist die Öffnung?", [("bis_3m", None), ("bis_4m", None)]),
        ("hs_alttuer", "Soll die alte Terrassentür ausgebaut werden?", None),
    ],
    "fenster.wartung": [
        ("anzahl", "Wie viele Fenster und Fenstertüren sind es?", None),
        ("fw_dichtung", "Bei wie vielen Fenstern zieht es oder ist die Dichtung spröde?", None),
    ],
    "fenster.rollladen_motorisieren": [
        ("anzahl", "Wie viele Rollläden sollen einen Motor bekommen?", None),
        ("rm_steuerung", "Wie möchten Sie den Rollladen bedienen?",
         [("schalter", None), ("funk", None), ("zeitschaltuhr", None)]),
        ("rm_strom", "Gibt es neben dem Fenster eine Steckdose oder einen Stromanschluss?", None),
    ],
    "garagentor.service": [
        ("gs_reparatur", "Gibt es einen bekannten Mangel?",
         [("keiner", None), ("federn", None), ("dichtungen", None), ("antrieb", None)]),
        ("gs_pruefung", "Brauchen Sie ein Prüfprotokoll?", None),
    ],
    "fenster.sicherheitstuer": [
        ("st_klasse", "Welche Widerstandsklasse wünschen Sie?", [("wk3", None), ("wk4", None)]),
        ("st_altbau", "Ist es eine zweiflügelige Altbautür?", None),
        ("access", Q_FLOOR, O_FLOOR),
    ],
    "fenster.markise_bespannen": [
        ("mb_groesse", "Wie breit ist die Markise?",
         [("klein", None), ("mittel", None), ("gross", None)]),
        ("mb_tuch", "Welche Tuchqualität wünschen Sie?", [("standard", None), ("premium", None)]),
    ],
    "barrierefrei.treppenlift": [
        ("tl_art", "Welche Art von Lift brauchen Sie?",
         [("sitzlift", None), ("stehlift", None), ("plattformlift", None)]),
        ("tl_verlauf", "Ist die Treppe gerade oder hat sie eine Kurve?",
         [("gerade", None), ("kurvig", None)]),
    ],
    "barrierefrei.haltegriffe": [
        ("anzahl", "Wie viele Griffe sollen montiert werden?", None),
        ("hg_art", "Welche Griffe brauchen Sie?",
         [("gerade", None), ("winkel", None), ("stuetzklapp", None)]),
        ("hg_wand", "An welcher Wand sollen die Griffe sitzen?",
         [("massiv", None), ("vorwand", None)]),
    ],
    "barrierefrei.rampe": [
        ("rp_art", "Wofür brauchen Sie die Rampe?", [("mobil", None), ("schwelle", None)]),
        ("rp_hoehe", "Wie hoch ist die Stufe oder Schwelle?",
         [("bis_20", None), ("ueber_20", None)]),
    ],
    "barrierefrei.tuerverbreiterung": [
        ("tv_wand", "Ist die Wand tragend?", [("nein", None), ("weiss_nicht", None)]),
        ("condition", Q_OCCUPIED, O_OCCUPIED),
    ],
    "montage.einbruchschutz": [
        ("anzahl", "Wie viele Fenster oder Türen sollen gesichert werden?", None),
        ("eb_massnahme", "Was soll nachgerüstet werden?",
         [("pilzkopf", None), ("griff", None), ("zusatzschloss", None), ("panzerriegel", None)]),
    ],
    "montage.arbeitsplatte_tauschen": [
        ("qty", "Wie viele Meter Arbeitsplatte sind es ungefähr?", None),
        ("ap_material", "Aus welchem Material soll die neue Platte sein?",
         [("schichtstoff", None), ("massivholz", None)]),
        ("ap_bauseits", "Haben Sie die Platte schon gekauft?", None),
    ],
    "montage.kuechenfronten_tauschen": [
        ("anzahl", "Wie viele Türen und Schubladen hat die Küche?", None),
        ("kf_material", "Welche Fronten wünschen Sie?",
         [("melamin", None), ("folie", None), ("lack", None), ("furnier", None),
          ("massiv", None)]),
        ("kf_griffe", "Sollen auch neue Griffe montiert werden?", None),
    ],
    "montage.gardinen_sonnenschutz": [
        ("anzahl", "An wie vielen Fenstern?", None),
        ("gs_mitliefern", "Soll die Stange oder Schiene mitgebracht werden?", None),
        ("gs_decke", "Wird an der Wand oder an der Decke montiert?",
         [("wand", None), ("decke", None)]),
    ],
    "montage.katzennetz": [
        ("kn_groesse", "Wie breit ist der Balkon?", [("bis_5m", None), ("bis_10m", None)]),
        ("kn_klemm", "Ist die Fassade gedämmt oder ist Bohren nicht erlaubt?", None),
    ],
}
_P11_PHOTOS = {
    "fenster.raffstore": ["Jedes Fenster von außen, ganz im Bild", "Den Sturz über dem Fenster"],
    "fenster.hebeschiebetuer": ["Die jetzige Terrassentür von innen und von außen"],
    "fenster.wartung": ["Ein Fenster offen, mit dem Beschlag im Bild"],
    "fenster.rollladen_motorisieren": ["Den geöffneten Rollladenkasten",
                                       "Den Gurt und die Wand daneben"],
    "garagentor.service": ["Das Tor von innen, mit Federn und Antrieb"],
    "fenster.sicherheitstuer": ["Die Tür von außen, ganz im Bild",
                                "Den Türstock bzw. die Zarge aus der Nähe"],
    "fenster.markise_bespannen": ["Die ausgefahrene Markise", "Das Typenschild der Markise"],
    "barrierefrei.treppenlift": ["Die ganze Treppe von unten", "Die Treppe von oben"],
    "barrierefrei.haltegriffe": ["Die Wand, an die die Griffe kommen"],
    "barrierefrei.rampe": ["Die Stufe oder Schwelle mit einem Zollstock daneben"],
    "barrierefrei.tuerverbreiterung": ["Die Tür von beiden Seiten, ganz im Bild"],
    "montage.einbruchschutz": ["Ein Fenster offen, mit dem Beschlag im Bild",
                               "Die Tür mit dem Schloss"],
    "montage.arbeitsplatte_tauschen": ["Die ganze Küchenzeile", "Spüle und Kochfeld"],
    "montage.kuechenfronten_tauschen": ["Die ganze Küche", "Eine Tür offen, mit dem Scharnier"],
    "montage.gardinen_sonnenschutz": ["Das Fenster mit der Wand darüber"],
    "montage.katzennetz": ["Den ganzen Balkon", "Die Balkondecke und die Brüstung"],
}
for _k, _row in _P11_LABELS.items():
    assert _k not in LABELS, _k
    LABELS[_k] = _row
for _k, _row in _P11_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]
for _k in _P11_BUYER_QUESTIONS:
    assert _k not in BUYER_QUESTIONS and _k not in PHOTO_REQUESTS, _k
BUYER_QUESTIONS.update(_P11_BUYER_QUESTIONS)
PHOTO_REQUESTS.update(_P11_PHOTOS)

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
        ("rr_zugang", "Wie kommt man an die Rinne?",
         [("leiter", "Mit einer Leiter"), ("hubsteiger", None), ("geruest", None)]),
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
        ("dw_neigung", "Wie steil ist das Dach?",
         [("normal", "Normal"), ("steil", "Steil"), ("sehr_steil", "Sehr steil")]),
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
        ("tu_fundament", "Gibt es schon Fundamente für die Pfosten?",
         [("vorhanden", "Ja"), ("neu", "Nein")]),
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
        ("dg_breite", "Wie breit soll die Gaube werden (Meter)?", None),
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
        ("zs_altverkleidung", "Muss eine alte Verkleidung vorher weg?", None),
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
        ("ka_tiefe", "Wie tief liegt der Keller im Boden?",
         [("bis_15", None), ("bis_20", None), ("bis_25", None)]),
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
        ("kb_dicke", "Wie dick ist die Wand oder Decke?",
         [("bis_20", None), ("bis_30", None), ("bis_40", None)]),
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
        ("ag_bauart", "Was soll abgerissen werden?",
         [("massiv", None), ("fertig", None), ("holz", None)]),
        ("ag_flaeche", "Wie groß ist die Grundfläche (Länge mal Breite in m²)?", None),
        ("ag_fundament", "Wie viele Quadratmeter Boden- oder Fundamentplatte sollen mit weg?",
         None),
        ("ag_dach", "Woraus ist das Dach?", [("ohne", None), ("asbest", "Alte graue Wellplatten")]),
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

# Wave E P13-data-garten: the customer's words, lead form and photos for the
# new garden jobs (`garten_gold.py`), and the gate words on the fence.
_P13_ALIASES = {
    "garten.stubbenfraesen": {"both": ["Baumstumpf fräsen", "Wurzelstock fräsen",
                                       "Wurzelstock entfernen", "Baumstumpf entfernen"],
                              "DE": ["Stubben fräsen"]},
    "garten.hecke_roden": {"both": ["Hecke entfernen", "Hecke roden",
                                    "Hecke ausgraben", "Thujenhecke entfernen"]},
    "garten.maehroboter_installation": {"both": ["Mähroboter installieren",
                                                 "Mähroboter Begrenzungsdraht verlegen",
                                                 "Rasenroboter installieren"]},
    "garten.zisterne": {"both": ["Zisterne einbauen", "Regenwassertank einbauen",
                                 "Regenwasserzisterne", "Erdtank einbauen"]},
    "garten.stuetzmauer": {"both": ["Stützmauer bauen", "Hangmauer", "Mauer am Hang"]},
    "garten.teich": {"both": ["Teich anlegen", "Gartenteich bauen", "Folienteich anlegen"],
                     "AT": ["Biotop anlegen"]},
    "garten.pflaster_reinigung": {"both": ["Pflaster reinigen", "Terrasse reinigen",
                                           "Einfahrt reinigen", "Pflastersteine reinigen"]},
    "garten.erdarbeiten_regie": {"both": ["Minibagger mit Fahrer", "Baggerarbeiten",
                                          "Bagger mit Fahrer mieten", "Erdarbeiten Garten"]},
    "garten.gruenschnitt_abholung": {"both": ["Grünschnitt abholen", "Grünschnitt entsorgen",
                                              "Gartenabfälle abholen"]},
    "garten.garten_roden": {"both": ["Garten roden", "Verwilderten Garten herrichten",
                                     "Garten entrümpeln", "Garten freischneiden"]},
    "garten.kiesweg": {"both": ["Kiesweg anlegen", "Gartenweg Kies", "Schotterweg anlegen"]},
    "garten.gartenhaus": {"both": ["Gartenhaus aufbauen", "Gartenhaus montieren",
                                   "Gartenhaus Fundament"],
                          "AT": ["Gartenhütte aufbauen"]},
    "garten.baum_pflanzen": {"both": ["Baum pflanzen", "Bäume pflanzen lassen",
                                      "Obstbaum pflanzen"]},
    "garten.strauchschnitt": {"both": ["Sträucher schneiden", "Strauchschnitt",
                                       "Büsche schneiden"]},
    "garten.kunstrasen": {"both": ["Kunstrasen verlegen", "Kunstrasen Garten"]},
    "garten.beetpflege": {"both": ["Beetpflege", "Beete pflegen", "Unkraut jäten lassen"]},
    "garten.zaun": {"both": ["Gartentor", "Gartentor setzen", "Schiebetor",
                             "Gartentor mit Antrieb", "Holzzaun", "Maschendrahtzaun"]},
}
_P13_BUYER_QUESTIONS = {
    "garten.stubbenfraesen": [
        ("anzahl", "Wie viele Baumstümpfe sollen weg?", None),
        ("sf_durchmesser", "Wie dick ist der Stamm ungefähr?",
         [("bis_30", None), ("30_50", None), ("50_80", None), ("ueber_80", None)]),
        ("access", "Kann eine kleine Maschine bis zum Baumstumpf fahren?", None),
    ],
    "garten.hecke_roden": [
        ("laenge", "Wie lang ist die Hecke (Meter)?", None),
        ("hr_wurzeln", "Sollen auch die Wurzeln heraus?",
         [("fraesen", "Ja, mit Wurzeln"), ("bleiben", "Nein, nur oberirdisch")]),
    ],
    "garten.maehroboter_installation": [
        ("mr_flaeche", "Wie groß ist der Rasen?", [("bis_400", None), ("bis_800", None),
                                               ("ueber_800", "Über 800 m²")]),
        ("mr_geraet", "Haben Sie den Mähroboter schon?",
         [("vorhanden", "Ja"), ("liefern", "Nein, bitte mitbringen")]),
    ],
    "garten.zisterne": [
        ("zi_volumen", "Wie groß soll der Tank sein?",
         [("3000", None), ("5000", None), ("8000", None)]),
        ("zi_pumpe", "Wofür soll das Regenwasser genutzt werden?",
         [("garten", "Nur für den Garten"), ("hauswasserwerk", "Auch für WC oder Waschmaschine")]),
        ("access", "Kann ein Minibagger bis zur Stelle fahren?", None),
    ],
    "garten.stuetzmauer": [
        ("flaeche", "Wie lang und wie hoch soll die Mauer werden (m²)?", None),
        ("sm_hoehe", "Wie hoch wird die Mauer?", [("bis_1m", None), ("ueber_1m", None)]),
        ("access", "Kann ein Minibagger bis zur Stelle fahren?", None),
    ],
    "garten.teich": [
        ("flaeche", "Wie groß soll der Teich werden (m²)?", None),
        ("te_pumpe", "Soll eine Pumpe dazu?", [("mit", "Ja"), ("ohne", "Nein")]),
    ],
    "garten.pflaster_reinigung": [
        ("flaeche", "Wie viele Quadratmeter sollen gereinigt werden?", None),
        ("pr_versiegeln", "Soll die Fläche danach versiegelt werden?", None),
        ("pr_schmutz", "Wie stark ist die Fläche verschmutzt?",
         [("normal", None), ("stark", None), ("extrem", None)]),
    ],
    "garten.erdarbeiten_regie": [
        ("stunden", "Wie viele Stunden brauchen Sie den Bagger ungefähr?", None),
        ("leitungen", "Wissen Sie, ob dort Leitungen im Boden liegen?",
         [("bekannt", "Ja"), ("unbekannt", "Nein")]),
    ],
    "garten.gruenschnitt_abholung": [
        ("gs_menge", "Wie viel Grünschnitt ist es ungefähr (m³)?", None),
        ("access", "Wie kommt man mit dem Fahrzeug zum Grünschnitt?", None),
    ],
    "garten.garten_roden": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("gr_bewuchs", "Was wächst dort?",
         [("wiese", None), ("gestruepp", None), ("verholzt", None)]),
    ],
    "garten.kiesweg": [
        ("flaeche", "Wie viele Quadratmeter soll der Weg haben?", None),
        ("kw_kante", "Wie viele Meter Randeinfassung braucht der Weg?", None),
    ],
    "garten.gartenhaus": [
        ("gh_groesse", "Wie groß ist das Gartenhaus?",
         [("bis_6", None), ("bis_12", None), ("bis_20", "12 bis 20 m²")]),
        ("gh_fundament", "Gibt es schon ein Fundament?",
         [("neu", "Nein, bitte mit herstellen"), ("vorhanden", "Ja")]),
        ("gh_strom", "Soll Strom ins Gartenhaus?", None),
    ],
    "garten.baum_pflanzen": [
        ("anzahl", "Wie viele Bäume sollen gepflanzt werden?", None),
        ("bp_groesse", "Wie groß sollen die Bäume sein?",
         [("klein", None), ("mittel", None), ("gross", None)]),
        ("bp_pflanzware", "Haben Sie die Bäume schon?",
         [("bauseits", "Ja"), ("liefern", "Nein, bitte mitbringen")]),
    ],
    "garten.strauchschnitt": [
        ("anzahl", "Wie viele Sträucher sollen geschnitten werden?", None),
        ("st_hoehe", "Wie hoch sind die Sträucher?",
         [("bis_200", None), ("bis_300", None), ("ueber_300", None)]),
    ],
    "garten.kunstrasen": [
        ("flaeche", "Wie viele Quadratmeter Kunstrasen?", None),
        ("kr_unterbau", "Was ist jetzt dort?",
         [("neu", "Erde oder Wiese"), ("vorhanden", "Eine ebene, befestigte Fläche")]),
    ],
    "garten.beetpflege": [
        ("flaeche", "Wie groß sind die Beete zusammen (m²)?", None),
        ("condition", "Wie sehen die Beete jetzt aus?", None),
    ],
}
_P13_PHOTOS = {
    "garten.stubbenfraesen": ["Jeden Baumstumpf mit einem Zollstock daneben", P_GARDEN_WAY],
    "garten.hecke_roden": ["Die ganze Hecke", P_GARDEN_WAY],
    "garten.maehroboter_installation": ["Den Rasen im Ganzen"],
    "garten.zisterne": ["Die Stelle, an der der Tank in den Boden soll", P_GARDEN_WAY],
    "garten.stuetzmauer": ["Den Hang, an dem die Mauer stehen soll", P_GARDEN_WAY],
    "garten.teich": ["Die Stelle, an der der Teich entstehen soll", P_GARDEN_WAY],
    "garten.pflaster_reinigung": ["Die ganze Fläche", "Eine verschmutzte Stelle aus der Nähe"],
    "garten.erdarbeiten_regie": ["Die Stelle, an der gegraben werden soll", P_GARDEN_WAY],
    "garten.gruenschnitt_abholung": ["Den Grünschnitt-Haufen", P_GARDEN_WAY],
    "garten.garten_roden": ["Den Garten im Ganzen", P_GARDEN_WAY],
    "garten.kiesweg": ["Den Verlauf des Wegs"],
    "garten.gartenhaus": ["Die Stelle, an der das Gartenhaus stehen soll",
                          "Den Bausatz bzw. das Datenblatt des Gartenhauses"],
    "garten.baum_pflanzen": ["Die Stelle, an der der Baum stehen soll"],
    "garten.strauchschnitt": ["Die Sträucher im Ganzen"],
    "garten.kunstrasen": ["Die ganze Fläche"],
    "garten.beetpflege": ["Die Beete im Ganzen"],
}
for _k, _row in _P13_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]
for _k in _P13_BUYER_QUESTIONS:
    assert _k not in BUYER_QUESTIONS and _k not in PHOTO_REQUESTS, _k
BUYER_QUESTIONS.update(_P13_BUYER_QUESTIONS)
PHOTO_REQUESTS.update(_P13_PHOTOS)

# ── Wave E P14-data-service ─────────────────────────────────────────────
# Critic: the rug washed off site (`reinigung.teppichwaesche`) takes the words
# for "Teppich reinigen"; the fitted carpet cleaned where it lies
# (`reinigung.polster`) keeps only words with "Teppichboden", so one search
# no longer returns both. Customer words from DEMAND.md and
# search/service/volumes_note.txt (AT "Verlassenschaft", "Hausbetreuung";
# DE "Hausmeisterservice", "Halteverbotszone").
ALIASES["reinigung.polster"] = {"both": ["Teppichbodenreinigung",
                                         "Teppichboden shampoonieren"],
                                "DE": ["Auslegwarenreinigung"]}
ALIASES.update({
    "hausmeister.pauschale_we": {"both": ["Hausmeister", "Hausmeisterdienst"],
                                 "DE": ["Hausmeisterservice"]},
    "reinigung.haushalt_regelmaessig": {"both": ["Putzfrau", "Putzhilfe", "Haushaltshilfe",
                                                 "Reinigungskraft"]},
    "schaedlinge.wespennest": {"both": ["Wespen entfernen", "Wespennest", "Hornissennest"]},
    "umzug.klavier": {"both": ["Klavier transportieren", "Flügel transportieren"]},
    "umzug.einlagerung": {"both": ["Möbel einlagern", "Einlagerung", "Lagerraum"]},
    "umzug.helfer_kleintransport": {"both": ["Möbelpacker", "Tragehilfe",
                                             "Umzugshelfer stundenweise"]},
    "reinigung.teppichwaesche": {"both": ["Teppichreinigung", "Teppich waschen",
                                          "Teppich reinigen", "Orientteppich reinigen"]},
})
for _k, _row in {
    "umzug.entruempelung": {"both": ["Haushaltsauflösung", "Wohnungsauflösung",
                                     "Wohnungsräumung", "Sperrmüll abholen",
                                     "Kellerentrümpelung"],
                            "AT": ["Verlassenschaft räumen"]},
    "umzug.wohnung": {"both": ["Möbellift"], "DE": ["Halteverbotszone"]},
    "reinigung.polstermoebel": {"both": ["Polsterreinigung", "Sessel reinigen"]},
}.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]

_FLOORS_ALT = [("eg_lift", None), ("1_2", None), ("3_4", None), ("ab_5", None),
               ("moebellift", None)]
BUYER_QUESTIONS.update({
    "umzug.entruempelung": [
        ("ue_wohnflaeche", "Wie groß ist die Wohnfläche ungefähr (m²)?", None),
        ("condition", "Wie voll sind die Räume?",
         [("neubau", None), ("renovierung_leer", None), ("renovierung_bewohnt", None),
          ("altbau_bewohnt", None)]),
        ("ue_objekt", "Was soll geräumt werden?",
         [("wohnung", None), ("haus", None), ("keller", None)]),
        ("access", "Wie kommt man zu den Räumen?",
         [("eg_oder_lift", None), ("og_ohne_lift", None), ("enge_treppe", None)]),
    ],
    "umzug.wohnung": [
        ("volumen", "Wie viel Umzugsgut ungefähr (m³)?", None),
        ("stockwerk_auszug", "In welchem Stock liegt die alte Wohnung?", _FLOORS_ALT),
        ("stockwerk_einzug", "In welchem Stock liegt die neue Wohnung?", _FLOORS_ALT),
        ("halteverbot", "Soll die Firma die Halteverbotszone beantragen?",
         [("keine", None), ("eine", None), ("beide", None)]),
    ],
    "hausmeister.pauschale_we": [
        ("hm_wohneinheiten", "Wie viele Wohnungen hat das Haus?", None),
        ("hm_aussen", "Sollen auch Garten und Winterdienst übernommen werden?", None),
    ],
    "reinigung.haushalt_regelmaessig": [
        ("hr_stunden", "Wie viele Stunden je Termin?", None),
        ("hr_rhythmus", "Wie oft soll geputzt werden?",
         [("woechentlich", None), ("vierzehntaegig", None)]),
    ],
    "schaedlinge.wespennest": [
        ("wn_lage", "Wo hängt das Nest?",
         [("frei", None), ("rollladen", None), ("dach", None), ("geruest", None)]),
        ("wn_art", "Sind es Wespen oder Hornissen?",
         [("wespen", None), ("hornissen", None), ("unbekannt", None)]),
        ("wn_termin", "Wann soll jemand kommen?", [("werktag", None), ("sonntag", None)]),
    ],
    "umzug.klavier": [
        ("kl_art", "Welches Instrument?",
         [("pianino", None), ("stutzfluegel", None), ("konzertfluegel", None)]),
        ("kl_etagen", "Wie viele Stockwerke ohne Lift, beide Adressen zusammen?", None),
        ("kl_stimmen", "Soll das Instrument danach gestimmt werden?", None),
    ],
    "umzug.einlagerung": [
        ("qty", "Wie viel Lagerfläche brauchen Sie (m²), falls bekannt?", None),
        ("el_wohnflaeche", "Wie groß ist die Wohnung, deren Möbel eingelagert werden (m²)?",
         None),
    ],
    "umzug.helfer_kleintransport": [
        ("kh_stunden", "Wie viele Helferstunden ungefähr?", None),
        ("kh_fahrzeug", "Brauchen Sie auch ein Fahrzeug?",
         [("ohne", None), ("transporter", None)]),
    ],
    "reinigung.teppichwaesche": [
        ("tw_flaeche", "Wie groß ist der Teppich (m²)?", None),
        ("tw_art", "Was für ein Teppich ist es?",
         [("maschine", None), ("hand", None), ("seide", None)]),
    ],
})
PHOTO_REQUESTS.update({
    "umzug.entruempelung": ["Jeder Raum mit seinem Inhalt",
                            "Keller oder Dachboden, falls dabei",
                            "Hauseingang und Treppenhaus"],
    "umzug.wohnung": ["Die vollsten Räume, je ein Foto",
                      "Treppenhaus und Hauseingang an der alten Adresse"],
    "hausmeister.pauschale_we": ["Das Haus von außen", "Treppenhaus und Eingangsbereich"],
    "reinigung.haushalt_regelmaessig": ["Die Wohnung, ein Foto je Raum"],
    "schaedlinge.wespennest": ["Das Nest aus sicherem Abstand",
                               "Die Stelle am Haus, ganz im Bild"],
    "umzug.klavier": ["Das Instrument von vorne und von der Seite",
                      "Treppenhaus oder Zugang an beiden Adressen"],
    "umzug.einlagerung": ["Die Möbel, die eingelagert werden"],
    "umzug.helfer_kleintransport": ["Was getragen werden soll", "Treppenhaus und Zugang"],
    "reinigung.teppichwaesche": ["Der ganze Teppich von oben",
                                 "Flecken oder Schäden aus der Nähe"],
})
# ── end Wave E P14-data-service ──

# ── Wave E merge: the three trades now offered ─────────────────────────────
# An offered job needs a German customer word and a lead form (harness
# "offered job: German alias and lead form"). Words from the measured demand
# (cat-e/search/volumes.tsv: "Gerüst mieten", "Bausachverständiger").
for _k, _row in {
    "geruest.standard": {"both": ["Gerüst mieten", "Baugerüst", "Fassadengerüst", "Gerüstbau"]},
    "gutachter.bauschaden": {"both": ["Bausachverständiger", "Baugutachter",
                                      "Gutachter Bauschaden"]},
}.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row
for _k in ("geruest.standard", "solar.pv_dach", "gutachter.bauschaden"):
    assert _k not in BUYER_QUESTIONS and _k not in PHOTO_REQUESTS, _k
BUYER_QUESTIONS.update({
    "geruest.standard": [
        ("qty", "Wie viele Quadratmeter Fassade sollen eingerüstet werden?", None),
        ("gr_wochen", "Wie viele Wochen länger als vier Wochen wird das Gerüst gebraucht?", None),
        ("gr_netz", "Braucht das Gerüst ein Staubschutznetz?", None),
    ],
    "solar.pv_dach": [
        ("qty", "Wie groß soll die Anlage werden (kWp)?", None),
        ("pv_dachart", "Womit ist das Dach gedeckt?",
         [("ziegel", None), ("blech", None), ("klein", None)]),
        ("pv_speicher_kwh", "Soll ein Batteriespeicher dazu? Wenn ja, wie groß (kWh, 0 = ohne)?",
         None),
        ("pv_zaehler", "Muss der Zählerschrank erneuert werden?", None),
    ],
    "gutachter.bauschaden": [
        ("ga_umfang", "Geht es um einen Schaden oder um mehrere bzw. das ganze Gebäude?",
         [("einzeln", None), ("mehrere", None)]),
        ("qty", "Für wie viele Gebäude oder Wohnungen?", None),
    ],
})
PHOTO_REQUESTS.update({
    "geruest.standard": ["Die Fassade, die eingerüstet werden soll, ganz im Bild",
                         "Den Boden vor der Fassade (Zufahrt, Garten oder Gehweg)"],
    "solar.pv_dach": ["Die Dachfläche, auf die die Module sollen",
                      "Den geöffneten Zählerschrank"],
    "gutachter.bauschaden": ["Den Schaden aus der Nähe",
                             "Den Raum oder die Fassade mit dem Schaden im Überblick"],
})
# ── end Wave E merge ──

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


# ── Maler audit (audit_maler.py) ─────────────────────────────────────────
_AUDIT_MALER_ALIASES = {
    "maler.regie": {"both": ["Maler Stundenlohn", "Maler stundenweise", "Regiearbeit Maler",
                             "Kleinauftrag Maler"]},
    "maler.kleinreparatur": {"both": ["Wasserfleck überstreichen", "Wasserfleck Decke",
                                      "Loch in der Wand", "Dübellöcher verschließen",
                                      "Putz abgeplatzt", "Schönheitsreparatur"]},
    "maler.fliesen_lackieren": {"both": ["Fliesen streichen", "Fliesenlack",
                                         "Badfliesen überstreichen"]},
    "maler.kuechenfronten": {"both": ["Küche lackieren", "Küchenfronten streichen",
                                      "Möbel lackieren", "Schrank lackieren"]},
    "maler.holzdecke": {"both": ["Holzdecke weiß streichen", "Paneele streichen",
                                 "Holzvertäfelung streichen"]},
    "maler.haustuer_lackieren": {"both": ["Haustür streichen", "Eingangstür lackieren"],
                                 "DE": ["Wohnungseingangstür lackieren"]},
    "maler.treppe_lackieren": {"both": ["Treppe streichen", "Treppe lackieren",
                                        "Holztreppe abschleifen"],
                               "AT": ["Stiege streichen", "Holzstiege lackieren"]},
    "maler.stuckleisten": {"both": ["Zierleisten", "Stuck anbringen", "Deckenleisten",
                                    "Rosette montieren"]},
    "maler.klimaplatten": {"both": ["Kalziumsilikatplatten", "Innendämmung gegen Schimmel",
                                    "Schimmelschutzplatten"]},
    "maler.fensterlaeden": {"both": ["Fensterläden lackieren", "Klappläden streichen",
                                     "Holzläden streichen"]},
}
assert not set(_AUDIT_MALER_ALIASES) & set(ALIASES)
ALIASES.update(_AUDIT_MALER_ALIASES)
LABELS[("maler.treppe_lackieren", "job")] = {"AT": "Holzstiege lackieren"}
BUYER_QUESTIONS.update({
    "maler.regie": [
        ("rg_stunden", "Wie viele Stunden schätzen Sie?", None),
        ("rg_material", "Wer besorgt Farbe und Material?",
         [("betrieb", "Der Betrieb"), ("kunde", "Ich selbst")]),
        ("rg_hoehe", "Wie hoch ist die Arbeit?", [("bis_3", None), ("darueber", None)]),
    ],
    "maler.kleinreparatur": [
        ("kr_anzahl", "Wie viele Stellen sind es?", None),
        ("kr_art", "Was ist beschädigt?",
         [("wasserfleck", None), ("duebelloecher", "Dübellöcher"), ("loch", None),
          ("putz", None)]),
        ("kr_groesse", "Wie groß ist die größte Stelle?",
         [("klein", None), ("mittel", None), ("gross", None)]),
        ("kr_ort", "Ist es an der Wand oder an der Decke?", [("wand", None), ("decke", None)]),
    ],
    "maler.fliesen_lackieren": [
        ("fl_flaeche", Q_AREA_M2, None),
        ("fl_bereich", "Wo sind die Fliesen?",
         [("kueche", None), ("bad", None), ("boden", None), ("dusche", None)]),
        ("fl_zustand", "Sitzen alle Fliesen fest?", [("fest", None), ("lose", None)]),
    ],
    "maler.kuechenfronten": [
        ("kf_flaeche", "Wie viele Quadratmeter Türen und Schubladen sind es ungefähr?", None),
        ("kf_material", "Wie ist die Oberfläche jetzt?",
         [("lackiert", None), ("holz", None), ("folie", None)]),
        ("kf_seiten", "Sollen auch die Innenseiten lackiert werden?",
         [("aussen", None), ("beide", None)]),
    ],
    "maler.holzdecke": [
        ("hd_flaeche", "Wie viele Quadratmeter Holz sind es ungefähr?", None),
        ("hd_ausfuehrung", "Wie soll es aussehen?", [("deckend", None), ("lasur", None)]),
        ("hd_oberflaeche", "Wie ist das Holz jetzt behandelt?",
         [("lasiert", None), ("roh", None), ("gewachst", None)]),
        ("moebel", Q_FURNITURE, O_FURNITURE),
    ],
    "maler.haustuer_lackieren": [
        ("ht_anzahl", Q_COUNT_DOORS, None),
        ("ht_tuer", "Welche Tür ist es?", [("haustuer", None), ("wohnungstuer", None)]),
        ("ht_seiten", "Welche Seiten sollen lackiert werden?",
         [("eine", None), ("beide", None)]),
        ("ht_zustand", "Hält der alte Anstrich noch?", [("fest", None), ("blaettert", None)]),
    ],
    "maler.treppe_lackieren": [
        ("tl_stufen", "Wie viele Stufen hat die Treppe?", None),
        ("tl_methode", "Was soll gemacht werden?",
         [("schleifen", None), ("deckend", None)]),
        ("tl_form", "Welche Form hat die Treppe?", [("gerade", None), ("gewendelt", None)]),
        ("tl_gelaender", "Wie viele Meter Geländer sollen mitlackiert werden?", None),
    ],
    "maler.stuckleisten": [
        ("sl_laenge", "Wie viele Laufmeter Leisten sind es ungefähr?", None),
        ("sl_material", "Aus welchem Material sollen die Leisten sein?",
         [("pu", None), ("styropor", None), ("gips", None)]),
        ("sl_streichen", "Sollen die Leisten auch gestrichen werden?", None),
    ],
    "maler.klimaplatten": [
        ("kp_flaeche", Q_WALL_M2, None),
        ("kp_untergrund", "Was ist jetzt auf der Wand?",
         [("putz", None), ("tapete", None), ("gips", None)]),
        ("kp_schimmel", "Ist Schimmel an der Wand?", None),
    ],
    "maler.fensterlaeden": [
        ("fd_anzahl", "Wie viele Flügel sind es? Bitte jeden einzeln zählen.", None),
        ("fd_bauart", "Wie sehen die Läden aus?", [("glatt", None), ("lamellen", None)]),
        ("fd_zustand", "Hält der alte Anstrich noch?", [("fest", None), ("blaettert", None)]),
    ],
})
PHOTO_REQUESTS.update({
    "maler.regie": [P_ROOM, P_DAMAGE],
    "maler.kleinreparatur": [P_DAMAGE, "Die ganze Wand oder Decke mit der Stelle"],
    "maler.fliesen_lackieren": ["Die ganze Fläche", P_SURFACE],
    "maler.kuechenfronten": ["Die Küche oder das Möbel im Ganzen", "Eine Front aus der Nähe"],
    "maler.holzdecke": [P_ROOM, P_WOOD],
    "maler.haustuer_lackieren": ["Jede Tür ganz, von beiden Seiten", P_SURFACE],
    "maler.treppe_lackieren": ["Die Treppe von unten und von oben", P_WOOD],
    "maler.stuckleisten": [P_ROOM, "Eine Ecke zwischen Wand und Decke"],
    "maler.klimaplatten": [P_ROOM, "Die Außenwand mit Fenster und Ecken"],
    "maler.fensterlaeden": [P_FACADE, "Einen Fensterladen aus der Nähe"],
})
# The quantity has its own question on these jobs now.
for _k, _q in (("maler.decke", "deckenflaeche"), ("maler.spachteln_q3", "wandflaeche"),
               ("maler.spachteln_q4", "wandflaeche"), ("maler.tapete_entfernen", "wandflaeche"),
               ("maler.tapezieren", "wandflaeche"), ("maler.designtapete", "wandflaeche"),
               ("maler.strukturputz", "wandflaeche")):
    BUYER_QUESTIONS[_k] = [((_q if row[0] == "qty" else row[0]), *row[1:])
                           for row in BUYER_QUESTIONS[_k]]
# ── end Maler audit ──


# ── Elektrik audit (1 January 2027) ─────────────────────────────────────
# Words for the twelve new jobs of audit_elektrik.py and the questions the
# audit added to the existing ones.
_AUDIT_ELEKTRIK_ALIASES = {
    "elektrik.regie": {
        "both": ["Elektriker Stunde", "Elektriker Stundensatz", "Regiearbeit Elektriker",
                 "Kleinreparatur Elektro", "Mängelbehebung", "E-Check Mängel beheben"],
        "AT": ["Mängelbehebung E-Befund", "Regiestunde Elektriker"],
        "DE": ["Stundenlohnarbeiten Elektro"]},
    "elektrik.erdung": {
        "both": ["Erdung nachrüsten", "Tiefenerder", "Staberder", "Erdspieß",
                 "Potentialausgleich", "Hauptpotentialausgleich", "Erdungsanlage",
                 "Fundamenterder fehlt", "Erder"],
        "AT": ["Nullung umstellen"], "DE": ["Haupterdungsschiene"]},
    "elektrik.erdkabel": {
        "both": ["Erdkabel", "Erdkabel verlegen", "Strom ins Gartenhaus", "Strom zur Garage",
                 "Kabelgraben", "NYY", "Zuleitung Carport"],
        "AT": ["E-YY", "Kabelkünette"], "DE": ["Erdkabel NYY-J"]},
    "elektrik.badluefter": {
        "both": ["Badlüfter", "Lüfter tauschen", "Badezimmerlüfter", "WC-Lüfter", "Abluft Bad",
                 "Feuchtesensor Lüfter"],
        "AT": ["Ventilator Bad"], "DE": ["Abluftventilator"]},
    "elektrik.baustrom": {
        "both": ["Baustrom", "Baustromverteiler", "Baustromanschluss", "Strom auf der Baustelle"],
        "AT": ["Baustromkasten"], "DE": ["Baustromverteiler mieten"]},
    "elektrik.gartenbeleuchtung": {
        "both": ["Gartenbeleuchtung", "Wegbeleuchtung", "Pollerleuchte", "Gartenleuchten",
                 "Bodenstrahler", "Außenbeleuchtung", "Terrassenbeleuchtung"],
        "AT": ["Einfahrt beleuchten"], "DE": ["Gartenspots"]},
    "elektrik.notstrom": {
        "both": ["Notstrom", "Notstromeinspeisung", "Blackout", "Ersatzstrom",
                 "Aggregat anschließen", "Netzumschalter", "Stromausfall vorsorgen"],
        "AT": ["Blackout-Vorsorge"], "DE": ["Notstromaggregat anschließen"]},
    "elektrik.wechselrichter": {
        "both": ["Wechselrichter tauschen", "Wechselrichter defekt", "PV Wechselrichter",
                 "Hybridwechselrichter", "Solaranlage Wechselrichter"],
        "AT": ["Inverter tauschen"], "DE": ["Wechselrichter austauschen"]},
    "elektrik.pv_anschluss": {
        "both": ["PV anschließen", "PV anmelden", "Photovoltaik Netzanschluss",
                 "PV Inbetriebnahme", "Solaranlage anschließen"],
        "AT": ["PV Fertigmeldung", "Netzzugang PV"], "DE": ["PV AC-Anschluss"]},
    "elektrik.notlicht_pruefung": {
        "both": ["Notbeleuchtung prüfen", "Sicherheitsbeleuchtung", "Notlicht",
                 "Fluchtwegbeleuchtung", "Notlichtprüfung", "Akku Notleuchte"],
        "AT": ["Fluchtwegleuchte prüfen"], "DE": ["Rettungszeichenleuchte"]},
    "elektrik.wlan": {
        "both": ["WLAN", "Access-Point", "WLAN Verstärker", "Heimnetz", "Internet im ganzen Haus",
                 "Netzwerkschrank"],
        "AT": ["WLAN einrichten"], "DE": ["WLAN Repeater"]},
    "elektrik.treppenhauslicht": {
        "both": ["Allgemeinbeleuchtung", "LED Umrüstung", "Treppenlichtautomat",
                 "Bewegungsmelder Treppenhaus", "Licht im Treppenhaus"],
        "AT": ["Stiegenhausbeleuchtung", "Stiegenhauslicht", "Ganglicht"],
        "DE": ["Treppenhausbeleuchtung", "Hausflur Licht"]},
    "elektrik.leitung_verlegen": {"DE": ["Stromleitung verlegen"]},
    "elektrik.smarthome": {"DE": ["Rollladensteuerung nachrüsten"]},
    "elektrik.zaehlerschrank": {"DE": ["Zählerschrank erneuern"]},
}
for _k, _row in _AUDIT_ELEKTRIK_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]

_AUDIT_ELEKTRIK_LABELS = {
    ("elektrik.treppenhauslicht", "job"): {
        "AT": "Stiegenhausbeleuchtung auf LED umrüsten",
        "DE": "Treppenhausbeleuchtung auf LED umrüsten"},
}
assert not set(_AUDIT_ELEKTRIK_LABELS) & set(LABELS)
LABELS.update(_AUDIT_ELEKTRIK_LABELS)

_AUDIT_ELEKTRIK_BUYER = {
    "elektrik.regie": [
        ("el_arbeit", "Worum geht es?", [
            ("reparatur", "Eine Reparatur"), ("maengel", "Mängel aus einem Prüfbericht"),
            ("umbau", "Umbau oder Erweiterung"), ("sonstiges", "Etwas anderes")]),
        ("el_stunden", "Wie viele Stunden schätzen Sie ungefähr?", None),
    ],
    "elektrik.erdung": [
        ("er_anlass", "Warum brauchen Sie eine Erdung?", [
            ("fehlt", "Es gibt keine"), ("befund", "Mangel in einem Prüfbericht"),
            ("pv", "Für Photovoltaik, Wallbox oder Zählerschrank")]),
        ("er_laenge", "Wie viele Meter sind es vom Garten bis zum Zählerschrank?", None),
    ],
    "elektrik.erdkabel": [
        ("ek_laenge", "Wie viele Meter sind es ungefähr?", None),
        ("ek_graben", "Wer macht den Graben?", [
            ("uns", "Sie, im Garten"), ("pflaster", "Sie, unter Pflaster"),
            ("bauseits", "Der Graben ist schon offen")]),
        ("ek_kabel", "Was soll angeschlossen werden?", [
            ("5x2,5", "Werkstatt oder Starkstrom"), ("3x2,5", "Steckdosen"),
            ("3x1,5", "Nur Licht"), ("5x6", "Wallbox")]),
    ],
    "elektrik.badluefter": [
        ("bl_art", "Gibt es schon einen Lüfter?", [
            ("tausch", "Ja, er soll getauscht werden"),
            ("schacht", "Nein, aber einen Lüftungsschacht"),
            ("wand", "Nein, er soll durch die Außenwand")]),
        ("bl_anzahl", "Wie viele Lüfter sind es?", None),
    ],
    "elektrik.baustrom": [
        ("bt_monate", "Wie viele Monate brauchen Sie den Baustrom?", None),
        ("bt_laenge", "Wie viele Meter sind es bis zum Anschlusspunkt?", None),
    ],
    "elektrik.gartenbeleuchtung": [
        ("gl_anzahl", "Wie viele Leuchten sollen es sein?", None),
        ("gl_art", "Welche Leuchten möchten Sie?", [
            ("poller", None), ("boden", None), ("spot", "Kleine Gartenspots"), ("wand", None),
            ("bauseits", "Ich habe schon welche")]),
        ("gl_graben", "Sollen wir auch den Graben machen?", [("bauseits", "Nein"), ("uns", "Ja")]),
    ],
    "elektrik.notstrom": [
        ("no_quelle", "Womit wollen Sie den Strom erzeugen?", [
            ("aggregat", "Mit einem Aggregat"), ("speicher", "Mit PV und Speicher")]),
        ("no_kreise", "Wie viele Stromkreise sollen weiterlaufen?", None),
    ],
    "elektrik.wechselrichter": [
        ("wr_kwp", "Wie groß ist die PV-Anlage?", [("bis_10", None), ("10_30", None)]),
        ("wr_typ", "Gibt es einen Stromspeicher?", [("string", "Nein"), ("hybrid", "Ja")]),
        ("wr_grund", "Warum soll der Wechselrichter getauscht werden?", [
            ("defekt", "Er ist defekt"), ("garantie", "Er ist defekt, die Garantie läuft noch"),
            ("speicher", "Ein Speicher kommt dazu")]),
    ],
    "elektrik.pv_anschluss": [
        ("pa_kwp", "Wie groß ist die PV-Anlage?", [("bis_10", None), ("10_30", None)]),
        ("pa_wr", "Hängt der Wechselrichter schon?", [("haengt", "Ja"), ("montieren", "Nein")]),
        ("pa_laenge", "Wie viele Meter sind es vom Wechselrichter zum Sicherungskasten?", None),
    ],
    "elektrik.notlicht_pruefung": [
        ("nl_anzahl", "Wie viele Notleuchten gibt es?", None),
        ("nl_system", "Haben die Leuchten eigene Akkus?", [
            ("einzel", "Ja"), ("zentral", "Nein, eine zentrale Batterie")]),
    ],
    "elektrik.wlan": [
        ("ap_anzahl", "An wie vielen Stellen fehlt der Empfang?", None),
        ("ap_leitung", "Gibt es dort schon eine Netzwerkdose?", None),
    ],
    "elektrik.treppenhauslicht": [
        ("sh_anzahl", "Wie viele Leuchten sind es?", None),
        ("sh_steuerung", "Wie soll das Licht geschaltet werden?", [
            ("bleibt", "Wie bisher"), ("automat", "Mit Zeitschaltung"),
            ("sensor", "Mit Bewegungsmelder")]),
    ],
}
_AUDIT_ELEKTRIK_PHOTOS = {
    "elektrik.regie": ["Die Stelle, um die es geht", P_PANEL],
    "elektrik.erdung": [P_PANEL, "Die Stelle neben dem Haus, wo der Erder hin kann",
                        "Den Prüfbericht, falls vorhanden"],
    "elektrik.erdkabel": ["Den Weg, auf dem das Kabel liegen soll", P_PANEL],
    "elektrik.badluefter": ["Den alten Lüfter oder die Stelle für den neuen", P_PLATE],
    "elektrik.baustrom": ["Die Stelle für den Verteiler", "Den Anschlusspunkt am Haus oder Mast"],
    "elektrik.gartenbeleuchtung": ["Den Garten bzw. Weg bei Tageslicht", P_PANEL],
    "elektrik.notstrom": [P_PANEL, "Das Typenschild von Aggregat oder Speicher"],
    "elektrik.wechselrichter": ["Den Wechselrichter mit Anschlüssen", P_PLATE],
    "elektrik.pv_anschluss": ["Den Wechselrichter oder den Platz dafür", P_PANEL],
    "elektrik.notlicht_pruefung": ["Eine der Leuchten aus der Nähe",
                                   "Den letzten Prüfbericht, falls vorhanden"],
    "elektrik.wlan": ["Die Stelle, an der der Router steht", "Den Grundriss, falls vorhanden"],
    "elektrik.treppenhauslicht": ["Eine der Leuchten aus der Nähe",
                                  "Das Treppenhaus über mehrere Geschosse"],
}
assert not (set(_AUDIT_ELEKTRIK_BUYER) & set(BUYER_QUESTIONS))
assert not (set(_AUDIT_ELEKTRIK_PHOTOS) & set(PHOTO_REQUESTS))
BUYER_QUESTIONS.update(_AUDIT_ELEKTRIK_BUYER)
PHOTO_REQUESTS.update(_AUDIT_ELEKTRIK_PHOTOS)
# ── end Elektrik audit ──


# ── Garten audit (1 January 2027) ───────────────────────────────────────
# Words for the eighteen new jobs of audit_garten.py, and the customer words
# and buyer questions seventeen older garden jobs never had.
_AUDIT_GARTEN_ALIASES = {
    "garten.stunde": {
        "both": ["Gärtner Stunde", "Gärtner Stundensatz", "Gartenarbeit", "Gartenhilfe",
                 "Regiearbeit Garten", "Gartenpflege nach Stunden"],
        "AT": ["Regiestunde Gärtner"], "DE": ["Stundenlohnarbeiten Garten"]},
    "garten.platten_verlegen": {
        "both": ["Terrassenplatten verlegen", "Platten verlegen", "Gehwegplatten",
                 "Feinsteinzeug Terrasse", "Natursteinplatten", "Terrasse bauen",
                 "Steinterrasse", "Platten auf Stelzlager"],
        "AT": ["Waschbetonplatten tauschen"], "DE": ["Terrassenbau Platten"]},
    "garten.rasen_duengen": {
        "both": ["Rasen düngen", "Rasendünger", "Rasenpflege", "Nachsaat", "Rasen nachsäen",
                 "Rasen kalken"],
        "AT": ["Herbstdüngung Rasen"], "DE": ["Rasendüngung"]},
    "garten.bewaesserung_wartung": {
        "both": ["Bewässerung einwintern", "Bewässerung winterfest machen",
                 "Bewässerungsanlage warten", "Beregnung reparieren", "Regner defekt",
                 "Bewässerung in Betrieb nehmen"],
        "AT": ["Gartenbewässerung ausblasen"], "DE": ["Beregnungsanlage ausblasen"]},
    "garten.gartentor": {
        "both": ["Gartentor einbauen", "Gartentor tauschen", "Gartentor reparieren",
                 "Gartentür", "Einfahrtstor", "Hoftor", "Torantrieb nachrüsten",
                 "Schiebetor einbauen"],
        "AT": ["Gartentürl"], "DE": ["Gartenpforte", "Hoftorantrieb"]},
    "garten.straeucher_pflanzen": {
        "both": ["Sträucher pflanzen", "Stauden pflanzen", "Büsche pflanzen", "Rosen pflanzen",
                 "Gräser pflanzen"],
        "AT": ["Stauden setzen"], "DE": ["Ziersträucher pflanzen"]},
    "garten.randsteine": {
        "both": ["Randsteine setzen", "Rasenkante", "Rasenkantensteine", "Beeteinfassung",
                 "Mähkante", "Bordsteine setzen"],
        "AT": ["Leistensteine", "Gartenrandstein"], "DE": ["Tiefbord setzen", "Kantensteine"]},
    "garten.pflaster_reparatur": {
        "both": ["Pflaster reparieren", "Pflaster abgesunken", "Platten abgesunken",
                 "Spurrinnen Einfahrt", "Pflaster neu verlegen", "Lose Platten"],
        "AT": ["Pflastersteine richten"], "DE": ["Pflaster ausbessern"]},
    "garten.zaun_reparatur": {
        "both": ["Zaun reparieren", "Zaun entfernen", "Zaun abbauen", "Zaunpfosten tauschen",
                 "Zaunlatten erneuern", "Zaun umgefallen"],
        "AT": ["Zaunsteher tauschen"], "DE": ["Zaun demontieren"]},
    "garten.strauch_roden": {
        "both": ["Strauch entfernen", "Strauch ausgraben", "Busch entfernen", "Büsche roden",
                 "Wurzeln entfernen"],
        "AT": ["Stauden ausgraben"], "DE": ["Sträucher roden"]},
    "garten.baumkontrolle": {
        "both": ["Baumkontrolle", "Baum prüfen", "Standsicherheit Baum", "Baumkataster",
                 "Baum nach Sturm prüfen"],
        "AT": ["Baumüberprüfung"], "DE": ["Regelkontrolle Baum"]},
    "garten.gartenplanung": {
        "both": ["Gartenplanung", "Gartenplan", "Gartengestaltung", "Gartendesign",
                 "Pflanzplan", "Garten neu gestalten"],
        "AT": ["Gartenplaner"], "DE": ["Gartenarchitekt"]},
    "garten.gelaende_modellieren": {
        "both": ["Gelände modellieren", "Gelände begradigen", "Garten einebnen", "Böschung",
                 "Humus verteilen", "Erde auffüllen"],
        "AT": ["Planie", "Humusieren"], "DE": ["Mutterboden verteilen", "Planum herstellen"]},
    "garten.natursteinmauer": {
        "both": ["Natursteinmauer", "Trockenmauer", "Steinmauer", "Bruchsteinmauer",
                 "Trockensteinmauer"],
        "AT": ["Steinschlichtung"], "DE": ["Gartenmauer Naturstein"]},
    "garten.winterfest": {
        "both": ["Garten winterfest machen", "Herbstputz im Garten", "Kübelpflanzen einpacken",
                 "Winterschutz Garten"],
        "AT": ["Garten einwintern"], "DE": ["Garten auf den Winter vorbereiten"]},
    "garten.grabpflege": {
        "both": ["Grabpflege", "Grab bepflanzen", "Grabgestaltung", "Grabbepflanzung",
                 "Urnengrab bepflanzen"],
        "AT": ["Allerheiligen Grab"], "DE": ["Totensonntag Grab"]},
    "garten.wiese_maehen": {
        "both": ["Wiese mähen", "Hohes Gras mähen", "Böschung mähen", "Freischneiden",
                 "Motorsense", "Grundstück mähen"],
        "AT": ["Bauplatz mähen"], "DE": ["Wildwuchs freischneiden"]},
    "garten.teich_pflege": {
        "both": ["Teich reinigen", "Gartenteich reinigen", "Teichfolie erneuern", "Algen im Teich",
                 "Teichpflege", "Teichschlamm absaugen"],
        "AT": ["Biotop reinigen"], "DE": ["Teichreinigung"]},
    # Older jobs without any German customer word.
    "garten.vertikutieren": {"both": ["Rasen vertikutieren", "Moos im Rasen"]},
    "garten.rasen_neu": {"both": ["Rasen säen", "Rasen neu anlegen", "Rasen ansäen"]},
    "garten.beet_anlegen": {"both": ["Blumenbeet anlegen", "Staudenbeet"]},
    "garten.hecke_pflanzen": {"both": ["Hecke setzen", "Thujen pflanzen", "Kirschlorbeer pflanzen"]},
    "garten.bewaesserung": {"both": ["Bewässerungsanlage", "Rasensprenger einbauen",
                                     "Automatische Gartenbewässerung"]},
    "garten.mauer_gabione": {"both": ["Gabionen", "Steinkörbe", "Gabionenzaun"]},
    "garten.drainage": {"both": ["Drainage verlegen", "Wasser im Garten", "Staunässe"]},
    "garten.treppe_aussen": {"both": ["Außentreppe bauen", "Gartentreppe", "Stufen im Garten"],
                             "AT": ["Gartenstiege"]},
    "garten.pool": {"both": ["Pool bauen", "Schwimmbecken", "GFK-Pool"]},
}
for _k, _row in _AUDIT_GARTEN_ALIASES.items():
    _have = ALIASES.setdefault(_k, {})
    for _part, _words in _row.items():
        _have[_part] = [*(_have.get(_part) or []),
                        *(w for w in _words if w not in (_have.get(_part) or []))]

_AUDIT_GARTEN_LABELS = {
    ("garten.treppe_aussen", "job"): {"AT": "Gartenstiege anlegen"},
}
assert not set(_AUDIT_GARTEN_LABELS) & set(LABELS)
LABELS.update(_AUDIT_GARTEN_LABELS)

_WAY_IN = ("access", "Wie kommt man mit Geräten in den Garten?", None)
_AUDIT_GARTEN_BUYER = {
    "garten.stunde": [
        ("gs_arbeit", "Worum geht es?",
         [("pflege", "Pflegen und aufräumen"), ("bau", "Etwas bauen oder anlegen")]),
        ("gs_stunden", "Wie viele Stunden schätzen Sie ungefähr?", None),
        ("gs_rhythmus", "Einmal oder regelmäßig?",
         [("einmalig", None), ("14_taegig", "Alle zwei Wochen"), ("monatlich", "Jeden Monat")]),
    ],
    "garten.platten_verlegen": [
        ("flaeche", "Wie viele Quadratmeter sollen belegt werden?", None),
        ("pv_unterbau", "Was ist jetzt dort?",
         [("neu", "Erde oder Wiese"), ("vorhanden", "Beton oder ein fester Unterbau")]),
        ("pv_material", "Welche Platten möchten Sie?",
         [("beton", None), ("feinsteinzeug", "Feinsteinzeug (Keramik)"), ("naturstein", None),
          ("bauseits", "Ich habe schon welche")]),
        ("pv_altbelag", "Liegt dort ein alter Belag, der weg soll?", None),
    ],
    "garten.rasen_duengen": [
        ("flaeche", "Wie groß ist der Rasen (m²)?", None),
        ("rd_nachsaat", "Gibt es kahle Stellen im Rasen?", None),
    ],
    "garten.bewaesserung_wartung": [
        ("bw_anlass", "Was soll gemacht werden?",
         [("einwintern", "Für den Winter entleeren"), ("fruehjahr", "Im Frühjahr einschalten"),
          ("stoerung", "Etwas funktioniert nicht")]),
        ("bw_kreise", "Wie viele Kreise hat die Anlage?", None),
    ],
    "garten.gartentor": [
        ("gt_art", "Was brauchen Sie?",
         [("gehtuer", "Eine Gartentür"), ("zweifluegelig", "Ein Tor mit zwei Flügeln"),
          ("schiebetor", "Ein Schiebetor"), ("nur_antrieb", "Einen Antrieb für mein Tor"),
          ("reparatur", "Eine Reparatur")]),
        ("gt_alt", "Muss ein altes Tor weg?", None),
        ("gt_antrieb", "Soll das Tor elektrisch aufgehen?", None),
    ],
    "garten.straeucher_pflanzen": [
        ("anzahl", "Wie viele Pflanzen sind es?", None),
        ("sp_art", "Was soll gepflanzt werden?",
         [("strauch", None), ("staude", None), ("gross", None)]),
        ("sp_ware", "Haben Sie die Pflanzen schon?",
         [("bauseits", "Ja"), ("liefern", "Nein, bitte mitbringen")]),
    ],
    "garten.randsteine": [
        ("laenge", "Wie viele Meter sind es?", None),
        ("rs_alt", "Müssen alte Randsteine weg?", None),
    ],
    "garten.pflaster_reparatur": [
        ("flaeche", "Wie groß ist die schadhafte Stelle (m²)?", None),
        ("pp_schaden", "Was ist passiert?",
         [("gesunken", "Abgesunken"), ("wurzeln", "Wurzeln drücken hoch"),
          ("gebrochen", "Steine sind gebrochen")]),
    ],
    "garten.zaun_reparatur": [
        ("zr_art", "Was soll gemacht werden?",
         [("reparieren", "Den Zaun reparieren"), ("entfernen", "Den Zaun entfernen")]),
        ("laenge", "Wie viele Meter sind es?", None),
        ("zr_pfosten", "Wie viele Pfosten sind betroffen?", None),
    ],
    "garten.strauch_roden": [
        ("anzahl", "Wie viele Sträucher sollen weg?", None),
        ("sr_groesse", "Wie hoch sind sie?",
         [("klein", None), ("mittel", None), ("gross", None)]),
        _WAY_IN,
    ],
    "garten.baumkontrolle": [
        ("anzahl", "Wie viele Bäume sind es?", None),
        ("bk_anlass", "Warum soll kontrolliert werden?",
         [("regel", "Zur Sicherheit"), ("schaden", "Nach einem Sturm oder Schaden")]),
    ],
    "garten.gartenplanung": [
        ("pl_groesse", "Wie groß ist der Garten?",
         [("bis_500", None), ("bis_1000", None), ("ueber_1000", None)]),
        ("pl_3d", "Möchten Sie eine 3D-Ansicht?", None),
    ],
    "garten.gelaende_modellieren": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("gm_neigung", "Wie ist das Gelände?",
         [("eben", None), ("haenge", None)]),
        _WAY_IN,
    ],
    "garten.natursteinmauer": [
        ("flaeche", "Wie lang und wie hoch soll die Mauer werden (m²)?", None),
        ("nm_funktion", "Soll die Mauer einen Hang halten?",
         [("frei", "Nein"), ("stuetz", "Ja")]),
        ("nm_stein", "Haben Sie die Steine schon?",
         [("vorhanden", "Ja"), ("sandstein", "Nein, Sandstein oder Kalkstein"),
          ("granit", "Nein, Granit")]),
    ],
    "garten.winterfest": [
        ("wf_groesse", "Wie groß ist der Garten?",
         [("bis_200", None), ("bis_500", None), ("bis_1000", None)]),
        ("wf_kuebel", "Wie viele Kübelpflanzen sollen eingepackt werden?", None),
    ],
    "garten.grabpflege": [
        ("gp_art", "Was soll gemacht werden?",
         [("bepflanzen", "Neu bepflanzen"), ("pflegen", "Regelmäßig pflegen")]),
        ("gp_groesse", "Was für ein Grab ist es?",
         [("einzel", None), ("doppel", None), ("urne", None)]),
    ],
    "garten.wiese_maehen": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("wm_hoehe", "Wie hoch ist das Gras?", [("knie", None), ("hoch", None)]),
        ("wm_gut", "Soll das Gras mitgenommen werden?",
         [("abtransport", "Ja"), ("zusammen", "Nein, auf einen Haufen"),
          ("liegen", "Nein, es kann liegen bleiben")]),
    ],
    "garten.teich_pflege": [
        ("flaeche", "Wie groß ist der Teich (m²)?", None),
        ("tp_arbeit", "Was soll gemacht werden?",
         [("reinigen", "Reinigen"), ("folie", "Reinigen und neue Folie")]),
    ],
    # Older jobs that had no lead form.
    "garten.baumfaellung": [
        ("anzahl", "Wie viele Bäume sollen gefällt werden?", None),
        ("groesse", "Wie hoch ist der Baum ungefähr?",
         [("bis_8", None), ("bis_15", None), ("ueber_15", None)]),
        ("umfeld", "Ist rund um den Baum Platz?",
         [("frei", "Ja, er kann umfallen"), ("beengt", "Nein, Haus oder Zaun sind nah")]),
        ("genehmigung", "Liegt eine Genehmigung vor?",
         [("liegt_vor", "Ja"), ("nicht_noetig", "Sie ist nicht nötig"),
          ("offen", "Das weiß ich nicht")]),
    ],
    "garten.baumschnitt": [
        ("anzahl", "Wie viele Bäume sollen geschnitten werden?", None),
        ("groesse", "Wie hoch ist der Baum?",
         [("obstbaum", "Obstbaum, vom Boden erreichbar"), ("mittel", "Bis 10 m"),
          ("gross", "Über 10 m")]),
        _WAY_IN,
    ],
    "garten.vertikutieren": [
        ("flaeche", "Wie groß ist der Rasen (m²)?", None),
        ("moos", "Ist viel Moos im Rasen?", None),
        ("nachsaat", "Soll danach nachgesät werden?", None),
    ],
    "garten.laub": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("menge", "Wie viel Laub liegt dort?", [("leicht", "Wenig"), ("stark", "Viel")]),
    ],
    "garten.winterdienst": [
        ("flaeche", "Wie viele Quadratmeter sind zu räumen?", None),
        ("wd_abrechnung", "Wie möchten Sie zahlen?",
         [("saison", "Fester Preis für den Winter"), ("pro_einsatz", "Je Einsatz")]),
        ("bereitschaft", "An welchen Tagen soll geräumt werden?",
         [("werktags", "Nur an Werktagen"), ("taeglich", "Auch am Wochenende")]),
    ],
    "garten.rasen_neu": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("vorbereitung", "Was ist jetzt dort?",
         [("erdplanum", "Ebene Erde"), ("altrasen", "Ein alter Rasen"),
          ("bauland", "Eine Baustelle")]),
        _WAY_IN,
    ],
    "garten.rollrasen": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("vorbereitung", "Was ist jetzt dort?",
         [("erdplanum", "Ebene Erde"), ("altrasen", "Ein alter Rasen"),
          ("bauland", "Eine Baustelle")]),
        _WAY_IN,
    ],
    "garten.beet_anlegen": [
        ("flaeche", "Wie groß soll das Beet werden (m²)?", None),
        ("bepflanzung", "Was soll dort wachsen?",
         [("bodendecker", "Niedrige Pflanzen"), ("stauden", "Blühende Stauden"),
          ("gehoelze", "Sträucher")]),
    ],
    "garten.hecke_pflanzen": [
        ("laenge", "Wie lang soll die Hecke werden (Meter)?", None),
        ("hoehe", "Wie hoch soll die Hecke gleich sein?",
         [("bis_100", None), ("bis_175", None), ("ueber_175", None)]),
        ("art", "Welche Pflanze möchten Sie?",
         [("hainbuche", None), ("zypresse", None), ("kirschlorbeer", None), ("eibe", None)]),
    ],
    "garten.bewaesserung": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("wasserquelle", "Woher kommt das Wasser?",
         [("hausanschluss", "Aus dem Haus"), ("brunnen", None), ("zisterne", None)]),
    ],
    "garten.terrasse_holz": [
        ("flaeche", "Wie groß soll die Terrasse werden (m²)?", None),
        ("material", "Welches Material möchten Sie?",
         [("laerche", None), ("bangkirai", None), ("wpc", "WPC (Verbundmaterial)")]),
        ("unterkonstruktion", "Was ist jetzt dort?",
         [("stelzlager", "Erde oder Wiese"), ("platte", "Eine Betonplatte")]),
    ],
    "garten.zaun": [
        ("laenge", "Wie viele Meter Zaun brauchen Sie?", None),
        ("za_typ", "Welcher Zaun soll es sein?",
         [("dsm", None), ("dsm_streifen", None), ("maschendraht", None), ("holz", None),
          ("wpc", None)]),
        ("hoehe", "Wie hoch soll der Zaun werden?",
         [("100", None), ("150", None), ("200", None)]),
        ("tor", "Brauchen Sie ein Tor?",
         [("kein", "Nein"), ("einfluegelig", "Eine Gartentür"),
          ("zweifluegelig", "Ein Tor mit zwei Flügeln"), ("schiebetor", "Ein Schiebetor")]),
    ],
    "garten.sichtschutz": [
        ("laenge", "Wie viele Meter sind es?", None),
        ("material", "Welches Material möchten Sie?",
         [("holz", None), ("wpc", "WPC (Verbundmaterial)"), ("glas_alu", None)]),
        ("hoehe", "Wie hoch soll er werden?",
         [("150", None), ("180", None), ("200", None)]),
    ],
    "garten.mauer_gabione": [
        ("flaeche", "Wie lang und wie hoch soll die Mauer werden (m²)?", None),
        ("funktion", "Soll die Mauer einen Hang halten?",
         [("gestaltung", "Nein"), ("stuetz", "Ja")]),
    ],
    "garten.drainage": [
        ("laenge", "Wie viele Meter Drainage brauchen Sie ungefähr?", None),
        ("ableitung", "Wohin kann das Wasser fließen?",
         [("gelaende", "Im Garten bergab"), ("kanal", "In den Kanal"),
          ("sickerschacht", "In einen Sickerschacht")]),
    ],
    "garten.treppe_aussen": [
        ("stufen", "Wie viele Stufen werden es?", None),
        ("breite", "Wie breit soll die Treppe werden?",
         [("bis_100", None), ("bis_150", None), ("ueber_150", None)]),
        _WAY_IN,
    ],
    "garten.pool": [
        ("groesse", "Wie groß soll der Pool werden?",
         [("klein", None), ("mittel", None), ("gross", None)]),
        ("technik", "Was wünschen Sie dazu?",
         [("basis", "Nur Filter und Pumpe"), ("komfort", "Auch eine Heizung"),
          ("premium", "Heizung, Abdeckung und Gegenstrom")]),
        _WAY_IN,
    ],
}
_AUDIT_GARTEN_PHOTOS = {
    "garten.stunde": ["Den Garten im Ganzen", "Die Stellen, um die es geht"],
    "garten.platten_verlegen": ["Die ganze Fläche", P_GARDEN_WAY],
    "garten.rasen_duengen": ["Den Rasen im Ganzen", "Kahle oder gelbe Stellen"],
    "garten.bewaesserung_wartung": ["Das Steuergerät", "Den Wasseranschluss der Anlage"],
    "garten.gartentor": ["Die Stelle oder das alte Tor", "Die Pfosten aus der Nähe"],
    "garten.straeucher_pflanzen": ["Die Stelle, an der gepflanzt werden soll", P_GARDEN_WAY],
    "garten.randsteine": ["Den Verlauf der Kante", P_GARDEN_WAY],
    "garten.pflaster_reparatur": ["Die schadhafte Stelle aus der Nähe", "Die ganze Fläche"],
    "garten.zaun_reparatur": ["Die schadhafte Stelle aus der Nähe", "Den Zaun im Ganzen"],
    "garten.strauch_roden": ["Die Sträucher im Ganzen", P_GARDEN_WAY],
    "garten.baumkontrolle": ["Den Baum im Ganzen", "Auffällige Stellen am Stamm"],
    "garten.gartenplanung": ["Den Garten von mehreren Seiten",
                             "Den Lageplan, falls vorhanden"],
    "garten.gelaende_modellieren": ["Das Gelände im Ganzen", P_GARDEN_WAY],
    "garten.natursteinmauer": ["Die Stelle, an der die Mauer stehen soll", P_GARDEN_WAY],
    "garten.winterfest": ["Den Garten im Ganzen", "Die Kübelpflanzen"],
    "garten.grabpflege": ["Das Grab im Ganzen", "Den Weg zum Grab"],
    "garten.wiese_maehen": ["Die Fläche im Ganzen", "Das Gras aus der Nähe"],
    "garten.teich_pflege": ["Den Teich im Ganzen", "Filter und Pumpe"],
    # Older jobs that had no lead form.
    "garten.baumfaellung": ["Den Baum im Ganzen mit dem Haus", P_GARDEN_WAY],
    "garten.baumschnitt": ["Den Baum im Ganzen", P_GARDEN_WAY],
    "garten.vertikutieren": ["Den Rasen im Ganzen", P_GARDEN_WAY],
    "garten.laub": ["Die Fläche im Ganzen"],
    "garten.winterdienst": ["Die Wege und Flächen, die zu räumen sind"],
    "garten.rasen_neu": ["Die Fläche im Ganzen", P_GARDEN_WAY],
    "garten.rollrasen": ["Die Fläche im Ganzen", P_GARDEN_WAY],
    "garten.beet_anlegen": ["Die Stelle für das Beet", P_GARDEN_WAY],
    "garten.hecke_pflanzen": ["Die Linie, an der die Hecke stehen soll", P_GARDEN_WAY],
    "garten.bewaesserung": ["Den Garten im Ganzen", "Den Wasseranschluss außen"],
    "garten.terrasse_holz": ["Die Stelle für die Terrasse", P_GARDEN_WAY],
    "garten.zaun": ["Die Grundstücksgrenze in voller Länge", P_GARDEN_WAY],
    "garten.sichtschutz": ["Die Stelle für den Sichtschutz", P_GARDEN_WAY],
    "garten.mauer_gabione": ["Die Stelle, an der die Mauer stehen soll", P_GARDEN_WAY],
    "garten.drainage": ["Die nasse Stelle im Garten", P_GARDEN_WAY],
    "garten.treppe_aussen": ["Den Höhenunterschied von der Seite", P_GARDEN_WAY],
    "garten.pool": ["Die Stelle für den Pool", P_GARDEN_WAY],
}
assert not (set(_AUDIT_GARTEN_BUYER) & set(BUYER_QUESTIONS))
assert not (set(_AUDIT_GARTEN_PHOTOS) & set(PHOTO_REQUESTS))
BUYER_QUESTIONS.update(_AUDIT_GARTEN_BUYER)
PHOTO_REQUESTS.update(_AUDIT_GARTEN_PHOTOS)
# ── end Garten audit ──


# ── Sanitär audit (1 January 2027) ──────────────────────────────────────
# Words for the seventeen new jobs of audit_sanitaer.py, and the buyer
# questions eleven older Sanitär jobs never had. The legionella duty is
# German law: its jobs keep no Austrian search word.
_AUDIT_SANITAER_ALIASES = {
    "sanitaer.regie": {
        "both": ["Installateur Stunde", "Installateur Stundensatz", "Regiearbeit Installateur",
                 "Installateur nach Aufwand", "Sanitär kleine Arbeiten"],
        "AT": ["Regiestunde Installateur"], "DE": ["Klempner Stundenlohn", "Stundenlohnarbeiten Sanitär"]},
    "sanitaer.druckminderer": {
        "both": ["Druckminderer tauschen", "Druckminderer defekt", "Wasserdruck zu hoch",
                 "Hauswasserstation", "Hauswasserfilter einbauen"],
        "AT": ["Druckreduzierventil"], "DE": ["Druckreduzierer"]},
    "sanitaer.aussenhahn": {
        "both": ["Außenwasserhahn", "Gartenwasserhahn", "Wasserhahn außen", "Wasseranschluss Garten",
                 "Frostsicherer Wasserhahn"],
        "AT": ["Außenauslauf"], "DE": ["Außenzapfstelle"]},
    "sanitaer.gaspruefung": {
        "both": ["Gasleitung prüfen", "Gasprüfung", "Gasbefund", "Dichtheitsprüfung Gas",
                 "Gasgeruch"],
        "AT": ["G10 Überprüfung", "Gasüberprüfung"], "DE": ["Gasleitungsprüfung", "Gas-Check"]},
    "sanitaer.kanalreinigung": {
        "both": ["Kanal verstopft", "Kanalreinigung", "Grundleitung verstopft",
                 "Fallrohr verstopft", "Hochdruckspülung", "Wurzeln im Kanal"],
        "AT": ["Kanalräumung"], "DE": ["Rohrreinigung Keller"]},
    "sanitaer.aufputz_spuelkasten": {
        "both": ["Aufputzspülkasten", "Spülkasten tauschen", "Spülkasten erneuern",
                 "Neuer Spülkasten"],
        "AT": ["Aufputz-Spülkasten wechseln"], "DE": ["AP-Spülkasten"]},
    "sanitaer.geraet_anschliessen": {
        "both": ["Waschmaschine anschließen", "Geschirrspüler anschließen",
                 "Waschmaschine aufstellen", "Geschirrspüler einbauen"],
        "AT": ["Geschirrspüler anstecken"], "DE": ["Spülmaschine anschließen"]},
    "sanitaer.rohinstallation": {
        "both": ["Rohinstallation Bad", "Wasserleitungen Bad erneuern", "Leitungen Küche neu",
                 "Sanitärinstallation Neubau", "Rohre im Bad erneuern"],
        "AT": ["Installationen Bad neu"], "DE": ["Sanitär-Rohinstallation"]},
    "sanitaer.anschluss_versetzen": {
        "both": ["Wasseranschluss versetzen", "Abfluss versetzen", "Küchenanschluss verlegen",
                 "Wasserleitung versetzen", "Spüle versetzen"],
        "AT": ["Wasseranschluss umlegen"], "DE": ["Abwasseranschluss verlegen"]},
    "sanitaer.fallstrang": {
        "both": ["Fallstrang erneuern", "Abwasserrohr tauschen", "Abflussrohr undicht",
                 "Fallrohr tauschen", "Gussrohr tauschen"],
        "AT": ["Abfallstrang"], "DE": ["Fallleitung erneuern"]},
    "sanitaer.trocknung": {
        "both": ["Wasserschaden trocknen", "Estrich trocknen", "Dämmschichttrocknung",
                 "Entfeuchter mieten", "Wände trocknen"],
        "AT": ["Bautrocknung"], "DE": ["Technische Trocknung", "Estrichtrocknung"]},
    "sanitaer.gas_durchlauferhitzer": {
        "both": ["Gasdurchlauferhitzer", "Gas-Durchlauferhitzer tauschen"],
        "AT": ["Gasdurchlauferhitzer defekt", "Badetherme"], "DE": ["Gas-Durchlauferhitzer"]},
    "sanitaer.gasherd": {
        "both": ["Gasherd anschließen", "Gasleitung Küche", "Gaskochfeld anschließen"],
        "AT": ["Gasherd Anschluss"], "DE": ["Gasherdanschluss"]},
    "sanitaer.wasserzaehler": {
        "both": ["Wasserzähler tauschen", "Gartenwasserzähler", "Wohnungswasserzähler",
                 "Wasserzähler einbauen"],
        "AT": ["Wasseruhr tauschen"], "DE": ["Wasseruhr wechseln", "Zwischenzähler Garten"]},
    "sanitaer.dusch_wc": {
        "both": ["Dusch-WC", "Dusch-WC Aufsatz", "WC mit Wasserstrahl", "Washlet"],
        "AT": ["Dusch-WC nachrüsten"], "DE": ["Dusch-WC einbauen"]},
    "sanitaer.wandpaneele": {
        "both": ["Duschrückwand", "Wandpaneele Bad", "Dusche ohne Fliesen", "Fliesen verkleiden"],
        "AT": ["Duschpaneele"], "DE": ["Duschrückwand montieren"]},
    "sanitaer.wasserfilter_wartung": {
        "both": ["Wasserfilter wechseln", "Hauswasserfilter reinigen", "Filterpatrone tauschen"],
        "AT": ["Wasserfilter Wartung"], "DE": ["Hauswasserfilter Wartung"]},
}
for _k, _row in _AUDIT_SANITAER_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row
ALIASES["sanitaer.legionellenpruefung"] = {
    "DE": [*ALIASES["sanitaer.legionellenpruefung"]["both"],
           *ALIASES["sanitaer.legionellenpruefung"].get("DE", [])]}
ALIASES["sanitaer.bad_basis"] = {"both": ["Bad teilweise erneuern", "WC und Waschtisch tauschen"],
                                 "DE": ["Teilsanierung Bad"], "AT": ["Bad auffrischen"]}

_AUDIT_SANITAER_BUYER = {
    "sanitaer.regie": [
        ("rg_arbeit", "Worum geht es?",
         [("reparatur", "Etwas ist kaputt"), ("umbau", "Etwas soll umgebaut werden"),
          ("sonstiges", None)]),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])],
    "sanitaer.druckminderer": [
        ("dm_geraet", "Was brauchen Sie?",
         [("druckminderer", "Einen Druckminderer"), ("station", "Filter und Druckminderer"),
          ("filter", "Nur einen Wasserfilter")]),
        ("dm_alt", "Ist schon ein altes Gerät eingebaut?", None)],
    "sanitaer.aussenhahn": [
        ("ah_art", "Gibt es dort schon einen Wasserhahn?",
         [("neu", "Nein"), ("tausch", "Ja, er soll getauscht werden")]),
        ("ah_wand", "Woraus ist die Außenwand?",
         [("ziegel", None), ("beton", None), ("daemmung", None)])],
    "sanitaer.gaspruefung": [
        ("gp_anlass", "Warum soll geprüft werden?",
         [("routine", "Die Prüfung ist fällig"), ("wohnungswechsel", "Neue Mieter ziehen ein"),
          ("neuanmeldung", None), ("geruch", None)]),
        ("gp_geraete", "Wie viele Gasgeräte haben Sie (Therme, Herd)?", None)],
    "sanitaer.kanalreinigung": [
        ("kr_leitung", "Wo staut es sich?",
         [("grundleitung", "Im Keller oder im ganzen Haus"),
          ("fallstrang", "In mehreren Wohnungen übereinander")]),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])],
    "sanitaer.aufputz_spuelkasten": [
        ("as_hoehe", "Wo hängt der Spülkasten?",
         [("tief", "Direkt über dem WC"), ("hoch", "Hoch oben, mit Kette")]),
        ("as_liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT)],
    "sanitaer.geraet_anschliessen": [
        ("ga_geraet", "Welches Gerät soll angeschlossen werden?",
         [("waschmaschine", None), ("geschirrspueler", None), ("einbau", None)]),
        ("ga_alt", "Ist noch ein altes Gerät angeschlossen?", None)],
    "sanitaer.rohinstallation": [
        ("ri_raum", "Um welchen Raum geht es?",
         [("bad", "Ein normales Bad"), ("bad_gross", None), ("gaeste_wc", None),
          ("kueche", None)]),
        ("ri_verlegung", "Dürfen die Wände aufgestemmt werden?",
         [("unterputz", "Ja"), ("vorwand", "Nein, lieber davor bauen")])],
    "sanitaer.anschluss_versetzen": [
        ("av_art", "Was soll versetzt werden?",
         [("beides", None), ("wasser", None), ("abwasser", None)]),
        ("av_mehr", "Wie viele Meter über zwei Meter hinaus?", None)],
    "sanitaer.fallstrang": [
        ("fs_laenge", "Wie lang ist die Leitung ungefähr (Meter)?", None),
        ("fs_alt", "Woraus ist das alte Rohr?",
         [("kunststoff", "Kunststoff, meist grau"), ("guss", "Metall, sehr schwer"),
          ("faserzement", None), ("unbekannt", "Weiß ich nicht")])],
    "sanitaer.trocknung": [
        ("tt_raeume", "Wie viele Räume sind nass?", None),
        ("tt_art", "Ist Wasser unter den Boden gelaufen?",
         [("raum", "Nein, nur Wände oder Decke"), ("daemmschicht", "Ja, unter den Boden")])],
    "sanitaer.gas_durchlauferhitzer": [
        ("gd_geraet", "Wofür macht das Gerät warmes Wasser?",
         [("bad", None), ("klein", "Nur für ein Waschbecken")]),
        ("gd_liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT)],
    "sanitaer.gasherd": [
        ("gh_leitung", "Gibt es in der Küche schon einen Gasanschluss?",
         [("vorhanden", "Ja"), ("neu", "Nein")]),
        ("gh_alt", "Ist noch ein alter Gasherd angeschlossen?", None)],
    "sanitaer.wasserzaehler": [
        ("wz_art", "Was soll gemacht werden?",
         [("tausch", "Alten Zähler tauschen"), ("garten", "Zähler für den Garten"),
          ("neu", "Zähler neu einbauen")]),
        ("wz_anzahl", "Wie viele Zähler sind es?", None)],
    "sanitaer.dusch_wc": [
        ("dc_art", "Was möchten Sie?",
         [("aufsatz", "Nur einen neuen Sitz mit Dusche"),
          ("aufsatz_kunde", "Den Sitz habe ich schon"), ("komplett", "Ein ganz neues WC"),
          ("komplett_kunde", "Das neue WC habe ich schon")]),
        ("dc_ventil", "Fehlt neben dem WC ein Wasseranschluss?", None)],
    "sanitaer.wandpaneele": [
        ("wp_flaeche", "Wie viele Quadratmeter Wand sind es?", None),
        ("wp_untergrund", "Was ist jetzt an der Wand?",
         [("fliesen", "Fliesen"), ("putz", "Putz oder Farbe")])],
    "sanitaer.wasserfilter_wartung": [
        ("wf_art", "Wie funktioniert Ihr Filter?",
         [("patrone", "Die Patrone wird getauscht"), ("rueckspuel", "Er wird mit Wasser gespült")]),
        ("wf_anzahl", "Wie viele Filter sind es?", None)],
    # Older jobs that had no lead form.
    "sanitaer.bad_basis": [
        ("leitungen", "Sollen auch die Rohre im Bad erneuert werden?", None),
        ("baujahr", Q_BUILT, None)],
    "sanitaer.badewanne_tausch": [
        ("wanne_typ", "Welche Wanne möchten Sie?",
         [("stahl", None), ("acryl", None), ("freistehend", "Eine frei stehende Wanne")]),
        ("fliesen", "Sollen die Fliesen danach ausgebessert werden?", None)],
    "sanitaer.duschkabine": [
        ("bauart", "Wie soll die Dusche aussehen?",
         [("nische", "Tür zwischen zwei Wänden"), ("eckeinstieg", "Einstieg über Eck"),
          ("walk_in", "Offen, nur eine Glaswand"), ("rund", "Rund")]),
        ("liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT)],
    "sanitaer.rohrbruch": [
        ("ort", "Wo ist das undichte Rohr?",
         [("sichtbar", "Man sieht es"), ("wand", "In der Wand"), ("boden", "Im Boden"),
          ("unbekannt", "Weiß ich nicht")]),
        ("wasser_ab", "Ist das Wasser abgedreht?", None),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])],
    "sanitaer.spuelkasten": [
        ("defekt", "Was ist das Problem?",
         [("fuellventil", "Wasser läuft ständig nach"), ("spuelventil", "Spülung geht nicht richtig"),
          ("undicht", "Es tropft"), ("druckerplatte", "Die Taste ist kaputt")]),
        ("hersteller", "Steht eine Marke auf der Taste?", None)],
    "sanitaer.steigleitung": [
        ("verlegung", "Dürfen die Wände aufgestemmt werden?",
         [("unterputz", "Ja"), ("aufputz", "Nein, lieber sichtbar")]),
        ("baujahr", Q_BUILT, None)],
    "sanitaer.therme_tausch": [
        ("standort", "Wo hängt die Therme?",
         [("bad_kueche", None), ("keller", None), ("dachboden", None)]),
        ("abgas", "Hat der Rauchfangkehrer oder Schornsteinfeger etwas beanstandet?",
         [("bestand_nutzbar", "Nein"), ("neu_erforderlich", "Ja"),
          ("ungeklaert", "Weiß ich nicht")])],
    "sanitaer.waschmaschinenanschluss": [
        ("abfluss", "Gibt es dort schon einen Abfluss?",
         [("vorhanden", "Ja"), ("anschluss_neu", "Nein")]),
        ("montage", "Dürfen die Rohre sichtbar sein?",
         [("unterputz", "Nein, in der Wand"), ("aufputz", "Ja")])],
    "sanitaer.waschtisch": [
        ("typ", "Welcher Waschtisch soll es werden?",
         [("standard", None), ("moebel", "Mit Unterschrank"), ("aufsatz", None)]),
        ("liefert", Q_SUPPLY_PRODUCT, O_SUPPLY_PRODUCT)],
}
_AUDIT_SANITAER_PHOTOS = {
    "sanitaer.regie": ["Die Stelle, um die es geht"],
    "sanitaer.druckminderer": ["Die Leitung beim Wasserzähler mit dem alten Gerät"],
    "sanitaer.aussenhahn": ["Die Wand außen", "Dieselbe Wand innen mit der Wasserleitung"],
    "sanitaer.gaspruefung": ["Den Gaszähler und die Leitung", P_PLATE],
    "sanitaer.kanalreinigung": ["Das Putzstück oder den Schachtdeckel"],
    "sanitaer.aufputz_spuelkasten": ["Den Spülkasten und das WC"],
    "sanitaer.geraet_anschliessen": ["Den Wasseranschluss und den Abfluss", P_PLATE],
    "sanitaer.rohinstallation": [P_ROOM],
    "sanitaer.anschluss_versetzen": ["Den Anschluss jetzt", "Die Stelle, an die er soll"],
    "sanitaer.fallstrang": ["Das alte Rohr aus der Nähe", P_ROOM],
    "sanitaer.trocknung": ["Die nassen Stellen", P_ROOM],
    "sanitaer.gas_durchlauferhitzer": [P_DEVICE, P_PLATE],
    "sanitaer.gasherd": ["Den Gasanschluss in der Küche", P_PLATE],
    "sanitaer.wasserzaehler": ["Den Wasserzähler mit den Ventilen"],
    "sanitaer.dusch_wc": ["Das WC von vorne und von der Seite", "Die nächste Steckdose"],
    "sanitaer.wandpaneele": ["Alle Wände, die verkleidet werden sollen"],
    "sanitaer.wasserfilter_wartung": [P_DEVICE],
    # Older jobs that had no lead form.
    "sanitaer.bad_basis": [P_BATH],
    "sanitaer.badewanne_tausch": ["Die Wanne mit der Wand dahinter"],
    "sanitaer.duschkabine": ["Die Dusche im Ganzen"],
    "sanitaer.rohrbruch": ["Die nasse Stelle", "Den Wasserzähler"],
    "sanitaer.spuelkasten": ["Den Spülkasten oder die Taste"],
    "sanitaer.steigleitung": ["Die Wand oder den Schacht mit der Leitung"],
    "sanitaer.therme_tausch": [P_DEVICE, P_PLATE],
    "sanitaer.waschmaschinenanschluss": ["Die Stelle für die Waschmaschine"],
    "sanitaer.waschtisch": ["Den Waschtisch mit den Rohren darunter"],
}
assert not (set(_AUDIT_SANITAER_BUYER) & set(BUYER_QUESTIONS))
assert not (set(_AUDIT_SANITAER_PHOTOS) & set(PHOTO_REQUESTS))
BUYER_QUESTIONS.update(_AUDIT_SANITAER_BUYER)
PHOTO_REQUESTS.update(_AUDIT_SANITAER_PHOTOS)
# ── end Sanitär audit ──

# ── Heizung audit (1 January 2027) ──────────────────────────────────────
# Words for audit_heizung.py. A twin answers to the same words as its first
# job: each trade searches only its own catalogue.
LABELS[("dach.kaminkehren", "op:kehrung")] = {"AT": "Jahrestarif Kehrung und Überprüfung"}
ALIASES["heizung.heizkoerper"]["both"] += ["Handtuchheizkörper", "Badheizkörper tauschen"]
ALIASES["heizung.wartung"]["both"] += ["Gastherme Wartung", "Heizung warten"]
_AH_OFEN = {"both": ["Kaminofen reinigen", "Kaminofen Wartung", "Pelletofen Wartung",
                     "Kachelofen reinigen"],
            "AT": ["Schwedenofen putzen"], "DE": ["Ofenreinigung"]}
_AH_MESSUNG = {"both": ["Abgasmessung", "Abgaswerte messen", "Feinstaubmessung"],
               "AT": ["Abgasbefund"], "DE": ["Emissionsmessung", "BImSchV Messung"]}
_AH_LUFT = {"both": ["Lüftungsanlage reinigen", "Wohnraumlüftung reinigen", "Lüftungsrohre reinigen"],
            "AT": ["Lüftung putzen"], "DE": ["KWL reinigen"]}
_AUDIT_HEIZUNG_ALIASES = {
    "rauchfangkehrer.kehrung_tarif": {
        "AT": ["Rauchfangkehrer", "Kamin kehren", "Kehrtarif", "Jahrestarif Rauchfangkehrer",
               "Hauptkehrung"]},
    "rauchfangkehrer.abnahme": {
        "both": ["Ofen abnehmen", "Kaminabnahme", "Abnahme Kaminofen"],
        "AT": ["Rauchfangbefund", "Kaminbefund"], "DE": ["Bauabnahme Schornsteinfeger"]},
    "rauchfangkehrer.abgasmessung": _AH_MESSUNG,
    "rauchfangkehrer.ausschlagen": {
        "both": ["Kamin ausbrennen", "Glanzruß entfernen", "Kamin ausschlagen"],
        "AT": ["Rauchfang ausbrennen"], "DE": ["Schornstein ausbrennen"]},
    "rauchfangkehrer.kamera": {
        "both": ["Kaminkamera", "Kamin untersuchen", "Kamerabefahrung Kamin"],
        "AT": ["Rauchfang Kamera"], "DE": ["Schornstein Kamera"]},
    "rauchfangkehrer.kessel_reinigen": {"DE": ["Heizkessel reinigen", "Kesselreinigung",
                                               "Holzkessel reinigen"]},
    "rauchfangkehrer.ofen_reinigen": _AH_OFEN,
    "rauchfangkehrer.feuerstaettenschau": {"DE": ["Feuerstättenschau", "Feuerstättenbescheid",
                                                  "Bezirksschornsteinfeger"]},
    "rauchfangkehrer.stilllegen": {
        "both": ["Kamin stilllegen", "Kamin verschließen", "Kamin abmelden"],
        "AT": ["Rauchfang stilllegen"], "DE": ["Schornstein stilllegen"]},
    "rauchfangkehrer.lueftung_reinigen": _AH_LUFT,
    "rauchfangkehrer.stoerung": {
        "both": ["Kamin raucht", "Kamin verstopft", "Ofen raucht ins Zimmer", "Vogel im Kamin",
                 "Kaminbrand"],
        "AT": ["Rauchfang verstopft"], "DE": ["Schornstein verstopft"]},
    "heizung.edelstahlkamin": {
        "both": ["Edelstahlkamin", "Außenkamin", "Kamin nachrüsten"],
        "AT": ["Rauchfang nachrüsten"], "DE": ["Edelstahlschornstein", "Schornstein nachrüsten"]},
    "heizung.fernwaerme": {
        "both": ["Fernwärme", "Fernwärmeanschluss", "Umstieg auf Fernwärme", "Übergabestation"],
        "AT": ["Nahwärme"], "DE": ["Hausstation Fernwärme"]},
    "heizung.kessel_tausch": {
        "both": ["Heizkessel tauschen", "Gaskessel tauschen", "Ölkessel tauschen",
                 "Neue Gasheizung", "Neue Ölheizung"],
        "AT": ["Kesseltausch"], "DE": ["Brennwertkessel einbauen"]},
    "heizung.fbh_spuelen": {
        "both": ["Fußbodenheizung spülen", "Fußbodenheizung reinigen", "Fußbodenheizung wird nicht warm",
                 "Fußbodenheizung verschlammt"],
        "AT": ["Bodenheizung spülen"], "DE": ["Heizkreise spülen"]},
    "heizung.heizungswasser": {
        "both": ["Heizungswasser prüfen", "Heizungswasser tauschen", "Heizung spülen",
                 "Schlammabscheider einbauen"],
        "AT": ["Heizungswasser ÖNORM"], "DE": ["Heizungswasser VDI 2035"]},
    "heizung.pumpe": {
        "both": ["Umwälzpumpe tauschen", "Heizungspumpe defekt", "Zirkulationspumpe tauschen",
                 "Hocheffizienzpumpe"],
        "AT": ["Heizungspumpe wechseln"], "DE": ["Umwälzpumpe wechseln"]},
    "heizung.heizkoerper_umbau": {
        "both": ["Heizkörper versetzen", "Heizkörper abnehmen", "Heizkörper abmontieren",
                 "Heizkörper zum Malen abbauen"],
        "AT": ["Radiator versetzen"], "DE": ["Heizkörper demontieren"]},
    "heizung.einzelraum": {
        "both": ["Einzelraumregelung", "Stellantrieb tauschen", "Raumthermostat Fußbodenheizung",
                 "Smarte Fußbodenheizung"],
        "AT": ["Raumregelung"], "DE": ["ERR Fußbodenheizung"]},
    "heizung.solarthermie_wartung": {
        "both": ["Solarthermie Wartung", "Solaranlage warten", "Solarflüssigkeit tauschen"],
        "AT": ["Solaranlage Service"], "DE": ["Solarflüssigkeit wechseln"]},
    "heizung.abgasmessung": _AH_MESSUNG,
    "heizung.ofen_reinigen": _AH_OFEN,
    "heizung.lueftung_reinigen": _AH_LUFT,
    "heizung.gaspruefung": ALIASES["sanitaer.gaspruefung"],
    "solar.wechselrichter": ALIASES["elektrik.wechselrichter"],
    "solar.notstrom": ALIASES["elektrik.notstrom"],
    "solar.anlagencheck": ALIASES["elektrik.pv_check"],
    "solar.pv_umbau": {
        "both": ["PV-Anlage abbauen", "Solaranlage abbauen", "Module abbauen Dachsanierung",
                 "PV wieder montieren"],
        "AT": ["Photovoltaik abmontieren"], "DE": ["PV-Demontage"]},
    "solar.pv_stoerung": {
        "both": ["PV-Anlage defekt", "Photovoltaik Störung", "Solaranlage bringt keinen Strom",
                 "Wechselrichter Fehler"],
        "AT": ["PV Reparatur"], "DE": ["Photovoltaik Reparatur"]},
    "solar.pv_flachdach": {
        "both": ["PV Flachdach", "Photovoltaik Flachdach", "Solaranlage Flachdach"],
        "AT": ["PV am Flachdach"], "DE": ["Flachdach Photovoltaik"]},
}
for _k, _row in _AUDIT_HEIZUNG_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = {c_: list(v) for c_, v in _row.items()}

_AH_B_OFEN = [
    ("or_ofen", "Was für einen Ofen haben Sie?",
     [("kaminofen", None), ("pellet", None), ("kachelofen", None)]),
    ("or_dichtung", "Ist die Dichtung an der Tür kaputt?", None),
    ("or_schamott", "Sind Steine im Ofen gebrochen?", None)]
_AH_B_MESSUNG = [
    ("am_brennstoff", "Womit wird geheizt?", [("gas", None), ("oel", None), ("fest", "Holz oder Pellets")]),
    ("am_weitere", "Wie viele Geräte kommen noch dazu?", None)]
_AH_B_LUFT = [
    ("lu_ventile", "Wie viele Lüftungsöffnungen gibt es in den Räumen?", None),
    ("lu_filter", "Sollen neue Filter eingesetzt werden?", None)]
_AUDIT_HEIZUNG_BUYER = {
    "heizung.heizkoerper": [
        ("qty", "Wie viele Heizkörper sollen getauscht werden?", None),
        ("hk_typ", "Welcher Heizkörper soll es werden?",
         [("typ22", "Normaler Heizkörper"), ("bad", None), ("design", None)]),
        ("hk_alt", "Was für ein Heizkörper hängt jetzt dort?", [("stahl", None), ("guss", None)])],
    "heizung.fussbodenheizung": [
        ("qty", "Wie viele Quadratmeter sollen Fußbodenheizung bekommen?", None),
        ("fbh_untergrund", "Ist der alte Boden schon weg?",
         [("frei", "Ja"), ("rueckbau", "Nein")])],
    "heizung.hydraulischer_abgleich": [
        ("qty", "Wie viele Heizkörper haben Sie?", None),
        ("ha_ventile", "Sind die Thermostatventile neu oder alt?",
         [("vorhanden", "Neu"), ("tauschen", "Alt")])],
    "heizung.notdienst_ausfall": [
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)]),
        ("hn_nachfuellen", "Ist der Druck an der Anzeige zu niedrig?", None)],
    "heizung.entlueften_check": [
        ("he_heizkoerper", "Wie viele Heizkörper haben Sie?", None),
        ("he_nachfuellen", "Muss Wasser nachgefüllt werden?", None)],
    "heizung.thermostatventile": [
        ("qty", "Um wie viele Heizkörper geht es?", None),
        ("tv_umfang", "Was soll getauscht werden?", [("ventil", None), ("kopf", None)]),
        ("tv_kopf", "Welcher Thermostat soll es sein?",
         [("manuell", None), ("programmierbar", None), ("smart", None)])],
    "dach.kaminkehren": [
        ("ke_feuerstaette", "Womit heizen Sie?",
         [("gas", None), ("oel", None), ("ofen", None), ("holzkessel", None)]),
        ("qty", "Wie viele Feuerstätten haben Sie?", None)],
    "rauchfangkehrer.kehrung_tarif": [
        ("kt_land", "In welchem Bundesland steht das Haus?", [("wien", None), ("anderes", None)]),
        ("kt_einheiten", "Wie viele Wohnungen hat das Haus?", None),
        ("kt_meter", "Wie hoch ist der Kamin (Meter vom Keller bis über das Dach)?", None)],
    "rauchfangkehrer.abnahme": [
        ("ab_anlass", "Worum geht es?", [("neu", None), ("tausch", None), ("wieder", None)]),
        ("ab_brennstoff", "Womit wird geheizt?", [("gas", None), ("oel", None), ("fest", None)])],
    "rauchfangkehrer.abgasmessung": _AH_B_MESSUNG,
    "rauchfangkehrer.ausschlagen": [
        ("au_meter", "Wie hoch ist der Kamin (Meter vom Keller bis über das Dach)?", None),
        ("au_kamera", "Soll der Kamin danach mit der Kamera geprüft werden?", None)],
    "rauchfangkehrer.kamera": [
        ("ka_grund", "Warum soll der Kamin geprüft werden?",
         [("zug", None), ("feucht", None), ("kauf", None), ("brand", None)]),
        ("ka_meter", "Wie hoch ist der Kamin (Meter vom Keller bis über das Dach)?", None)],
    "rauchfangkehrer.kessel_reinigen": [
        ("kr_kessel", "Was für ein Kessel ist es?", [("holz", None), ("oel", None)]),
        ("kr_rohr", "Soll auch das Rohr zum Kamin gereinigt werden?", None)],
    "rauchfangkehrer.ofen_reinigen": _AH_B_OFEN,
    "rauchfangkehrer.feuerstaettenschau": [
        ("fs_feuer", "Wie viele Öfen und Heizgeräte gibt es im Haus?", None),
        ("fs_einheiten", "Wie viele weitere Wohnungen hat das Haus?", None)],
    "rauchfangkehrer.stilllegen": [
        ("sl_oeffnungen", "Wie viele Öffnungen hat der Kamin in den Räumen?", None),
        ("sl_abdeckung", "Soll der Kamin oben abgedeckt werden?", None)],
    "rauchfangkehrer.lueftung_reinigen": _AH_B_LUFT,
    "rauchfangkehrer.stoerung": [
        ("so_art", "Was ist passiert?",
         [("zug", None), ("verstopft", None), ("vogel", None), ("brand", None)]),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])],
    "heizung.edelstahlkamin": [
        ("ek_hoehe", "Wie hoch muss der Kamin werden (Meter bis über das Dach)?", None),
        ("ek_wand", "Woraus ist die Außenwand?",
         [("massiv", None), ("daemmung", None), ("holz", None)])],
    "heizung.fernwaerme": [
        ("fw_alt", "Was für eine Heizung haben Sie jetzt?",
         [("kessel", None), ("oeltank", None), ("keine", "Keine")]),
        ("fw_speicher", "Brauchen Sie einen neuen Warmwasserspeicher?",
         [("neu", "Ja"), ("bestand", "Nein")])],
    "heizung.kessel_tausch": [
        ("kc_kessel", "Welcher Kessel soll es werden?",
         [("gas_25", "Gas, Einfamilienhaus"), ("gas_70", "Gas, größeres Haus"),
          ("oel_25", "Öl, Einfamilienhaus"), ("oel_70", "Öl, größeres Haus")]),
        ("kc_puffer", "Soll ein Pufferspeicher dazu?", None)],
    "heizung.fbh_spuelen": [
        ("fu_flaeche", "Wie viele Quadratmeter haben Fußbodenheizung?", None),
        ("fu_zustand", "Wie schlimm ist es?",
         [("normal", "Manche Räume werden nicht richtig warm"),
          ("schlamm", "Der Boden wird kaum noch warm")])],
    "heizung.heizungswasser": [
        ("hz_umfang", "Was soll gemacht werden?", [("neu", None), ("pruefen", None)]),
        ("hz_abscheider", "Soll ein Schlammabscheider eingebaut werden?", None)],
    "heizung.pumpe": [
        ("pu_art", "Welche Pumpe ist es?", [("heizung", None), ("zirkulation", None)]),
        ("pu_absperr", "Gibt es Hähne vor und nach der Pumpe?", None),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])],
    "heizung.heizkoerper_umbau": [
        ("hu_anzahl", "Um wie viele Heizkörper geht es?", None),
        ("hu_umfang", "Was soll damit passieren?",
         [("malen", None), ("weg", None), ("versetzen", None)])],
    "heizung.einzelraum": [
        ("er_raeume", "Wie viele Räume sollen einzeln geregelt werden?", None),
        ("er_kreise", "Wie viele Heizkreise hat der Verteiler?", None)],
    "heizung.solarthermie_wartung": [
        ("sw_zweck", "Wofür arbeitet die Solaranlage?", [("warmwasser", None), ("heizung", None)]),
        ("sw_fluessigkeit", "Soll die Solarflüssigkeit getauscht werden?", None)],
    "heizung.abgasmessung": _AH_B_MESSUNG,
    "heizung.ofen_reinigen": _AH_B_OFEN,
    "heizung.lueftung_reinigen": _AH_B_LUFT,
    "heizung.gaspruefung": BUYER_QUESTIONS["sanitaer.gaspruefung"],
    "solar.wechselrichter": BUYER_QUESTIONS["elektrik.wechselrichter"],
    "solar.notstrom": BUYER_QUESTIONS["elektrik.notstrom"],
    "solar.anlagencheck": BUYER_QUESTIONS["elektrik.pv_check"],
    "solar.pv_umbau": [
        ("pu_kwp", "Wie groß ist Ihre PV-Anlage (kWp)?", None),
        ("pu_umfang", "Soll die Anlage wieder auf das Dach?",
         [("beides", "Ja"), ("ab", "Nein")])],
    "solar.pv_stoerung": [
        ("ps_zeichen", "Was fällt auf?",
         [("fehler", None), ("wenig", None), ("aus", None), ("sturm", None)]),
        ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])],
    "solar.pv_flachdach": [
        ("qty", "Wie groß soll die Anlage werden (kWp)?", None),
        ("fp_belag", "Womit ist das Dach gedeckt?",
         [("bitumen", None), ("folie", None), ("kies", None)]),
        ("pv_speicher_kwh", "Wollen Sie einen Stromspeicher dazu (kWh)?", None)],
}
_AH_P_OFEN = ["Den Ofen mit offener Tür", "Das Rohr vom Ofen zum Kamin"]
_AH_P_GERAET = ["Das Heizgerät mit dem Typenschild"]
_AH_P_KAMIN = ["Den Kamin über dem Dach", "Die Stelle im Haus, an der der Kamin beginnt"]
_AH_P_HK = ["Den Heizkreisverteiler mit offener Tür"]
_AH_P_LUFT = ["Das Lüftungsgerät", "Eine Lüftungsöffnung im Raum"]
_AUDIT_HEIZUNG_PHOTOS = {
    "heizung.heizkoerper": ["Den Heizkörper mit Ventil und Rohren"],
    "heizung.fussbodenheizung": ["Die Räume mit dem jetzigen Boden", "Den Platz für den Verteiler"],
    "heizung.hydraulischer_abgleich": ["Einen Heizkörper mit Ventil", "Die Heizung mit dem Typenschild"],
    "heizung.notdienst_ausfall": ["Die Anzeige an der Heizung", "Das Typenschild der Heizung"],
    "heizung.entlueften_check": ["Einen Heizkörper mit Ventil", "Die Druckanzeige der Heizung"],
    "heizung.thermostatventile": ["Einen Heizkörper mit Thermostat"],
    "dach.kaminkehren": _AH_P_KAMIN,
    "rauchfangkehrer.kehrung_tarif": _AH_P_KAMIN,
    "rauchfangkehrer.abnahme": [*_AH_P_OFEN, "Das Typenschild des Geräts"],
    "rauchfangkehrer.abgasmessung": _AH_P_GERAET,
    "rauchfangkehrer.ausschlagen": _AH_P_KAMIN,
    "rauchfangkehrer.kamera": _AH_P_KAMIN,
    "rauchfangkehrer.kessel_reinigen": _AH_P_GERAET,
    "rauchfangkehrer.ofen_reinigen": _AH_P_OFEN,
    "rauchfangkehrer.feuerstaettenschau": _AH_P_GERAET,
    "rauchfangkehrer.stilllegen": _AH_P_KAMIN,
    "rauchfangkehrer.lueftung_reinigen": _AH_P_LUFT,
    "rauchfangkehrer.stoerung": _AH_P_KAMIN,
    "heizung.edelstahlkamin": ["Die Außenwand vom Boden bis über das Dach",
                               "Den Platz für den Ofen innen"],
    "heizung.fernwaerme": ["Den Heizraum mit der alten Heizung", "Den Verteiler der Heizkreise"],
    "heizung.kessel_tausch": ["Den Heizraum mit der alten Heizung", *_AH_P_GERAET],
    "heizung.fbh_spuelen": _AH_P_HK,
    "heizung.heizungswasser": [*_AH_P_GERAET, "Den Füllhahn der Heizung"],
    "heizung.pumpe": ["Die Pumpe mit dem Typenschild", "Die Rohre vor und nach der Pumpe"],
    "heizung.heizkoerper_umbau": ["Den Heizkörper mit Ventil und Rohren"],
    "heizung.einzelraum": [*_AH_P_HK, "Einen Thermostat im Raum"],
    "heizung.solarthermie_wartung": ["Den Speicher mit Pumpe und Druckanzeige",
                                     "Die Kollektoren auf dem Dach, vom Boden aus"],
    "heizung.abgasmessung": _AH_P_GERAET,
    "heizung.ofen_reinigen": _AH_P_OFEN,
    "heizung.lueftung_reinigen": _AH_P_LUFT,
    "heizung.gaspruefung": PHOTO_REQUESTS["sanitaer.gaspruefung"],
    "solar.wechselrichter": PHOTO_REQUESTS["elektrik.wechselrichter"],
    "solar.notstrom": PHOTO_REQUESTS["elektrik.notstrom"],
    "solar.anlagencheck": PHOTO_REQUESTS["elektrik.pv_check"],
    "solar.pv_umbau": ["Die Module auf dem Dach, vom Boden aus", "Den Wechselrichter"],
    "solar.pv_stoerung": ["Die Anzeige am Wechselrichter",
                          "Die Module auf dem Dach, vom Boden aus"],
    "solar.pv_flachdach": ["Das Flachdach", "Den Zählerschrank mit offener Tür"],
}
for _new, _old in ((_AUDIT_HEIZUNG_BUYER, BUYER_QUESTIONS), (_AUDIT_HEIZUNG_PHOTOS, PHOTO_REQUESTS)):
    assert not set(_new) & set(_old), set(_new) & set(_old)
    _old.update({k: list(v) for k, v in _new.items()})
# ── end Heizung audit ──

# ── Dach audit (1 January 2027) ─────────────────────────────────────────
# Words for audit_dach.py, and the lead forms that roof and flat roof lacked.
ALIASES["dach.ziegel_umdecken"]["both"] += ["Eternitdach sanieren", "Dachsanierung"]
ALIASES["geruest.standard"].update({"AT": ["Gerüst leihen"], "DE": ["Gerüst mieten Kosten"]})
_AUDIT_DACH_ALIASES = {
    "metallbau.gelaender": {"both": ["Geländer montieren", "Balkongeländer", "Stahlgeländer",
                                     "Edelstahlgeländer"],
                            "AT": ["Stiegengeländer"], "DE": ["Treppengeländer"]},
    "metallbau.tor": {"both": ["Einfahrtstor", "Gartentor", "Hoftor", "Schiebetor", "Zauntor"]},
    "metallbau.torantrieb": {"both": ["Torantrieb", "Tor automatisch", "Drehtorantrieb",
                                      "Schiebetorantrieb"]},
    "metallbau.reparatur": {"both": ["Tor reparieren", "Geländer reparieren", "Schweißen",
                                     "Gartentor schließt nicht"],
                            "AT": ["Schlosser"], "DE": ["Schlosserei"]},
    "metallbau.fenstergitter": {"both": ["Fenstergitter", "Einbruchschutz Gitter",
                                         "Kellerfenster Gitter"]},
    "metallbau.handlauf": {"both": ["Handlauf", "Handlauf montieren", "Handlauf Edelstahl"],
                           "AT": ["Stiegenhandlauf"], "DE": ["Treppenhandlauf"]},
    "metallbau.stahltreppe": {"both": ["Stahltreppe", "Außentreppe", "Spindeltreppe",
                                       "Wendeltreppe"],
                              "AT": ["Stahlstiege", "Außenstiege"], "DE": ["Metalltreppe"]},
    "metallbau.zaun": {"both": ["Metallzaun", "Doppelstabmattenzaun", "Schmiedezaun",
                                "Alu Zaun"]},
    "metallbau.franz_balkon": {"both": ["Französischer Balkon", "Fenstergeländer"]},
    "metallbau.balkon": {"both": ["Balkon anbauen", "Anbaubalkon", "Vorstellbalkon",
                                  "Stahlbalkon"]},
    "metallbau.glasgelaender": {"both": ["Glasgeländer", "Ganzglasgeländer", "Glasbrüstung"]},
    "metallbau.stahltraeger": {"both": ["Stahlträger", "Träger einbauen", "HEB Träger"],
                               "AT": ["Traverse einbauen"], "DE": ["Doppel-T-Träger"]},
    "metallbau.vordach": {"both": ["Vordach", "Glasvordach", "Haustür Überdachung"]},
    "geruest.dachfang": {"both": ["Dachfanggerüst", "Fanggerüst", "Gerüst für Dacharbeiten"]},
    "geruest.klein": {"both": ["Kleines Gerüst", "Kamingerüst", "Giebelgerüst"],
                      "AT": ["Rauchfanggerüst"], "DE": ["Schornsteingerüst"]},
    "geruest.raum": {"both": ["Innengerüst", "Raumgerüst"], "AT": ["Gerüst Stiegenhaus"],
                     "DE": ["Gerüst Treppenhaus"]},
    "geruest.fahrgeruest": {"both": ["Rollgerüst", "Fahrgerüst", "Rollgerüst mieten"]},
    "geruest.schutzdach": {"both": ["Schutzdach Gerüst", "Fußgängertunnel", "Gehwegschutz"]},
    "geruest.verlaengerung": {"both": ["Gerüst länger", "Standzeit verlängern",
                                       "Gerüst verlängern"]},
    "geruest.umbau": {"both": ["Gerüst umbauen", "Gerüst umsetzen", "Gerüst ändern"]},
    "dach.kamin_verblechen": {
        "both": ["Kamin verblechen", "Kamineinfassung", "Kamin undicht", "Kaminverkleidung"],
        "AT": ["Rauchfang verblechen"], "DE": ["Schornstein verkleiden"]},
    "dach.blechdach": {"both": ["Blechdach", "Stehfalzdach", "Metalldach", "Trapezblechdach"]},
    "dach.flachdach_reparatur": {"both": ["Flachdach reparieren", "Blase im Flachdach",
                                          "Wasser kommt durchs Flachdach"]},
    "dach.verblechung": {"both": ["Attikaverblechung", "Mauerabdeckung", "Ortgangblech",
                                  "Kehlblech"],
                         "AT": ["Spengler"], "DE": ["Klempner Dach"]},
    "dach.rinne_reparatur": {"both": ["Dachrinne reparieren", "Dachrinne tropft",
                                      "Fallrohr kaputt"],
                             "AT": ["Regenrinne löten"], "DE": ["Regenrinne abdichten"]},
    "dach.dachstuhl": {"both": ["Dachstuhl erneuern", "Sparren tauschen", "Dachstuhl morsch",
                                "Sparren verstärken"]},
    "dach.notabdeckung": {"both": ["Dach abgedeckt", "Dach mit Plane abdecken",
                                   "Hagelschaden Dach", "Notabdeckung"]},
    "dach.pv_ab_auf": {"both": ["PV-Anlage abbauen", "Solarmodule abbauen",
                                "Module für Dachsanierung abbauen"]},
    "dach.windbrett": {"both": ["Windbrett", "Stirnbrett", "Ortgangbrett"]},
}
for _k, _row in _AUDIT_DACH_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row

_AD_ZEIT = ("zeit", Q_WHEN, [("regulaer", None), ("abend", None), ("nacht_sonntag", None)])
_AD_BLECH = [("zink", None), ("alu", None), ("kupfer", None), ("edelstahl", None)]
_AD_WOCHEN = "Wie viele Wochen länger als vier Wochen wird das Gerüst gebraucht?"
_AUDIT_DACH_BUYER = {
    "dach.ziegel_umdecken": [
        ("qty", "Wie groß ist das Dach ungefähr (m²)?", None),
        ("dz_deckung", "Womit soll das Dach neu gedeckt werden?",
         [("falzziegel", None), ("betondachstein", None), ("biber", None), ("schiefer", None),
          ("faserzement_neu", None), ("trapezblech", None)]),
        ("dz_altdeckung", "Was liegt jetzt auf dem Dach?",
         [("ziegel", None), ("faserzement", None), ("faserzement_asbestfrei", None)]),
        ("dz_unterdach", "Ist das Dachgeschoss bewohnt?", None)],
    "dach.flachdach": [
        ("qty", "Wie groß ist das Flachdach ungefähr (m²)?", None),
        ("fd_umfang", "Was soll gemacht werden?",
         [("komplett", "Alles alte weg, neu dämmen und abdichten"),
          ("auf_bestand", "Dämmen und neu abdichten, das Alte bleibt"),
          ("nur_abdichtung", "Nur neu abdichten")]),
        ("fd_gullys", "Wie viele Abläufe hat das Dach?", None)],
    "metallbau.gelaender": [
        ("qty", "Wie viele Meter Geländer brauchen Sie?", None),
        ("mb_ausfuehrung", "Welches Geländer wünschen Sie?",
         [("verzinkt", None), ("edelstahl", None), ("glas", None)]),
        ("mb_demontage", "Muss ein altes Geländer weg?", None)],
    "metallbau.tor": [
        ("to_art", "Was für ein Tor brauchen Sie?",
         [("zweifluegelig", None), ("einfluegelig", None), ("schiebetor", None),
          ("gehtuer", None)]),
        ("to_breite", "Wie breit ist die Einfahrt?",
         [("bis3", None), ("bis4", None), ("ueber4", None)]),
        ("to_antrieb", "Soll das Tor elektrisch aufgehen?", None)],
    "metallbau.torantrieb": [
        ("ta_tor", "Was für ein Tor haben Sie?",
         [("ein", None), ("zwei", None), ("schiebe", None)]),
        ("ta_strom", "Gibt es Strom beim Tor?", [("vorhanden", "Ja"), ("neu", "Nein")])],
    "metallbau.reparatur": [
        ("rp_art", "Was ist kaputt?",
         [("gelaender", None), ("tor", None), ("schweissen", None), ("antrieb", None)]),
        _AD_ZEIT],
    "metallbau.fenstergitter": [
        ("fg_anzahl", "Wie viele Fenster sollen ein Gitter bekommen?", None),
        ("fg_groesse", "Wie groß sind die Fenster?",
         [("klein", None), ("normal", None), ("gross", None)]),
        ("fg_oeffnen", "Soll man das Gitter öffnen können?", None)],
    "metallbau.handlauf": [
        ("ha_laenge", "Wie lang soll der Handlauf werden (Meter)?", None),
        ("ha_material", "Welches Material wünschen Sie?",
         [("edelstahl", None), ("stahl", None), ("holz", None)])],
    "metallbau.stahltreppe": [
        ("sp_art", "Was für eine Treppe brauchen Sie?",
         [("gerade", None), ("podest", None), ("spindel", None), ("aussen_klein", None)]),
        ("sp_gelaender", "Wie viele Meter Geländer brauchen Sie dazu?", None)],
    "metallbau.zaun": [
        ("mz_laenge", "Wie lang soll der Zaun werden (Meter)?", None),
        ("mz_art", "Welchen Zaun wünschen Sie?",
         [("matte", None), ("stab", None), ("schmiede", None), ("alu", None)]),
        ("mz_hoehe", "Wie hoch soll der Zaun werden?",
         [("h100", None), ("h140", None), ("h180", None)])],
    "metallbau.franz_balkon": [
        ("fb_anzahl", "Um wie viele Fenster geht es?", None),
        ("fb_breite", "Wie breit sind die Fenster?",
         [("bis120", None), ("bis200", None), ("ueber200", None)])],
    "metallbau.balkon": [
        ("bl_flaeche", "Wie groß soll der Balkon werden (m²)?", None),
        ("bl_bauart", "Wie soll der Balkon stehen?",
         [("vorstell", None), ("angehaengt", None)])],
    "metallbau.glasgelaender": [
        ("gg_laenge", "Wie viele Meter Glasgeländer brauchen Sie?", None),
        ("gg_ort", "Wo kommt das Geländer hin?", [("balkon", None), ("treppe", None)])],
    "metallbau.stahltraeger": [
        ("sr_laenge", "Wie viele Meter Träger sind es zusammen?", None),
        ("sr_statik", "Gibt es schon eine Statik?", [("bauseits", "Ja"), ("wir", "Nein")])],
    "metallbau.vordach": [
        ("vd_material", "Welches Vordach wünschen Sie?",
         [("glas", None), ("edelstahl_glas", None), ("holz", None), ("alu", None)]),
        ("vd_wdvs", "Ist die Fassade gedämmt (Vollwärmeschutz)?", None)],
    "geruest.dachfang": [
        ("gd_flaeche", "Wie viele Quadratmeter Fassade sollen eingerüstet werden?", None),
        ("gd_traufe", "Wie lang sind die Dachkanten, an denen gearbeitet wird (Meter)?", None),
        ("gd_wochen", _AD_WOCHEN, None)],
    "geruest.klein": [
        ("gk_zweck", "Wofür brauchen Sie das Gerüst?",
         [("giebel", None), ("kamin", None), ("eingang", None)]),
        ("gk_hoehe", "Wie hoch muss das Gerüst sein?",
         [("bis6", None), ("bis9", None), ("ueber9", None)])],
    "geruest.raum": [
        ("gi_volumen", "Wie groß ist der Raum (Länge x Breite x Höhe in m³)?", None),
        ("gi_ort", "Wo steht das Gerüst?", [("halle", None), ("stiege", None)])],
    "geruest.fahrgeruest": [
        ("gf_wochen", "Wie viele Wochen brauchen Sie das Gerüst?", None),
        ("gf_hoehe", "In welcher Höhe wird gearbeitet?", [("bis6", None), ("ueber6", None)]),
        ("gf_lieferung", "Sollen wir liefern und abholen?", None)],
    "geruest.schutzdach": [
        ("gs_laenge", "Wie viele Meter Gehweg oder Eingang sollen geschützt werden?", None),
        ("gs_art", "Was brauchen Sie?", [("dach", None), ("tunnel", None)])],
    "geruest.verlaengerung": [
        ("gv_wochen", "Wie viele Wochen soll das Gerüst noch stehen?", None),
        ("gv_flaeche", "Wie groß ist das Gerüst (m²)?", None)],
    "geruest.umbau": [
        ("gu_arbeit", "Was soll am Gerüst geändert werden?",
         [("lage", None), ("konsolen", None), ("anker", None), ("oeffnung", None)]),
        ("gu_konsolen", "Wie viele Meter Konsolen brauchen Sie dazu?", None)],
    "dach.kamin_verblechen": [
        ("kv_umfang", "Was soll gemacht werden?",
         [("beides", None), ("einfassung", None), ("kopf", None)]),
        ("kv_material", "Welches Blech wünschen Sie?", _AD_BLECH)],
    "dach.blechdach": [
        ("bd_flaeche", "Wie groß ist das Dach ungefähr (m²)?", None),
        ("bd_system", "Welches Blechdach wünschen Sie?",
         [("stehfalz", None), ("blechziegel", None), ("trapez", None), ("sandwich", None)]),
        ("bd_alt", "Was liegt jetzt auf dem Dach?",
         [("keine", None), ("ziegel", None), ("faserzement", None)])],
    "dach.flachdach_reparatur": [
        ("fr_art", "Was ist passiert?",
         [("unbekannt", None), ("blase", None), ("anschluss", None), ("gully", None)]),
        _AD_ZEIT],
    "dach.verblechung": [
        ("bv_laenge", "Wie viele Meter Blech sind es ungefähr?", None),
        ("bv_teil", "Wo fehlt das Blech oder ist kaputt?",
         [("mauer", None), ("ortgang", None), ("wandanschluss", None), ("kehle", None)])],
    "dach.rinne_reparatur": [
        ("rx_art", "Was ist an der Dachrinne kaputt?",
         [("naht", None), ("haengt", None), ("fallrohr", None), ("stueck", None)]),
        ("rx_zugang", "Wie kommt man an die Stelle?",
         [("leiter", "Mit einer Leiter"), ("hubsteiger", None), ("geruest", None)])],
    "dach.dachstuhl": [
        ("ds_umfang", "Was soll gemacht werden?",
         [("neu", None), ("aufdoppeln", None), ("sparren", None)]),
        ("ds_flaeche", "Wie groß ist das Dach ungefähr (m²)?", None)],
    "dach.notabdeckung": [
        ("nt_flaeche", "Wie viele Quadratmeter Dach sind offen?", None), _AD_ZEIT],
    "dach.pv_ab_auf": [
        ("pa_module", "Wie viele Module sind auf dem Dach?", None),
        ("pa_umfang", "Sollen die Module wieder auf das Dach?",
         [("beides", "Ja"), ("ab", "Nein")])],
    "dach.windbrett": [
        ("wb_laenge", "Wie viele Meter Brett sind es ungefähr?", None),
        ("wb_material", "Welches Material wünschen Sie?",
         [("holz", None), ("faserzement", None), ("blech", None)])],
}
_AD_P_DACH = ["Das ganze Dach von unten, jede Seite"]
_AD_P_STELLE = ["Die Stelle aus der Nähe", "Die ganze Seite des Hauses"]
_AD_P_FASSADE = ["Die Fassade ganz im Bild",
                 "Den Boden vor der Fassade (Zufahrt, Garten oder Gehweg)"]
_AUDIT_DACH_PHOTOS = {
    **{k: _AD_P_STELLE for k in (
        "metallbau.reparatur", "metallbau.fenstergitter", "metallbau.handlauf",
        "metallbau.franz_balkon", "metallbau.glasgelaender", "metallbau.gelaender",
        "metallbau.stahltraeger", "metallbau.vordach", "metallbau.stahltreppe",
        "metallbau.balkon", "dach.kamin_verblechen", "dach.verblechung", "dach.rinne_reparatur",
        "dach.windbrett", "dach.flachdach_reparatur", "dach.notabdeckung")},
    **{k: _AD_P_DACH for k in ("dach.ziegel_umdecken", "dach.blechdach", "dach.pv_ab_auf")},
    "dach.flachdach": ["Das Flachdach von oben", "Den Dachrand und den Abfluss"],
    "dach.dachstuhl": ["Die Balken von innen", "Das ganze Dach von unten, jede Seite"],
    **{k: ["Die Einfahrt oder Öffnung, ganz im Bild", "Die Pfosten und den Boden daneben"]
       for k in ("metallbau.tor", "metallbau.torantrieb", "metallbau.zaun")},
    **{k: _AD_P_FASSADE for k in ("geruest.dachfang", "geruest.klein", "geruest.schutzdach")},
    "geruest.raum": ["Den Raum von unten nach oben"],
    "geruest.fahrgeruest": ["Den Platz, an dem das Gerüst stehen soll"],
    "geruest.verlaengerung": ["Das Gerüst, ganz im Bild"],
    "geruest.umbau": ["Das Gerüst, ganz im Bild"],
}
assert not (set(_AUDIT_DACH_BUYER) & set(BUYER_QUESTIONS))
BUYER_QUESTIONS.update(_AUDIT_DACH_BUYER)
_dup = set(_AUDIT_DACH_PHOTOS) & set(PHOTO_REQUESTS)
assert not _dup, _dup
PHOTO_REQUESTS.update(_AUDIT_DACH_PHOTOS)
# ── end Dach audit ──

# ── Bau audit (1 January 2027): Trockenbau, Maurer, Abriss ──
for _k, _at, _de, _both in (
    ("maurer.durchbruch", [], [], ["tragende Wand abreißen", "Wand öffnen Küche Wohnzimmer"]),
    ("abriss.gebaeude", [], [], ["Fertiggarage abreißen"]),
    ("abriss.nichttragende_wand", [], [], ["Gipswand abreißen"]),
):
    _row = ALIASES.setdefault(_k, {})
    _row["both"] = [*_row.get("both", []), *(w for w in _both if w not in _row.get("both", []))]
_AUDIT_BAU_ALIASES = {
    "trockenbau.trockenestrich": {"both": ["Trockenestrich", "Trockenestrich verlegen",
                                           "Fertigteilestrich", "Boden ausgleichen Altbau"]},
    "trockenbau.rohrverkleidung": {"both": ["Rohre verkleiden", "Rohrkasten", "Vorwand Bad",
                                            "Schacht verkleiden", "WC Vorwand"]},
    "trockenbau.reparatur": {"both": ["Gipskarton reparieren", "Loch in Gipswand",
                                      "Wasserschaden Decke reparieren"],
                             "AT": ["Loch in Rigipswand"], "DE": ["Rigips reparieren"]},
    "trockenbau.brandschutzwand": {"both": ["Brandschutzwand", "F90 Wand", "EI 90 Wand",
                                            "Brandwand Trockenbau"]},
    "trockenbau.rasterdecke": {"both": ["Rasterdecke", "Akustikdecke", "Odenwalddecke",
                                        "Bürodecke"]},
    "trockenbau.regie": {"both": ["Trockenbauer Stundenlohn", "Regiestunden Trockenbau",
                                  "Trockenbau stundenweise"]},
    "maurer.regie": {"both": ["Maurer Stundenlohn", "Regiestunden Maurer", "Maurer stundenweise",
                              "kleine Maurerarbeiten"]},
    "maurer.oeffnung_zumauern": {"both": ["Tür zumauern", "Fenster zumauern",
                                          "Durchgang schließen", "Türöffnung verschließen"]},
    "maurer.putz_ausbessern": {"both": ["Putz ausbessern", "Putz reparieren",
                                        "Schlitze verputzen", "Putz bröckelt"],
                               "AT": ["Verputz ausbessern"], "DE": ["Putzschaden beheben"]},
    "maurer.streifenfundament": {"both": ["Streifenfundament", "Fundament betonieren",
                                          "Fundament Mauer"]},
    "maurer.punktfundament": {"both": ["Punktfundament", "Fundament Terrassenüberdachung",
                                       "Fundament Carport", "Pfosten einbetonieren"]},
    "maurer.aussenwand_mauern": {"both": ["Außenwand mauern", "tragende Wand mauern",
                                          "Zubau mauern", "Ziegelwand mauern"],
                                 "AT": ["Hochlochziegel mauern"], "DE": ["Anbau mauern"]},
    "maurer.gartenmauer": {"both": ["Gartenmauer", "Gartenmauer bauen", "Grundstücksmauer",
                                    "Schalsteinmauer", "Natursteinmauer"],
                           "AT": ["Einfriedung mauern"], "DE": ["Einfriedungsmauer"]},
    "maurer.riss_sanieren": {"both": ["Riss in der Wand", "Mauerriss sanieren", "Setzriss",
                                      "Spiralanker", "Rissverpressung"]},
    "maurer.fassade_verfugen": {"both": ["Klinker verfugen", "Fassade neu verfugen",
                                         "Fugen auskratzen", "Ziegelfassade verfugen"]},
    "maurer.beton_saegen": {"both": ["Betonwand öffnen", "Beton schneiden", "Beton sägen",
                                     "Türöffnung in Betonwand"]},
    "abriss.haus": {"both": ["Haus abreißen", "Hausabriss", "Einfamilienhaus abreißen",
                             "Haus abbrechen"]},
    "abriss.decke": {"both": ["Decke abreißen", "Holzdecke entfernen", "Gipskartondecke entfernen",
                              "Schilfdecke entfernen", "Paneele entfernen"],
                     "AT": ["Rigipsdecke entfernen"], "DE": ["Rigipsdecke abreißen"]},
    "abriss.putz": {"both": ["Putz abschlagen", "Putz entfernen", "Putz abstemmen"],
                    "AT": ["Verputz abschlagen"], "DE": ["Altputz entfernen"]},
    "abriss.bad": {"both": ["Bad abreißen", "Bad entkernen", "Badezimmer rückbauen",
                            "altes Bad raus"]},
    "abriss.betonplatte": {"both": ["Betonplatte entfernen", "Terrasse abreißen",
                                    "Fundament entfernen", "Beton abbrechen"]},
    "abriss.gartenmauer": {"both": ["Gartenmauer abreißen", "Mauer abreißen Garten"]},
    "abriss.faserzement": {"both": ["Asbestplatten entfernen", "Eternitplatten entsorgen",
                                    "Asbestdach abbauen", "Wellplatten entfernen"],
                           "AT": ["Eternitdach abtragen"], "DE": ["Eternitdach entsorgen"]},
}
for _k, _row in _AUDIT_BAU_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row

_AB_JN = [("bagger", "Ja"), ("hand", "Nein")]
_AUDIT_BAU_BUYER = {
    "trockenbau.trockenestrich": [
        ("te_flaeche", "Wie groß ist der Boden (m²)?", None),
        ("te_schuettung", "Wie viel muss ausgeglichen werden?",
         [("keine", "Nichts, der Boden ist eben"), ("bis3", None), ("bis6", None),
          ("ueber6", None)]),
        ("te_altbelag", "Muss ein alter Belag vorher weg?", None)],
    "trockenbau.rohrverkleidung": [
        ("rk_art", "Was soll verkleidet werden?",
         [("rohrkasten", None), ("schacht", None), ("wc_vorwand", None), ("bad_vorwand", None)]),
        ("rk_revision", "Wie viele Klappen zu Absperrhähnen oder Zählern brauchen Sie?", None)],
    "trockenbau.reparatur": [
        ("gr_art", "Was ist kaputt?",
         [("klein", None), ("gross", None), ("wasser", "Platten sind nass geworden")]),
        ("gr_bauteil", "Wo ist der Schaden?", [("wand", None), ("decke", None)])],
    "trockenbau.brandschutzwand": [
        ("bw_flaeche", "Wie groß soll die Wand werden (m²)?", None),
        ("bw_klasse", "Welcher Brandschutz ist vorgeschrieben?", [("f90", None), ("f30", None)]),
        ("bw_tueren", "Wie viele Türen kommen in die Wand?", None)],
    "trockenbau.rasterdecke": [
        ("rd_flaeche", "Wie groß ist die Decke (m²)?", None),
        ("rd_art", "Welche Decke wünschen Sie?", [("mineral", None), ("akustik", None)])],
    "trockenbau.regie": [
        ("tr_stunden", "Wie viele Stunden Arbeit sind es ungefähr?", None),
        ("tr_material", "Wer besorgt das Material?",
         [("betrieb", "Der Betrieb"), ("kunde", "Ich selbst")])],
    "maurer.regie": [
        ("mr_stunden", "Wie viele Stunden Arbeit sind es ungefähr?", None),
        ("mr_material", "Wer besorgt das Material?",
         [("betrieb", "Der Betrieb"), ("kunde", "Ich selbst")])],
    "maurer.oeffnung_zumauern": [
        ("oz_art", "Was soll zugemauert werden?",
         [("tuer", None), ("fenster", None), ("breit", None)]),
        ("oz_dicke", "Wie dick ist die Wand?", [("d12", None), ("d25", None), ("d40", None)]),
        ("oz_zarge", "Ist die alte Zarge oder das Fenster noch drin?", None)],
    "maurer.putz_ausbessern": [
        ("pa_flaeche", "Wie viele Quadratmeter Putz sind kaputt?", None),
        ("pa_ort", "Ist die Stelle innen oder außen?", [("innen", "Innen"), ("aussen", "Außen")]),
        ("pa_feucht", "Ist die Wand feucht oder hat sie weiße Ränder?", None)],
    "maurer.streifenfundament": [
        ("fu_laenge", "Wie viele Meter Fundament brauchen Sie?", None),
        ("fu_zugang", "Kommt ein kleiner Bagger hin?", _AB_JN)],
    "maurer.punktfundament": [
        ("pf_anzahl", "Wie viele Fundamente brauchen Sie?", None),
        ("pf_groesse", "Wie groß sollen sie sein?",
         [("g40", None), ("g60", None), ("plan", None)])],
    "maurer.aussenwand_mauern": [
        ("aw_flaeche", "Wie groß soll die Wand werden (m²)?", None),
        ("aw_stein", "Welchen Stein wünschen Sie?",
         [("ziegel", None), ("ks", None), ("porenbeton", None)])],
    "maurer.gartenmauer": [
        ("gm_laenge", "Wie lang soll die Mauer werden (Meter)?", None),
        ("gm_hoehe", "Wie hoch soll die Mauer werden?",
         [("h100", None), ("h150", None), ("h200", None)]),
        ("gm_stein", "Welches Material wünschen Sie?", [("schalstein", None), ("naturstein", None)])],
    "maurer.riss_sanieren": [
        ("rs_laenge", "Wie lang ist der Riss ungefähr (Meter)?", None),
        ("rs_lage", "Ist der Riss innen oder außen?", [("innen", None), ("aussen", None)])],
    "maurer.fassade_verfugen": [
        ("vf_flaeche", "Wie viele Quadratmeter sollen verfugt werden?", None),
        ("vf_stein", "Was für ein Mauerwerk ist es?", [("klinker", None), ("naturstein", None)])],
    "maurer.beton_saegen": [
        ("bs_groesse", "Wie groß soll die Öffnung werden?",
         [("tuer", None), ("fenster", None), ("breit", None)]),
        ("bs_dicke", "Wie dick ist der Beton?",
         [("bis20", None), ("bis30", None), ("bis40", None)])],
    "abriss.haus": [
        ("ha_flaeche", "Wie groß ist die Wohnfläche (m²)?", None),
        ("ha_keller", "Gibt es einen Keller?",
         [("kein", "Nein"), ("verfuellen", "Ja, er soll verfüllt werden"),
          ("ausbaggern", "Ja, er soll mit weg")]),
        ("ha_bauart", "Woraus ist das Haus?", [("massiv", None), ("holz", None)]),
        ("ha_raeumen", "Muss das Haus noch ausgeräumt werden?", None)],
    "abriss.decke": [
        ("da_flaeche", "Wie viele Quadratmeter sollen weg?", None),
        ("da_art", "Woraus ist die Verkleidung?",
         [("gk", None), ("holz", None), ("schilf", None)])],
    "abriss.putz": [
        ("pu_flaeche", "Wie viele Quadratmeter Putz sollen weg?", None),
        ("pu_dicke", "Wie dick ist der Putz?", [("bis2", None), ("bis5", None)])],
    "abriss.bad": [
        ("br_flaeche", "Wie groß ist das Bad (m²)?", None),
        ("br_wand", "Wie viele Quadratmeter Wand sind gefliest?", None),
        ("br_tragen", "Gibt es einen Lift oder liegt das Bad im Erdgeschoss?",
         [("kurz", "Ja"), ("lang", "Nein")])],
    "abriss.betonplatte": [
        ("fb_flaeche", "Wie viele Quadratmeter Beton sollen weg?", None),
        ("fb_dicke", "Wie dick ist der Beton?",
         [("bis15", None), ("bis20", None), ("bis30", None)]),
        ("fb_zugang", "Kommt ein kleiner Bagger hin?", _AB_JN)],
    "abriss.gartenmauer": [
        ("gw_flaeche", "Wie groß ist die Mauer (Länge mal Höhe in m²)?", None),
        ("gw_zugang", "Kommt ein kleiner Bagger hin?", _AB_JN)],
    "abriss.faserzement": [
        ("fz_flaeche", "Wie viele Quadratmeter Platten sind es?", None),
        ("fz_ort", "Wo sind die Platten?", [("dach", None), ("fassade", None)])],
}
_AB_P_STELLE = ["Die Stelle aus der Nähe", "Die ganze Wand oder Decke"]
_AB_P_GARTEN = ["Den Platz im Ganzen", "Die Zufahrt für Bagger und Lkw"]
_AUDIT_BAU_PHOTOS = {
    **{k: _AB_P_STELLE for k in (
        "trockenbau.rohrverkleidung", "trockenbau.reparatur", "maurer.oeffnung_zumauern",
        "maurer.putz_ausbessern", "maurer.riss_sanieren", "maurer.beton_saegen",
        "maurer.fassade_verfugen", "abriss.putz", "abriss.decke")},
    **{k: _AB_P_GARTEN for k in (
        "maurer.streifenfundament", "maurer.punktfundament", "maurer.gartenmauer",
        "maurer.aussenwand_mauern", "abriss.betonplatte", "abriss.gartenmauer")},
    **{k: [P_ROOM] for k in ("trockenbau.trockenestrich", "trockenbau.rasterdecke",
                             "trockenbau.brandschutzwand", "trockenbau.regie", "maurer.regie",
                             "abriss.bad")},
    "abriss.haus": ["Das Haus von allen Seiten", "Die Zufahrt für Bagger und Lkw"],
    "abriss.faserzement": ["Die Platten, ganz im Bild", "Eine Platte aus der Nähe"],
}
assert not set(_AUDIT_BAU_BUYER) & set(BUYER_QUESTIONS)
BUYER_QUESTIONS.update(_AUDIT_BAU_BUYER)
assert not set(_AUDIT_BAU_PHOTOS) & set(PHOTO_REQUESTS)
PHOTO_REQUESTS.update(_AUDIT_BAU_PHOTOS)
# ── end Bau audit ──

# ── Holz audit (1 January 2027): Fenster, Glaser, Tischler, Küche, Polster ──
for _k, _at, _de, _both in (
    ("fenster.markise", [], ["Markise kaufen und montieren"], ["neue Markise", "Gelenkarmmarkise"]),
    ("fenster.rolladen", [], [], ["Vorbaurollladen", "Rollladen nachrüsten"]),
    ("fenster.raffstore", [], [], ["Jalousie außen"]),
    ("garagentor.tausch", [], [], ["Garagentor elektrisch"]),
    ("glaser.scheibe", [], [], ["Isolierglas blind", "Glasbruch"]),
    ("tischler.innentuer", ["Zimmertür neu"], ["Zimmertür einbauen"], ["neue Innentür"]),
    ("tischler.einbauschrank", ["Kasten nach Maß", "Einbaukasten"],
     ["Schreiner Einbauschrank", "Kleiderschrank nach Maß"],
     ["Einbauschrank", "Schrank unter der Dachschräge", "Schiebetürenschrank"]),
    ("polster.sofa", ["Couch tapezieren", "Sofa neu überziehen"], ["Couch neu beziehen"],
     ["Sofa neu beziehen", "Couch neu polstern"]),
):
    _row = ALIASES.setdefault(_k, {})
    for _c, _w in (("AT", _at), ("DE", _de), ("both", _both)):
        _have = _row.get(_c, [])
        _row[_c] = [*_have, *(w for w in _w if w not in _have)]
_AUDIT_HOLZ_ALIASES = {
    "tischler.moebel_reparatur": {"both": ["Möbel reparieren", "Schublade klemmt",
                                           "Scharnier ausgerissen", "Stuhl verleimen"],
                                  "AT": ["Kasten reparieren", "Lade reparieren"],
                                  "DE": ["Schreiner Reparatur", "Schrank reparieren"]},
    "tischler.innentuer_richten": {"both": ["Tür schleift", "Tür kürzen", "Türschloss klemmt",
                                            "Zimmertür einstellen"],
                                   "AT": ["Türschnalle tauschen"], "DE": ["Türklinke tauschen"]},
    "tischler.tuerblatt_tauschen": {"both": ["Türblatt tauschen", "neues Türblatt",
                                             "Tür tauschen Zarge bleibt"],
                                    "AT": ["Türstock bleibt"], "DE": ["Türblatt austauschen"]},
    "tischler.schiebetuer_innen": {"both": ["Schiebetür", "Schiebetür innen",
                                            "Schiebetür in der Wand", "Glasschiebetür"]},
    "tischler.moebel_nach_mass": {"both": ["Möbel nach Maß", "Regal nach Maß", "Tisch nach Maß",
                                           "Bett nach Maß", "Eckbank", "Waschtischunterschrank",
                                           "Garderobe nach Maß"],
                                  "AT": ["Maßmöbel Tischler"], "DE": ["Schreinermöbel"]},
    "tischler.kueche_nach_mass": {"both": ["Küche nach Maß", "Küche vom Tischler",
                                           "Einbauküche nach Maß"],
                                  "AT": ["Tischlerküche"], "DE": ["Schreinerküche"]},
    "tischler.massivholz_aufarbeiten": {"both": ["Tisch abschleifen", "Tischplatte ölen",
                                                 "Arbeitsplatte abschleifen", "Holz auffrischen",
                                                 "Möbel abschleifen"]},
    "tischler.holztreppe_neu": {"both": ["Holztreppe", "neue Treppe", "Treppe bauen"],
                                "AT": ["Holzstiege"], "DE": ["Holztreppe einbauen"]},
    "tischler.stufen_belegen": {"both": ["Stufen belegen", "Treppe mit Holz verkleiden",
                                         "Betontreppe mit Holz belegen", "Trittstufen erneuern"],
                                "AT": ["Stiege mit Holz belegen"]},
    "tischler.fensterbank_holz": {"both": ["Fensterbank Holz", "Fensterbank innen"],
                                  "AT": ["Fensterbrett"], "DE": ["Fensterbrett Holz"]},
    "kueche.geraet_tauschen": {"both": ["Geschirrspüler einbauen", "Backofen tauschen",
                                        "Kochfeld tauschen", "Kühlschrank einbauen",
                                        "Dunstabzug tauschen"],
                               "AT": ["Backrohr tauschen", "Ceranfeld tauschen"],
                               "DE": ["Spülmaschine einbauen", "Dunstabzugshaube montieren"]},
    "kueche.uebersiedeln": {"both": ["Küche abbauen und aufbauen", "Küche mitnehmen",
                                     "Küche versetzen"],
                            "AT": ["Küche übersiedeln"], "DE": ["Küchenumzug", "Küche umziehen"]},
    "kueche.rueckwand": {"both": ["Küchenrückwand", "Küchenrückwand Glas", "Spritzschutz Küche"],
                         "DE": ["Nischenrückwand"]},
    "kueche.spuele_tauschen": {"both": ["Spüle tauschen", "Küchenarmatur tauschen",
                                        "Spülbecken austauschen"],
                               "AT": ["Abwasch tauschen"], "DE": ["Spültischarmatur wechseln"]},
    "kueche.reparatur": {"both": ["Küche reparieren", "Küche einstellen", "Küchentür hängt",
                                  "Sockelleiste Küche", "Küchenscharnier tauschen"],
                         "AT": ["Küchenlade klemmt"], "DE": ["Küchenschublade klemmt"]},
    "kueche.auffrischen": {"both": ["Küche auffrischen", "neue Küchenfronten", "Küche renovieren",
                                    "Küchengriffe tauschen"]},
    "kueche.arbeitsplatte_stein": {"both": ["Arbeitsplatte Stein", "Granit Arbeitsplatte",
                                            "Quarz Arbeitsplatte", "Keramik Arbeitsplatte"]},
    "kueche.planung": {"both": ["Küche planen", "Küche ausmessen", "Küchenplanung",
                                "Aufmaß Küche"]},
    "fenster.insektenschutz": {"both": ["Insektenschutz", "Fliegengitter", "Insektenschutztür",
                                        "Pollenschutz"],
                               "AT": ["Gelsengitter"], "DE": ["Mückengitter"]},
    "fenster.innensonnenschutz": {"both": ["Plissee", "Rollo", "Innenjalousie",
                                           "Lamellenvorhang", "Sonnenschutz innen"]},
    "fenster.reparatur": {"both": ["Fenster reparieren", "Fenster klemmt", "Fenstergriff tauschen",
                                   "Fenster geht nicht zu", "Balkontür reparieren"]},
    "fenster.balkontuer_tauschen": {"both": ["Balkontür tauschen", "neue Terrassentür",
                                             "Schiebekipptür", "PSK Tür"]},
    "fenster.kastenfenster_sanieren": {"both": ["Kastenfenster sanieren",
                                                "Kastenfenster abdichten", "Altbaufenster sanieren"],
                                       "DE": ["Doppelkastenfenster"]},
    "fenster.sonnenschutz_reparatur": {"both": ["Rollladen reparieren", "Rollladengurt gerissen",
                                                "Raffstore reparieren", "Jalousie reparieren",
                                                "Rollladenmotor defekt"],
                                       "AT": ["Rollbalken reparieren"],
                                       "DE": ["Rolladen klemmt"]},
    "glaser.notverglasung": {"both": ["Notverglasung", "Glasbruch Notdienst",
                                      "Scheibe eingeschlagen Notdienst", "Fenster sichern"]},
    "glaser.duschwand": {"both": ["Duschwand Glas", "Glasdusche", "Walk-in Dusche Glas",
                                  "Duschtür Glas nach Maß"]},
    "glaser.spiegel_nach_mass": {"both": ["Spiegel nach Maß", "Badspiegel", "Glasplatte nach Maß",
                                          "Glas zuschneiden"]},
    "polster.stuhl": {"both": ["Stuhl neu beziehen", "Stühle polstern", "Esszimmerstühle beziehen",
                               "Gastronomie Stühle beziehen"],
                      "AT": ["Sessel tapezieren"], "DE": ["Stuhlpolster erneuern"]},
    "polster.sessel": {"both": ["Ohrensessel beziehen", "Lehnsessel polstern"],
                       "AT": ["Fauteuil neu beziehen", "Fauteuil tapezieren"],
                       "DE": ["Sessel neu beziehen", "Sessel polstern"]},
    "polster.kissen": {"both": ["Sitzkissen nach Maß", "Bankauflage", "Sitzpolster nach Maß",
                                "Palettenkissen", "Schaumstoff nach Maß"]},
    "polster.auffrischen": {"both": ["Sofa durchgesessen", "Polster auffrischen",
                                     "Schaumstoff erneuern", "Sofa aufpolstern"]},
    "polster.reparatur": {"both": ["Sofa reparieren", "Naht Sofa offen", "Loch im Sofa",
                                   "Feder Sofa gebrochen", "Ledersofa reparieren"]},
    "polster.vorhaenge": {"both": ["Vorhänge nähen", "Vorhänge nach Maß", "Gardinen nach Maß",
                                   "Verdunkelungsvorhang"],
                          "AT": ["Vorhangschiene montieren"], "DE": ["Raumausstatter Gardinen"]},
}
for _k, _row in _AUDIT_HOLZ_ALIASES.items():
    assert _k not in ALIASES, _k
    ALIASES[_k] = _row


def _opt(*keys):
    return [(k, None) for k in keys]


_AH_BEZUG = "Welchen Bezug wünschen Sie?"
_AH_BEZUG_O = [("stoff", None), ("kunstleder", None), ("leder", None),
               ("kunde", "Ich besorge den Stoff selbst")]
_AUDIT_HOLZ_BUYER = {
    "tischler.moebel_reparatur": [
        ("mr_art", "Was ist kaputt?", _opt("scharnier", "lade", "laufwerk", "verleimen")),
        ("mr_anzahl", "Wie viele Stellen sind zu reparieren?", None)],
    "tischler.innentuer_richten": [
        ("ir_art", "Was ist mit der Tür?", _opt("einstellen", "kuerzen", "schloss", "ausbessern")),
        ("ir_anzahl", "Um wie viele Türen geht es?", None)],
    "tischler.tuerblatt_tauschen": [
        ("tb_anzahl", "Wie viele Türblätter brauchen Sie?", None),
        ("tb_ausfuehrung", "Welche Tür wünschen Sie?",
         _opt("cpl", "lack", "furniert", "massiv", "glas"))],
    "tischler.schiebetuer_innen": [
        ("si_art", "Soll die Tür vor der Wand oder in der Wand laufen?",
         _opt("vor_wand", "in_wand")),
        ("si_fluegel", "Wie breit ist die Öffnung?", _opt("eine", "zwei")),
        ("si_alttuer", "Muss eine alte Tür weg?", None)],
    "tischler.moebel_nach_mass": [
        ("mm_art", "Welches Möbel wünschen Sie?",
         _opt("kommode", "regal", "tisch", "bett", "garderobe", "eckbank", "waschtisch")),
        ("mm_holz", "Aus welchem Material?", _opt("platte", "eiche", "nuss")),
        ("access", Q_FLOOR, O_FLOOR)],
    "tischler.kueche_nach_mass": [
        ("kn_laenge", "Wie viele Meter Küche sind es zusammen?", None),
        ("kn_ausfuehrung", "Welche Fronten wünschen Sie?", _opt("standard", "massiv")),
        ("kn_platte", "Welche Arbeitsplatte?", _opt("schichtstoff", "holz", "quarz")),
        ("kn_altkueche", "Muss eine alte Küche weg?", None)],
    "tischler.massivholz_aufarbeiten": [
        ("ma_flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("ma_lack", "Ist noch alter Lack auf dem Holz?", None),
        ("ma_finish", "Ölen oder lackieren?", _opt("oel", "lack"))],
    "tischler.holztreppe_neu": [
        ("hn_stufen", "Wie viele Stufen hat die Treppe?", None),
        ("hn_form", "Welche Form hat die Treppe?", _opt("gerade", "viertel", "halb")),
        ("hn_alttreppe", "Muss eine alte Treppe weg?", None)],
    "tischler.stufen_belegen": [
        ("sb_stufen", "Wie viele Stufen sind es?", None),
        ("sb_art", "Welchen Belag wünschen Sie?", _opt("massivholz", "laminat")),
        ("sb_altbelag", "Liegt noch Teppich oder PVC auf den Stufen?", None)],
    "tischler.fensterbank_holz": [
        ("fb_laenge", "Wie viele Meter Fensterbank sind es zusammen?", None),
        ("fb_alt", "Muss die alte Fensterbank weg?", None)],
    "tischler.einbauschrank": [
        ("te_ausfuehrung", "Welche Ausführung wünschen Sie?", _opt("basic", "standard", "premium")),
        ("te_schraege", "Steht der Schrank unter einer Dachschräge?", None),
        ("access", Q_FLOOR, O_FLOOR)],
    "tischler.innentuer": [
        ("ti_ausfuehrung", "Welche Tür wünschen Sie?",
         _opt("cpl", "furniert", "lack", "massiv", "glas", "schall")),
        ("ti_alttuer", "Muss die alte Tür ausgebaut werden?", None)],
    "kueche.geraet_tauschen": [
        ("kg_art", "Welches Gerät wird getauscht?",
         _opt("geschirrspueler", "backofen", "kochfeld", "kuehlschrank", "dunstabzug")),
        ("kg_altgeraet", "Sollen wir das alte Gerät mitnehmen?", None)],
    "kueche.uebersiedeln": [
        ("ku_laenge", "Wie viele Meter Küche sind es zusammen?", None),
        ("ku_transport", "Wer transportiert die Küche?",
         [("betrieb", "Der Betrieb"), ("kunde", "Ich selbst")]),
        ("access", Q_FLOOR, O_FLOOR)],
    "kueche.rueckwand": [
        ("kr_flaeche", "Wie groß ist die Rückwand (m²)?", None),
        ("kr_material", "Welches Material wünschen Sie?",
         _opt("glas", "acryl", "edelstahl", "holz")),
        ("kr_steckdosen", "Wie viele Steckdosen sind in der Fläche?", None)],
    "kueche.spuele_tauschen": [
        ("ks_umfang", "Was soll getauscht werden?", _opt("beides", "armatur")),
        ("ks_produkt", "Haben Sie Spüle und Armatur schon?",
         [("kunde", "Ja, ich besorge sie selbst"), ("armatur", "Bitte die Armatur mitbringen"),
          ("beides", "Nein, bitte beides mitbringen")])],
    "kueche.reparatur": [
        ("kp_einstellen", "Wie viele Türen und Schubladen hängen oder klemmen?", None),
        ("kp_scharniere", "Wie viele Scharniere sind kaputt?", None),
        ("kp_auszuege", "Wie viele Schubladen laufen nicht mehr?", None)],
    "kueche.auffrischen": [
        ("ka_fronten", "Wie viele Türen und Schubladen hat die Küche?", None),
        ("ka_material", "Welche Fronten wünschen Sie?",
         _opt("melamin", "folie", "lack", "furnier")),
        ("ka_platte", "Wie viele Meter neue Arbeitsplatte brauchen Sie?", None)],
    "kueche.arbeitsplatte_stein": [
        ("kt_laenge", "Wie lang ist die Arbeitsplatte (m)?", None),
        ("kt_stein", "Welches Material wünschen Sie?", _opt("quarz", "granit", "keramik")),
        ("kt_altplatte", "Muss die alte Platte weg?", None)],
    "kueche.planung": [
        ("kl_umfang", "Was brauchen Sie?", _opt("aufmass", "planung")),
        ("kl_form", "Welche Form soll die Küche haben?", _opt("zeile", "l_form", "u_form"))],
    "fenster.insektenschutz": [
        ("is_anzahl", "Wie viele Fenster und Türen sind es?", None),
        ("is_art", "Welche Ausführung wünschen Sie?",
         _opt("spannrahmen", "drehrahmen", "rollo", "schiebe", "lichtschacht"))],
    "fenster.innensonnenschutz": [
        ("ij_anzahl", "Wie viele Fenster sind es?", None),
        ("ij_art", "Was wünschen Sie?", _opt("plissee", "rollo", "jalousie", "lamellen")),
        ("ij_befestigung", "Darf gebohrt werden?",
         [("bohren", "Ja"), ("klemmen", "Nein, bitte klemmen")])],
    "fenster.reparatur": [
        ("fr_art", "Was ist mit dem Fenster?",
         _opt("getriebe", "einstellen", "griff", "dichtung", "holz")),
        ("fr_anzahl", "Wie viele Fenster oder Türen sind betroffen?", None),
        ("fr_material", "Woraus ist der Rahmen?", _opt("kunststoff", "holz", "alu"))],
    "fenster.balkontuer_tauschen": [
        ("bt_anzahl", "Wie viele Türen sollen getauscht werden?", None),
        ("bt_art", "Welche Bauart wünschen Sie?", _opt("drehkipp", "zweifluegelig", "psk")),
        ("access", Q_FLOOR, O_FLOOR)],
    "fenster.kastenfenster_sanieren": [
        ("kf_anzahl", "Wie viele Kastenfenster sind es?", None),
        ("kf_glas", "Soll besseres Glas hinein?", None),
        ("kf_holz", "Ist das Holz an manchen Stellen morsch?", None)],
    "fenster.sonnenschutz_reparatur": [
        ("rr_schaden", "Was ist kaputt?", _opt("gurt", "motor", "lamellen", "schnur", "kurbel")),
        ("rr_anzahl", "Wie viele sind betroffen?", None)],
    "glaser.notverglasung": [
        ("nv_groesse", "Wie groß ist die kaputte Scheibe?", _opt("mittel", "gross")),
        ("zeit", "Wann sollen wir kommen?", _opt("regulaer", "abend", "nacht_sonntag"))],
    "glaser.scheibe": [
        ("groesse", "Wie groß ist die Scheibe?", _opt("klein", "mittel", "gross")),
        ("glasart", "Welches Glas ist es?",
         _opt("zweifach", "dreifach", "vsg_isolier", "einfach"))],
    "glaser.duschwand": [
        ("gd_art", "Welche Dusche wünschen Sie?", _opt("walk_in", "tuer", "ecke")),
        ("gd_alt", "Muss eine alte Duschwand weg?", None)],
    "glaser.spiegel_nach_mass": [
        ("gs_art", "Was brauchen Sie?", _opt("spiegel", "esg", "ablage")),
        ("gs_flaeche", "Wie groß ist die Fläche (m²)?", None)],
    "fenster.markise": [
        ("bauart", "Welche Markise wünschen Sie?", _opt("gelenkarm", "kassette", "senkrecht")),
        ("breite", "Wie breit soll sie sein?", _opt("bis_300", "bis_500", "ueber_500")),
        ("befestigung", "Woran wird sie befestigt?", _opt("massiv", "wdvs", "sparren"))],
    "fenster.rolladen": [
        ("anzahl", "Wie viele Rollläden brauchen Sie?", None),
        ("groesse", "Ist es ein Fenster oder eine Tür?", _opt("fenster", "tuer")),
        ("ro_grund", "Ist die Hauswand gedämmt?", [("massiv", "Nein"), ("wdvs", "Ja")])],
    "haustuer.tausch": [
        ("ht_material", "Aus welchem Material soll die Tür sein?",
         _opt("kunststoff", "aluminium", "holz")),
        ("ht_seitenteil", "Gibt es ein Glasteil neben oder über der Tür?", None),
        ("ht_klasse", "Wünschen Sie mehr Einbruchschutz?", _opt("standard", "rc2", "rc3"))],
    "garagentor.tausch": [
        ("gt_bauart", "Welches Tor wünschen Sie?", _opt("sektional", "schwing", "roll")),
        ("gt_breite", "Wie breit ist die Öffnung?", _opt("bis_3m", "ueber_3m")),
        ("gt_antrieb", "Soll das Tor elektrisch aufgehen?", None)],
    "polster.sofa": [
        ("ps_groesse", "Wie groß ist das Sofa?", _opt("zwei", "drei", "ecke")),
        ("ps_bezug", _AH_BEZUG, _opt("stoff", "leder")),
        ("ps_fuellung", "Ist das Sofa durchgesessen?", None)],
    "polster.stuhl": [
        ("sz_anzahl", "Wie viele Stühle sind es?", None),
        ("sz_art", "Was soll bezogen werden?", _opt("sitz", "fest", "ruecken")),
        ("sz_bezug", _AH_BEZUG, _AH_BEZUG_O)],
    "polster.sessel": [
        ("ss_art", "Was für ein Sessel ist es?", _opt("fest", "lose", "ohren")),
        ("ss_bezug", _AH_BEZUG, _AH_BEZUG_O),
        ("ss_fuellung", "Ist der Sessel durchgesessen?", None)],
    "polster.kissen": [
        ("sk_anzahl", "Wie viele Kissen brauchen Sie?", None),
        ("sk_art", "Wie groß sollen sie sein?", _opt("sitz", "bank", "palette")),
        ("sk_aussen", "Sind die Kissen für draußen?", None)],
    "polster.auffrischen": [
        ("pa_sitze", "Wie viele Sitze sind durchgesessen?", None),
        ("pa_art", "Sind die Kissen lose?", [("lose", "Ja"), ("fest", "Nein, fest gepolstert")])],
    "polster.reparatur": [
        ("pr_art", "Was ist kaputt?", _opt("naht", "loch", "federn", "gestell")),
        ("pr_bezug", "Ist das Möbel aus Stoff oder Leder?", _opt("stoff", "leder"))],
    "polster.vorhaenge": [
        ("vh_fenster", "Für wie viele Fenster?", None),
        ("vh_art", "Welchen Stoff wünschen Sie?",
         [("einfach", None), ("edel", None), ("verdunkelung", None),
          ("kunde", "Ich besorge den Stoff selbst")]),
        ("vh_schiene", "Gibt es schon eine Schiene oder Stange?",
         [("vorhanden", "Ja"), ("neu", "Nein")])],
}
for _k, _rows in _AUDIT_HOLZ_BUYER.items():
    assert _k not in BUYER_QUESTIONS, _k
    BUYER_QUESTIONS[_k] = _rows
_AH_DAMAGE = "Den Schaden aus der Nähe"
_AH_PIECE = "Das ganze Möbel"
_AH_WINDOW = "Das ganze Fenster von innen und von außen"
_AH_KITCHEN = "Die ganze Küche"
PHOTO_REQUESTS.update({
    "tischler.moebel_reparatur": [_AH_PIECE, _AH_DAMAGE],
    "tischler.innentuer_richten": ["Die ganze Tür mit dem Rahmen", _AH_DAMAGE],
    "tischler.tuerblatt_tauschen": ["Die ganze Tür mit dem Rahmen"],
    "tischler.schiebetuer_innen": ["Die Öffnung und die Wand daneben"],
    "tischler.moebel_nach_mass": ["Den Platz für das Möbel"],
    "tischler.einbauschrank": ["Den Platz für das Möbel"],
    "tischler.kueche_nach_mass": [P_ROOM, "Wasseranschluss, Abfluss und Steckdosen"],
    "tischler.innentuer": ["Die ganze Tür mit dem Rahmen"],
    "tischler.massivholz_aufarbeiten": [_AH_PIECE, _AH_DAMAGE],
    "tischler.holztreppe_neu": ["Die ganze Treppe oder den Platz dafür"],
    "tischler.stufen_belegen": ["Die ganze Treppe von unten", "Eine Stufe aus der Nähe"],
    "tischler.fensterbank_holz": [_AH_WINDOW],
    "kueche.geraet_tauschen": ["Das Gerät im Schrank", P_PLATE],
    "kueche.uebersiedeln": [_AH_KITCHEN, "Die neue Küche, leer"],
    "kueche.rueckwand": ["Die Wand über der Arbeitsplatte"],
    "kueche.spuele_tauschen": ["Die Spüle von oben", "Die Anschlüsse unter der Spüle"],
    "kueche.reparatur": [_AH_KITCHEN, _AH_DAMAGE],
    "kueche.auffrischen": [_AH_KITCHEN, "Eine Tür offen, mit dem Scharnier"],
    "kueche.arbeitsplatte_stein": [_AH_KITCHEN],
    "kueche.planung": [P_ROOM],
    "fenster.insektenschutz": [_AH_WINDOW],
    "fenster.innensonnenschutz": [_AH_WINDOW],
    "fenster.reparatur": [_AH_WINDOW, _AH_DAMAGE],
    "fenster.balkontuer_tauschen": ["Die jetzige Tür von innen und von außen"],
    "fenster.kastenfenster_sanieren": [_AH_WINDOW, _AH_DAMAGE],
    "fenster.sonnenschutz_reparatur": ["Den ganzen Rollladen oder Raffstore", _AH_DAMAGE],
    "glaser.notverglasung": ["Die kaputte Scheibe aus sicherem Abstand"],
    "glaser.duschwand": ["Die ganze Dusche"],
    "glaser.scheibe": ["Die ganze Scheibe mit dem Rahmen", "Die Prägung im Randverbund"],
    "fenster.markise": ["Die Hauswand, ganz im Bild"],
    "fenster.rolladen": [_AH_WINDOW],
    "haustuer.tausch": ["Die jetzige Tür von innen und von außen"],
    "garagentor.tausch": ["Das jetzige Tor von innen und von außen"],
    "glaser.spiegel_nach_mass": ["Die Wand oder den Platz für das Glas"],
    "polster.sofa": [_AH_PIECE, _AH_DAMAGE],
    "polster.stuhl": ["Einen Stuhl von vorne und von unten"],
    "polster.sessel": [_AH_PIECE, _AH_DAMAGE],
    "polster.kissen": ["Die Bank oder den Stuhl für die Kissen"],
    "polster.auffrischen": [_AH_PIECE],
    "polster.reparatur": [_AH_PIECE, _AH_DAMAGE],
    "polster.vorhaenge": ["Jedes Fenster ganz, mit der Wand darüber"],
})
# ── end Holz audit ──

# ── Montage audit (1 January 2027): Montage and Umzug ──
LABELS[("montage.rollladen", "op:kasten")] = {"AT": "Rollbalkenkasten öffnen und wieder schließen"}
for _k, _at, _de, _both in (
    ("montage.markise", [], ["Markise anbringen lassen"], ["Markise montieren"]),
    ("montage.innentuer", ["Tür einsetzen"], ["Zimmertür einbauen"], ["Innentür einbauen"]),
    ("umzug.entruempelung", ["Dachboden räumen"], ["Speicher entrümpeln"], ["Keller räumen"]),
    ("vordach.montage", [], [], ["Vordach Haustür"]),
):
    _row = ALIASES.setdefault(_k, {})
    for _c, _w in (("AT", _at), ("DE", _de), ("both", _both)):
        _have = _row.get(_c, [])
        _row[_c] = [*_have, *(w for w in _w if w not in _have)]
_AUDIT_MONTAGE_ALIASES = {
    "umzug.team_stunde": {"both": ["Umzug nach Stunden", "zwei Mann mit Lkw",
                                   "Umzugsteam stundenweise", "Umzugswagen mit Fahrer"],
                          "AT": ["Übersiedlung nach Stunden", "Lastentaxi"],
                          "DE": ["Umzugswagen mit Helfern"]},
    "umzug.einzeltransport": {"both": ["Sofa transportieren", "Waschmaschine transportieren",
                                       "Möbeltransport", "Schrank transportieren"],
                              "AT": ["Möbeltaxi", "Kasten transportieren"],
                              "DE": ["Möbeltaxi", "Kleintransport"]},
    "umzug.buero": {"both": ["Büroumzug", "Firmenumzug"], "AT": ["Büroübersiedlung"],
                    "DE": ["Betriebsumzug"]},
    "umzug.kueche": {"both": ["Küche mitnehmen", "Küche ab- und aufbauen"],
                     "AT": ["Küche übersiedeln"], "DE": ["Küchenumzug"]},
    "umzug.einpackservice": {"both": ["Einpackservice", "Umzugskartons packen",
                                      "Auspackservice"], "DE": ["Packservice"]},
    "umzug.moebellift": {"both": ["Möbellift", "Außenaufzug", "Umzugslift"],
                         "DE": ["Möbelaufzug mieten"]},
    "umzug.halteverbot": {"both": ["Halteverbot Umzug", "Halteverbotszone", "Halteverbotsschilder"],
                          "AT": ["Halte- und Parkverbot Umzug"], "DE": ["Parkverbot Umzug"]},
    "umzug.moebel_ab_aufbau": {"both": ["Schrank abbauen und aufbauen", "Bett zerlegen",
                                        "Möbel zerlegen"],
                               "AT": ["Kasten zerlegen"], "DE": ["Möbeldemontage"]},
    "montage.plissee_rollo": {"both": ["Plissee montieren", "Rollo montieren",
                                       "Jalousie anbringen", "Dachfensterrollo"]},
    "montage.kueche_abbau": {"both": ["Küche abbauen", "Küche entsorgen", "alte Küche entfernen"],
                             "AT": ["Küche abbauen und wegbringen"], "DE": ["Küchendemontage"]},
    "montage.bilder_spiegel": {"both": ["Bilder aufhängen", "Spiegel aufhängen",
                                        "Spiegelschrank montieren", "Bilderwand"]},
    "montage.gartenbausatz": {"both": ["Gartenhaus aufbauen", "Pavillon aufbauen",
                                       "Gewächshaus aufbauen", "Gerätehaus aufbauen"],
                              "AT": ["Gartenhütte aufbauen", "Glashaus aufbauen"],
                              "DE": ["Gartenlaube aufbauen"]},
    "montage.badmoebel": {"both": ["Badmöbel montieren", "Waschtischunterschrank montieren",
                                   "Hochschrank Bad"],
                          "AT": ["Badkasten montieren"], "DE": ["Badezimmerschrank montieren"]},
    "montage.hausgeraet": {"both": ["Waschmaschine anschließen", "Geschirrspüler anschließen",
                                    "Trockner aufstellen", "Kühlschrank aufstellen"],
                           "DE": ["Spülmaschine anschließen"]},
    "montage.tuer_reparatur": {"both": ["Tür schleift", "Tür kürzen", "Türschloss klemmt",
                                        "Tür einstellen"],
                               "AT": ["Türschnalle tauschen"], "DE": ["Türklinke tauschen"]},
    "montage.garten_klein": {"both": ["Gartenmöbel aufbauen", "Grill aufbauen",
                                      "Trampolin aufbauen", "Schaukel aufbauen", "Spielturm"]},
    "montage.balkonkraftwerk": {"both": ["Balkonkraftwerk", "Balkonkraftwerk montieren",
                                         "Mini-PV Balkon"],
                                "DE": ["Steckersolar", "Balkonsolar"]},
}
assert not set(_AUDIT_MONTAGE_ALIASES) & set(ALIASES)
ALIASES.update(_AUDIT_MONTAGE_ALIASES)


def _am(*pairs):
    return [p if isinstance(p, tuple) else (p, None) for p in pairs]


_AM_FLOOR = "Wie viele Stockwerke ohne Lift, beide Adressen zusammen?"
_AM_KM = "Wie weit ist es über die ersten 30 km hinaus (km)?"
_AM_DAY = _am("werktag", "samstag", "sonntag")
_AM_BUILD = "Was soll aufgebaut werden?"
_AM_WALL = "Woraus ist die Wand?"
_AUDIT_MONTAGE_BUYER = {
    "umzug.team_stunde": [
        ("ts_stunden", "Wie viele Stunden ungefähr?", None),
        ("ts_team", "Wie viele Personen sollen kommen?", _am("zwei", "drei", "vier")),
        ("ts_tag", "An welchem Tag?", _AM_DAY)],
    "umzug.einzeltransport": [
        ("et_stueck", "Wie viele Stücke sollen transportiert werden?", None),
        ("et_art", "Was soll transportiert werden?", _am("normal", "gross")),
        ("et_etagen", _AM_FLOOR, None),
        ("et_km", _AM_KM, None)],
    "umzug.buero": [
        ("bu_plaetze", "Wie viele Arbeitsplätze ziehen um?", None),
        ("bu_umfang", "Was kommt alles mit?", _am("normal", "viel")),
        ("bu_stock", "In welchem Stock liegt das Büro?", _am("eg_lift", "1_2", "ab_3")),
        ("bu_tag", "An welchem Tag?", _AM_DAY)],
    "umzug.kueche": [
        ("ku_laenge", "Wie viele Meter Küche sind es?", None),
        ("ku_geraete", "Wie viele Elektrogeräte gehören dazu?", None),
        ("ku_transport", "Wer transportiert die Küche?", _am("betrieb", "kunde"))],
    "umzug.einpackservice": [
        ("ep_volumen", "Wie viel Umzugsgut ungefähr (m³)?", None),
        ("ep_kartons", "Haben Sie schon Kartons?", None),
        ("ep_auspacken", "Soll auch ausgepackt werden?", None)],
    "umzug.moebellift": [
        ("ml_stunden", "Wie viele Stunden brauchen Sie den Lift?", None),
        ("ml_stock", "In welches Stockwerk?", _am("bis_5", "ab_6")),
        ("ml_zweite", "Wird der Lift auch an der zweiten Adresse gebraucht?", None)],
    "umzug.halteverbot": [
        ("hv_adressen", "An wie vielen Adressen?", None),
        ("hv_kurzfristig", "Ist der Termin in weniger als zwei Wochen?", None)],
    "umzug.moebel_ab_aufbau": [
        ("mu_anzahl", "Wie viele Möbelstücke?", None),
        ("mu_groesse", "Wie groß sind sie?", _am("klein", "mittel", "gross")),
        ("mu_umfang", "Abbauen, aufbauen oder beides?", _am("beides", "ab", "auf"))],
    "montage.plissee_rollo": [
        ("pl_anzahl", "An wie vielen Fenstern?", None),
        ("pl_mitliefern", "Soll der Sonnenschutz mitgebracht werden?", None),
        ("pl_befestigung", "Darf gebohrt werden?",
         [("bohren", "Ja, schrauben ist in Ordnung"), ("klemmen", "Nein, bitte klemmen")])],
    "montage.kueche_abbau": [
        ("ka_laenge", "Wie viele Meter Küche sind es?", None),
        ("ka_ziel", "Was soll mit der Küche passieren?", _am("entsorgen", "bleibt", "weiter")),
        ("ka_geraete", "Wie viele alte Elektrogeräte sollen mit?", None)],
    "montage.bilder_spiegel": [
        ("bs_anzahl", "Wie viele Stücke sollen aufgehängt werden?", None),
        ("bs_art", "Was soll aufgehängt werden?", _am("bild", "schwer", "spiegelschrank")),
        ("bs_wand", _AM_WALL, _am("massiv", "hohlwand", "fliesen"))],
    "montage.gartenbausatz": [
        ("gb_art", _AM_BUILD, _am("pavillon", "gewaechshaus", "gartenhaus")),
        ("gb_gross", "Ist es größer als 6 m²?", None),
        ("gb_anker", "Soll es im Boden verankert werden?", None)],
    "montage.badmoebel": [
        ("bm_zustand", "Sind die Möbel schon zusammengebaut?", _am("montiert", "bausatz")),
        ("bm_schraenke", "Wie viele weitere Schränke?", None),
        ("bm_alt", "Muss ein alter Waschtisch weg?", None)],
    "montage.hausgeraet": [
        ("hg_geraet", "Welches Gerät soll angeschlossen werden?",
         _am("waschmaschine", "trockner", "geschirrspueler", "kuehlschrank")),
        ("hg_altgeraet", "Soll das alte Gerät mitgenommen werden?", None)],
    "montage.tuer_reparatur": [
        ("ir_anzahl", "Wie viele Türen sind es?", None),
        ("ir_art", "Was ist zu tun?", _am("einstellen", "kuerzen", "schloss", "ausbessern"))],
    "montage.garten_klein": [
        ("gk_anzahl", "Wie viele Stücke?", None),
        ("gk_art", _AM_BUILD, _am("moebel", "grill", "trampolin", "spielturm"))],
    "montage.balkonkraftwerk": [
        ("bk_ort", "Wo soll die Anlage hin?", _am("balkon", "flach", "fassade", "ziegeldach")),
        ("bk_halterung", "Soll die Halterung mitgebracht werden?", None),
        ("bk_miete", "Wem gehört die Wohnung?", _am("eigen", "miete"))],
    # The older jobs of the trade had no lead form.
    "montage.stunde": [
        ("stunden", "Wie viele Stunden ungefähr?", None),
        ("buehne", "Ist die Stelle höher als 3 Meter?", None)],
    "montage.moebel": [
        ("anzahl", "Wie viele Möbelstücke?", None),
        ("groesse", "Wie groß sind sie?", _am("klein", "mittel", "gross"))],
    "montage.regal": [
        ("anzahl", "Wie viele Regale oder Schränke?", None),
        ("traglast", "Was kommt hinein?", _am("leicht", "mittel", "schwer")),
        ("wand", _AM_WALL, _am("ziegel", "hohlwand", "porenbeton"))],
    "montage.tv_wandhalterung": [
        ("halterung", "Welche Halterung ist es?", _am("fix", "neigbar", "schwenkarm")),
        ("kabel", "Wohin mit den Kabeln?", _am("sichtbar", "kanal", "unterputz")),
        ("wand", _AM_WALL, _am("ziegel", "hohlwand", "porenbeton"))],
    "montage.innentuer": [
        ("anzahl", "Wie viele Türen sind es?", None),
        ("it_alttuer", "Muss die alte Tür ausgebaut werden?", None),
        ("zarge", "Kommt auch ein neuer Türrahmen?", _am("bestand", "neu_holz", "neu_stahl"))],
    "montage.markise": [
        ("breite", "Wie breit ist die Markise?", _am("bis_300", "bis_500", "ueber_500")),
        ("befestigung", "Woran wird sie befestigt?", _am("massiv", "wdvs", "sparren")),
        ("motor", "Hat die Markise einen Motor?", None)],
    "montage.kueche": [
        ("laenge", "Wie viele Meter Küche sind es?", None),
        ("lieferzustand", "Wie kommen die Schränke?", _am("bausatz", "montiert")),
        ("altkueche", "Muss eine alte Küche weg?", None)],
    "montage.fliegengitter": [
        ("anzahl", "Wie viele Fenster oder Türen?", None),
        ("bauart", "Welche Art von Gitter?", _am("spannrahmen", "drehrahmen", "plissee")),
        ("fg_mitliefern", "Soll das Gitter mitgebracht werden?", None)],
    "montage.rollladen": [
        ("anzahl", "Wie viele Rollläden?", None),
        ("fehler", "Was ist kaputt?", _am("gurt", "wickler", "welle", "panzer", "motor"))],
    "montage.schliesszylinder": [
        ("anzahl", "Wie viele Zylinder sollen getauscht werden?", None),
        ("art", "Welchen Zylinder brauchen Sie?",
         _am("standard", "sicherheit", "knauf", "schliessanlage"))],
    "schluessel.tueroeffnung": [
        ("schloss", "Ist die Tür zugefallen oder abgesperrt?",
         _am("zugefallen", "abgesperrt", "sicherheitsschloss")),
        ("zeit", "Wann soll jemand kommen?", _am("regulaer", "abend", "nacht_sonntag"))],
}
assert not set(_AUDIT_MONTAGE_BUYER) & set(BUYER_QUESTIONS)
BUYER_QUESTIONS.update(_AUDIT_MONTAGE_BUYER)
# The floor is the job's own question now.
BUYER_QUESTIONS["umzug.entruempelung"] = [
    row if row[0] != "access" else
    ("ue_stock", "In welchem Stock sind die Räume?", _am("eg_lift", "1", "2", "ab_3"))
    for row in BUYER_QUESTIONS["umzug.entruempelung"]]
# Four questions are the limit; the distance moves the price more than the
# Halteverbotszone, which stays in the firm's own form.
BUYER_QUESTIONS["umzug.wohnung"] = [
    ("wm_km", _AM_KM, None) if row[0] == "halteverbot" else row
    for row in BUYER_QUESTIONS["umzug.wohnung"]]
_AM_PIECES = "Die Möbelstücke, um die es geht"
_AM_STAIRS = "Treppenhaus und Hauseingang"
_AM_PLACE = "Die Stelle, an der montiert wird"
_AM_PACKET = "Den Karton mit dem Namen des Produkts"
PHOTO_REQUESTS.update({
    "umzug.team_stunde": ["Die vollsten Räume, je ein Foto", _AM_STAIRS],
    "umzug.einzeltransport": [_AM_PIECES, _AM_STAIRS],
    "umzug.buero": [P_ROOMS, _AM_STAIRS],
    "umzug.kueche": [_AH_KITCHEN, "Die neue Küche, leer"],
    "umzug.einpackservice": [P_ROOMS],
    "umzug.moebellift": ["Die Hauswand mit dem Fenster oder Balkon", "Den Platz vor dem Haus"],
    "umzug.halteverbot": ["Die Straße vor dem Haus"],
    "umzug.moebel_ab_aufbau": [_AM_PIECES],
    "montage.plissee_rollo": [_AH_WINDOW],
    "montage.kueche_abbau": [_AH_KITCHEN],
    "montage.bilder_spiegel": ["Die Wand und die Stücke"],
    "montage.gartenbausatz": ["Den Platz im Garten", _AM_PACKET],
    "montage.badmoebel": [P_BATH, "Die Anschlüsse unter dem Waschbecken"],
    "montage.hausgeraet": ["Den Platz und die Anschlüsse", P_PLATE],
    "montage.tuer_reparatur": ["Die ganze Tür mit dem Rahmen", _AH_DAMAGE],
    "montage.garten_klein": [_AM_PACKET],
    "montage.balkonkraftwerk": ["Den Platz für die Module", "Die Steckdose"],
})
for _k, _row in {
    "montage.moebel": [_AM_PACKET], "montage.regal": [_AM_PLACE],
    "montage.tv_wandhalterung": [_AM_PLACE], "montage.innentuer": ["Die ganze Tür mit dem Rahmen"],
    "montage.markise": ["Die Hauswand, ganz im Bild"], "montage.kueche": [P_ROOM],
    "montage.fliegengitter": [_AH_WINDOW], "montage.rollladen": [_AH_WINDOW, _AH_DAMAGE],
    "montage.schliesszylinder": ["Das Schloss von beiden Seiten"],
    "montage.stunde": ["Die Stelle, an der gearbeitet wird"],
    "schluessel.tueroeffnung": ["Das Türschloss von außen"],
}.items():
    PHOTO_REQUESTS.setdefault(_k, _row)
# ── end Montage audit ──

# ── Fliesen/Boden audit (1 January 2027): the words stand with the jobs ──
import audit_fliesenboden as _audit_fliesenboden  # noqa: E402
for _table, _new in ((ALIASES, _audit_fliesenboden.ALIASES), (LABELS, _audit_fliesenboden.LABELS),
                     (BUYER_QUESTIONS, _audit_fliesenboden.BUYER_QUESTIONS),
                     (PHOTO_REQUESTS, _audit_fliesenboden.PHOTO_REQUESTS)):
    assert not set(_table) & set(_new), sorted(map(str, set(_table) & set(_new)))
    _table.update(_new)
for _k, _c, _w in (("boden.ausgleich", "DE", "Boden nivellieren"),
                   ("fliesen.entfernen_dickbett", "DE", "Fliesen mit Mörtelbett entfernen"),
                   ("fliesen.verlegen_wand", "AT", "Bad verfliesen"),
                   ("fliesen.treppe", "AT", "Stiege verfliesen"),
                   ("boden.treppe_renovieren", "AT", "Holzstiege renovieren")):
    _row = ALIASES.setdefault(_k, {})
    _row[_c] = [*(_row.get(_c) or []), *(w for w in [_w] if w not in (_row.get(_c) or []))]
# "Outdoors" left the indoor floor job; the bathroom wall is asked for its
# sealing, which moves the price more than who buys the tiles.
BUYER_QUESTIONS["fliesen.verlegen_boden"] = [
    (k, l, [o for o in opts if o[0] != "aussen"] if k == "raum" else opts)
    for k, l, opts in BUYER_QUESTIONS["fliesen.verlegen_boden"]]
BUYER_QUESTIONS["fliesen.verlegen_wand"].insert(
    2, ("abdichtung_m2", "Wie viel davon wird nass, bei Dusche oder Wanne (m²)?", None))
# ── end Fliesen/Boden audit ──

# ── Service audit: Reinigung, KFZ, Fahrrad, Gutachter (audit_service.py) ──
import audit_service as _audit_service  # noqa: E402
for _table, _new in ((ALIASES, _audit_service.ALIASES), (LABELS, _audit_service.LABELS),
                     (BUYER_QUESTIONS, _audit_service.BUYER_QUESTIONS),
                     (PHOTO_REQUESTS, _audit_service.PHOTO_REQUESTS)):
    assert not set(_table) & set(_new), sorted(map(str, set(_table) & set(_new)))
    _table.update(_new)
# ── end Service audit ──

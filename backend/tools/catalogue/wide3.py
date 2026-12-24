from schema import JobType as J, Operation as Op, Question as Q

# ── Guided forms for Reinigung and Montage ──────────────────────────────
#
# Both trades are offered in the picker and neither had a single question
# between them: twenty templates whose whole form was the quantity plus the two
# shared questions the survey appends. A pro quoting a kitchen fit, a lockout,
# an infestation and a carpet clean answered the same three things every time,
# and the number came back the same shape every time.
#
# The questions below are the ones a tradesperson asks on the phone before
# naming a price, and every one of them is priced in `pricing.py` — a question
# that changes nothing is a tap that teaches the pro to stop reading the form.
#
# Where a question repeats across templates it is a constant here, so the
# wording cannot drift between two screens that mean the same thing.

Q_WANDAUFBAU = Q("wand", "Wandaufbau", "choice", affects="variant",
                 options=[("ziegel", "Ziegel oder Beton"),
                          ("hohlwand", "Gipskarton oder Hohlwand"),
                          ("porenbeton", "Porenbeton oder Altbauputz")],
                 default="ziegel",
                 note_if={"hohlwand": "untergrund_tragfaehig",
                          "porenbeton": "untergrund_tragfaehig"},
                 help_de="Entscheidet über Dübel und Bohrzeit — Beton ist die teure Antwort.")
Q_SONDERMASS = Q("mass", "Maße", "choice", affects="variant",
                 options=[("standard", "Standardmaß ab Lager"),
                          ("sondermass", "Sondermaß, muss angepasst werden")],
                 default="standard", note_if={"sondermass": "aufmass_vor_fertigung"})

REINIGUNG_FORMS = {
    "reinigung.grundreinigung": [
        Q("flaeche", "Wohnfläche", "number", unit="m2", affects="qty", default=95),
        Q("umfang", "Umfang", "choice", affects="variant",
          options=[("standard", "Böden, Bad, Küche, Staubflächen"),
                   ("mit_fenster", "Zusätzlich Fenster innen"),
                   ("komplett", "Zusätzlich Schränke innen und Fenster")],
          default="standard"),
        Q("kueche_fett", "Küche stark verfettet", "bool", affects="variant",
          default=False),
        Q("bad_kalk", "Starke Kalk- oder Urinsteinablagerungen", "bool",
          affects="variant", default=False),
    ],
    "reinigung.fenster": [
        Q("anzahl", "Anzahl Fensterflügel", "number", unit="Stk", affects="qty",
          default=18),
        Q("art", "Fensterart", "choice", affects="variant",
          options=[("standard", "Standardfenster"),
                   ("sprossen", "Sprossenfenster"),
                   ("dachfenster", "Dachfenster"),
                   ("grossflaeche", "Großflächiges Glaselement")],
          default="standard"),
        Q("rahmen", "Rahmen und Falz mitreinigen", "bool", affects="variant",
          default=True),
        Q("bauschluss", "Nach Bauarbeiten (Zement- und Farbreste)", "bool",
          affects="variant", default=False),
    ],
    "reinigung.hausbetreuung": [
        Q("geschosse", "Geschosse", "choice", affects="variant",
          options=[("bis_3", "Bis 3"), ("bis_6", "4 bis 6"), ("ueber_6", "Mehr als 6")],
          default="bis_3"),
        Q("leistungen", "Umfang je Besuch", "choice", affects="variant",
          options=[("kehren", "Kehren und Wischen"),
                   ("komplett", "Zusätzlich Glas, Geländer, Müllraum"),
                   ("aussen", "Zusätzlich Außenflächen und Müllplatz")],
          default="kehren"),
    ],
    "reinigung.schaedlinge": [
        Q("schaedling", "Schädling", "choice", affects="variant",
          options=[("ameisen", "Ameisen"), ("schaben", "Schaben"),
                   ("nager", "Ratten oder Mäuse"), ("wespen", "Wespen oder Hornissen"),
                   ("bettwanzen", "Bettwanzen")],
          default="schaben", note_if={"bettwanzen": "raeumung_waehrend"}),
        Q("befall", "Ausmaß", "choice", affects="variant",
          options=[("ein_raum", "Ein Raum"), ("wohnung", "Ganze Wohnung"),
                   ("gebaeude", "Mehrere Einheiten oder Gebäude")],
          default="wohnung"),
    ],
    "reinigung.bauendreinigung": [
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=150),
        Q("bauphase", "Bauphase", "choice", affects="variant",
          options=[("grob", "Grobreinigung, noch Rohbau"),
                   ("endreinigung", "Bauendreinigung vor Übergabe"),
                   ("feinreinigung", "Feinreinigung, bezugsfertig")],
          default="endreinigung"),
        Q("estrich_zement", "Zement- oder Mörtelreste auf dem Boden", "bool",
          affects="variant", default=True),
        Q("fenster_mit", "Fenster und Rahmen enthalten", "bool", affects="variant",
          default=True),
    ],
    "reinigung.graffiti": [
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=11),
        Q("untergrund", "Untergrund", "choice", affects="variant",
          options=[("glatt", "Glatter Lack, Glas oder Metall"),
                   ("putz", "Putz oder Beton"),
                   ("klinker", "Klinker oder Naturstein"),
                   ("holz", "Holz")],
          default="putz",
          help_de="Poröser Untergrund saugt die Farbe auf — das ist der Preisunterschied."),
        Q("schutz", "Schutzbeschichtung vorhanden", "choice", affects="variant",
          options=[("ja", "Ja"), ("nein", "Nein"), ("unbekannt", "Unbekannt")],
          default="nein"),
        Q("alter", "Alter", "choice", affects="variant",
          options=[("frisch", "Wenige Tage"), ("alt", "Älter als ein Monat")],
          default="alt"),
    ],
    "reinigung.polster": [
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=27),
        Q("objekt", "Objekt", "choice", affects="variant",
          options=[("teppich", "Teppich oder Teppichboden"),
                   ("polstermoebel", "Polstermöbel"),
                   ("matratze", "Matratze"),
                   ("fahrzeug", "Fahrzeugpolster")],
          default="teppich"),
        Q("flecken", "Flecken", "choice", affects="variant",
          options=[("keine", "Keine besonderen"), ("vereinzelt", "Vereinzelt"),
                   ("stark", "Stark, Tierhaare oder Urin")],
          default="vereinzelt"),
        Q("impraegnierung", "Imprägnierung gewünscht", "bool", affects="variant",
          default=False),
    ],
    "reinigung.tiefgarage": [
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=850),
        Q("verfahren", "Verfahren", "choice", affects="variant",
          options=[("kehren", "Maschinell kehren"),
                   ("nass", "Nass reinigen mit Aufsitzmaschine"),
                   ("hochdruck", "Hochdruck mit Schmutzwasseraufnahme")],
          default="kehren"),
        Q("oel", "Ölflecken vorhanden", "bool", affects="variant", default=True),
        Q("belegung", "Stellplätze", "choice", affects="variant",
          options=[("leer", "Frei geräumt"), ("teilweise", "Teilweise belegt"),
                   ("belegt", "Voll belegt, in Etappen")],
          default="teilweise",
          help_de="Um parkende Autos herum zu arbeiten kostet mehr als die Fläche selbst."),
    ],
    "reinigung.unterhalt_buero": [
        Q("flaeche", "Bürofläche", "number", unit="m2", affects="qty", default=240),
        Q("frequenz", "Häufigkeit", "choice", affects="variant",
          options=[("taeglich", "Täglich"), ("dreimal", "3x pro Woche"),
                   ("woechentlich", "Wöchentlich")],
          default="dreimal"),
        Q("sanitaer_umfang", "Sanitäranlagen", "choice", affects="variant",
          options=[("keine", "Nicht enthalten"), ("eine", "Eine Anlage"),
                   ("mehrere", "Mehrere Anlagen")],
          default="eine"),
        Q("zeitfenster", "Zeitfenster", "choice", affects="variant",
          options=[("tagsueber", "Während der Bürozeit"),
                   ("rand", "Früh oder abends"), ("nacht", "Nachts")],
          default="rand"),
    ],
}

MONTAGE_FORMS = {
    "montage.stunde": [
        Q("stunden", "Geschätzte Stunden", "number", unit="h", affects="qty",
          default=4),
        # mon-11: "Art der Arbeit" priced nothing and printed nothing, and
        # "Gerüst oder Hebebühne" put +30-60 % on every Regie hour while its
        # note said the Bühne was not included. A Regie hour is billed as
        # worked, so the question is now what it always was on the quote: a
        # term (nur Hinweis), that the platform is not in the price.
        Q("buehne", "Arbeitsbühne oder Gerüst nötig", "bool", affects="note",
          default=False, note_if={True: "arbeitsbuehne"}),
    ],
    "montage.kueche": [
        Q("laenge", "Küchenzeile gesamt", "number", unit="lfm", affects="qty",
          default=5.5),
        Q("form", "Form", "choice", affects="variant",
          options=[("zeile", "Einzeilig"), ("winkel", "L-Form"),
                   ("u_form", "U-Form"), ("insel", "Mit Kochinsel")],
          default="zeile"),
        Q("geraete", "Elektrogeräte", "choice", affects="variant",
          options=[("keine", "Keine"), ("standard", "Standardgeräte einbauen"),
                   ("voll", "Inkl. Kochfeld, Dunstabzug, Geschirrspüler")],
          default="standard",
          # mon-12: who connects a 400 V cooker, not an E-Befund.
          note_if={"standard": "herd_elektrofachkraft",
                   "voll": "herd_elektrofachkraft"}),
        Q("arbeitsplatte", "Arbeitsplatte", "choice", affects="variant",
          options=[("laminat", "Laminat, werkseitig zugeschnitten"),
                   ("holz", "Massivholz, vor Ort anpassen"),
                   ("stein", "Naturstein oder Keramik, bauseits aufgemessen")],
          default="laminat"),
        # mon-12: "Ja" brings in the tear-out with its Sperrmüll (`adds`
        # the `abbau` operation) instead of +35-70 % on the fitting hours
        # and no disposal.
        Q("altkueche", "Alte Küche muss zuerst raus", "bool", affects="variant",
          default=False, note_if={True: "abtransport"}, adds={True: ["abbau"]}),
        # IKEA AT prices the fit per METOD carcass because assembly time
        # follows the carcasses; a kitchen delivered assembled skips it.
        Q("lieferzustand", "Schränke kommen", "choice", affects="variant",
          options=[("bausatz", "Als Bausatz, müssen aufgebaut werden"),
                   ("montiert", "Fertig montiert")],
          default="bausatz"),
    ],
    "montage.fliegengitter": [
        Q("anzahl", "Anzahl", "number", unit="Stk", affects="qty", default=3),
        Q("bauart", "Bauart", "choice", affects="variant",
          options=[("spannrahmen", "Spannrahmen im Fensterfalz"),
                   ("drehrahmen", "Drehrahmen für Türen"),
                   ("plissee", "Plissee oder Rollo")],
          default="spannrahmen"),
        Q_SONDERMASS,
    ],
    "montage.innentuer": [
        Q("anzahl", "Anzahl Türen", "number", unit="Stk", affects="qty", default=2),
        Q("zarge", "Zarge", "choice", affects="variant",
          options=[("bestand", "Bestandszarge bleibt, nur Türblatt"),
                   ("neu_holz", "Neue Holzzarge"),
                   ("neu_stahl", "Stahlzarge, einputzen")],
          default="neu_holz"),
        Q_SONDERMASS,
        Q("beschlag", "Neue Beschläge und Drücker", "bool", affects="variant",
          default=True),
    ],
    "montage.markise": [
        Q("bauart", "Bauart", "choice", affects="variant",
          options=[("gelenkarm", "Gelenkarmmarkise"),
                   ("kassette", "Kassettenmarkise"),
                   ("senkrecht", "Senkrecht- oder Fallarmmarkise")],
          default="gelenkarm"),
        Q("breite", "Breite", "choice", affects="variant",
          options=[("bis_300", "Bis 3 m"), ("bis_500", "3 bis 5 m"),
                   ("ueber_500", "Über 5 m")],
          default="bis_500"),
        Q("befestigung", "Befestigungsgrund", "choice", affects="variant",
          options=[("massiv", "Massivwand"),
                   ("wdvs", "Wand mit Wärmedämmung"),
                   ("sparren", "Dachsparren oder Balkonplatte")],
          default="massiv", note_if={"wdvs": "untergrund_tragfaehig"}),
        Q("motor", "Mit Motor und Funk", "bool", affects="variant", default=True,
          note_if={True: "elektro_festanschluss"}),
    ],
    "montage.moebel": [
        Q("anzahl", "Anzahl Möbelstücke", "number", unit="Stk", affects="qty",
          default=2),
        Q("groesse", "Größe", "choice", affects="variant",
          options=[("klein", "Kommode, Nachttisch, Stuhl"),
                   ("mittel", "Kleiderschrank, 2 bis 3 Türen"),
                   ("gross", "Schrankwand oder Eckschrank")],
          default="mittel"),
        Q("wandbefestigung", "Muss an der Wand gesichert werden", "bool",
          affects="variant", default=True),
    ],
    "montage.regal": [
        Q("anzahl", "Anzahl", "number", unit="Stk", affects="qty", default=3),
        Q_WANDAUFBAU,
        Q("traglast", "Belastung", "choice", affects="variant",
          options=[("leicht", "Dekoration"), ("mittel", "Bücher oder Geschirr"),
                   ("schwer", "Hängeschrank oder schwere Last")],
          default="mittel"),
    ],
    "montage.rollladen": [
        Q("anzahl", "Anzahl Rollläden", "number", unit="Stk", affects="qty", default=1),
        Q("fehler", "Was ist defekt", "choice", affects="variant",
          options=[("gurt", "Gurt gerissen"), ("wickler", "Gurtwickler defekt"),
                   ("welle", "Welle oder Lager"), ("panzer", "Panzer beschädigt"),
                   ("motor", "Motor defekt")],
          default="gurt"),
        Q("zugang_kasten", "Rollladenkasten", "choice", affects="variant",
          options=[("innen", "Von innen zugänglich"), ("aussen", "Nur von außen"),
                   ("zugeputzt", "Zugeputzt oder verbaut")],
          default="innen", note_if={"zugeputzt": "oeffnung_wand"},
          help_de="Ein zugeputzter Kasten ist der Unterschied zwischen 30 Minuten und einem halben Tag."),
    ],
    "montage.schliesszylinder": [
        Q("anzahl", "Anzahl Zylinder", "number", unit="Stk", affects="qty", default=1),
        Q("art", "Ausführung", "choice", affects="variant",
          options=[("standard", "Standardzylinder"),
                   ("sicherheit", "Sicherheitszylinder mit Karte"),
                   ("knauf", "Knaufzylinder"),
                   ("schliessanlage", "Teil einer Schließanlage")],
          default="standard"),
        Q("mass_bekannt", "Maß des alten Zylinders bekannt", "bool", affects="variant",
          default=False),
    ],
    "montage.tv_wandhalterung": [
        Q("anzahl", "Anzahl", "number", unit="Stk", affects="qty", default=1),
        Q_WANDAUFBAU,
        Q("halterung", "Halterung", "choice", affects="variant",
          options=[("fix", "Starr"), ("neigbar", "Neigbar"),
                   ("schwenkarm", "Schwenkarm")],
          default="neigbar"),
        Q("kabel", "Kabelführung", "choice", affects="variant",
          options=[("sichtbar", "Sichtbar"), ("kanal", "Im Kabelkanal"),
                   ("unterputz", "Unterputz, Wand aufstemmen")],
          default="sichtbar", note_if={"unterputz": "oeffnung_wand"}),
    ],
    "schluessel.tueroeffnung": [
        Q("schloss", "Zustand des Schlosses", "choice", affects="variant",
          options=[("zugefallen", "Nur zugefallen"),
                   ("abgesperrt", "Abgesperrt"),
                   ("sicherheitsschloss", "Sicherheitsschloss oder Mehrfachverriegelung")],
          default="zugefallen",
          help_de="Zugefallen ist eine Minutensache. Abgesperrt ist eine andere Arbeit."),
        # The time of day is a surcharge on the whole opening, as AK Wien
        # surveys it (pricing.py), not the Notdienst hourly rate: the job is
        # not `emergency_capable` and prints no `nacht_zuschlag` note.
        Q("zeit", "Einsatzzeit", "choice", affects="variant",
          options=[("regulaer", "Werktag 7-17 Uhr"),
                   ("abend", "Abend oder Samstag"),
                   ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
          default="regulaer"),
        Q("beschaedigung", "Öffnung ohne Beschädigung erforderlich", "bool",
          affects="variant", default=True),
    ],
}

# ══ Heizung (174) ═════════════════════════════════════════════════════
HEIZUNG = [
    J(key="heizung.heizkoerper", messy=False, trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Heizkörper tauschen", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 8),
      market_band_at=(320, 750), market_band_de=(340, 800), band_basis="total",
      confidence="medium", note_keys=["anlage_entleeren", "hydraulischer_abgleich",
                                      "altgeraet_entsorgung"],
      operations=[
          Op("demontage", "Altheizkörper demontieren", "Stk", (0.6, 1.1),
             debris_kg_per_unit=(25, 55)),
          Op("koerper", "Heizkörper und Ventile", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(140, 340)),
          Op("montage", "Montieren und anschließen", "Stk", (1.1, 2.0)),
          Op("befuellen", "Befüllen und entlüften", "Stk", (0.3, 0.6)),
      ]),
    J(key="heizung.fussbodenheizung", trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Fußbodenheizung verlegen (Nass)",
      unit="m2", setup_hours=(2.0, 4.0), typical_size=(40, 150),
      market_band_at=(55, 110), market_band_de=(58, 115), confidence="medium",
      note_keys=["estrich_folgt", "aufbauhoehe"],
      operations=[
          Op("daemmung", "Systemplatte verlegen", "m2", (0.08, 0.15),
             material_per_unit=(11, 20)),
          Op("rohr", "Heizrohr verlegen", "m2", (0.10, 0.18),
             material_per_unit=(6, 12), waste_factor=0.05),
          Op("verteiler", "Verteiler anschließen und abdrücken", "m2", (0.05, 0.10),
             material_per_unit=(6, 14)),
      ]),
    J(key="heizung.waermepumpe", trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Luft-Wasser-Wärmepumpe einbauen",
      unit="Stk", setup_hours=(2.0, 4.0), typical_size=(1, 1),
      market_band_at=(14000, 30000), market_band_de=(15000, 32000),
      band_basis="total", confidence="low",
      note_keys=["foerderung", "schallschutz", "stromanschluss_bauseits",
                 "heizlastberechnung"],
      operations=[
          Op("demontage", "Altanlage demontieren", "Stk", (3.0, 6.0),
             debris_kg_per_unit=(80, 200)),
          Op("geraet", "Wärmepumpe inkl. Speicher", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(9000, 18000)),
          Op("montage", "Aufstellung, Hydraulik, Elektro", "Stk", (24, 45)),
          Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (3.0, 6.0)),
      ]),
    J(key="heizung.kaminofen", trade="heizung", group="Heizung", segment="Kaminbau",
      label_de="Kaminofen anschließen", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 1),
      market_band_at=(450, 1400), market_band_de=(480, 1500), band_basis="total",
      confidence="low", note_keys=["rauchfangkehrer", "brandschutz_abstand"],
      operations=[
          Op("anschluss", "Rauchrohr und Anschluss herstellen", "Stk", (2.5, 5.0),
             material_per_unit=(120, 340)),
          Op("bodenplatte", "Bodenplatte / Funkenschutz", "Stk", (0.5, 1.0),
             material_per_unit=(80, 220), tier_min="standard"),
      ]),
]

# ══ Umzug & Transport (154) ═══════════════════════════════════════════
UMZUG = [
    J(key="umzug.wohnung", trade="umzug", group="Umzug & Transport",
      segment="Umzugsunternehmen", label_de="Wohnungsumzug", unit="m3",
      setup_hours=(1.0, 2.0), typical_size=(20, 60),
      market_band_at=(28, 60), market_band_de=(30, 65), confidence="medium",
      note_keys=["halteverbot", "kein_lift", "versicherung"],
      operations=[
          Op("verpacken", "Verpacken und sichern", "m3", (0.25, 0.50),
             material_per_unit=(2.50, 6.00)),
          Op("tragen", "Aus- und Einladen", "m3", (0.28, 0.52)),
          Op("transport", "Transport", "m3", (0.10, 0.20),
             material_per_unit=(3.00, 7.00)),
      ]),
    J(key="umzug.entruempelung", trade="umzug", group="Umzug & Transport",
      segment="Transportunternehmen", label_de="Entrümpelung", unit="m3",
      setup_hours=(1.0, 2.0), typical_size=(10, 50),
      market_band_at=(40, 95), market_band_de=(42, 100), confidence="medium",
      note_keys=["abtransport", "wertgegenstaende"],
      operations=[
          Op("raeumen", "Räumen und tragen", "m3", (0.45, 0.85),
             debris_kg_per_unit=(120, 220), debris_type="sperrmuell"),
          Op("entsorgung", "Entsorgung", "m3", (0.0, 0.0), kind="disposal"),
      ]),
]

# ══ Reinigung (45) ════════════════════════════════════════════════════
REINIGUNG = [
    J(key="reinigung.grundreinigung", messy=False, trade="reinigung", group="Reinigung",
      segment="Gebäudereiniger", label_de="Grundreinigung Wohnung", unit="m2",
      setup_hours=(0.5, 1.0), typical_size=(50, 140),
      market_band_at=(4, 12), market_band_de=(4, 13), confidence="medium",
      note_keys=["schluessel_uebergabe"],
      operations=[
          Op("reinigung", "Grundreinigung aller Flächen", "m2", (0.06, 0.13),
             material_per_unit=(0.20, 0.50)),
      ]),
    J(key="reinigung.fenster", messy=False, trade="reinigung", group="Reinigung",
      segment="Gebäudereiniger", label_de="Fensterreinigung", unit="Stk",
      setup_hours=(0.3, 0.7), typical_size=(8, 30),
      market_band_at=(6, 18), market_band_de=(6, 20), confidence="medium",
      note_keys=["erreichbarkeit"],
      operations=[Op("fenster", "Fenster beidseitig reinigen", "Stk", (0.10, 0.25),
                     material_per_unit=(0.20, 0.60))]),
    J(key="reinigung.hausbetreuung", messy=False, trade="reinigung", group="Reinigung",
      segment="Hausmeisterservice", label_de="Hausbetreuung (Stiegenhaus, pro Besuch)",
      unit="Stk", setup_hours=(0.2, 0.4), typical_size=(1, 1),
      market_band_at=(45, 130), market_band_de=(48, 140), band_basis="total",
      confidence="medium", note_keys=["schluessel_uebergabe"],
      operations=[Op("reinigung", "Stiegenhaus reinigen", "Stk", (1.0, 2.5),
                     material_per_unit=(3, 8))]),
    J(key="reinigung.schaedlinge", messy=False, trade="reinigung", group="Reinigung",
      segment="Schädlingsbekämpfung", label_de="Schädlingsbekämpfung (Erstbehandlung)",
      unit="Stk", setup_hours=(0.4, 0.8), typical_size=(1, 1),
      market_band_at=(180, 480), market_band_de=(190, 500), band_basis="total",
      confidence="low", note_keys=["nachkontrolle", "raeumung_waehrend"],
      operations=[
          Op("befund", "Befund und Ortung", "Stk", (0.5, 1.2)),
          Op("behandlung", "Behandlung", "Stk", (1.0, 2.5),
             material_per_unit=(45, 140)),
      ]),
    J(key="reinigung.bauendreinigung", trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Bauendreinigung nach Umbau", unit="m2",
      setup_hours=(0.4, 0.8), typical_size=(50, 250),
      market_band_at=(5, 13), market_band_de=(5, 14),
      confidence="medium", note_keys=[],
      operations=[
          Op("grob", "Grobreinigung und Bauschutt aufnehmen", "m2", (0.05, 0.1),
             debris_kg_per_unit=(0.8, 2.5), debris_type="bauschutt"),
          Op("fein", "Feinreinigung Flächen und Glas", "m2", (0.06, 0.12),
             material_per_unit=(0.3, 0.7)),
      ]),
    J(key="reinigung.graffiti", trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Graffiti entfernen", unit="m2",
      setup_hours=(0.4, 0.8), typical_size=(2, 20),
      market_band_at=(28, 80), market_band_de=(30, 85),
      confidence="low", note_keys=[],
      operations=[
          Op("entfernung", "Lösemittel und Hochdruck", "m2", (0.25, 0.7),
             material_per_unit=(4, 12)),
      ]),
    J(key="reinigung.polster", messy=False, trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Teppich- und Polsterreinigung", unit="m2",
      setup_hours=(0.3, 0.5), typical_size=(8, 45),
      market_band_at=(7, 18), market_band_de=(8, 19),
      confidence="medium", note_keys=[],
      operations=[
          Op("spruehex", "Sprühextraktion", "m2", (0.1, 0.22),
             material_per_unit=(0.6, 1.5)),
      ]),
    J(key="reinigung.tiefgarage", messy=False, trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Tiefgaragen- und Parkflächenreinigung",
      unit="m2", setup_hours=(0.5, 1), typical_size=(200, 1500),
      market_band_at=(1.4, 4), market_band_de=(1.5, 4.2),
      confidence="low", note_keys=[],
      operations=[
          Op("kehren", "Maschinell kehren und waschen", "m2", (0.022, 0.05),
             material_per_unit=(0.05, 0.14)),
      ]),
    J(key="reinigung.unterhalt_buero", messy=False, trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Unterhaltsreinigung Büro (pro Einsatz)",
      # svc-02. The band was the market's price per m2 per MONTH (1.50-3.50
      # EUR netto, meister-job.de 02.09.2026) used as a price per VISIT, and
      # the hours (14-33 m2/h) were fitted to it: 240 m2 three times a week
      # came to ~6,800 EUR a month. ÖNORM D 2050:2017 Tabelle 1 gives
      # Büros 180 m2/h (Vollreinigung) and 250 m2/h (Teilreinigung),
      # Nassräume 60 m2/h, so 0.004-0.0065 h/m2 for a mixed office. The band
      # is per visit at the default frequency (3x a week, 13 visits a month):
      # 1.50-3.50 / 13 = 0.12-0.27 EUR/m2, widened a little for the setup
      # share on small offices.
      # Setup is the cleaner's arrival and cart, not a craftsman's site setup.
      unit="m2", setup_hours=(0.15, 0.3), typical_size=(80, 400),
      market_band_at=(0.12, 0.30), market_band_de=(0.12, 0.32),
      confidence="medium", note_keys=["unterhalt_monatlich"],
      operations=[
          Op("reinigung", "Böden, Sanitär, Papierkorb", "m2", (0.004, 0.0065),
             material_per_unit=(0.01, 0.03)),
      ]),
]

# ══ Polsterarbeiten (38) ══════════════════════════════════════════════
POLSTER = [
    J(key="polster.sofa", trade="polster", group="Polsterarbeiten",
      segment="Polsterei", label_de="Sofa neu beziehen (3-Sitzer)", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 1),
      market_band_at=(900, 2400), market_band_de=(950, 2500), band_basis="total",
      confidence="low", note_keys=["transport_werkstatt"],
      # "Beistellung des Bezugsstoffs … möglich; Materialanteil entfällt dann"
      # was printed with no way to say so; the question now removes the
      # fabric line (svc-09).
      guided_form=[
          Q("stoff_bauseits", "Bezugsstoff wird beigestellt", "bool", affects="variant",
            default=False, note_if={False: "stoff_bauseits_moeglich",
                                    True: "stoff_bauseits"})],
      operations=[
          # "Abholung und Rücklieferung in die Werkstatt sind enthalten" was
          # printed over a total with no transport in it (svc-09). Two people
          # and a van, there and back: meister-job.de (02.09.2026) gives about
          # 100 EUR, hausjournal.net 120-180 EUR; 2-3 h at the Polster rate
          # comes to 80-186 EUR.
          Op("transport", "Abholung und Rücklieferung (Werkstatt)", "Stk", (2.0, 3.0),
             kind="travel"),
          Op("demontage", "Altbezug abnehmen", "Stk", (2.0, 4.0)),
          Op("stoff", "Bezugsstoff", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(280, 700), waste_factor=0.12),
          Op("polstern", "Polsterung erneuern und beziehen", "Stk", (10, 20)),
      ]),
]

# ══ Erneuerbare Energien (2) ══════════════════════════════════════════
SOLAR = [
    J(key="solar.pv_dach", trade="solar", group="Erneuerbare Energien",
      segment="Solarteur", label_de="PV-Anlage Schrägdach", unit="kWp",
      # geb-04: 0 % VAT in Germany up to 30 kWp, see `vat_de` in schema.py.
      vat_de="pv_zero",
      setup_hours=(3.0, 6.0), typical_size=(5, 15),
      market_band_at=(1300, 2100), market_band_de=(1250, 2000), confidence="medium",
      note_keys=["netzanmeldung", "statik_dach", "geruest_erforderlich", "foerderung"],
      operations=[
          Op("montage_system", "Unterkonstruktion montieren", "kWp", (2.5, 4.5),
             material_per_unit=(140, 260)),
          Op("module", "Module und Wechselrichter", "kWp", (0.0, 0.0),
             kind="material", material_per_unit=(650, 1050)),
          Op("dc_ac", "DC/AC-Verkabelung", "kWp", (1.5, 3.0),
             material_per_unit=(60, 130)),
          Op("inbetriebnahme", "Inbetriebnahme und Anmeldung", "kWp", (0.8, 1.6)),
      ]),
]

# ══ Montage & Allround (89) ═══════════════════════════════════════════
MONTAGE = [
    J(key="montage.stunde", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Allround-Handwerker (Regiestunde)", unit="h",
      setup_hours=(0.4, 0.8), typical_size=(2, 8),
      # "high" claimed with no source (mon-17); one DE source opened, none AT.
      market_band_at=(45, 80), market_band_de=(45, 85), confidence="medium",
      sources=["clean-invoice.com Möbelmontage (11.02.2026, DE, netto): Monteur "
               "35-55 EUR/h",
               "meister-job Möbelmontage (09/2026, brutto): Monteur 45-75 EUR/h, "
               "Anfahrt 18-90"],
      note_keys=["regie_abrechnung"],
      operations=[Op("arbeit", "Handwerkerleistung nach Aufwand", "h", (1.0, 1.0))]),
    J(key="montage.kueche", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Einbauküche montieren (Möbel und Arbeitsplatte bauseits)",
      unit="lfm", setup_hours=(0.5, 1), typical_size=(3, 8),
      market_band_at=(130, 320), market_band_de=(140, 340),
      confidence="medium",
      sources=["clean-invoice.com Küche montieren (02-03/2026, brutto): freier "
               "Monteur 150-250 EUR/lfm, Küchenstudio 200-350, Abbau und "
               "Entsorgung 120-150 EUR/lfm",
               "IKEA AT Küchenmontage (2026, brutto): 99 EUR je METOD-Korpus"],
      note_keys=["element_bauseits"],
      # mon-12: the carcasses arrive flat-packed by default (1.2-2.0 h/lfm,
      # the review's figure; IKEA charges the fit per carcass), and the old
      # kitchen's tear-out is kueche.demontage's 0.6-1.1 h/lfm with 55-110
      # kg/lfm of Sperrmüll, priced only on "Alte Küche muss zuerst raus" (`adds`).
      # Default about 193 EUR/lfm AT, 196 DE (126-210 net from clean-invoice;
      # IKEA AT about 210-250 net).
      operations=[
          Op("abbau", "Alte Küche abbauen", "lfm", (0.6, 1.1),
             debris_kg_per_unit=(55, 110), debris_type="sperrmuell",
             optional=True),
          Op("aufbau", "Korpusse aus dem Bausatz aufbauen", "lfm", (1.2, 2.0)),
          Op("montage", "Korpusse setzen und ausrichten", "lfm", (0.9, 1.6)),
          Op("anschluss", "Arbeitsplatte und Anschlüsse", "lfm", (0.4, 0.9),
             material_per_unit=(12, 35)),
      ]),
    J(key="montage.fliegengitter", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker", label_de="Fliegengitter montieren",
      unit="Stk", setup_hours=(0.15, 0.3), typical_size=(1, 6),
      # mon-09 is open: the only anchors are from 2021/2022, so the
      # made-to-measure and Drehrahmen prices are not re-set from them, and
      # the job says how far to trust it.
      market_band_at=(55, 170), market_band_de=(60, 180), band_basis="total",
      confidence="low",
      sources=["hausjournal.net Fliegengitter (16.02.2022, veraltet): 250-700 "
               "montiert je Fenster, Spannrahmen 120-250, Drehrahmen Tür 400-700",
               "energiesparhaus.at Forum (06/2021, veraltet): Warema Spannrahmen "
               "280 + 15 Montage"],
      note_keys=[],
      operations=[
          Op("montage", "Rahmen anpassen und einsetzen", "Stk", (0.4, 1),
             material_per_unit=(18, 55)),
      ]),
    J(key="montage.innentuer", trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Innentür montieren (Tür wird beigestellt)", unit="Stk",
      setup_hours=(0.3, 0.5), typical_size=(1, 3), messy=False,
      # mon-15: Einbau 1.0-1.8, Demontage 0.3-0.6, no protection setup;
      # band AT 120-300, DE 125-280 from clean-invoice 02/2026 (brutto):
      # Montage only 120-200 per door, with Demontage and Entsorgung 150-280.
      market_band_at=(120, 300), market_band_de=(125, 280), band_basis="total",
      confidence="medium",
      sources=["clean-invoice.com Tür einbauen (02/2026, brutto): nur Montage "
               "120-200 je Tür, mit Demontage und Entsorgung 150-280",
               "toom Innentür einbauen (2026, brutto): ab 139 je Tür, ab 4 Türen, "
               "ohne Anfahrt und Demontage"],
      note_keys=["element_bauseits", "altbauteil_entsorgung"],
      operations=[
          Op("demontage", "Alte Tür ausbauen", "Stk", (0.3, 0.6),
             debris_kg_per_unit=(18, 35), debris_type="bauschutt"),
          Op("einbau", "Zarge setzen und Blatt einhängen", "Stk", (1.0, 1.8),
             material_per_unit=(25, 70)),
      ]),
    J(key="montage.markise", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Markise montieren (Markise wird beigestellt)",
      unit="Stk", setup_hours=(0.4, 0.7), typical_size=(1, 1),
      market_band_at=(250, 700), market_band_de=(265, 750), band_basis="total",
      confidence="medium",
      sources=["meister-job Markise anbringen (09/2026, brutto): Montage 300-800 "
               "pauschal (252-672 netto); Elektriker-Anschluss ca. 125",
               "toom Gelenkarm-Markise montieren (2026, brutto): ab 349 bis "
               "300x200, ohne Anfahrt und ohne Motor"],
      note_keys=["element_bauseits"],
      # mon-13: an awning is a two-person lift, so at least 2 x 2 h.
      operations=[
          Op("montage", "Bohren, dübeln, ausrichten (zwei Monteure)", "Stk",
             (4.0, 6.0), material_per_unit=(20, 60)),
      ]),
    J(key="montage.moebel", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Möbel montieren (Schrank, Kommode)", unit="Stk",
      setup_hours=(0.2, 0.4), typical_size=(1, 3),
      market_band_at=(70, 220), market_band_de=(75, 240), band_basis="total",
      confidence="medium",
      sources=["clean-invoice.com Möbelmontage (11.02.2026, DE): PAX 2 m 80-150, "
               "Kommode 30-70, Regal 25-60, Wandmontage 30-80; Monteur 35-55 "
               "EUR/h netto",
               "meister-job Möbelmontage (09/2026, brutto): PAX 80-200, Kommode "
               "30-60"],
      note_keys=[],
      # mon-16: hours by size, klein 0.4-0.8, mittel 1.2-2.5, gross 3-5 h
      # (the size answers in pricing.py move the mittel base to the others).
      operations=[Op("aufbau", "Aufbauen und ausrichten", "Stk", (1.2, 2.5))]),
    J(key="montage.regal", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Regal oder Hängeschrank montieren", unit="Stk",
      setup_hours=(0.15, 0.3), typical_size=(1, 5),
      # mon-16: 0.3-0.8 h; the band is clean-invoice's Regal 25-60 and
      # Wandmontage 30-80 (gross), 21-67 net.
      market_band_at=(21, 67), market_band_de=(21, 67), band_basis="total",
      confidence="medium",
      sources=["clean-invoice.com Möbelmontage (11.02.2026, DE): Regal 25-60, "
               "Wandmontage (Hängeschrank, TV) 30-80"],
      note_keys=["leitungsortung"],
      operations=[
          Op("montage", "Ausrichten, bohren, befestigen", "Stk", (0.3, 0.8),
             material_per_unit=(5, 20)),
      ]),
    J(key="montage.rollladen", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Rollladen (Rollbalken) reparieren oder Gurt tauschen", unit="Stk",
      setup_hours=(0.2, 0.4), typical_size=(1, 4),
      # mon-16: a belt swap is 0.5-1.2 h and an 8-20 EUR belt; the band runs
      # from meister-job's belt swap 68 gross to its standard repair 210
      # gross, 57-175 net. The fault answers carry the rest (pricing.py).
      market_band_at=(57, 175), market_band_de=(57, 175), band_basis="total",
      confidence="medium",
      sources=["meister-job Rollladen reparieren (09/2026, MyHammer-Daten, "
               "brutto): Gurt Arbeit 40-80 + Gurt 8-20, Anfahrt 20-30; "
               "Standardreparatur 150-210; Motor 100-160 (bis 200); Panzer PVC "
               "20-50 EUR/m²"],
      note_keys=[],
      operations=[
          Op("reparatur", "Fehler suchen und beheben", "Stk", (0.5, 1.2),
             material_per_unit=(8, 20)),
      ]),
    J(key="montage.schliesszylinder", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker", label_de="Schließzylinder tauschen",
      unit="Stk", setup_hours=(0.15, 0.3), typical_size=(1, 3),
      market_band_at=(75, 210), market_band_de=(80, 220), band_basis="total",
      confidence="medium",
      sources=["ADAC Türschloss wechseln (28.10.2026, brutto): einfacher "
               "Profilzylinder inkl. Einbau 60-120, höhere Sicherheit 130-250, "
               "Arbeit 30-80"],
      note_keys=[],
      operations=[
          Op("tausch", "Zylinder ausmessen und tauschen", "Stk", (0.3, 0.8),
             material_per_unit=(25, 80)),
      ]),
    J(key="montage.tv_wandhalterung", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="TV-Wandhalterung montieren", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      market_band_at=(90, 240), market_band_de=(95, 250), band_basis="total",
      confidence="medium",
      sources=["MediaMarkt AT Lieferung & Montage (2026, brutto): TV Deluxe mit "
               "Wandmontage 179 = 59 Lieferung + 120 Service, ohne Halterung",
               "clean-invoice.com Möbelmontage (11.02.2026, DE): Wandmontage "
               "(Hängeschrank, TV) 30-80"],
      note_keys=["untergrund_tragfaehig", "leitungsortung"],
      operations=[
          Op("montage", "Halterung dübeln und ausrichten", "Stk", (1.0, 2.0),
             material_per_unit=(15, 45)),
      ]),
]

# ══ Gutachter (18) ════════════════════════════════════════════════════
GUTACHTER = [
    J(key="gutachter.bauschaden", trade="gutachter", group="Gutachter & Sachverständige",
      segment="Bausachverständiger / Gutachter", label_de="Bauschadengutachten",
      unit="Stk", setup_hours=(1.0, 2.0), typical_size=(1, 1),
      market_band_at=(900, 2500), market_band_de=(950, 2600), band_basis="total",
      confidence="low", note_keys=["unabhaengigkeit", "laborkosten_extra"],
      operations=[
          # geb-02 / rates-08: 13.7-32.8 h at 35-58 EUR/h reached the band
          # only because the rate was a third of the market. At the JVEG /
          # meister-job rates the hours are the review's: Ortstermin 2-4 h,
          # Bericht 3-8 h (written at the desk, so uplift-exempt).
          Op("ortstermin", "Ortstermin und Aufnahme", "Stk", (2.0, 4.0)),
          Op("gutachten", "Auswertung und Gutachten", "Stk", (3.0, 8.0)),
      ]),
]

from schema import JobType as J, Operation as Op, Question as Q
from gebaeude_forms import GEBAEUDE_FORMS as GF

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
        Q("taetigkeit", "Art der Arbeit", "choice", affects="note",
          options=[("allgemein", "Allgemeine Handwerksarbeiten"),
                   ("moebel", "Möbel und Einrichtung"),
                   ("reparatur", "Kleinreparaturen"),
                   ("aussen", "Außen und Garten")],
          default="allgemein"),
        Q("werkzeug", "Spezialwerkzeug nötig", "choice", affects="variant",
          options=[("nein", "Nein, Standardwerkzeug"),
                   ("bohrhammer", "Bohrhammer oder Kernbohrung"),
                   ("buehne", "Gerüst oder Hebebühne")],
          default="nein", note_if={"buehne": "arbeitsbuehne"}),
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
          default="standard", note_if={"voll": "e_befund"}),
        Q("arbeitsplatte", "Arbeitsplatte", "choice", affects="variant",
          options=[("laminat", "Laminat, werkseitig zugeschnitten"),
                   ("holz", "Massivholz, vor Ort anpassen"),
                   ("stein", "Naturstein oder Keramik, bauseits aufgemessen")],
          default="laminat"),
        Q("altkueche", "Alte Küche muss zuerst raus", "bool", affects="variant",
          default=False),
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
        Q("motor", "Mit Motor und Funk", "bool", affects="variant", default=True),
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
#
# Wave C (geb-01, -05, -09, -20, -22, cov-03). Market sources, opened by the
# catalogue review (catalogue/gebaeude/jobs.md):
#  · clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten (Stand
#    04/2026, gross, DE): Typ 22 incl. Montage 350-650 EUR (≈294-546 net),
#    Montage allein 150-310 EUR (1.5-2.5 h), Material Typ 22 120-280.
#  · test.de "Einbau von Wärmepumpen" (25.06.2025, VZ RLP, 160 offers,
#    private i.e. gross): Luft-Wasser-WP 20,228-63,061 EUR, Ø 36,279, Median
#    34,979; Fundament in under half, Heizkörpertausch in ≈10 % of offers.
#  · daibau.at Wärmepumpen-Kostenrechner (aktualisiert 19.12.2025, read as
#    gross, AT): 6-12 kW Niedertemperatur 10-20k, Hochtemperatur 12-32k EUR.
#  · co2online.de "Fußbodenheizung Kosten" (17.06.2026, DE): Nasssystem
#    Neubau 45-100 EUR/m², Altbau 65-130 incl. Estrich-Rückbau 20-30.
#  · biallo.de Kaminofen (07.10.2024, DE): Anschluss 200-500, Abnahme 200-500.
HEIZUNG = [
    J(key="heizung.heizkoerper", messy=False, trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Heizkörper tauschen", unit="Stk",
      # geb-09: the system is drained, refilled and bled once per job, not
      # once per radiator. That time is in the setup line, which says so.
      setup_hours=(1.5, 2.5), typical_size=(1, 8),
      setup_label_de="Anfahrt, Anlage entleeren, wieder befüllen und entlüften",
      # Per radiator (E5): a 4-radiator job is not four 1-radiator jobs. DE
      # band = clean-invoice Typ 22 incl. Montage 350-650 gross / 1.19. AT has
      # no source of its own; the old AT band is kept.
      market_band_at=(320, 750), market_band_de=(294, 546), band_basis="per_unit",
      confidence="medium",
      sources=["clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten (04/2026): "
               "Typ 22 inkl. Montage 350-650 EUR gross; Montage allein 150-310 EUR "
               "(1.5-2.5 h), DE"],
      note_keys=["anlage_entleeren", "hydraulischer_abgleich", "altgeraet_entsorgung"],
      guided_form=GF["heizung.heizkoerper"],
      # The review's proposal (jobs.md §5): 0.3-0.5 h off, 0.8-1.4 h on, and
      # no `befuellen` per radiator — clean-invoice's 1.5-2.5 h Montage is
      # the whole job per radiator.
      operations=[
          Op("demontage", "Altheizkörper demontieren", "Stk", (0.3, 0.5),
             debris_kg_per_unit=(25, 55)),
          Op("koerper", "Heizkörper und Ventile", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(140, 320)),
          Op("montage", "Montieren und anschließen", "Stk", (0.8, 1.4)),
      ]),
    J(key="heizung.fussbodenheizung", trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Fußbodenheizung verlegen (Nass)",
      unit="m2", setup_hours=(2.0, 4.0), typical_size=(40, 150),
      # DE: co2online Nasssystem Neubau 45-100 EUR/m² (VAT not stated). AT has
      # no source; the old AT band is kept.
      market_band_at=(55, 110), market_band_de=(45, 100), confidence="medium",
      sources=["co2online.de/…/fussbodenheizung-kosten (17.06.2026): Nasssystem Neubau "
               "45-100 EUR/m², Altbau 65-130 EUR/m² incl. Estrich-Rückbau 20-30, DE"],
      note_keys=["estrich_folgt", "aufbauhoehe"],
      guided_form=GF["heizung.fussbodenheizung"],
      operations=[
          Op("daemmung", "Systemplatte und Randdämmstreifen verlegen", "m2", (0.08, 0.15),
             material_per_unit=(11, 20)),
          Op("rohr", "Heizrohr verlegen", "m2", (0.10, 0.18),
             material_per_unit=(6, 12), waste_factor=0.05),
          # geb-22: a manifold is a piece per floor, but the form has one
          # quantity and the review found no unit price for one. Heating
          # circuits scale with the area (one per 10-15 m²), so it stays per
          # m² and says so on the line.
          Op("verteiler", "Heizkreisverteiler, Stellantriebe und Druckprobe (anteilig je m²)",
             "m2", (0.05, 0.10), material_per_unit=(6, 14)),
      ]),
    J(key="heizung.waermepumpe", trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Luft-Wasser-Wärmepumpe einbauen",
      unit="Stk", setup_hours=(2.0, 4.0), typical_size=(1, 1),
      # DE: the review's band 20-38k net inside the VZ RLP offers (20,228-
      # 63,061 gross, Ø 36,279; many offers were incomplete). AT: daibau
      # Hochtemperatur 12-32k gross / 1.2 = 10,000-26,667 net — the default
      # answer is radiators, i.e. Hochtemperatur (cov-03).
      market_band_at=(10000, 26700), market_band_de=(20000, 38000),
      band_basis="total", confidence="medium",
      sources=["test.de Einbau von Wärmepumpen (25.06.2025, VZ RLP, 160 Angebote): "
               "20,228-63,061 EUR, Ø 36,279, Lohn Ø ≈7,000, gross, DE",
               "daibau.at/baukostenrechner/waermepumpen (19.12.2025): Luft-Wasser-WP 6-12 kW "
               "NT 10-20k, HT 12-32k EUR, read as gross, AT"],
      note_keys=["foerderung", "schallschutz", "stromanschluss_bauseits",
                 "heizlastberechnung"],
      guided_form=GF["heizung.waermepumpe"],
      # geb-05: the positions VZ found missing from offers (Fundament,
      # Abgleich, hydraulic and electrical material) and the labour at the
      # VZ average of ≈7,000 EUR. Values per the review's re-run (jobs.md §7,
      # propose.py): ≈26k net mid in DE.
      operations=[
          Op("demontage", "Altanlage demontieren", "Stk", (4.0, 8.0),
             debris_kg_per_unit=(150, 350)),
          Op("fundament", "Fundament, Kondensatablauf und Wanddurchführung", "Stk",
             (4.0, 8.0), material_per_unit=(300, 800)),
          Op("geraet", "Wärmepumpe inkl. Speicher", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(11000, 19000)),
          Op("montage", "Aufstellung, Hydraulik und Elektroanschluss", "Stk", (40, 70),
             material_per_unit=(800, 1800)),
          Op("abgleich", "Hydraulischer Abgleich", "Stk", (4.0, 8.0)),
          Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (3.0, 6.0)),
      ]),
    J(key="heizung.kaminofen", trade="heizung", group="Heizung", segment="Kaminbau",
      label_de="Kaminofen anschließen", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 1),
      # DE: the review's band 600-1,400 net incl. material (jobs.md §8),
      # around biallo Anschluss 200-500 plus Rauchrohr, Bodenplatte and
      # carrying. AT has no source; the old AT band is kept.
      market_band_at=(450, 1400), market_band_de=(600, 1400), band_basis="total",
      confidence="low",
      sources=["biallo.de Kaminofen Kosten (07.10.2024): Anschluss durch Fachbetrieb "
               "200-500 EUR, Abnahme 200-500 EUR, DE (old)"],
      note_keys=["rauchfangkehrer", "brandschutz_abstand"],
      guided_form=GF["heizung.kaminofen"],
      operations=[
          Op("aufstellen", "Ofen anliefern, tragen und aufstellen", "Stk", (1.0, 2.0)),
          Op("anschluss", "Rauchrohr und Anschluss herstellen", "Stk", (2.5, 5.0),
             material_per_unit=(120, 340)),
          # geb-20: was gated to tier "standard", so the basic tier dropped a
          # fire-safety item in front of a combustible floor. Now the floor
          # answer decides.
          Op("bodenplatte", "Bodenplatte / Funkenschutz", "Stk", (0.5, 1.0),
             material_per_unit=(80, 220)),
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
      # geb-03: a fixed block per system plus a variable part per kWp, which
      # is what the market's size curve shows. 42watt.de "Photovoltaik
      # Kosten" (VZ NRW data, 03.11.2026, 0 % USt so net = gross): 4-6 kWp
      # 2,090, 9-10 kWp 1,410, 10-12 kWp 1,290, >16 kWp 1,010 EUR/kWp.
      # Verified fix: block ≈5,000-5,500 EUR + ≈850-950 EUR/kWp, giving about
      # 1,950 (5 kWp), 1,400 (10), 1,200 (16). The block is the setup hours
      # plus the `system` fee below; the variable part is the per-kWp lines.
      setup_hours=(6.0, 12.0), typical_size=(5, 15),
      market_band_at=(1000, 1800), market_band_de=(1000, 2100), confidence="medium",
      sources=["42watt.de/magazin/photovoltaik-kosten (VZ NRW 03.11.2026): 4-6 kWp 2,090, "
               "9-10 kWp 1,410, 10-12 kWp 1,290, >16 kWp 1,010 EUR/kWp, 0 % USt, DE",
               "infina.at/ratgeber/photovoltaik-kosten-foerderung (19.02.2026): schlüsselfertig "
               "ohne Speicher 1,000-1,800 EUR/kWp, VAT not stated, AT",
               "pvXchange via solarserver.de (07/2026): Mainstream-Module 0.135 EUR/Wp, "
               "wholesale net"],
      note_keys=["netzanmeldung", "statik_dach", "geruest_erforderlich", "foerderung"],
      guided_form=GF["solar.pv_dach"],
      operations=[
          # Variable part ≈870 EUR/kWp at the default. Modules and inverter
          # 400-600 EUR/kWp per the verified fix (wholesale modules alone are
          # 135 EUR/kWp, pvXchange 07/2026); mounting and DC labour cut from
          # 4.0-7.5 h/kWp, which carried a rate a third over the market.
          Op("montage_system", "Unterkonstruktion montieren", "kWp", (1.0, 1.6),
             material_per_unit=(100, 160)),
          Op("module", "Module und Wechselrichter", "kWp", (0.0, 0.0),
             kind="material", material_per_unit=(400, 600)),
          Op("dc_ac", "DC-Verkabelung", "kWp", (0.6, 1.0),
             material_per_unit=(50, 90)),
          # The per-system part of the block, net EUR per country: AC side,
          # meter position and the grid operator's registration, which were
          # priced per kWp ("Inbetriebnahme und Anmeldung", 0.8-1.6 h/kWp).
          # 4,300-4,800 plus the 6-12 h setup makes the 5,000-5,500 block.
          Op("system", "AC-Anschluss, Zählerplatz, Inbetriebnahme und Anmeldung beim Netzbetreiber",
             "psch", (0.0, 0.0), kind="material",
             fee_net={"AT": [4300, 4800], "DE": [4300, 4800]}),
      ]),
]

# ══ Montage & Allround (89) ═══════════════════════════════════════════
MONTAGE = [
    J(key="montage.stunde", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Allround-Handwerker (Regiestunde)", unit="h",
      setup_hours=(0.4, 0.8), typical_size=(2, 8),
      market_band_at=(45, 80), market_band_de=(45, 85), confidence="high",
      note_keys=["regie_abrechnung"],
      operations=[Op("arbeit", "Handwerkerleistung nach Aufwand", "h", (1.0, 1.0))]),
    J(key="montage.kueche", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Einbauküche montieren (Möbel und Arbeitsplatte bauseits)",
      unit="lfm", setup_hours=(0.5, 1), typical_size=(3, 8),
      market_band_at=(130, 320), market_band_de=(140, 340),
      confidence="low", note_keys=["element_bauseits"],
      operations=[
          Op("montage", "Korpusse setzen und ausrichten", "lfm", (0.9, 1.6)),
          Op("anschluss", "Arbeitsplatte und Anschlüsse", "lfm", (0.4, 0.9),
             material_per_unit=(12, 35)),
      ]),
    J(key="montage.fliegengitter", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker", label_de="Fliegengitter montieren",
      unit="Stk", setup_hours=(0.15, 0.3), typical_size=(1, 6),
      market_band_at=(55, 170), market_band_de=(60, 180), band_basis="total",
      confidence="medium", note_keys=[],
      operations=[
          Op("montage", "Rahmen anpassen und einsetzen", "Stk", (0.4, 1),
             material_per_unit=(18, 55)),
      ]),
    J(key="montage.innentuer", trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Innentür montieren (Tür wird beigestellt)", unit="Stk",
      setup_hours=(0.3, 0.5), typical_size=(1, 3),
      market_band_at=(240, 620), market_band_de=(260, 660), band_basis="total",
      confidence="medium", note_keys=["element_bauseits"],
      operations=[
          Op("demontage", "Alte Tür ausbauen", "Stk", (0.5, 1),
             debris_kg_per_unit=(18, 35), debris_type="bauschutt"),
          Op("einbau", "Zarge setzen und Blatt einhängen", "Stk", (1.5, 3),
             material_per_unit=(25, 70)),
      ]),
    J(key="montage.markise", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Markise montieren (Markise wird beigestellt)",
      unit="Stk", setup_hours=(0.4, 0.7), typical_size=(1, 1),
      market_band_at=(250, 700), market_band_de=(265, 750), band_basis="total",
      confidence="low", note_keys=["element_bauseits"],
      operations=[
          Op("montage", "Bohren, dübeln, ausrichten", "Stk", (2, 4.5),
             material_per_unit=(20, 60)),
      ]),
    J(key="montage.moebel", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Möbel montieren (Schrank, Kommode)", unit="Stk",
      setup_hours=(0.2, 0.4), typical_size=(1, 3),
      market_band_at=(70, 220), market_band_de=(75, 240), band_basis="total",
      confidence="medium", note_keys=[],
      operations=[Op("aufbau", "Aufbauen und ausrichten", "Stk", (1, 2.5))]),
    J(key="montage.regal", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Regal oder Hängeschrank montieren", unit="Stk",
      setup_hours=(0.15, 0.3), typical_size=(1, 5),
      market_band_at=(55, 165), market_band_de=(60, 175), band_basis="total",
      confidence="medium", note_keys=[],
      operations=[
          Op("montage", "Ausrichten, bohren, befestigen", "Stk", (0.4, 1.2),
             material_per_unit=(5, 20)),
      ]),
    J(key="montage.rollladen", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Rollladen reparieren oder Gurt tauschen", unit="Stk",
      setup_hours=(0.2, 0.4), typical_size=(1, 4),
      market_band_at=(110, 320), market_band_de=(120, 340), band_basis="total",
      confidence="medium", note_keys=[],
      operations=[
          Op("reparatur", "Fehler suchen und beheben", "Stk", (0.8, 2.2),
             material_per_unit=(10, 45)),
      ]),
    J(key="montage.schliesszylinder", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker", label_de="Schließzylinder tauschen",
      unit="Stk", setup_hours=(0.15, 0.3), typical_size=(1, 3),
      market_band_at=(75, 210), market_band_de=(80, 220), band_basis="total",
      confidence="medium", note_keys=[],
      operations=[
          Op("tausch", "Zylinder ausmessen und tauschen", "Stk", (0.3, 0.8),
             material_per_unit=(25, 80)),
      ]),
    J(key="montage.tv_wandhalterung", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="TV-Wandhalterung montieren", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      market_band_at=(90, 240), market_band_de=(95, 250), band_basis="total",
      confidence="medium", note_keys=["untergrund_tragfaehig", "leitungsortung"],
      operations=[
          Op("montage", "Halterung dübeln und ausrichten", "Stk", (1.0, 2.0),
             material_per_unit=(15, 45)),
      ]),
]

# ══ Gutachter (18) ════════════════════════════════════════════════════
GUTACHTER = [
    J(key="gutachter.bauschaden", trade="gutachter", group="Gutachter & Sachverständige",
      segment="Bausachverständiger / Gutachter", label_de="Bauschadengutachten",
      # geb-10/-18: a report protects nothing and the setup is the drive and
      # reading the documents, not "Schutzmaßnahmen".
      messy=False, setup_label_de="Anfahrt und Unterlagen sichten",
      # Setup 1-1.5 h per the review (jobs.md §12).
      unit="Stk", setup_hours=(1.0, 1.5), typical_size=(1, 1),
      # meister-job.de Bausachverständiger (02.09.2026, gross): Bauschaden-
      # gutachten einfacher Fall 800-2,500 EUR ≈ 672-2,101 net (DE). The old
      # bands contain it; AT has no source.
      market_band_at=(900, 2500), market_band_de=(950, 2600), band_basis="total",
      confidence="low",
      sources=["meister-job.de/was-kosten-bausachverstaendigen-beauftragen (02.09.2026): "
               "90-180 EUR/h; Bauschadengutachten einfacher Fall 800-2,500 EUR gross, DE",
               "JVEG Anlage 1 Nr. 4.3 (ab 01.06.2025): 114 EUR/h, DE"],
      note_keys=["unabhaengigkeit", "laborkosten_extra"],
      guided_form=GF["gutachter.bauschaden"],
      operations=[
          # geb-02 / rates-08: 13.7-32.8 h at 35-58 EUR/h reached the band
          # only because the rate was a third of the market. At the JVEG /
          # meister-job rates the hours are the review's: Ortstermin 2-4 h,
          # Bericht 3-8 h (written at the desk, so uplift-exempt).
          Op("ortstermin", "Ortstermin und Aufnahme", "Stk", (2.0, 4.0)),
          Op("gutachten", "Auswertung und Gutachten", "Stk", (3.0, 8.0)),
      ]),
]

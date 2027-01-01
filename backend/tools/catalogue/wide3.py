from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from gebaeude_forms import GEBAEUDE_FORMS as GF, _hoehe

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
                 help_de="Entscheidet über Dübel und Bohrzeit. Hohlwand und Altbauputz brauchen besondere Dübel.")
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
        # Wave E P14-data-service. The Endreinigung for the hand-over is the
        # same work (trustlocal.de: Endreinigung 280-690, Grundreinigung
        # 280-450 EUR); what differs is the agreement with the landlord.
        Q("gr_anlass", "Anlass", "choice", affects="variant",
          options=[("grundreinigung", "Grundreinigung"),
                   ("endreinigung", "Endreinigung zur Wohnungsübergabe")],
          default="grundreinigung", note_if={"endreinigung": "endreinigung_uebergabe"},
          # Service audit: the hand-over is checked, the spring clean is not
          # (trustlocal: 280-690 against 280-450). The oven, the fridge and
          # the balcony make the rest of the difference and are asked below.
          uplift={"endreinigung": (0.05, 0.25)}),
        Q("gr_backofen", "Backofen und Herd innen reinigen", "bool", affects="variant",
          default=False, adds={"True": ["backofen"]}),
        Q("gr_kuehlschrank", "Kühlschrank innen reinigen", "bool", affects="variant",
          default=False, adds={"True": ["kuehlschrank"]}),
        Q("gr_balkon", "Balkon oder Loggia reinigen", "bool", affects="variant",
          default=False, adds={"True": ["balkon"]}),
        # trustlocal.de (11.12.2026): Grundreinigung 280-450, "inkl.
        # Desinfektion" 350-750 EUR, i.e. +25 to +65 %.
        Q("gr_desinfektion", "Mit Desinfektion", "bool", affects="variant",
          default=False, uplift={True: (0.25, 0.65)},
          material_uplift={True: (0.25, 0.65)}),
    ],
    "reinigung.fenster": [
        Q("anzahl", "Anzahl Fensterflügel", "number", unit="Stk", affects="qty",
          default=18),
        Q("art", "Fensterart", "choice", affects="variant",
          options=[("standard", "Standardfenster"),
                   ("sprossen", "Sprossenfenster"),
                   ("dachfenster", "Dachfenster"),
                   ("grossflaeche", "Großflächiges Glaselement")],
          default="standard",
          # Service audit: these three move the sashes only. They also hit
          # the glass roof, which is priced per m² on its own line.
          uplift_ops={a: ["fenster"] for a in ("sprossen", "dachfenster", "grossflaeche")}),
        Q("rahmen", "Rahmen und Falz mitreinigen", "bool", affects="variant",
          default=True, uplift_ops={"False": ["fenster"]}),
        Q("bauschluss", "Nach Bauarbeiten (Zement- und Farbreste)", "bool",
          affects="variant", default=False, uplift_ops={"True": ["fenster"]},
          material_uplift_ops={"True": ["fenster"]}),
        # Wave E P14-data-service: the `glasdach` line, per m² of glass.
        Q("fe_glasdach_m2", "Wintergarten oder Glasdach", "number", unit="m2",
          affects="variant", default=0,
          help_de="Glasfläche in m², zusätzlich zu den Fensterflügeln."),
        _hoehe("fe_zugang"),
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
        # Service audit: a landing with five or more doors has a corridor;
        # estimated at 35 to 40 m² a floor against 25.
        Q("hs_breite", "Wohnungen je Geschoss", "choice", affects="variant",
          options=[("bis_4", "Bis 4"), ("ab_5", "5 oder mehr, mit langem Gang")],
          default="bis_4", uplift={"ab_5": (0.35, 0.60)}),
    ],
    "reinigung.schaedlinge": [
        Q("schaedling", "Schädling", "choice", affects="variant",
          options=[("ameisen", "Ameisen"), ("schaben", "Schaben"),
                   # Service audit: wasps have their own job.
                   ("nager", "Ratten oder Mäuse"),
                   ("bettwanzen", "Bettwanzen"),
                   # Wave E P14-data-service: priced only after a visit.
                   ("marder", "Marder")],
          default="schaben", note_if={"bettwanzen": "raeumung_waehrend",
                                      "marder": "marder_besichtigung"}),
        Q("befall", "Ausmaß", "choice", affects="variant",
          options=[("ein_raum", "Ein Raum"), ("wohnung", "Ganze Wohnung"),
                   ("gebaeude", "Mehrere Einheiten oder Gebäude")],
          default="wohnung"),
        # Wave E P14-data-service
        Q("sb_methode", "Verfahren", "choice", affects="variant",
          options=[("koeder", "Köder oder Gel"), ("spritz", "Spritzmittel"),
                   ("waerme", "Wärmebehandlung")],
          default="koeder", note_if={"spritz": "raeumung_waehrend",
                                     "waerme": "schaedling_waerme"},
          drops={"waerme": ["behandlung"]}),
        Q("sb_nachbehandlung", "Zweite Behandlung gleich mitbeauftragen", "bool",
          affects="variant", default=False, adds={True: ["nachbehandlung"]}),
    ],
    "reinigung.bauendreinigung": [
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=150),
        Q("bauphase", "Bauphase", "choice", affects="variant",
          # Service audit: meister-job has two prices, Baugrobreinigung 2-4
          # and Baufein-/Bauendreinigung 4-9 EUR/m² net. The third answer
          # asked for +25 to +50 % on the same work.
          options=[("grob", "Grobreinigung während der Bauzeit"),
                   ("endreinigung", "Bauendreinigung vor der Übergabe")],
          default="endreinigung", drops={"grob": ["fein", "glas"]},
          uplift={"grob": (0.25, 0.45)}),
        Q("estrich_zement", "Zement- oder Mörtelreste auf dem Boden", "bool",
          affects="variant", default=True),
        Q("fenster_mit", "Fenster und Rahmen enthalten", "bool", affects="variant",
          default=True, drops={"False": ["glas"]},
          ignored_if={"bauphase": ["grob"]}),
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
        _hoehe("gf_zugang"),
    ],
    # svc-07: carpet by the m², upholstery by the seat. The single m² job
    # priced a three-seater sofa (3 m²) at 43 EUR against 150-240.
    "reinigung.polster": [
        Q("flaeche", "Teppichfläche", "number", unit="m2", affects="qty", default=27),
        Q("flecken", "Flecken", "choice", affects="variant",
          options=[("keine", "Keine besonderen"), ("vereinzelt", "Vereinzelt"),
                   ("stark", "Stark, Tierhaare oder Urin")],
          default="vereinzelt"),
        Q("impraegnierung", "Imprägnierung gewünscht", "bool", affects="variant",
          default=False),
    ],
    "reinigung.polstermoebel": [
        Q("anzahl", "Anzahl Sitzplätze", "number", unit="Stk", affects="qty",
          default=4,
          help_de="Ein 3-Sitzer hat drei Sitzplätze; ein Ecksitz über 60 cm zählt als zwei."),
        # Service audit: mattresses in the same visit are their own line. A
        # visit for mattresses alone is `reinigung.matratze`.
        Q("pm_matratzen", "Matratzen dazu", "number", unit="Stk", affects="variant",
          default=0),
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
                   ("nass", "Nass reinigen mit Scheuersaugmaschine"),
                   ("hochdruck", "Hochdruck mit Schmutzwasseraufnahme")],
          default="kehren", drops={"nass": ["kehren"], "hochdruck": ["kehren"]},
          adds={"nass": ["nass"], "hochdruck": ["hochdruck"]}),
        Q("oel", "Ölflecken vorhanden", "bool", affects="variant", default=True),
        Q("belegung", "Stellplätze", "choice", affects="variant",
          options=[("leer", "Frei geräumt"), ("teilweise", "Teilweise belegt"),
                   ("belegt", "Voll belegt, in Etappen")],
          default="teilweise",
          help_de="Ist die Garage voll belegt, wird in Etappen gereinigt. Das braucht weitere Anfahrten."),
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
        Q("ub_teekueche", "Teeküche mitreinigen", "bool", affects="variant",
          default=False, adds={"True": ["teekueche"]}),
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
          options=[("keine", "Keine"), ("standard", "Backofen und Kühlschrank einbauen"),
                   ("voll", "Dazu Kochfeld, Dunstabzug und Geschirrspüler")],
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
          default="spannrahmen",
          material_uplift_ops={a: ["gitter"] for a in ("drehrahmen", "plissee")}),
        replace(Q_SONDERMASS, material_uplift_ops={"sondermass": ["gitter"]}),
        # Montage audit: the price never said whether the screen was in it.
        Q("fg_mitliefern", "Gitter soll mitgebracht werden", "bool", affects="variant",
          default=False, adds={True: ["gitter"]},
          note_if={False: "element_bauseits", True: "element_enthalten"}),
    ],
    "montage.innentuer": [
        Q("anzahl", "Anzahl Türen", "number", unit="Stk", affects="qty", default=2),
        Q("zarge", "Zarge", "choice", affects="variant",
          options=[("bestand", "Bestandszarge bleibt, nur Türblatt"),
                   ("neu_holz", "Neue Holzzarge"),
                   ("neu_stahl", "Stahlzarge, einputzen")],
          default="neu_holz",
          op_labels={"bestand": {"einbau": "Türblatt anpassen und einhängen"}}),
        # clean-invoice: Montage 120-200, with Demontage and Entsorgung 150-280.
        Q("it_alttuer", "Alte Tür ausbauen und entsorgen", "bool", affects="variant",
          default=True, drops={False: ["demontage", "entsorgung"]},
          note_if={True: "altbauteil_entsorgung"}),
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
          default="gurt",
          # On the repair only, not on opening the box (Montage audit).
          uplift_ops={a: ["reparatur"] for a in ("wickler", "welle", "panzer", "motor")},
          material_uplift_ops={a: ["reparatur"] for a in ("wickler", "welle", "panzer",
                                                          "motor")}),
        Q("zugang_kasten", "Rollladenkasten", "choice", affects="variant",
          options=[("innen", "Von innen zugänglich"), ("aussen", "Nur von außen"),
                   ("zugeputzt", "Zugeputzt oder verbaut")],
          default="innen", uplift_ops={"aussen": ["reparatur"]},
          note_if={"zugeputzt": "oeffnung_wand"},
          help_de="Ein zugeputzter Kasten wird geöffnet und wieder geschlossen; das dauert oft länger als die Reparatur."),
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
        # svc-10: "Nein" used to make the opening cheaper. A drilled-out
        # cylinder has to be replaced, so the answer adds the new cylinder.
        Q("beschaedigung", "Öffnung ohne Beschädigung erforderlich", "bool",
          affects="variant", default=True,
          op_labels={"False": {"oeffnung": "Tür öffnen, Zylinder aufbohren"}},
          help_de="Darf der Zylinder aufgebohrt werden, kommt ein neuer Zylinder dazu."),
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
      segment="Heizungsinstallateur", label_de="Fußbodenheizung verlegen",
      unit="m2", setup_hours=(2.0, 4.0), typical_size=(40, 150),
      # DE: co2online Nasssystem Neubau 45-100 EUR/m² (VAT not stated). AT has
      # no source; the old AT band is kept.
      market_band_at=(55, 110), market_band_de=(45, 100), confidence="medium",
      # Heizung audit: who lays what on top follows the system (fbh_system).
      note_keys=["aufbauhoehe"],
      guided_form=GF["heizung.fussbodenheizung"],
      operations=[
          # Heizung audit: taking the floor out was a percentage on the
          # laying, with no debris and no tip. Hours and tonnage as
          # `heizung.fbh_fraesen` (belag) and `abriss.estrich` (abbruch).
          Op("belag_alt", "Alten Bodenbelag entfernen", "m2", (0.06, 0.15),
             debris_kg_per_unit=(5, 15), debris_type="baumischabfall",
             note_keys=["asbest_vor_1990"]),
          Op("estrich_alt", "Alten Estrich abbrechen", "m2", (0.28, 0.50),
             debris_kg_per_unit=(100, 145), rate_trade="abriss"),
          Op("daemmung", "Systemplatte und Randdämmstreifen verlegen", "m2", (0.08, 0.15),
             material_per_unit=(11, 20)),
          Op("rohr", "Heizrohr verlegen", "m2", (0.10, 0.18),
             material_per_unit=(6, 12), waste_factor=0.05),
          # Heizung audit: the manifold is a piece, as in `fbh_fraesen`; the
          # circuits grow with the area (one per 10-15 m²). Split so that
          # 95 m² cost what they did (0.05-0.10 h and 6-14 EUR per m²); the
          # split is an estimate.
          Op("verteiler_fix", "Heizkreisverteiler setzen, an die Heizung anschließen, "
                              "Druckprobe", "Stk", (3.0, 6.0), material_per_unit=(250, 700),
             qty_from="once"),
          Op("verteiler", "Heizkreise und Stellantriebe anschließen (anteilig je m²)",
             "m2", (0.018, 0.037), material_per_unit=(3.4, 6.6)),
      ]),
    J(key="heizung.waermepumpe", trade="heizung", group="Heizung",
      segment="Heizungsinstallateur", label_de="Wärmepumpe einbauen",
      unit="Stk", setup_hours=(2.0, 4.0), typical_size=(1, 1),
      # DE: the review's band 20-38k net inside the VZ RLP offers (20,228-
      # 63,061 gross, Ø 36,279; many offers were incomplete). AT: daibau
      # Hochtemperatur 12-32k gross / 1.2 = 10,000-26,667 net — the default
      # answer is radiators, i.e. Hochtemperatur (cov-03).
      market_band_at=(10000, 26700), market_band_de=(20000, 38000),
      band_basis="total", confidence="medium",
      # Wave E P09a (heizung-04): the bands of the other heat sources (see
      # wp_quelle in gebaeude_forms.py), net: AT daibau gross / 1.2, DE
      # enpal lower end / 1.19.
      band_by_answer={"wp_quelle": {
          "sole_bohrung": {"AT": (15000, 40800), "DE": (29400, 57000)},
          "sole_kollektor": {"AT": (15000, 40800), "DE": (29400, 57000)},
          "wasser": {"AT": (15000, 37500), "DE": (35300, 68000)}}},
      # Heizung audit: the electrical connection is a line, so nothing is
      # expected on site unless the customer's electrician does it (wp_elektro).
      note_keys=["foerderung", "schallschutz", "heizlastberechnung"],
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
          # Wave E P09a: the Warmwasserspeicher and the electrical connection
          # are lines of their own (gebaeude_forms.py, wp_warmwasser and
          # wp_elektro), at the same total for the default answers.
          Op("geraet", "Wärmepumpe", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(9500, 16500)),
          Op("speicher", "Warmwasserspeicher", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(1500, 2500)),
          Op("montage", "Aufstellung und hydraulische Einbindung", "Stk", (36, 66),
             material_per_unit=(600, 1450)),
          Op("elektro_wp", "Elektroanschluss der Wärmepumpe", "Stk", (3.0, 5.0),
             material_per_unit=(200, 500), rate_trade="elektrik"),
          Op("abgleich", "Hydraulischer Abgleich", "Stk", (4.0, 8.0)),
          Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (3.0, 6.0)),
          # Wave E P09a: positions an answer adds (gebaeude_forms.py).
          Op("zaehlerplatz", "Zählerschrank bzw. Zählerplatz für die Wärmepumpe ertüchtigen",
             "Stk", (4.0, 8.0), material_per_unit=(300, 1100), rate_trade="elektrik"),
          Op("bohrung", "Erdsonden-Tiefenbohrung inkl. Sonden und Verfüllung", "m",
             (0.0, 0.0), kind="material", material_per_unit=(45, 100),
             qty_from="wp_bohrtiefe"),
          Op("kollektor", "Flächenkollektor verlegen inkl. Erdarbeiten", "m2", (0.0, 0.0),
             kind="material", material_per_unit=(28, 60), qty_from="wp_kollektor"),
          Op("sole_anbindung", "Soleleitungen, Soleverteiler und Hauseinführung", "Stk",
             (8.0, 14.0), material_per_unit=(800, 1800)),
          Op("brunnen", "Saug- und Schluckbrunnen bohren und ausbauen", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(5000, 14000)),
          Op("brunnen_anbindung", "Brunnenpumpe, Brunnenleitungen und Hauseinführung", "Stk",
             (6.0, 10.0), material_per_unit=(600, 1400)),
          # Heizung audit, DE only: BKI Q3/2026 net (Schwäbisch Hall, opened
          # 1.1.2027) water heat pump up to 15 kW with tank and wells 53,300
          # new, 58,200 existing house; this job came to 35,663. The sum is the
          # difference to BKI's new-build mean, rounded down; what it pays for
          # is an estimate (note `wp_wasser_richtwert`).
          Op("brunnen_ausbau", "Brunnenausbau und Pumpversuch (Richtwert)", "psch",
             (0.0, 0.0), kind="other", fee_net={"DE": [13000, 19000]},
             note_keys=["wp_wasser_richtwert"]),
          Op("heizlast", "Raumweise Heizlastberechnung", "Stk", (4.5, 6.5)),
          Op("heizkoerper", "Heizkörper gegen einen größeren tauschen", "Stk", (1.2, 2.0),
             material_per_unit=(120, 260), qty_from="wp_heizkoerper"),
          Op("puffer", "Pufferspeicher einbinden", "Stk", (4.0, 6.0),
             material_per_unit=(700, 1800)),
      ]),
    J(key="heizung.kaminofen", trade="heizung", group="Heizung", segment="Kaminbau",
      label_de="Kaminofen anschließen", unit="Stk",
      setup_hours=(0.5, 0.9), typical_size=(1, 1),
      # Heizung audit: the job was two to three times its sources. DE (VAT not
      # stated): biallo connection by a firm 200-500, "ein einfacher Einbau
      # ohne große bauliche Anpassungen ... meist weniger als 1.000 Euro";
      # hausjournal (2022) 250-500. Band 250 / 1.19 to 1,000. The bare
      # connection (stove in place, tiled floor, opening there) ≈ 420, carrying
      # and the floor plate on top. AT has no page: no band.
      market_band_at=None, market_band_de=(210, 1000), band_basis="total",
      confidence="low", offer_without_band=["AT"],
      note_keys=["rauchfangkehrer", "brandschutz_abstand"],
      guided_form=GF["heizung.kaminofen"],
      operations=[
          Op("aufstellen", "Ofen anliefern, tragen und aufstellen", "Stk", (1.0, 2.0)),
          Op("anschluss", "Rauchrohr und Anschluss herstellen", "Stk", (1.5, 2.5),
             material_per_unit=(110, 220)),
          # Heizung audit: what an answer needs is a line, not a percentage.
          # meister-job: core drilling about 150 EUR; the rest is estimated.
          Op("anbohren", "Kamin anbohren und Wandfutter setzen", "Stk", (1.0, 2.0),
             material_per_unit=(30, 70)),
          Op("rohr_lang", "Längeres Rauchrohr mit Bögen", "Stk", (0.5, 1.0),
             material_per_unit=(40, 110)),
          Op("zuluft", "Anschluss für Verbrennungsluft von außen herstellen", "Stk",
             (1.5, 2.5), material_per_unit=(50, 130)),
          # geb-20: was gated to tier "standard", so the basic tier dropped a
          # fire-safety item in front of a combustible floor. Now the floor
          # answer decides.
          Op("bodenplatte", "Bodenplatte / Funkenschutz", "Stk", (0.5, 1.0),
             material_per_unit=(80, 220)),
      ]),
]

# ══ Umzug & Transport (154) ═══════════════════════════════════════════
#
# Wave C (svc-06). Packing used to be in every move (0.25-0.50 h/m³ plus
# boxes, about 860 of 2,162 EUR at 40 m³ AT) and nothing else could be said:
# floors, weekend and Halteverbot were missing.
#
# Market, as opened by the review and re-read for this change:
#  · meister-job.de "Was kostet ein Umzugsunternehmen" (Stand 2.9.2026, VAT not
#    stated, DE): Ø 55 EUR/m³, 40-80 EUR/m³ for "reine Transport- und
#    Arbeitsleistung" (no packing); 60 m² flat ≈ 24 m³ → 1,320 EUR transport
#    and labour; 25-45 EUR/h per person, 3 men + 7.5 t 90-180 EUR/h;
#    Halteverbot 60-120 EUR per location; weekend/holiday +50-100 %;
#    packing material ≈150 EUR flat, Karton ≈2.25 EUR.
#  · regionalsuche.at "Wie viel kostet eine Umzugsfirma in Österreich"
#    (22.07.2025, VAT not stated): Wien Werktag 2-Zi 600-900, 3-Zi 800-1,100,
#    4+ Zi 1,200-1,800 EUR; 2-Mann-Team 80-120 EUR/h; Stockwerk +50 EUR (Wien
#    50-100); Samstag +25-50 %, Sonntag bis +100 %; Halteverbot Wien 50-150.
#  · herold.at "Umzug Wien" (20.10.2025, VAT not stated): Halteverbotszone Wien
#    52.08 EUR; Etagenzuschlag 5-15 EUR per floor (hourly billing).
#
# AT band 25-50 EUR/m³: the regionalsuche Wien prices over the volume at
# meister-job's own ratio (60 m² ≈ 24 m³, i.e. 0.4 m³/m²), for flats of
# 50-60 m² (2-Zi), 70-80 m² (3-Zi) and 90-120 m² (4-Zi) — the flat sizes are
# an assumption, the prices are not: 600/24 = 25 … 1,800/36 = 50.
# DE band 40-80 EUR/m³: meister-job's range.
# The review's AT target was 20-32 and DE 45-60; with one set of hours both
# cannot be met, because the sourced AT team rate (40-60 EUR per man-hour)
# is not below the DE one (25-45). The hours below put DE at the low end of
# meister-job (≈0.85 man-hours per m³ against its implied 1.2-1.6) and AT inside
# the band derived above. The hourly rates are unchanged (umzug in schema.py).
UMZUG = [
    J(key="umzug.wohnung", trade="umzug", group="Umzug & Transport",
      segment="Umzugsunternehmen", label_de="Wohnungsumzug", unit="m3",
      setup_hours=(1.0, 2.0), typical_size=(20, 60),
      market_band_at=(25, 50), market_band_de=(40, 80), confidence="low",
      note_keys=["versicherung"],
      operations=[
          # Ordered by the `einpacken` answer only. Hours are the old model
          # value (no source); material from meister-job (packing material
          # ≈150 EUR for 24 m³ ≈ 6.25 EUR/m³, Karton 2.25 EUR).
          Op("verpacken", "Einpacken und Kartons durch die Firma", "m3", (0.25, 0.50),
             material_per_unit=(2.50, 6.25), optional=True),
          Op("tragen", "Aus- und Einladen", "m3", (0.55, 0.85)),
          Op("transport", "Transport", "m3", (0.10, 0.20),
             material_per_unit=(3.00, 7.00)),
          # Montage audit: a long move cost what a move next door costs.
          # trustlocal.de (31.12.2026): 0,50-1,50 EUR je km; meister-job.de
          # (2.9.2026): Zuschlag ab etwa 30 km, 400 km etwa 740 EUR = 2 EUR
          # je km. VAT not stated: 0.42-2.00. No AT page: same figures.
          Op("fernfahrt", "Fahrtstrecke über die ersten 30 km hinaus", "km", (0.0, 0.0),
             kind="material", material_per_unit=(0.42, 2.00), qty_from="wm_km"),
          # A fixed fee per location, ordered by the `halteverbot` answer.
          Op("halteverbot_1", "Halteverbotszone (erste Adresse)", "psch", (0.0, 0.0),
             kind="material", optional=True,
             fee_net={"AT": [52.08, 52.08], "DE": [60, 120]}),
          Op("halteverbot_2", "Halteverbotszone (zweite Adresse)", "psch", (0.0, 0.0),
             kind="material", optional=True,
             fee_net={"AT": [52.08, 52.08], "DE": [60, 120]}),
          # ── Wave E P14-data-service: lines the answers order ──────────
          # Möbellift, per address, ordered by "Mit Möbellift" on the floor
          # question (pricing.py: that answer carries no carrying surcharge).
          # meister-job.de Umzugslift (2.9.2026), packages inkl. MwSt: 1 h
          # ca. 150 (Anfahrt bis 25 km), 2 h ca. 170, 3 h ca. 295 EUR, i.e.
          # 126-248 net (÷ 1.19). No AT price: no line in AT (note `moebellift`).
          Op("moebellift_auszug", "Möbellift mit Bedienung (Auszug)", "psch", (0.0, 0.0),
             kind="material", optional=True, fee_net={"DE": [126, 248]},
             note_keys=["moebellift"]),
          Op("moebellift_einzug", "Möbellift mit Bedienung (Einzug)", "psch", (0.0, 0.0),
             kind="material", optional=True, fee_net={"DE": [126, 248]},
             note_keys=["moebellift"]),
          # trustlocal.de Umzugsunternehmen (11.12.2026): Möbelab- und
          # -aufbau 50-150 EUR je Möbelstück. As hours at the umzug rate
          # (DE 30-50, mid 40): 1.25-3.75 h a piece, entered ÷ 1.185 because
          # this job's hours carry the folded condition share (axes.py).
          # Its own source per piece, so no country factor (Montage audit).
          Op("moebelmontage", "Möbel ab- und wieder aufbauen", "Stk", (1.05, 3.16),
             qty_from="wm_moebel_stk", sourced_hours=True),
          # meister-job.de: "Packmaterial-Pauschale von rund 150 Euro für
          # Kartons, Klebeband und Luftpolsterfolie" (60 m²), VAT not
          # stated: 126-150 net. Ordered when the customer packs but takes the
          # boxes from the firm; packing by the firm already carries its
          # material (`verpacken`).
          Op("packmaterial", "Kartons und Packmaterial (Pauschale)", "psch", (0.0, 0.0),
             kind="material", optional=True, fee_net={"DE": [126, 150]}),
          # A piano carried with the move. trustlocal.de: Klaviertransport
          # 200-500 EUR (VAT not stated: 168-500 net); herold.at (31.5.2022):
          # Klavier 120 EUR Erdgeschoss zu Erdgeschoss (AT, 100-120 net).
          Op("klavier", "Klavier oder Flügel (Schwerlasttransport)", "psch", (0.0, 0.0),
             kind="material", optional=True,
             fee_net={"AT": [100, 120], "DE": [168, 500]}),
          # meister-job.de: "zusätzliche Transportversicherung … etwa 50
          # Euro" bei einem durchschnittlichen Umzug (42-50 net). No AT price.
          Op("versicherung", "Zusätzliche Transportversicherung", "psch", (0.0, 0.0),
             kind="material", optional=True, fee_net={"DE": [42, 50]}),
      ]),
    J(key="umzug.entruempelung", trade="umzug", group="Umzug & Transport",
      segment="Transportunternehmen", label_de="Entrümpelung", unit="m3",
      setup_hours=(1.0, 2.0), typical_size=(10, 50),
      market_band_at=(40, 95), market_band_de=(42, 100), confidence="low",
      # svc-15: the market is quoted per flat or per m² of floor, not per m³,
      # so the band is not yet tied to these figures (no m³ conversion found).
      # Wave E P14-data-service: the conversion is the `ue_wohnflaeche`
      # question below; the band and the m³ path are unchanged.
      note_keys=["abtransport", "wertgegenstaende"],
      # Wave E P14-data-service: a clearance has no dust sheets to put down;
      # the fixed time is the drive and the vehicle (the hours are unchanged).
      setup_label_de="Anfahrt und Bereitstellung des Fahrzeugs",
      operations=[
          Op("raeumen", "Räumen und tragen", "m3", (0.45, 0.85),
             debris_kg_per_unit=(120, 220), debris_type="sperrmuell"),
          Op("entsorgung", "Entsorgung", "m3", (0.0, 0.0), kind="disposal"),
          # Wave E P14-data-service: the same fee per location as the move
          # (herold.at: Halteverbotszone Wien 52,08; meister-job.de: 60-120
          # je Standort), ordered by `ue_halteverbot`.
          Op("halteverbot", "Halteverbotszone", "psch", (0.0, 0.0),
             kind="material", optional=True,
             fee_net={"AT": [52.08, 52.08], "DE": [60, 120]}),
      ]),
]

UMZUG_FORMS = {
    # Wave E P14-data-service (svc-ent): what a customer clearing a flat can
    # answer. The quantity stays the m³ the pro estimates; a lead form that
    # only knows the Wohnfläche gets its m³ from the Füllgrad.
    # rechner-portal.de Entrümpelung-Rechner (4.11.2026): "normal" 0,3 m³ je
    # m² Wohnfläche, Messie 0,8, Spanne 0,2-0,8; the 0,2 (wenig Inhalt) and
    # 0,5 (voll, dicht gestellt) on the levels in between are read off that
    # span, not printed on the page. Checked against clean-invoice.com
    # (11.2.2026): leicht gefüllt 20, vollgestellt 40-50, Messie 60-100 EUR
    # je m² Wohnfläche (tests/test_wave_e_p14.py).
    "umzug.entruempelung": [
        Q("ue_wohnflaeche", "Wohnfläche", "number", unit="m2", affects="variant",
          default=0,
          derive={"qty_from_area": {"neubau": 0.2, "renovierung_leer": 0.3,
                                    "renovierung_bewohnt": 0.5, "altbau_bewohnt": 0.8}},
          help_de="Ohne Angabe in m³ wird die Menge aus Wohnfläche und Füllgrad geschätzt."),
        # rechner-portal.de: "Keller +15 %" of the whole price. Montage audit:
        # an uplift reaches the clearing line only, a third of the price, so
        # +15 % of the job is +38-45 % of that line (it was 15 %).
        Q("ue_objekt", "Was wird geräumt?", "choice", affects="variant",
          options=[("wohnung", "Wohnung"), ("haus", "Haus"),
                   ("keller", "Keller oder Dachboden")],
          default="wohnung", uplift={"keller": (0.38, 0.45)},
          uplift_ops={"keller": ["raeumen"]}),
        # clean-invoice.com (11.2.2026): +5-10 % of the price per floor
        # without a lift, i.e. 14-28 % of the clearing line a floor. It
        # replaces the shared access question, whose one answer "upper floor"
        # cost the same on the first and the fifth floor.
        Q("ue_stock", "Stockwerk ohne Lift", "choice", affects="variant",
          options=[("eg_lift", "Erdgeschoss oder mit Lift"), ("1", "1. Stock"),
                   ("2", "2. Stock"), ("ab_3", "3. Stock oder höher")],
          default="eg_lift",
          uplift={"1": (0.14, 0.28), "2": (0.28, 0.55), "ab_3": (0.42, 0.83)},
          uplift_ops={"1": ["raeumen"], "2": ["raeumen"], "ab_3": ["raeumen"]},
          note_if={"1": "kein_lift", "2": "kein_lift", "ab_3": "kein_lift"},
          ignored_if={"ue_objekt": ["keller"]}),
        Q("ue_halteverbot", "Halteverbotszone durch die Firma", "bool",
          affects="variant", default=False, adds={True: ["halteverbot"]},
          help_de="Damit der Lkw direkt vor dem Haus parken darf."),
    ],
    "umzug.wohnung": [
        Q("volumen", "Umzugsgut", "number", unit="m3", affects="qty", default=40,
          help_de="Faustregel: rund 0,4 m³ je m² Wohnfläche, eine 60-m²-Wohnung hat etwa 24 m³."),
        Q("einpacken", "Wer packt die Kartons?", "choice", affects="variant",
          options=[("selbst", "Ich packe selbst"),
                   ("firma", "Die Umzugsfirma packt ein"),
                   # Wave E P14-data-service
                   ("selbst_material", "Ich packe selbst, Kartons von der Firma")],
          default="selbst", note_if={"selbst_material": "packmaterial_angebot"},
          help_de="Einpacken durch die Firma kostet Arbeitszeit und Kartons zusätzlich."),
        Q("stockwerk_auszug", "Auszug: Stockwerk ohne Lift", "choice", affects="variant",
          options=[("eg_lift", "Erdgeschoss oder mit Lift"), ("1_2", "1. oder 2. Stock"),
                   ("3_4", "3. oder 4. Stock"), ("ab_5", "5. Stock oder höher"),
                   # Wave E P14-data-service: the lift instead of the stairs.
                   ("moebellift", "Über einen Möbellift (Außenaufzug)")],
          default="eg_lift", note_if={"1_2": "kein_lift", "3_4": "kein_lift",
                                      "ab_5": "kein_lift",
                                      "moebellift": "moebellift"},
          # Montage audit: the stairs slow the carrying, not the packing, the
          # drive or the furniture assembly.
          uplift_ops={a: ["tragen"] for a in ("1_2", "3_4", "ab_5")}),
        Q("stockwerk_einzug", "Einzug: Stockwerk ohne Lift", "choice", affects="variant",
          options=[("eg_lift", "Erdgeschoss oder mit Lift"), ("1_2", "1. oder 2. Stock"),
                   ("3_4", "3. oder 4. Stock"), ("ab_5", "5. Stock oder höher"),
                   # Wave E P14-data-service: the lift instead of the stairs.
                   ("moebellift", "Über einen Möbellift (Außenaufzug)")],
          default="eg_lift", note_if={"1_2": "kein_lift", "3_4": "kein_lift",
                                      "ab_5": "kein_lift",
                                      "moebellift": "moebellift"},
          # Montage audit: the stairs slow the carrying, not the packing, the
          # drive or the furniture assembly.
          uplift_ops={a: ["tragen"] for a in ("1_2", "3_4", "ab_5")}),
        Q("umzugstag", "Umzugstag", "choice", affects="variant",
          options=[("werktag", "Montag bis Freitag"), ("samstag", "Samstag"),
                   ("sonntag", "Sonn- oder Feiertag")],
          default="werktag"),
        Q("halteverbot", "Halteverbotszone", "choice", affects="variant",
          options=[("keine", "Nicht nötig oder selbst beantragt"),
                   ("eine", "Die Firma beantragt sie an einer Adresse"),
                   ("beide", "Die Firma beantragt sie an beiden Adressen")],
          default="keine",
          note_if={"keine": "halteverbot", "eine": "halteverbot_enthalten",
                   "beide": "halteverbot_enthalten"},
          help_de="Damit der Lkw direkt vor dem Haus parken darf."),
        Q("wm_km", "Fahrtstrecke über 30 km hinaus", "number", unit="km",
          affects="variant", default=0,
          help_de="Die ersten 30 km sind im Preis. Bei 100 km zwischen den Wohnungen bitte "
                  "70 eintragen."),
        # Wave E P14-data-service: lines ordered on the move (sources beside
        # the operations above). Defaults order nothing.
        Q("wm_moebel_stk", "Möbel ab- und aufbauen", "number", unit="Stk",
          affects="variant", default=0,
          help_de="Schränke, Betten und Regale, die die Firma zerlegt und wieder aufbaut."),
        Q("wm_klavier", "Klavier oder Flügel mitnehmen", "bool", affects="variant",
          default=False, adds={True: ["klavier"]}),
        Q("wm_versicherung", "Zusätzliche Transportversicherung", "bool",
          affects="variant", default=False, adds={True: ["versicherung"]},
          note_if={True: "versicherung_angebot"},
          help_de="Für wertvolle Möbel, Antiquitäten oder empfindliche Elektronik."),
    ],
}

# ══ Reinigung (45) ════════════════════════════════════════════════════
REINIGUNG = [
    J(key="reinigung.grundreinigung", messy=False, trade="reinigung", group="Reinigung",
      segment="Gebäudereiniger", label_de="Grundreinigung Wohnung", unit="m2",
      setup_hours=(0.5, 1.0), typical_size=(50, 140),
      # svc-15. DE band from trustlocal: 50-100 m² for 280-450 EUR, i.e.
      # 2.80-9.00 EUR/m². No AT price found; the AT band is the old one.
      market_band_at=(4, 12), market_band_de=(2.8, 9), confidence="medium",
      note_keys=["schluessel_uebergabe"],
      operations=[
          Op("reinigung", "Grundreinigung aller Flächen", "m2", (0.06, 0.13),
             material_per_unit=(0.20, 0.50)),
          # Service audit: asked for at a hand-over. Hours estimated.
          Op("backofen", "Backofen und Herd innen reinigen", "psch", (0.5, 1.0), optional=True,
             qty_from="once", material_per_unit=(2, 5), uplift_exempt=True),
          Op("kuehlschrank", "Kühlschrank innen reinigen", "psch", (0.25, 0.5), optional=True,
             qty_from="once", material_per_unit=(0.5, 1.5), uplift_exempt=True),
          Op("balkon", "Balkon oder Loggia reinigen", "psch", (0.4, 0.8), optional=True,
             qty_from="once", material_per_unit=(0.5, 1.5), uplift_exempt=True),
      ]),
    J(key="reinigung.fenster", messy=False, trade="reinigung", group="Reinigung",
      segment="Gebäudereiniger", label_de="Fensterreinigung", unit="Stk",
      setup_hours=(0.3, 0.7), typical_size=(8, 30),
      # svc-08: 7.9-9.4 EUR per Flügel was 1.5-2x the market. meister-job.de
      # Fensterreinigung (Stand 2.9.2026, DE, hourly 25-50 net): 1-flügelig
      # 2.50-6, 2-flügelig 4-10, Dachfenster 6-15 EUR per window both sides
      # incl. Rahmen; 4-6 Standardfenster/h, i.e. 0.07-0.14 h per Flügel at
      # 1.5 Flügel a window. Sprossen about +30 %. No AT source: the AT band
      # is the review's provisional 3-8 EUR. The Mindestauftrag (40-80 EUR)
      # is the trade's minimum per visit (schema.MIN_CALLOUT_NET).
      market_band_at=(3, 8), market_band_de=(2.5, 6), confidence="medium",
      note_keys=[],
      operations=[Op("fenster", "Fenster beidseitig reinigen", "Stk", (0.07, 0.14),
                     material_per_unit=(0.20, 0.60)),
                  # Wave E P14-data-service. ganz-wien.at (Reinigungsfirma,
                  # undated, ©2026, VAT not stated): Wintergarten- und
                  # Glasdachreinigung 2-4 EUR je m² Glasfläche. At the AT
                  # cleaning rate (25-42) and the default condition share
                  # that is 0.05-0.10 h per m² (no material of its own, so
                  # the answers' material shares stay on the window line).
                  Op("glasdach", "Wintergarten oder Glasdach reinigen", "m2", (0.05, 0.10),
                     qty_from="fe_glasdach_m2")]),
    J(key="reinigung.hausbetreuung", messy=False, trade="reinigung", group="Reinigung",
      # svc-16: "Stiegenhaus" and "Hausbetreuung" are Austrian; the German
      # market says Treppenhausreinigung. One label for both countries, with
      # both words. The service is sold monthly; the note gives the factor.
      # Hours: ÖNORM D 2050:2017 Tab. 1 Stiegenhäuser in Wohnhäusern inkl.
      # Gänge, Vollreinigung 65 m²/h; up to three floors are 60-90 m², i.e.
      # 0.9-1.4 h (review: 0.8-1.5). DE band: hausjournal.net 88.50 EUR a
      # month for 8 Parteien, fortnightly (≈44 per visit, 2023) to trustlocal
      # 60-89 per visit (3 floors weekly). AT: no price; old band, provisional.
      segment="Hausmeisterservice",
      label_de="Treppenhausreinigung (Stiegenhaus, pro Besuch)",
      # The German range is for three floors; no page has one for more.
      band_by_answer={"geschosse": {"bis_6": {"AT": (45, 130), "DE": None},
                                    "ueber_6": {"AT": (45, 130), "DE": None}}},
      unit="Stk", setup_hours=(0.2, 0.4), typical_size=(1, 1), no_min_callout=True,
      market_band_at=(45, 130), market_band_de=(44, 89), band_basis="total",
      confidence="medium",
      note_keys=["schluessel_uebergabe", "treppenhaus_monatlich"],
      operations=[Op("reinigung", "Treppenhaus reinigen", "Stk", (0.8, 1.5),
                     material_per_unit=(3, 8))]),
    J(key="reinigung.schaedlinge", messy=False, trade="reinigung", group="Reinigung",
      segment="Schädlingsbekämpfung", label_de="Schädlingsbekämpfung (Erstbehandlung)",
      unit="Stk", setup_hours=(0.4, 0.8), typical_size=(1, 1),
      # svc-15: DE band from ADAC (Kakerlaken 160-540, the default pest) and
      # hausjournal (single visit 150-250). AT: no price; old band.
      market_band_at=(180, 480), market_band_de=(150, 540), band_basis="total",
      confidence="low",
      note_keys=[],
      note_rules=[{"if": {"sb_nachbehandlung": [False]}, "note": "nachkontrolle"},
                  {"if": {"sb_nachbehandlung": [True]}, "note": "nachkontrolle_enthalten"}],
      no_public_price={"schaedling": ["marder"], "sb_methode": ["waerme"]},
      operations=[
          Op("befund", "Befund und Ortung", "Stk", (0.5, 1.2)),
          Op("behandlung", "Behandlung", "Stk", (1.0, 2.5),
             material_per_unit=(45, 140)),
          # Wave E P14-data-service. hausjournal.net Kammerjäger (13.3.2023):
          # Nachkontrolle 100-150 EUR. Service audit: as hours alone it was
          # longer than the first visit. Now one to two hours with the drive
          # and the price of the bait, which is what remains of the page's
          # figure (estimated split).
          Op("nachbehandlung", "Zweite Behandlung (Folgetermin)", "Stk", (1.0, 1.8),
             optional=True, qty_from="once", material_per_unit=(40, 90)),
      ]),
    # svc-14: a cleaner does not take the trades' Bauschutt away and does
    # not mask a building site, so no debris and not `messy`. Hours per the
    # review (grob 0.03-0.06, fein 0.05-0.10 h/m²); band 3.5-9 EUR/m²
    # (trustlocal 3.50-6.50; meister-job Baufeinreinigung 4-9 net).
    J(key="reinigung.bauendreinigung", messy=False, trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Bauendreinigung nach Umbau", unit="m2",
      setup_hours=(0.4, 0.8), typical_size=(50, 250),
      # meister-job.de (2.9.2026): Baugrobreinigung 2-4 EUR/m² net.
      band_by_answer={"bauphase": {"grob": {"AT": None, "DE": (2, 4)}}},
      market_band_at=(3.5, 9), market_band_de=(3.5, 9),
      confidence="medium",
      note_keys=[],
      operations=[
          Op("grob", "Grobreinigung (Baustaub, Mörtel- und Farbreste)", "m2", (0.03, 0.06)),
          # Service audit: the glass is its own line, so "no windows" takes it
          # off the quote. The split is estimated, the sum is unchanged.
          Op("fein", "Feinreinigung aller Flächen", "m2", (0.04, 0.08),
             material_per_unit=(0.25, 0.55)),
          Op("glas", "Fenster und Rahmen reinigen", "m2", (0.01, 0.02),
             material_per_unit=(0.05, 0.15)),
      ]),
    J(key="reinigung.graffiti", trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Graffiti entfernen", unit="m2",
      setup_hours=(0.4, 0.8), typical_size=(2, 20),
      # svc-15: clean-invoice gives 15-40 EUR/m²; the old top was 2x that.
      market_band_at=(15, 40), market_band_de=(15, 40),
      confidence="low",
      note_keys=[],
      operations=[
          Op("entfernung", "Graffiti entfernen, Verfahren je nach Untergrund", "m2", (0.25, 0.7),
             material_per_unit=(4, 12)),
      ]),
    # svc-07: carpet only. ÖNORM D 2050:2017 Tab. 2 Teppich Sprühextrahieren
    # 25 m²/h (0.04 h/m²; review 0.035-0.05); WKO Tirol 2026 material
    # 0.46 EUR/m². Setup carries the drive: hausjournal.net's invoices show
    # Anfahrt 55 and 62 EUR (DE, 2023), about 1-1.5 h at the cleaning rate.
    # Band 3-8 EUR/m² (trustlocal, DE); AT has no price, so the same band,
    # provisional.
    J(key="reinigung.polster", messy=False, trade="reinigung", group="Reinigung",
      # Wave E P14-data-service: the fitted carpet, cleaned where it lies;
      # a rug taken away to be washed is `reinigung.teppichwaesche`.
      segment="Reinigungsdienst", label_de="Teppichbodenreinigung vor Ort (Sprühextraktion)",
      unit="m2",
      setup_hours=(0.8, 1.4), typical_size=(8, 45),
      market_band_at=(3, 8), market_band_de=(3, 8),
      confidence="medium",
      note_keys=[],
      operations=[
          Op("spruehex", "Teppich sprühextrahieren", "m2", (0.035, 0.05),
             material_per_unit=(0.40, 0.60)),
      ]),
    # svc-07: upholstery is sold per seat. hausjournal.net Polsterreinigung
    # Sofa (16.03.2023, VAT not stated): 50-80 EUR per Sitzfläche, 3-Sitzer
    # 150-240, Anfahrt 55/62 EUR in the examples; haus-garten-test.de
    # (11.01.2024): 30-40 EUR per Sitzplatz plus travel. Band 30-80 per seat.
    # Hours 0.4-0.7 h per seat are the review's (no time source found);
    # material ≈ WKO 0.46 EUR/m² over the 1.5-3 m² of fabric a seat has
    # (seat, back, arms — an assumption). No AT price: same band, provisional.
    J(key="reinigung.polstermoebel", messy=False, trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Polstermöbelreinigung (je Sitzplatz)",
      unit="Stk", setup_hours=(0.8, 1.4), typical_size=(2, 6),
      market_band_at=(30, 80), market_band_de=(30, 80),
      confidence="low",
      note_keys=[],
      operations=[
          # Service audit: a country factor of 2 had doubled the drive as
          # well (5 to 10 hours for one sofa). The hours are estimates now and
          # the rest of the page's price per seat is its own line: the
          # machine, the cleaner and the drive's cost.
          Op("spruehex", "Polster sprühextrahieren, je Sitzplatz", "Stk", (0.35, 0.60),
             material_per_unit=(0.70, 1.40)),
          Op("geraet", "Gerät und Reinigungsmittel, je Sitzplatz", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(24, 48)),
          Op("matratze", "Matratze sprühextrahieren", "Stk", (0.4, 0.7),
             qty_from="pm_matratzen", material_per_unit=(25, 50)),
          Op("impraegnierung", "Polster imprägnieren, je Sitzplatz", "Stk", (0.10, 0.20),
             optional=True, material_per_unit=(3, 7)),
      ]),
    J(key="reinigung.tiefgarage", messy=False, trade="reinigung", group="Reinigung",
      segment="Reinigungsdienst", label_de="Tiefgaragen- und Parkflächenreinigung",
      unit="m2", setup_hours=(1.0, 2.0), typical_size=(200, 1500),
      # svc-12: band to trustlocal's 0.80-2.50 EUR/m². Service audit: 0.022 to
      # 0.05 h/m² made 850 m² a job of 21 to 54 hours. ÖNORM D 2050:2017 Tab.
      # 3 and 4: 641-2,838 m²/h behind and 2,112-3,548 m²/h on the machine.
      # The hours are that plus edges, corners and columns by hand (estimated
      # at 200-400 m²/h). What is left of the page's price is the machine,
      # its transport and the dirty water: one line, estimated.
      market_band_at=(0.8, 2.5), market_band_de=(0.8, 2.5),
      confidence="low",
      note_keys=[],
      operations=[
          Op("kehren", "Maschinell kehren, Ränder und Stützen von Hand", "m2", (0.003, 0.007)),
          Op("nass", "Nass reinigen mit Scheuersaugmaschine, Ränder von Hand", "m2",
             (0.005, 0.010), optional=True),
          Op("hochdruck", "Mit Hochdruck reinigen und Schmutzwasser aufnehmen", "m2",
             (0.010, 0.020), optional=True),
          Op("maschine", "Maschine, Transport und Schmutzwasser", "m2", (0.0, 0.0),
             kind="material", material_per_unit=(0.60, 1.70)),
          Op("etappen", "Weitere Anfahrten für Etappen", "psch", (2.0, 4.0), optional=True,
             qty_from="once"),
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
      unit="m2", setup_hours=(0.15, 0.3), typical_size=(80, 400), no_min_callout=True,
      market_band_at=(0.12, 0.30), market_band_de=(0.12, 0.32),
      confidence="medium",
      note_keys=["unterhalt_monatlich"],
      operations=[
          Op("reinigung", "Böden, Sanitär, Papierkorb", "m2", (0.004, 0.0065),
             material_per_unit=(0.01, 0.03)),
          # ÖNORM D 2050:2017 Tab. 1: Teeküchen 110 m²/h; the worktop, the
          # sink and the bins are estimated.
          Op("teekueche", "Teeküche reinigen", "psch", (0.15, 0.30), optional=True,
             qty_from="once", material_per_unit=(0.3, 0.8)),
      ]),
]

# ══ Polsterarbeiten (38) ══════════════════════════════════════════════
POLSTER = [
    J(key="polster.sofa", trade="polster", group="Polsterarbeiten",
      segment="Polsterei", label_de="Sofa neu beziehen (3-Sitzer)", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 1),
      market_band_at=(900, 2400), market_band_de=(950, 2500), band_basis="total",
      confidence="low",
      # Holz audit: the transport note follows the answer to `ps_ort`.
      note_keys=[],
      # "Beistellung des Bezugsstoffs … möglich; Materialanteil entfällt dann"
      # was printed with no way to say so; the question now removes the
      # fabric line (svc-09).
      guided_form=[
          Q("stoff_bauseits", "Bezugsstoff wird beigestellt", "bool", affects="variant",
            default=False, note_if={False: "stoff_bauseits_moeglich",
                                    True: "stoff_bauseits"}),
          # Only work in the home counts for § 35a (links_gold.py).
          Q("ps_ort", "Wo wird gepolstert?", "choice", affects="variant",
            options=[("werkstatt", "In der Werkstatt, mit Abholung"),
                     ("vor_ort", "Beim Kunden vor Ort")],
            default="werkstatt", drops={"vor_ort": ["transport"]},
            note_if={"werkstatt": "transport_werkstatt"}),
          Q("ps_fuellung", "Polsterung durchgesessen: Schaumstoff und Vlies erneuern", "bool",
            affects="variant", default=False, adds={True: ["polstermaterial"]}),
          # clean-invoice, Stand 11.02.2026: Möbelstoff 40-80, Leder 80-200 €
          # per metre. The slower cutting and sewing is an estimate.
          Q("ps_bezug", "Bezug", "choice", affects="variant",
            options=[("stoff", "Möbelstoff"), ("leder", "Leder")], default="stoff",
            material_uplift={"leder": (1.00, 1.50)}, material_uplift_ops={"leder": ["stoff"]},
            uplift={"leder": (0.10, 0.25)}, uplift_ops={"leder": ["polstern"]})],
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
          # meister-job: Polstermaterial 150 € gross in its sofa example.
          Op("polstermaterial", "Schaumstoff, Vlies und Gurte", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(100, 150), optional=True),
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
          # The per-system part of the block: what a turnkey system costs once
          # whatever its size (VZ NRW size curve, 42W-PV), 4,300-4,800 EUR net.
          # Heizung audit: one line "Fixkosten" became the electrician's hours,
          # his material and the planning, at the same 4,550 in both countries;
          # the split is an estimate. A new meter cabinet is not in it, nor are
          # the grid operator's own charges (note `netzanmeldung`).
          Op("ac", "AC-Anschluss, Messung und Inbetriebnahme durch den Elektriker", "psch",
             (10.0, 14.0), rate_trade="elektrik", qty_from="once", uplift_exempt=True),
          Op("ac_material", "AC-Material: Schutzorgane, Überspannungsschutz, Leitungen",
             "psch", (0.0, 0.0), kind="other", fee_net={"AT": [1000, 1600], "DE": [1000, 1600]}),
          Op("planung", "Planung, Netzanmeldung und Anlagendokumentation "
                        "(ohne Netzbetreiber-Entgelte)", "psch", (0.0, 0.0), kind="other",
             fee_net={"AT": [1902, 2402], "DE": [1956, 2456]}),
          # Heizung audit: was +21..71 % on the material per kWp, so a cabinet
          # cost 966 EUR at 3 kWp and 9,660 at 30. 42watt (23.12.2026):
          # Zählerschrank 1,500-5,000 EUR. The split is an estimate.
          Op("zaehlerschrank", "Zählerschrank erneuern", "psch", (10.0, 16.0),
             material_per_unit=(1300, 3000), rate_trade="elektrik", qty_from="once",
             uplift_exempt=True),
          # photovoltaik.info (29.05.2026): box 500-1,500, fitting 500-1,500.
          Op("notstrom", "Notstrom-Umschaltbox einbauen und prüfen", "psch", (5.5, 9.5),
             material_per_unit=(500, 1500), rate_trade="elektrik", qty_from="once",
             uplift_exempt=True),
          # Wave E P09b (elektrik-01): a battery installed with the system,
          # `pv_speicher_kwh` kWh. ADAC "PV-Stromspeicher" (03.12.2026):
          # hardware "300 bis 420 Euro pro Kilowattstunde"; the inverter is
          # the system's own (`module`), the hours per kWh are reasoned. Set
          # in the house, not on the roof: no roof or access uplift. 10 kWh
          # adds ≈ 3,840 EUR DE (ADAC 10 kWh device 3,100-4,200).
          Op("speicher", "Batteriespeicher", "kWh", (0.2, 0.4),
             material_per_unit=(300, 420), qty_from="pv_speicher_kwh", uplift_exempt=True),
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
      note_keys=["regie_abrechnung"],
      operations=[Op("arbeit", "Handwerkerleistung nach Aufwand", "h", (1.0, 1.0))]),
    J(key="montage.kueche", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Einbauküche montieren (Möbel und Arbeitsplatte bauseits)",
      unit="lfm", setup_hours=(0.5, 1), typical_size=(3, 8),
      market_band_at=(130, 320), market_band_de=(140, 340),
      confidence="medium",
      note_keys=["element_bauseits"],
      # mon-12: the carcasses arrive flat-packed by default (1.2-2.0 h/lfm,
      # the review's figure; IKEA charges the fit per carcass), and the old
      # kitchen's tear-out is 1.3-2.0 h/lfm with 55-110
      # kg/lfm of Sperrmüll, priced only on "Alte Küche muss zuerst raus" (`adds`).
      # Default about 193 EUR/lfm AT, 196 DE (126-210 net from clean-invoice;
      # IKEA AT about 210-250 net).
      operations=[
          # Montage audit: 0.6-1.1 h came to about 60 EUR a metre with the
          # Sperrmüll; clean-invoice asks 120-150 gross, meister-job 119.
          Op("abbau", "Alte Küche abbauen", "lfm", (1.3, 2.0),
             debris_kg_per_unit=(55, 110), debris_type="sperrmuell",
             optional=True),
          Op("aufbau", "Korpusse aus dem Bausatz aufbauen", "lfm", (1.2, 2.0)),
          Op("montage", "Korpusse setzen und ausrichten", "lfm", (0.9, 1.6)),
          Op("anschluss", "Arbeitsplatte und Anschlüsse", "lfm", (0.4, 0.9),
             material_per_unit=(12, 35)),
      ]),
    J(key="montage.fliegengitter", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker", label_de="Fliegengitter montieren (Gitter wird beigestellt)",
      unit="Stk", setup_hours=(0.15, 0.3), typical_size=(1, 6),
      # Montage audit: fitting only, as for the door and the awning beside it.
      # The one page that prices the fitting with the screen (hausjournal,
      # 2022) does not split it, and the Austrian figure was a forum post, so
      # the job has no band. Hours are estimated.
      market_band_at=None, market_band_de=None, band_basis="total",
      offer_without_band=["AT", "DE"], confidence="low",
      note_keys=[],
      operations=[
          Op("montage", "Rahmen anpassen und einsetzen", "Stk", (0.4, 1),
             material_per_unit=(3, 8)),
          # greenox-group.de: Spannrahmen 80-150 EUR ohne Montage, VAT not
          # stated (67-150 net); Rollosystem 150-300 is about the factor of
          # the `bauart` answers.
          Op("gitter", "Fliegengitter nach Maß, Lieferung", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(67, 150), optional=True),
      ]),
    J(key="montage.innentuer", trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker",
      label_de="Innentür montieren (Tür wird beigestellt)", unit="Stk",
      setup_hours=(0.3, 0.5), typical_size=(1, 3), messy=False,
      # mon-15: Einbau 1.0-1.8, Demontage 0.3-0.6, no protection setup;
      # band from clean-invoice 02/2026 (brutto): Montage only 120-200 per
      # door, with Demontage and Entsorgung 150-280. Wave D (E18): the band
      # was those gross figures (AT 120-300, DE 125-280) compared with a net
      # estimate; now net, at 20 % / 19 %: AT 100-250, DE 105-235.
      market_band_at=(100, 250), market_band_de=(105, 235), band_basis="total",
      confidence="medium",
      note_keys=["element_bauseits"],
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
      note_keys=["element_bauseits", "hoehe_hilfsmittel_aussen"],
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
      note_keys=[],
      operations=[
          Op("reparatur", "Fehler suchen und beheben", "Stk", (0.5, 1.2),
             material_per_unit=(8, 20)),
          # Montage audit: hours estimated, no page prices the opening alone.
          Op("kasten", "Rollladenkasten öffnen und wieder schließen", "Stk", (1.5, 3.0),
             material_per_unit=(10, 25), optional=True),
      ]),
    J(key="montage.schliesszylinder", messy=False, trade="montage", group="Montage & Allround",
      segment="Montageservice & Allroundhandwerker", label_de="Schließzylinder tauschen",
      unit="Stk", setup_hours=(0.15, 0.3), typical_size=(1, 3),
      market_band_at=(75, 210), market_band_de=(80, 220), band_basis="total",
      confidence="medium",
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
      # geb-10/-18: a report protects nothing and the setup is the drive and
      # reading the documents, not "Schutzmaßnahmen".
      messy=False, setup_label_de="Anfahrt und Unterlagen sichten",
      # Setup 1-1.5 h per the review (jobs.md §12).
      unit="Stk", setup_hours=(1.0, 1.5), typical_size=(1, 1),
      # meister-job.de Bausachverständiger (02.09.2026, gross): Bauschaden-
      # gutachten einfacher Fall 800-2,500 EUR ≈ 672-2,101 net (DE). The old
      # bands were higher at both ends. Service audit: the page's range, gross
      # ÷ 1.19 (DE) and ÷ 1.20 (AT, no page of its own).
      market_band_at=(667, 2083), market_band_de=(672, 2101), band_basis="total",
      confidence="low",
      note_keys=["unabhaengigkeit", "laborkosten_extra"],
      guided_form=GF["gutachter.bauschaden"],
      operations=[
          # geb-02 / rates-08: 13.7-32.8 h at 35-58 EUR/h reached the band
          # only because the rate was a third of the market. At the JVEG /
          # meister-job rates the hours are the review's: Ortstermin 2-4 h,
          # Bericht 3-8 h (written at the desk, so uplift-exempt).
          Op("ortstermin", "Ortstermin und Aufnahme", "Stk", (2.0, 4.0)),
          # Service audit: more damage is more report as well.
          Op("gutachten", "Auswertung und Gutachten", "Stk", (3.0, 8.0), answers_apply=True),
      ]),
]

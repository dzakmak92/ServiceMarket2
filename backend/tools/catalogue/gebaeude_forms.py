"""Guided forms for Dach, Heizung, Solar & more (catalogue Wave C).

All fifteen jobs of this family opened with the quantity, Zustand and Zugang
and nothing else (geb-01, int-16, cov-17). The things that move these prices
by 50-100 % — what goes on the roof, what the heat pump feeds, whether the
radiator connection fits, galvanised steel or stainless — could not be
entered, so a pro either quoted the default or abandoned the form.

Every question below changes the price or the scope (E15): an uplift on the
labour, a share on the material, or an operation dropped. The default answer
costs nothing, because the market bands are checked at the default.

**Where the numbers come from.** Where a figure was found it is cited beside
the answer. The rest is reasoned the way `pricing.py` reasons: from the
physical content of the work, deliberately conservative, and marked
"reasoned" so nobody mistakes it for a survey. Uplifts are additive on the
labour factor of the job (1.0 + Zustand + Zugang + answers); a material
share applies to every material line of the job.

Keys carry a job prefix so that no generic entry in `pricing.py` (which is
looked up by bare question key) can overwrite them.
"""
from schema import Question as Q, Operation as Op


# Service audit: where the vehicle is worked on. It was the shared access
# question and moved the labour only, so a mechanic drove out for 7 EUR. The
# drive is a line of its own now; its time is estimated.
ANFAHRT_KFZ = Op("anfahrt", "Anfahrt zum Kunden", "psch", (0.4, 0.8), kind="travel",
                 qty_from="once", optional=True, material_per_unit=(5, 15))
ANFAHRT_RAD = Op("anfahrt", "Anfahrt zum Kunden", "psch", (0.3, 0.6), kind="travel",
                 qty_from="once", optional=True, material_per_unit=(3, 8))


def _ort(key):
    return Q(key, "Wo wird gearbeitet?", "choice", affects="variant",
             options=[("werkstatt", "In der Werkstatt"), ("vor_ort", "Beim Kunden vor Ort"),
                      ("beengt", "Vor Ort und beengt (Tiefgarage, Hof)")],
             default="werkstatt", adds={"vor_ort": ["anfahrt"], "beengt": ["anfahrt"]},
             uplift={"vor_ort": (0.08, 0.18), "beengt": (0.15, 0.30)},
             help_de="Vor Ort fehlen Hebebühne und Werkzeugwand, und die Fahrt kommt dazu.")


def _hoehe(key):
    """How the glass or the wall is reached (was the shared access question)."""
    return Q(key, "Zugang zur Arbeitsfläche", "choice", affects="variant",
             options=[("leiter", "Vom Boden, von innen oder von der Leiter"),
                      ("buehne", "Hubsteiger nötig"), ("geruest", "Nur über Gerüst erreichbar")],
             default="leiter", uplift={"buehne": (0.08, 0.18), "geruest": (0.15, 0.30)},
             note_if={"leiter": "erreichbarkeit", "buehne": "hoehe_hilfsmittel",
                      "geruest": "hoehe_hilfsmittel"})

GEBAEUDE_FORMS: dict[str, list] = {

    # ══ Dach ════════════════════════════════════════════════════════════

    "dach.ziegel_umdecken": [
        # BKI Q3/2026 via schwaebisch-hall.de (gross, DE): Deckung Falzziegel
        # 58, Betonstein 52, Schiefer 151, Faserzement-Doppeldeckung 124
        # EUR/m². Roof audit: every share is scoped to the covering's own
        # lines. Unscoped, "Schiefer" made the insulation, the snow guards
        # and the asbestos removal dearer too. Schiefer is fitted to the
        # difference of 93 gross = 78 net, Betonstein to -6 gross = -5 net.
        # Biber: +40-80 % material is the earlier review's proposal.
        # Trapezblech: daibau.at 26.3-50, Faserzement 49-95 EUR/m² (AT,
        # 12.03.2026, VAT not stated; opened by the checker, the page refuses
        # automatic readers here); Faserzement sits between that and the BKI.
        Q("dz_deckung", "Neue Deckung", "choice", affects="variant",
          options=[("falzziegel", "Tondachziegel (Falzziegel)"),
                   ("betondachstein", "Betondachstein"),
                   ("biber", "Biberschwanz"),
                   ("schiefer", "Schiefer"),
                   ("faserzement_neu", "Faserzementplatten (neu, asbestfrei)"),
                   ("trapezblech", "Trapezblech")],
          default="falzziegel",
          help_de="Biber und Schiefer sind kleinformatig: mehr Stück je m² und teureres Material.",
          uplift={"biber": (0.15, 0.30), "schiefer": (0.60, 0.90),
                  "faserzement_neu": (0.0, 0.15), "trapezblech": (-0.50, -0.35)},
          material_uplift={"betondachstein": (-0.18, -0.10),
                           "biber": (0.40, 0.80), "schiefer": (1.15, 1.55),
                           "faserzement_neu": (0.20, 0.70), "trapezblech": (-0.60, -0.40)},
          uplift_ops={"biber": ["eindecken", "first_ortgang"],
                      "schiefer": ["eindecken", "first_ortgang"],
                      "faserzement_neu": ["eindecken"], "trapezblech": ["eindecken"]},
          material_uplift_ops={"betondachstein": ["eindecken"],
                               "biber": ["eindecken", "first_ortgang"],
                               "schiefer": ["eindecken", "first_ortgang"],
                               "faserzement_neu": ["eindecken"],
                               "trapezblech": ["eindecken"]}),
        # The review's proposal: Walm, Gauben, Kehlen +10-25 % labour, on
        # what is cut to the roof's shape (not on insulation or snow guards).
        Q("dz_dachform", "Dachform", "choice", affects="variant",
          options=[("sattel", "Satteldach oder Pultdach"),
                   ("walm", "Walmdach, Gauben oder Kehlen")],
          default="sattel",
          help_de="Jeder Grat und jede Kehle wird von Hand angepasst.",
          uplift={"walm": (0.10, 0.25)},
          uplift_ops={"walm": ["abdecken", "lattung_alt", "lattung", "eindecken",
                               "first_ortgang"]}),
        # Asbestos cement was banned in Austria from 1.1.1994 (Asbest-
        # verordnung BGBl 324/1990, Salzburg Merkblatt), not from 1990: a
        # sheet laid in 1992 is asbestos work. A sheet proved free of it is
        # ordinary removal (15-20 kg/m²; hours as for tiles, estimate).
        Q("dz_altdeckung", "Alte Deckung", "choice", affects="variant",
          options=[("ziegel", "Ziegel oder Betonstein"),
                   ("faserzement",
                    "Faserzementplatten (Eternit), vor 1994 verlegt oder Baujahr unbekannt"),
                   ("faserzement_asbestfrei", "Faserzementplatten, nachweislich asbestfrei")],
          default="ziegel",
          note_if={"ziegel": "abtransport", "faserzement": "faserzement_altdeckung",
                   "faserzement_asbestfrei": "abtransport"},
          adds={"faserzement_asbestfrei": ["fz_abdecken"]},
          drops={"faserzement": ["abdecken"], "faserzement_asbestfrei": ["abdecken"]}),
        # A lived-in attic needs a watertight sub-roof, not only a membrane:
        # boarding and a sealed membrane. bauprofessor.de (January 2027, net)
        # Dachschalung 24 mm 37.65-41.66 EUR/m², 0.25 h/m².
        Q("dz_unterdach", "Dachgeschoss ausgebaut oder bewohnt", "bool", affects="variant",
          default=False, adds={"True": ["unterdach"]}, drops={"True": ["unterspann"]},
          note_if={"True": "unterdach_norm"},
          help_de="Dann kommen eine Schalung und ein dichtes Unterdach unter die Deckung."),
    ],

    "dach.rinne": [
        # Roof audit: the downpipes are counted in metres (they were one
        # metre per metre of gutter) and the Standrohre by the piece (they
        # were a share of the gutter's length).
        Q("ri_fallrohr", "Fallrohre", "choice", affects="variant",
          options=[("mit", "Fallrohre werden mit erneuert"),
                   ("ohne", "Nur die Rinne, Fallrohre bleiben")],
          default="mit", drops={"ohne": ["fallrohr"]}),
        Q("ri_fallrohr_lfm", "Länge aller Fallrohre zusammen", "number", unit="lfm",
          affects="variant", default=15, ignored_if={"ri_fallrohr": ["ohne"]},
          help_de="Ein Fallrohr an einem zweistöckigen Haus hat etwa 5 bis 7 Meter."),
        # clean-invoice (11.02.2026, DE): Kupfer +100-150 %, Aluminium +20 %
        # against zinc; Kupfer 50-90 against Zink 25-45 per metre. Kunststoff
        # is reasoned: cheaper material, lighter fixing.
        Q("ri_material", "Material", "choice", affects="variant",
          options=[("zink", "Titanzink"), ("alu", "Aluminium, farbbeschichtet"),
                   ("kupfer", "Kupfer"), ("kunststoff", "Kunststoff")],
          default="zink",
          material_uplift={"alu": (0.10, 0.30), "kupfer": (1.00, 1.50),
                           "kunststoff": (-0.35, -0.20)},
          material_uplift_ops={k: ["rinne", "fallrohr"] for k in ("alu", "kupfer", "kunststoff")},
          uplift={"kunststoff": (-0.10, -0.05)},
          uplift_ops={"kunststoff": ["montage", "fallrohr"]}),
        # Estimate: an hour or two and a fitting per pipe.
        Q("ri_standrohre", "Standrohre erneuern und an die Grundleitung anschließen",
          "number", unit="Stk", affects="variant", default=0),
    ],

    "dach.flachdach": [
        # infina.at (06.08.2026, AT) Abdichtung about 60 EUR/m², mit Dämmung
        # about 120. The default is the complete renewal; the two smaller
        # scopes drop what is not done.
        Q("fd_umfang", "Umfang", "choice", affects="variant",
          options=[("komplett", "Altaufbau entfernen, neu dämmen und abdichten"),
                   ("auf_bestand", "Neue Dämmung und Abdichtung auf den Bestand"),
                   ("nur_abdichtung", "Nur neue Abdichtung auf den Bestand")],
          default="komplett",
          note_if={"komplett": "abtransport",
                   "auf_bestand": "rueckbau_nicht_enthalten",
                   "nur_abdichtung": "flachdach_nur_abdichtung"},
          drops={"auf_bestand": ["rueckbau", "altdaemmung", "dampfsperre"],
                 "nur_abdichtung": ["rueckbau", "altdaemmung", "dampfsperre", "daemmung"]},
          help_de="Auf dem Bestand heißt: der alte Aufbau ist trocken und tragfähig."),
        # Roof audit: drains and the edge were a percentage of the whole
        # roof (one drain cost 254 EUR on 50 m² and 1,017 on 200 m²). They
        # are counted now. greenox-group.de (29.12.2026, DE): Dachgully from
        # 35 EUR, Dachrandprofile 8-20 EUR/lfm; hours are estimates.
        Q("fd_gullys", "Dachgullys und Notüberläufe erneuern", "number", unit="Stk",
          affects="variant", default=0),
        Q("fd_attika_lfm", "Dachrand mit Blech neu abdecken (Attika)", "number", unit="lfm",
          affects="variant", default=0),
    ],

    # ══ Heizung ═════════════════════════════════════════════════════════

    "heizung.heizkoerper": [
        # clean-invoice.com "Heizkörper tauschen Kosten" (Stand 04/2026,
        # gross): Typ 11/22/33 incl. Montage 250-750 EUR, Typ 22 350-650,
        # Typ 22 material 120-280. Typ 11 and 33 sit either side of Typ 22;
        # the shares below put the material where that spread does.
        # Bad: 250-600 complete, material 80-250 (Heizung audit: it
        # was dearer than Typ 22). Design radiators are reasoned.
        Q("hk_typ", "Neuer Heizkörper", "choice", affects="variant",
          options=[("typ22", "Flachheizkörper Typ 22 (Standard)"),
                   ("typ11", "Flachheizkörper Typ 11 (einlagig)"),
                   ("typ33", "Flachheizkörper Typ 33 (dreilagig)"),
                   ("bad", "Badheizkörper"),
                   ("design", "Designheizkörper")],
          default="typ22",
          material_uplift={"typ11": (-0.35, -0.20), "typ33": (0.25, 0.50),
                           "bad": (-0.35, -0.10), "design": (0.80, 1.60)},
          uplift={"design": (0.05, 0.15)}),
        # Reasoned: shortening or moving the supply pipes is most of an hour
        # more per radiator.
        Q("hk_anschluss", "Anschluss", "choice", affects="variant",
          options=[("passt", "Anschlussmaß passt"),
                   ("anpassen", "Anschluss muss angepasst werden")],
          default="passt",
          uplift={"anpassen": (0.25, 0.50)}, material_uplift={"anpassen": (0.04, 0.10)}),
        # clean-invoice 04/2026: voreinstellbares Ventil 15-35 EUR, on a
        # material line of 140-320 EUR per radiator.
        Q("hk_ventil", "Thermostatventil", "choice", affects="variant",
          options=[("neu", "Neues voreinstellbares Ventil"),
                   ("bestand", "Vorhandenes Ventil bleibt")],
          default="neu", material_uplift={"bestand": (-0.15, -0.06)}),
        # Reasoned: a cast-iron radiator weighs several times a steel panel
        # and usually takes two people down the stairs.
        Q("hk_alt", "Alter Heizkörper", "choice", affects="variant",
          options=[("stahl", "Stahl-Flachheizkörper"),
                   ("guss", "Gussradiator (schwer)")],
          default="stahl", uplift={"guss": (0.10, 0.25)}),
    ],

    "heizung.fussbodenheizung": [
        # co2online.de "Fußbodenheizung Kosten" (17.06.2026): Altbau +20-30
        # EUR/m² for taking out the old screed. Heizung audit: real lines with
        # debris and a skip instead of +65..100 % on the laying hours.
        Q("fbh_untergrund", "Untergrund", "choice", affects="variant",
          options=[("frei", "Rohboden, alter Estrich ist schon entfernt"),
                   ("rueckbau", "Belag und alter Estrich müssen erst entfernt werden")],
          default="frei", note_if={"rueckbau": "fbh_rueckbau"},
          adds={"rueckbau": ["belag_alt", "estrich_alt"]}),
        # Reasoned: 10 cm instead of 15 cm is half as much pipe again and the
        # time to lay it.
        Q("fbh_abstand", "Verlegeabstand", "choice", affects="variant",
          options=[("va15", "Standard (etwa 15 cm)"),
                   ("va10", "Eng (etwa 10 cm, Bad oder Altbau)")],
          default="va15",
          uplift={"va10": (0.19, 0.38)}, uplift_ops={"va10": ["rohr"]},
          material_uplift={"va10": (0.35, 0.50)}, material_uplift_ops={"va10": ["rohr"]}),
        # Reasoned: a tacker board is cheaper than a studded board; a dry
        # system with heat-conducting plates is dearer and slower. Heizung
        # audit: on the boards only, the same money as before on all material.
        Q("fbh_system", "System", "choice", affects="variant",
          options=[("noppe", "Noppenplatte"), ("tacker", "Tackersystem"),
                   ("trocken", "Trockensystem mit Wärmeleitblechen")],
          default="noppe",
          material_uplift={"tacker": (-0.27, -0.11), "trocken": (0.68, 1.35)},
          material_uplift_ops={"tacker": ["daemmung"], "trocken": ["daemmung"]},
          uplift={"trocken": (0.10, 0.20)},
          note_if={"noppe": "estrich_folgt", "tacker": "estrich_folgt",
                   "trocken": "fbh_trocken_last"}),
    ],

    "heizung.waermepumpe": [
        # daibau.at Wärmepumpen-Kostenrechner (aktualisiert 19.12.2025, figures
        # read as gross): Luft-Wasser-WP 6-12 kW Niedertemperatur 10-20k,
        # Hochtemperatur 12-32k EUR. Midpoints 15k vs 22k: a low-temperature
        # system is about a third cheaper, mostly in the unit (cov-03).
        Q("wp_abgabe", "Wärmeabgabe im Haus", "choice", affects="variant",
          options=[("heizkoerper", "Heizkörper (höhere Vorlauftemperatur)"),
                   ("fbh", "Fußbodenheizung (Niedertemperatur)")],
          default="heizkoerper",
          material_uplift={"fbh": (-0.35, -0.20)},
          # Wave E P09a: the unit is what is cheaper, not the Fundament or the
          # installation material.
          material_uplift_ops={"fbh": ["geraet"]},
          help_de="Heizkörper brauchen eine höhere Vorlauftemperatur und meist ein größeres Gerät."),
        # Reasoned: the unit is two thirds of the material; a size step
        # moves its price by roughly 10-25 %.
        Q("wp_leistung", "Heizleistung", "choice", affects="variant",
          options=[("mittel", "9 bis 12 kW (Einfamilienhaus)"),
                   ("klein", "Bis 8 kW"),
                   ("gross", "13 bis 16 kW")],
          default="mittel",
          material_uplift={"klein": (-0.15, -0.05), "gross": (0.10, 0.25)},
          material_uplift_ops={"klein": ["geraet"], "gross": ["geraet"]},
          help_de="Richtwert bis zur Heizlastberechnung."),
        Q("wp_altanlage", "Altanlage", "choice", affects="variant",
          options=[("kessel", "Gas- oder Ölkessel ohne Tank"),
                   ("oeltank", "Ölkessel mit Tank"),
                   ("keine", "Keine Altanlage (Neubau)")],
          default="kessel",
          note_if={"oeltank": "oeltank_nicht_enthalten"},
          drops={"keine": ["demontage"]}),
        # Wave E P09a (elektrik-03, heizung-01): was a material uplift of
        # +9..30 % on every material line (+1,089..+11,880 EUR, read off a PV
        # Zählerschrank price). Now the work itself: enpal.de "Wärmepumpe
        # Kosten" (14.12.2026, VAT not stated) "Zählerschrank/Zählerplatz
        # 500-2.500 €", at the electrician's rate (op `zaehlerplatz`).
        Q("wp_zaehler", "Zählerschrank muss ertüchtigt werden", "bool",
          affects="variant", default=False, adds={"True": ["zaehlerplatz"]}),
        # Wave E P09a (elektrik-03): enpal "Elektrische Anpassungen 300-
        # 1.200 €", split out of the installation line so that a customer's
        # own electrician can take it.
        Q("wp_elektro", "Elektroanschluss der Wärmepumpe", "choice", affects="variant",
          options=[("wir", "Durch uns, inklusive Elektriker"),
                   ("kunde", "Durch den eigenen Elektriker des Auftraggebers")],
          default="wir", drops={"kunde": ["elektro_wp"]},
          note_if={"kunde": "stromanschluss_bauseits"}),
        # Wave E P09a (heizung-04): the heat source. Ground and water need no
        # outdoor Fundament but a borehole, a collector field or two wells,
        # and the brine or well circuit into the house.
        #  · Tiefenbohrung: daibau.at Wärmepumpen (19.12.2025, gross) 50-120
        #    €/m; enpal 50-80 €/m → 45-100 €/m net (op `bohrung`, per metre).
        #  · Flächenkollektor: daibau 200 m² 6.700-12.000 € (gross) → 28-60
        #    €/m² (op `kollektor`).
        #  · Wasser-Wasser: daibau "zwei 60 m tiefe Brunnen 6.000-14.000 €"
        #    (gross) → 5,000-14,000 (op `brunnen`).
        #  · The circuit lines into the house are reasoned (8-14 h, 800-1,800
        #    EUR for brine; 6-10 h, 600-1,400 EUR for a well pump circuit).
        # Bands per answer (heizung.waermepumpe.band_by_answer): enpal
        # Erdwärme 35.000-57.000, Wasser-Wasser 42.000-68.000 (DE, VAT not
        # stated); daibau Sole-Wasser 18.000-49.000, Wasser-Wasser 18.000-
        # 45.000 (AT, gross).
        Q("wp_quelle", "Wärmequelle", "choice", affects="variant",
          options=[("luft", "Luft (Außengerät)"),
                   ("sole_bohrung", "Erdwärme mit Tiefenbohrung"),
                   ("sole_kollektor", "Erdwärme mit Flächenkollektor"),
                   ("wasser", "Grundwasser (Brunnen)")],
          default="luft",
          drops={"sole_bohrung": ["fundament"], "sole_kollektor": ["fundament"],
                 "wasser": ["fundament"]},
          adds={"sole_bohrung": ["bohrung", "sole_anbindung"],
                "sole_kollektor": ["kollektor", "sole_anbindung"],
                "wasser": ["brunnen", "brunnen_anbindung", "brunnen_ausbau"]},
          note_if={"sole_bohrung": "wp_genehmigung", "wasser": "wp_genehmigung"},
          help_de="Bohrung und Brunnen brauchen in der Regel eine behördliche Genehmigung."),
        # Heizung audit: 100 m was short for the 9-12 kW of the form.
        # energiesparhaus.at (opened 1.1.2027): 50-70 W per metre, a house of
        # 10 kW "knapp 150 m"; 42watt Erdwärmesonde (8 kW) 103-307 m.
        Q("wp_bohrtiefe", "Bohrmeter gesamt (bei Tiefenbohrung)", "number", unit="m",
          affects="variant", default=150,
          ignored_if={"wp_quelle": ["luft", "sole_kollektor", "wasser"]},
          help_de="Richtwert 15 m je kW Heizleistung, je nach Boden mehr oder weniger."),
        Q("wp_kollektor", "Kollektorfläche (bei Flächenkollektor)", "number", unit="m2",
          affects="variant", default=200,
          ignored_if={"wp_quelle": ["luft", "sole_bohrung", "wasser"]}),
        # Wave E P09a (heizung-02): what test.de and the VZ found missing
        # from most offers. Heizlast: the VZ's Verfahren B "zzgl. 400-600 €"
        # (the same hours as `heizung.hydraulischer_abgleich`). Heizkörper:
        # clean-invoice Typ 22 inkl. Montage 350-650 € gross per radiator.
        # Puffer: enpal "Anpassung Heizkreis (Pufferspeicher, Hydraulik)
        # 1.000-3.000 €". The Warmwasserspeicher is split out of the unit
        # line at the same total (reasoned 1,500-2,500 of it).
        Q("wp_heizlast", "Raumweise Heizlastberechnung mitbeauftragen", "bool",
          affects="variant", default=False, adds={"True": ["heizlast"]}),
        Q("wp_heizkoerper", "Heizkörper, die gegen größere getauscht werden", "number",
          unit="Stk", affects="variant", default=0),
        Q("wp_puffer", "Pufferspeicher einbauen", "bool", affects="variant",
          default=False, adds={"True": ["puffer"]}),
        Q("wp_warmwasser", "Warmwasserspeicher", "choice", affects="variant",
          options=[("neu", "Neuer Warmwasserspeicher"),
                   ("bestand", "Vorhandener Speicher bleibt oder eigene Lösung")],
          default="neu", drops={"bestand": ["speicher"]}),
    ],

    "heizung.kaminofen": [
        # geb-20: the Bodenplatte is a fire-safety item in front of a
        # combustible floor, not a premium tier. It is in the price unless
        # the floor is not combustible.
        Q("ko_boden", "Boden vor dem Ofen", "choice", affects="variant",
          options=[("brennbar", "Brennbar (Holz, Laminat, Teppich)"),
                   ("fest", "Nicht brennbar (Fliesen, Stein)")],
          default="brennbar", drops={"fest": ["bodenplatte"]}),
        # A stove weighs 150-250 kg (jobs.md §8). Carrying it in is a line;
        # a stove already in place drops it.
        Q("ko_aufstellort", "Ofen zum Aufstellort", "choice", affects="variant",
          options=[("tragen", "Wird von uns hingetragen und aufgestellt"),
                   ("vorort", "Steht bereits am Aufstellort")],
          default="tragen", drops={"vorort": ["aufstellen"]}),
        Q("ko_anschluss", "Anschluss am Kamin", "choice", affects="variant",
          options=[("vorhanden", "Anschlussöffnung mit Wandfutter vorhanden"),
                   ("neu", "Kamin muss angebohrt werden, neues Wandfutter")],
          default="vorhanden", adds={"neu": ["anbohren"]}),
        Q("ko_rohr", "Rauchrohr", "choice", affects="variant",
          options=[("kurz", "Kurz und gerade"), ("lang", "Länger oder mit Bögen")],
          default="kurz", adds={"lang": ["rohr_lang"]}),
        Q("ko_zuluft", "Ofen braucht Luft von außen", "bool", affects="variant",
          default=False, adds={"True": ["zuluft"]}),
    ],

    # ══ Solar (hidden trade) ════════════════════════════════════════════

    "solar.pv_dach": [
        # Reasoned: hooks on a tiled roof are the slow case; trapezoidal
        # sheet takes clamps, small formats and fibre cement take care.
        Q("pv_dachart", "Dacheindeckung", "choice", affects="variant",
          options=[("ziegel", "Ziegel oder Betonstein"),
                   ("blech", "Blech- oder Trapezdach"),
                   ("klein", "Biber, Schiefer oder Faserzement")],
          default="ziegel",
          uplift={"blech": (-0.25, -0.10), "klein": (0.20, 0.45)}),
        Q("pv_zaehler", "Zählerschrank muss erneuert werden", "bool",
          affects="variant", default=False, adds={"True": ["zaehlerschrank"]}),
        # Wave E P09b (elektrik-01): the battery with the new system, priced
        # per kWh on the `speicher` line (wide3.py). Default 0: no battery,
        # as the band was checked.
        Q("pv_speicher_kwh", "Batteriespeicher dazu (kWh, 0 = ohne)", "number",
          unit="kWh", affects="variant", default=0),
        # Heizung audit.
        Q("pv_notstrom", "Notstrom bei Netzausfall (nur mit Speicher)", "bool",
          affects="variant", default=False, adds={"True": ["notstrom"]}),
    ],

    # ══ Metallbau (hidden trade) ════════════════════════════════════════

    "metallbau.gelaender": [
        # clean-invoice.com "Kosten und Kalkulation Metallbau" (11.02.2026):
        # Stahl verzinkt 200-350, Edelstahl 350-600 EUR/lfm, Glasfüllung
        # +100-200 EUR/lfm.
        Q("mb_ausfuehrung", "Ausführung", "choice", affects="variant",
          options=[("verzinkt", "Stahl feuerverzinkt"),
                   ("edelstahl", "Edelstahl"),
                   ("glas", "Edelstahl mit Glasfüllung")],
          default="verzinkt",
          material_uplift={"edelstahl": (0.80, 1.20), "glas": (1.67, 2.94)},
          material_uplift_ops={k: ["fertigung"] for k in ("edelstahl", "glas")},
          uplift={"edelstahl": (0.20, 0.40), "glas": (0.30, 0.50)},
          uplift_ops={k: ["fertigung", "montage"] for k in ("edelstahl", "glas")}),
        # Reasoned: fixing to the slab edge needs brackets; through an ETICS
        # facade it needs thermally separated special anchors.
        Q("mb_befestigung", "Befestigung", "choice", affects="variant",
          options=[("aufsatz", "Von oben aufgesetzt"),
                   ("stirn", "Seitlich an der Deckenstirn"),
                   ("wdvs", "Durch eine Wärmedämmung (Spezialanker)")],
          default="aufsatz",
          uplift={"stirn": (0.10, 0.25), "wdvs": (0.25, 0.50)},
          uplift_ops={k: ["fertigung", "montage"] for k in ("stirn", "wdvs")},
          material_uplift={"wdvs": (0.05, 0.12)},
          material_uplift_ops={"wdvs": ["fertigung"]}),
        Q("mb_demontage", "Altes Geländer demontieren und entsorgen", "bool",
          affects="variant", default=False, adds={"True": ["altes_gelaender"]}),
    ],

    # ══ Gerüst ══════════════════════════════════════════════════════════

    "geruest.standard": [
        # meister-job.de "Was kostet ein Baugerüst" (02.09.2026, DE):
        # Staubnetz about 4, Wetterplane about 6 EUR/m²; each further week
        # 0.40-1.40 EUR/m²; Dachfangnetz about 15 EUR/lfm; Konsolen 7-9
        # EUR/lfm. Roof audit: each is a line of its own. They were shares of
        # the rent and printed "Gerüstmiete 4 Wochen" at 12.44 EUR/m² for
        # twelve weeks with a net.
        Q("gr_netz", "Staubschutznetz", "bool", affects="variant", default=False,
          adds={"True": ["netz"]}),
        Q("gr_plane", "Wetterschutzplane", "bool", affects="variant", default=False,
          adds={"True": ["plane"]}),
        Q("gr_wochen", "Weitere Wochen nach den ersten vier", "number", unit="Woche",
          affects="variant", default=0),
        Q("gr_konsolen", "Konsolen zur Verbreiterung", "number", unit="lfm",
          affects="variant", default=0),
        Q("gr_fangnetz", "Dachfangnetz an der Traufe", "number", unit="lfm",
          affects="variant", default=0),
    ],

    # ══ Gutachter (hidden trade) ════════════════════════════════════════

    "gutachter.bauschaden": [
        # Estimated. Service audit: several damage patterns lengthen the visit
        # and the report; the report used to stay as it was.
        Q("ga_umfang", "Umfang", "choice", affects="variant",
          options=[("einzeln", "Ein Schadensbild"),
                   ("mehrere", "Mehrere Schadensbilder oder ganzes Gebäude")],
          default="einzeln", uplift={"mehrere": (0.30, 0.60)},
          uplift_ops={"mehrere": ["ortstermin", "gutachten"]}),
    ],

    # ══ Fahrzeuge (hidden trades) ═══════════════════════════════════════

    "kfz.service_klein": [
        # Reasoned: oil volume and specification are most of the material.
        Q("kfz_klasse", "Fahrzeugklasse", "choice", affects="variant",
          options=[("mittel", "Kompakt- und Mittelklasse"),
                   ("klein", "Kleinwagen"),
                   ("gross", "SUV, Transporter oder Sonderöl")],
          default="mittel",
          material_uplift={"klein": (-0.25, -0.10), "gross": (0.20, 0.50)}),
        _ort("kfz_ort"),
    ],

    "kfz.reifenwechsel": [
        # geb-15: Räderwechsel (complete wheels swapped) and Reifenwechsel
        # (tyres mounted on rims and balanced) are two services. The review
        # gives 0.3-0.5 h for the first and 0.6-1.0 h for the second, i.e.
        # +0.3-0.5 h on a 0.4 h base: +0.75..1.25 of the base hours.
        Q("kfz_leistung", "Leistung", "choice", affects="variant",
          options=[("raeder", "Räderwechsel (Kompletträder umstecken)"),
                   ("reifen", "Reifenwechsel (Reifen auf die Felgen montieren und wuchten)")],
          default="raeder", uplift={"reifen": (0.75, 1.25)},
          op_labels={"reifen": {"wechsel": "Reifen auf die Felgen montieren, wuchten und "
                                           "Räder montieren"}},
          note_if={"reifen": "reifen_zubehoer"}),
        # adac.de "Kosten Radwechsel" (30.10.2026): RDKS anlernen 20-50 EUR,
        # about 0.14-0.35 h at the Kfz rate, on a 0.4 h base.
        Q("kfz_rdks", "RDKS-Sensoren anlernen", "bool", affects="variant",
          default=False, uplift={"True": (0.35, 0.85)}, note_if={"True": "rdks_sensoren"}),
        _ort("kfz_ort"),
    ],

    "fahrrad.service": [
        # Service audit: 0.6 to 1.0 of the small service made the big one 26
        # EUR dearer. Decathlon AT: 69.99 and 139.99 EUR, twice as much.
        Q("fr_umfang", "Umfang", "choice", affects="variant",
          options=[("standard", "Standard-Inspektion"),
                   ("gross", "Große Inspektion (Lager und Naben zerlegen und fetten)")],
          default="standard", drops={"gross": ["service"]}, adds={"gross": ["gross"]}),
        # The review's proposal (jobs.md §15): E-Bike +0.2-0.4 h on a 0.7 h
        # base.
        Q("fr_ebike", "E-Bike (Software, Motor und Akku prüfen)", "bool",
          affects="variant", default=False, uplift={"True": (0.30, 0.55)}),
        _ort("fr_ort"),
    ],
}

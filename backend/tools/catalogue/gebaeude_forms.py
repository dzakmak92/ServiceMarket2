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
from schema import Question as Q

GEBAEUDE_FORMS: dict[str, list] = {

    # ══ Dach ════════════════════════════════════════════════════════════

    "dach.ziegel_umdecken": [
        # BKI Q3/2026 via schwaebisch-hall.de (gross, DE): Deckung Falzziegel
        # 58, Betonstein 52 EUR/m² — the covering is about 70 % of the
        # material, so Betonstein is roughly -7..-10 % of it. Biber +40-80 %
        # material and Schiefer +150 % are the review's proposal (geb-12,
        # jobs.md §1); BKI gives Schiefer 151 EUR/m² gross. The extra labour
        # for small formats (many more pieces per m²) is reasoned.
        Q("dz_deckung", "Neue Deckung", "choice", affects="variant",
          options=[("falzziegel", "Tondachziegel (Falzziegel)"),
                   ("betondachstein", "Betondachstein"),
                   ("biber", "Biberschwanz"),
                   ("schiefer", "Schiefer")],
          default="falzziegel",
          help_de="Biber und Schiefer sind kleinformatig: mehr Stück je m² und teureres Material.",
          uplift={"biber": (0.15, 0.30), "schiefer": (0.60, 1.00)},
          material_uplift={"betondachstein": (-0.10, -0.05),
                           "biber": (0.40, 0.80), "schiefer": (1.30, 1.70)}),
        # The review's proposal: Walm, Gauben, Kehlen +10-25 % labour.
        Q("dz_dachform", "Dachform", "choice", affects="variant",
          options=[("sattel", "Satteldach oder Pultdach"),
                   ("walm", "Walmdach, Gauben oder Kehlen")],
          default="sattel",
          help_de="Jeder Grat und jede Kehle wird von Hand angepasst.",
          uplift={"walm": (0.10, 0.25)}),
        # A fibre-cement roof from before 1990 is a job for a licensed
        # specialist; the roofer does not take it off and the tip does not
        # take it as Bauschutt. So the answer drops the removal outright and
        # says so, instead of pricing asbestos at the Bauschutt rate.
        Q("dz_altdeckung", "Alte Deckung", "choice", affects="variant",
          options=[("ziegel", "Ziegel oder Betonstein"),
                   ("faserzement", "Faserzementplatten (vor 1990)")],
          default="ziegel",
          note_if={"ziegel": "abtransport", "faserzement": "faserzement_altdeckung"},
          drops={"faserzement": ["abdecken"]}),
    ],

    "dach.rinne": [
        # Fallrohr used to be folded into the gutter's metre price (geb-13).
        # It is now its own line, and the customer who keeps the downpipes
        # does not pay for them.
        Q("ri_fallrohr", "Fallrohre", "choice", affects="variant",
          options=[("mit", "Fallrohre werden mit erneuert"),
                   ("ohne", "Nur die Rinne, Fallrohre bleiben")],
          default="mit", drops={"ohne": ["fallrohr"]}),
        # Kupfer +80-120 % on the material: the review's proposal (jobs.md
        # §2). Kunststoff is reasoned: cheaper material, lighter fixing.
        Q("ri_material", "Material", "choice", affects="variant",
          options=[("zink", "Titanzink"), ("kupfer", "Kupfer"),
                   ("kunststoff", "Kunststoff")],
          default="zink",
          material_uplift={"kupfer": (0.80, 1.20), "kunststoff": (-0.35, -0.20)},
          uplift={"kunststoff": (-0.10, -0.05)}),
        # Reasoned: a new Standrohr and its connection to the ground pipe is
        # an hour or two and a fitting per downpipe.
        Q("ri_standrohr", "Standrohr und Anschluss an die Grundleitung erneuern",
          "bool", affects="variant", default=False,
          uplift={"True": (0.08, 0.16)}, material_uplift={"True": (0.05, 0.12)}),
    ],

    "dach.flachdach": [
        # geb-06, jobs.md §3: infina.at (06.08.2026, AT) Abdichtung ≈60 EUR/m²,
        # mit Dämmung ≈120 EUR/m². The default is the complete renewal the
        # review priced at ≈125 EUR/m²; the two smaller scopes drop what is
        # not done.
        Q("fd_umfang", "Umfang", "choice", affects="variant",
          options=[("komplett", "Altaufbau entfernen, neu dämmen und abdichten"),
                   ("auf_bestand", "Neue Dämmung und Abdichtung auf den Bestand"),
                   ("nur_abdichtung", "Nur neue Abdichtung auf den Bestand")],
          default="komplett",
          note_if={"komplett": "abtransport",
                   "auf_bestand": "rueckbau_nicht_enthalten",
                   "nur_abdichtung": "rueckbau_nicht_enthalten"},
          drops={"auf_bestand": ["rueckbau", "dampfsperre"],
                 "nur_abdichtung": ["rueckbau", "dampfsperre", "daemmung"]},
          help_de="Auf dem Bestand heißt: der alte Aufbau ist trocken und tragfähig."),
        # Reasoned: an Attika capping in sheet metal is an edge detail of a
        # few metres per 10 m² of roof.
        Q("fd_attika", "Randabschluss (Attika)", "choice", affects="variant",
          options=[("bestand", "Bestehender Randabschluss bleibt"),
                   ("neu", "Attika-Abdeckung aus Blech erneuern")],
          default="bestand",
          uplift={"neu": (0.06, 0.14)}, material_uplift={"neu": (0.04, 0.10)}),
        Q("fd_gully", "Dachgully und Notüberlauf erneuern", "bool",
          affects="variant", default=False,
          uplift={"True": (0.03, 0.07)}, material_uplift={"True": (0.03, 0.06)}),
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
        # +100-200 EUR/lfm. Edelstahl material +80-120 % and labour +20-40 %
        # is the review's proposal (jobs.md §10); Glas adds 100-200 EUR on a
        # material line of 70-160 EUR/lfm, i.e. +87..174 % more.
        Q("mb_ausfuehrung", "Ausführung", "choice", affects="variant",
          options=[("verzinkt", "Stahl feuerverzinkt"),
                   ("edelstahl", "Edelstahl"),
                   ("glas", "Edelstahl mit Glasfüllung")],
          default="verzinkt",
          material_uplift={"edelstahl": (0.80, 1.20), "glas": (1.67, 2.94)},
          uplift={"edelstahl": (0.20, 0.40), "glas": (0.30, 0.50)}),
        # Reasoned: fixing to the slab edge needs brackets; through an ETICS
        # facade it needs thermally separated special anchors.
        Q("mb_befestigung", "Befestigung", "choice", affects="variant",
          options=[("aufsatz", "Von oben aufgesetzt"),
                   ("stirn", "Seitlich an der Deckenstirn"),
                   ("wdvs", "Durch eine Wärmedämmung (Spezialanker)")],
          default="aufsatz",
          uplift={"stirn": (0.10, 0.25), "wdvs": (0.25, 0.50)},
          material_uplift={"wdvs": (0.05, 0.12)}),
    ],

    # ══ Gerüst (hidden trade) ═══════════════════════════════════════════

    "geruest.standard": [
        # meister-job.de "Was kostet ein Baugerüst" (02.09.2026, example net):
        # Fassadengerüst 5-9 EUR/m² incl. 4 weeks, mit Netz 8-12 — +3 EUR/m²
        # on a rent line of 2.25 EUR/m² (mid) is +133 %.
        Q("gr_netz", "Netz oder Plane", "bool", affects="variant", default=False,
          material_uplift={"True": (1.33, 1.33)}),
        # Same source: Verlängerung 0.40-1.40 EUR/m² per week, on the same
        # 2.25 EUR/m² rent line (the `standzeit` note promised weekly billing
        # and no question asked for it).
        Q("gr_standzeit", "Standzeit", "choice", affects="variant",
          options=[("w4", "4 Wochen (im Preis)"), ("w6", "6 Wochen"),
                   ("w8", "8 Wochen"), ("w12", "12 Wochen")],
          default="w4",
          material_uplift={"w6": (0.36, 1.24), "w8": (0.71, 2.49),
                           "w12": (1.42, 4.98)}),
    ],

    # ══ Gutachter (hidden trade) ════════════════════════════════════════

    "gutachter.bauschaden": [
        # Reasoned: several damage patterns mean a longer site visit; the
        # report hours are uplift-exempt, so only the visit moves.
        Q("ga_umfang", "Umfang", "choice", affects="variant",
          options=[("einzeln", "Ein Schadensbild"),
                   ("mehrere", "Mehrere Schadensbilder oder ganzes Gebäude")],
          default="einzeln", uplift={"mehrere": (0.50, 1.00)}),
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
    ],

    "kfz.reifenwechsel": [
        # geb-15: Räderwechsel (complete wheels swapped) and Reifenwechsel
        # (tyres mounted on rims and balanced) are two services. The review
        # gives 0.3-0.5 h for the first and 0.6-1.0 h for the second, i.e.
        # +0.3-0.5 h on a 0.4 h base: +0.75..1.25 of the base hours.
        Q("kfz_leistung", "Leistung", "choice", affects="variant",
          options=[("raeder", "Räderwechsel (Kompletträder umstecken)"),
                   ("reifen", "Reifenwechsel (Reifen auf die Felgen montieren und wuchten)")],
          default="raeder", uplift={"reifen": (0.75, 1.25)}),
        # adac.de "Kosten Radwechsel" (30.10.2026): RDKS anlernen 20-50 EUR,
        # about 0.14-0.35 h at the Kfz rate, on a 0.4 h base.
        Q("kfz_rdks", "RDKS-Sensoren anlernen", "bool", affects="variant",
          default=False, uplift={"True": (0.35, 0.85)}),
    ],

    "fahrrad.service": [
        # Reasoned, bounded by bike-magazin (31.10.2025): "Länger als zwei
        # Stunden dauert ein Service in der Regel nicht."
        Q("fr_umfang", "Umfang", "choice", affects="variant",
          options=[("standard", "Standard-Inspektion"),
                   ("gross", "Große Inspektion (Lager und Naben zerlegen und fetten)")],
          default="standard", uplift={"gross": (0.60, 1.00)}),
        # The review's proposal (jobs.md §15): E-Bike +0.2-0.4 h on a 0.7 h
        # base.
        Q("fr_ebike", "E-Bike (Software, Motor und Akku prüfen)", "bool",
          affects="variant", default=False, uplift={"True": (0.30, 0.55)}),
    ],
}

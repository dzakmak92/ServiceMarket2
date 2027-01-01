"""Heizung, Wave E P09a: the heat jobs the catalogue could not price.

Six jobs a heating installer sells every week and the picker did not offer
(catalogue Wave E, package P09a; findings heizung-05, -07, -10, -15,
fliesen_boden-08, bundles_upsell-13):

  · heizung.wartung — the yearly service of a heat pump, an oil or a pellet
    boiler. Gas stays on `sanitaer.therme_wartung`, whose key, price and
    contract are unchanged.
  · heizung.oeltank_entsorgen — the job `wp_altanlage = oeltank` and the
    note `oeltank_nicht_enthalten` point at.
  · heizung.pelletheizung — a pellet boiler with store, feed and buffer.
  · heizung.kamin_sanieren — a flue liner pulled into an existing chimney.
  · heizung.fbh_fraesen — underfloor heating milled into the existing screed.
  · heizung.heizungspruefung — the check and optimisation of an older
    water-based heating system; in Germany the one § 60b GModG (formerly
    GEG) requires.

Every page cited was opened for this change (24.12.2026); the structured
sources sit in `sources.py` (block "Wave E P09a"), with the figure as the
page states it, its date and VAT basis. Hours are fitted so that the default
answers land inside both bands at the catalogue's own rates (heizung AT
77-125, DE 68-112; elektrik AT 68-115, DE 62-112), measured the way the app
measures (`engine.band_check`).

**How a band is set when the page does not say net or gross** (as in
`heizung_klima.py`): the lower end reads the figure as gross (÷ 1.20 AT,
÷ 1.19 DE), the upper end as net, so either reading lies inside it. A figure
stated as gross is converted.

**No band without a page for that country.** Where only one country has a
price page, the other country's band is None: the job prices at that
country's rates and its card shows "low" confidence.

Question keys carry a job prefix (hw_, ot_, pe_, ks_, ff_, hp_) so that no
generic entry in `pricing.py` can overwrite them.
"""
from schema import JobType as J, Operation as Op, Question as Q

G_HZ, S_HZ = "Heizung", "Heizungsinstallateur"

HEIZUNG_GOLD = [
    # ══ Wartung: Wärmepumpe, Öl, Pellets (heizung-10) ══════════════════════
    #
    # Per visit, one appliance. Default Wärmepumpe because that is the
    # service an installation of `heizung.waermepumpe` starts
    # (recur.INSTALL_SERVICE prices the service job at its defaults).
    #
    # Bands (sources.py, Wave E P09a):
    #  · DE Wärmepumpe 92-330: co2online "Heizungswartung" (05.05.2026, VAT
    #    not stated) Wärmepumpe 110-220 € → 110 / 1.19 = 92; Daikin
    #    Wartungsauftrag WP 2026 (incl. 19 % MwSt.) bis 20 kW 242,76 € =
    #    204 net plus Auftragspauschale 172,55 € = 145 net → 349 net; the band
    #    top 330 sits between the two Daikin sizes with the Pauschale
    #    (bis 8 kW: 181 + 145 = 326 net).
    #  · AT Wärmepumpe 120-270: daibau.at Heizungsreparatur (2026, VAT not
    #    stated) "Wärmepumpe Wartung" projects 144-240 € → 144 / 1.2 = 120;
    #    Mitterhuemer Wartungsvereinbarung WP 2026 "Einzelwartung ab € 320,00
    #    inkl. MWSt." = 266.67 net.
    #  · DE Öl 101-260 and Pellet 92-370: co2online Öl 120-260, Pellet
    #    110-370 (Ø 215). No Austrian page prices them: AT None.
    # Default DE ≈ 173, AT ≈ 192; Öl DE ≈ 225; Pellet DE ≈ 256.
    J(key="heizung.wartung", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Heizungswartung (Wärmepumpe, Gas, Öl, Pellets)", unit="Stk",
      messy=False, setup_hours=(0.4, 0.6), typical_size=(1, 1),
      setup_label_de="Anfahrt",
      market_band_at=(120, 270), market_band_de=(92, 330), band_basis="total",
      confidence="high",
      note_keys=["heizung_teile_nach_befund", "wartungsvertrag"],
      # Heizung audit: gas is here too, because a heating firm does not see
      # the Sanitär catalogue. DE 67-220: co2online Gas 80-220; AT: the band of
      # `sanitaer.therme_wartung`.
      band_by_answer={"hw_typ": {
          "gas": {"AT": (170, 280), "DE": (67, 220)},
          "oel": {"AT": None, "DE": (101, 260)},
          "pellet": {"AT": None, "DE": (92, 370)}}},
      guided_form=[
          Q("hw_typ", "Wärmeerzeuger", "choice", affects="variant",
            options=[("waermepumpe", "Wärmepumpe"),
                     ("gas", "Gastherme oder Gaskessel"),
                     ("oel", "Ölkessel"),
                     ("pellet", "Pelletkessel")],
            default="waermepumpe",
            # co2online: Öl Ø 160 and Pellet Ø 215 against Wärmepumpe Ø 140.
            # The difference is the burner and the combustion chamber; the
            # hours below are fitted to it.
            adds={"gas": ["gasbrenner"], "oel": ["brenner"], "pellet": ["brennraum"]}),
          # Reasoned, the same as `sanitaer.therme_wartung/letzte`
          # (pricing.py): an overdue service is more cleaning and more parts.
          Q("hw_letzte", "Letzte Wartung", "choice", affects="variant",
            options=[("unter_2j", "Vor unter 2 Jahren"),
                     ("ueber_2j", "Vor über 2 Jahren / unbekannt")],
            default="unter_2j", note_if={"ueber_2j": "wartungsstau"},
            uplift={"ueber_2j": (0.15, 0.30)},
            material_uplift={"ueber_2j": (0.15, 0.35)},
            material_uplift_ops={"ueber_2j": ["kleinmaterial"]}),
          # Heizung audit; time and test material are estimates.
          Q("hw_wasser", "Heizungswasser mitprüfen", "bool", affects="variant",
            default=False, adds={"True": ["wasserprobe"]}),
      ],
      operations=[
          Op("wartung", "Wartung nach Herstellervorgabe: Sichtprüfung, Reinigung, "
                        "Funktions- und Dichtheitsprüfung, Wartungsprotokoll", "Stk",
             (1.0, 1.4)),
          Op("kleinmaterial", "Kleinmaterial und Dichtungen", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(10, 30)),
          Op("gasbrenner", "Gasbrenner und Wärmetauscher reinigen, Abgaswerte messen", "Stk",
             (0.15, 0.30), material_per_unit=(8, 20)),
          Op("wasserprobe", "Heizungswasser prüfen (Härte, pH-Wert, Leitfähigkeit)", "Stk",
             (0.2, 0.4), material_per_unit=(5, 15)),
          Op("brenner", "Ölbrenner reinigen, Düse und Ölfilter tauschen, "
                        "Verbrennung einstellen und Abgaswerte messen", "Stk",
             (0.2, 0.4), material_per_unit=(15, 35)),
          Op("brennraum", "Brennraum, Heizflächen und Austragung reinigen, "
                          "Asche entsorgen, Abgaswerte messen", "Stk",
             (0.5, 0.9), material_per_unit=(10, 30)),
      ]),

    # ══ Öltank entsorgen (heizung-05) ═════════════════════════════════════
    #
    # One tank in the cellar, cleaned, cut up where it is steel, carried out
    # and disposed of with a certificate. Bands (sources.py):
    #  · AT: energie-noe Ratgeber Öltankentsorgung (PDF 08/2020, VAT not
    #    stated): Kunststofftank 300-1.700, Stahltank 400-2.000, Erdtank
    #    600-4.000 → lower ends / 1.2.
    #  · DE: 42watt.de "Öltank entsorgen" (16.10.2026, VAT not stated):
    #    Kunststoff 1.000 l 350-700, 5.000-6.000 l 450-950; Stahl 1.000 l
    #    700-1.000, geschweißt 1.000-1.500; Erdtank 1.000 l 950-2.500,
    #    Stilllegung und Verfüllung 1.800-4.000 → lower ends / 1.19.
    # Restöl: 42watt 150-500 € je angefangene 1.000 l.
    # Default DE ≈ 576, AT ≈ 635; Stahl DE ≈ 904; Erdtank DE ≈ 1,746.
    J(key="heizung.oeltank_entsorgen", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Öltank entsorgen", unit="Stk", messy=False,
      setup_hours=(0.8, 1.2), typical_size=(1, 1), setup_label_de="Anfahrt und Einrichten",
      market_band_at=(250, 1700), market_band_de=(294, 950), band_basis="total",
      confidence="medium",
      band_by_answer={"ot_typ": {
          # Heizung audit: with the size asked, up to 10,000 l (1,700).
          "stahl": {"AT": (333, 2000), "DE": (588, 1700)},
          "erdtank": {"AT": (500, 4000), "DE": (798, 4000)}}},
      note_keys=["oeltank_fachbetrieb_de"],
      guided_form=[
          Q("ot_typ", "Art des Tanks", "choice", affects="variant",
            options=[("kunststoff", "Kunststofftank im Keller"),
                     ("stahl", "Stahltank im Keller (wird vor Ort zerlegt)"),
                     ("erdtank", "Erdtank im Garten")],
            default="kunststoff", note_if={"erdtank": "oeltank_erdtank"},
            adds={"stahl": ["zerlegen"], "erdtank": ["erdtank"]}),
          # Heizung audit: 42watt (16.10.2026) Kunststoff 1.000 l 350-700,
          # 5.000-6.000 l 450-950, 10.000 l 950-1.250; Stahl 1.000 l 700-1.000,
          # 10.000 l 950-1.700; Erdtank 1.000 l 950-2.500, 5.000-10.000 l
          # 1.400-3.500. The price was the middle size; the shares follow.
          Q("ot_groesse", "Tankgröße (bei mehreren Tanks alle zusammen)", "choice",
            affects="variant",
            options=[("bis_1500", "Bis 1.500 Liter"), ("bis_6000", "Bis 6.000 Liter"),
                     ("bis_10000", "Bis 10.000 Liter")],
            default="bis_6000",
            uplift={"bis_1500": (-0.25, -0.15), "bis_10000": (0.45, 0.75)},
            material_uplift={"bis_1500": (-0.25, -0.15), "bis_10000": (0.45, 0.75)},
            uplift_ops={k: ["absaugen", "demontage", "zerlegen", "erdtank"]
                        for k in ("bis_1500", "bis_10000")},
            material_uplift_ops={k: ["entsorgung", "zerlegen", "erdtank"]
                                 for k in ("bis_1500", "bis_10000")}),
          # Was a number "in angefangenen 1.000 Litern": whoever typed litres
          # paid for thousands of them.
          Q("ot_rest", "Restöl im Tank", "choice", affects="variant",
            options=[("leer", "Tank ist leer oder das Öl wird weiterverwendet"),
                     ("bis_1000", "Bis 1.000 Liter"), ("bis_2000", "Bis 2.000 Liter"),
                     ("bis_3000", "Bis 3.000 Liter"), ("mehr", "Mehr als 3.000 Liter")],
            default="leer",
            adds={"bis_1000": ["restoel"], "bis_2000": ["restoel_2"],
                  "bis_3000": ["restoel_3"], "mehr": ["restoel_4"]},
            note_if={"mehr": "oeltank_restoel_menge"}),
      ],
      operations=[
          Op("absaugen", "Tank absaugen, Ölschlamm entfernen und Tank reinigen", "Stk",
             (1.5, 2.5)),
          Op("demontage", "Tank, Leitungen und Armaturen demontieren und abtransportieren",
             "Stk", (1.5, 2.5), debris_kg_per_unit=(60, 150), debris_type="metall"),
          Op("entsorgung", "Entsorgung ölverschmutzter Reststoffe", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(60, 120)),
          Op("nachweis", "Reinigungs- und Entsorgungsnachweis ausstellen", "Stk",
             (0.3, 0.5)),
          # 42watt: Stahl 1.000 l 700-1.000 against Kunststoff 350-700, the
          # difference is cutting the tank up where it stands.
          Op("zerlegen", "Stahltank vor Ort zerlegen (Kaltschnitt)", "Stk", (2.5, 4.0),
             material_per_unit=(20, 50)),
          # 42watt: Erdtank 950-2.500, Stilllegung und Verfüllung 1.800-4.000.
          Op("erdtank", "Erdtank freilegen und ausbauen oder stilllegen und verfüllen",
             "Stk", (6.0, 10.0), material_per_unit=(300, 600)),
          # 130-400 EUR and 0.2-0.3 h per 1,000 litres; above 3,000: four to five.
          *[Op(k, f"Restöl abpumpen und entsorgen ({words})", "Stk",
               (round(0.2 * lo, 1), round(0.3 * hi, 1)), material_per_unit=(130 * lo, 400 * hi))
            for k, words, lo, hi in (
                ("restoel", "bis 1.000 Liter", 1, 1), ("restoel_2", "bis 2.000 Liter", 2, 2),
                ("restoel_3", "bis 3.000 Liter", 3, 3), ("restoel_4", "mehr als 3.000 Liter", 4, 5))],
      ]),

    # ══ Pelletsheizung einbauen (heizung-07) ══════════════════════════════
    #
    # A pellet boiler up to 15 kW in an existing house, with store, feed,
    # buffer, flue and commissioning. DE band 15,100-33,000: aroundhome
    # "Pelletheizung" (12.08.2026, Stand April 2026, VAT not stated) "18.000-
    # 32.000 €" → 18,000 / 1.19 = 15,126; BKI via Schwäbisch Hall (Q3/2026,
    # netto) Pellet bis 15 kW Altbau 29.000, Neubau 27.500, incl. "Einbau
    # ohne weitere Abbruch- und Umbaumaßnahmen" → top 33,000 (the BKI 25 kW
    # Altbau figure). bis 25 kW: BKI 31.000 / 33.000, band 24,000-38,000.
    # The components are aroundhome's: Kessel 9.000-15.000, Pelletlager
    # 1.000-3.000, Fördersystem 1.000-2.000, Pufferspeicher 1.500-3.000,
    # Montage 4.000-6.000, Schornstein 1.500-3.000.
    # AT: no installed price with a date and VAT was found (the ÖkoFEN
    # page "16.000-22.000 €" is undated), so no AT band.
    # Default DE ≈ 28,000 (BKI 29,000 ± 15 %).
    J(key="heizung.pelletheizung", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Pelletsheizung einbauen", unit="Stk",
      setup_hours=(2.0, 4.0), typical_size=(1, 1),
      market_band_at=None, market_band_de=(15100, 33000), band_basis="total",
      confidence="high",
      # Heizung audit: the electrical connection is in the Montage line.
      note_keys=["foerderung", "rauchfangkehrer", "heizlastberechnung"],
      band_by_answer={"pe_leistung": {"bis_25": {"AT": None, "DE": (24000, 38000)}}},
      guided_form=[
          Q("pe_altanlage", "Altanlage", "choice", affects="variant",
            options=[("kessel", "Gas- oder Ölkessel ohne Tank"),
                     ("oeltank", "Ölkessel mit Tank"),
                     ("keine", "Keine Altanlage (Neubau)")],
            default="kessel",
            note_if={"oeltank": "oeltank_nicht_enthalten"},
            drops={"keine": ["demontage"]}),
          # BKI: bis 25 kW 33.000 against bis 15 kW 29.000 (Altbau): +4,000,
          # about a third of the boiler.
          Q("pe_leistung", "Heizleistung", "choice", affects="variant",
            options=[("bis_15", "Bis 15 kW (Einfamilienhaus)"),
                     ("bis_25", "16 bis 25 kW (großes Haus)")],
            default="bis_15",
            material_uplift={"bis_25": (0.20, 0.45)},
            material_uplift_ops={"bis_25": ["kessel"]},
            help_de="Richtwert bis zur Heizlastberechnung."),
          # Reasoned: a chimney that already takes a solid-fuel flue needs
          # only the connection; the liner line goes.
          Q("pe_abgas", "Abgasweg", "choice", affects="variant",
            options=[("einziehen", "Neues Abgasrohr in den Kamin einziehen"),
                     ("geeignet", "Kamin ist für Pellets geeignet, nur Anschluss")],
            default="einziehen",
            drops={"geeignet": ["abgas"]}, adds={"geeignet": ["abgas_anschluss"]}),
          # Heizung audit: the hot water was not mentioned at all. Tank as on
          # the heat pump, hours an estimate.
          Q("pe_warmwasser", "Warmwasserspeicher", "choice", affects="variant",
            options=[("bestand", "Vorhandener Speicher bleibt oder eigene Lösung"),
                     ("neu", "Neuer Warmwasserspeicher")],
            default="bestand", adds={"neu": ["warmwasser"]},
            note_if={"bestand": "warmwasser_nicht_enthalten"}),
      ],
      operations=[
          Op("demontage", "Altanlage demontieren", "Stk", (6.0, 10.0),
             debris_kg_per_unit=(150, 350), debris_type="metall"),
          Op("kessel", "Pelletkessel bis 15 kW inkl. Regelung", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(9000, 15000)),
          Op("lager", "Pelletlager (Gewebesilo oder Lagerraum-Ausbau)", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(1000, 3000)),
          Op("zufuehrung", "Pelletzuführung (Saug- oder Schneckenaustragung)", "Stk",
             (0.0, 0.0), kind="material", material_per_unit=(1000, 2000)),
          Op("puffer", "Pufferspeicher", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(1500, 3000)),
          Op("warmwasser", "Warmwasserspeicher einbauen und anschließen", "Stk", (3.0, 5.0),
             material_per_unit=(1500, 2500)),
          Op("montage", "Aufstellung, hydraulische Einbindung und Elektroanschluss", "Stk",
             (40, 60), material_per_unit=(500, 1200)),
          Op("abgas", "Abgasrohr aus Edelstahl in den Kamin einziehen und anschließen", "Stk",
             (6.0, 10.0), material_per_unit=(900, 2000)),
          Op("abgas_anschluss", "Rauchrohr zum vorhandenen Kamin anschließen", "Stk",
             (1.5, 2.5), material_per_unit=(100, 250)),
          Op("inbetriebnahme", "Inbetriebnahme, Einregulierung und Einweisung", "Stk",
             (4.0, 6.0)),
      ]),

    # ══ Kamin sanieren: Abgasrohr einziehen (heizung-15) ═════════════════
    #
    # Per metre of chimney. Bands (sources.py):
    #  · AT 83-240: daibau.at Kaminsanierung (2026, VAT not stated)
    #    Edelstahlspule Ø 180 mm 100-140 €/lm → 100 / 1.2 = 83; projects
    #    "Rauchfangsanierung, ca. 5-10 m" 1.080-1.800 € → 1,800 / 7.5 m = 240.
    #  · DE 84-354: clean-invoice "Schornstein sanieren" (Stand Februar 2026,
    #    VAT not stated) Edelstahlrohr einwandig einziehen 100-240 €/m →
    #    100 / 1.19 = 84; versotteter Schornstein, 8 m, gesamt 1.310-2.830 €
    #    → 2,830 / 8 = 354.
    # Kunststoff (PPs) for a condensing boiler: clean-invoice 60-120 €/m
    # against 100-240 for steel, the material line about 40 % lower.
    # Default (9 m) DE ≈ 187 €/m, AT ≈ 200 €/m.
    J(key="heizung.kamin_sanieren", trade="heizung", group=G_HZ, segment="Kaminbau",
      label_de="Kamin sanieren: Abgasrohr einziehen", unit="lfm",
      setup_hours=(1.0, 2.0), typical_size=(6, 12),
      market_band_at=(83, 240), market_band_de=(84, 354), band_basis="per_unit",
      confidence="medium",
      note_keys=["rauchfangkehrer"],
      guided_form=[
          Q("ks_laenge", "Länge des Kamins (vom Anschluss bis über Dach)", "number",
            unit="lfm", affects="qty", default=9),
          Q("ks_material", "Abgasrohr", "choice", affects="variant",
            options=[("edelstahl", "Edelstahl (Holz, Pellets, Öl)"),
                     ("kunststoff", "Kunststoff (für Brennwertgeräte)")],
            default="edelstahl",
            material_uplift={"kunststoff": (-0.50, -0.30)},
            material_uplift_ops={"kunststoff": ["rohr"]}),
          # Heizung audit: meister-job (1.1.2027, VAT not stated) cover
          # 20-180, chimney head 500-1,500 labour, soaked chimney 700-1,200.
          Q("ks_kopf", "Kaminkopf über dem Dach", "choice", affects="variant",
            options=[("bleibt", "In Ordnung, bleibt so"),
                     ("abdeckung", "Neue Abdeckung gegen Regen"),
                     ("sanieren", "Verwittert, muss saniert werden")],
            default="bleibt", adds={"abdeckung": ["abdeckung"], "sanieren": ["kopf"]},
            note_if={"sanieren": "geruest_erforderlich"}),
          Q("ks_versottet", "Kamin ist feucht oder versottet", "bool", affects="variant",
            default=False, adds={"True": ["versottung"]}),
      ],
      operations=[
          Op("rohr", "Abgasrohr mit Abstandshaltern in den Kamin einziehen", "lfm",
             (0.35, 0.6), material_per_unit=(35, 70)),
          Op("anschluss", "Mündungsabschluss, Reinigungsöffnung und Anschluss am "
                          "Wärmeerzeuger", "Stk", (2.0, 4.0), material_per_unit=(150, 350),
             qty_from="once"),
          Op("abdeckung", "Kaminabdeckung liefern und montieren", "Stk", (0.5, 1.0),
             material_per_unit=(20, 180), qty_from="once"),
          Op("kopf", "Kaminkopf sanieren (mauern und verputzen)", "Stk", (5.0, 14.0),
             material_per_unit=(60, 200), qty_from="once"),
          Op("versottung", "Versotteten Kamin trocknen und abdichten", "Stk", (3.0, 5.0),
             material_per_unit=(320, 750), qty_from="once"),
      ]),

    # ══ Fußbodenheizung einfräsen (fliesen_boden-08) ═════════════════════
    #
    # Per m² heated floor, channels milled into the existing screed, pipe
    # laid and the channels filled; no new screed, no build-up. co2online
    # "Fußbodenheizung fräsen" (08.05.2026, VAT not stated), table "Kosten
    # fürs Fräsen im Einfamilienhaus": alten Bodenbelag entfernen 5-20 €/m²,
    # fräsen und Rohre verlegen 20-60 €/m², Heizungsanschluss 300-1.500 €,
    # verfüllen 5-10 €/m², insgesamt 30-90 €/m² + 300-1.500 €. "Pro Raum mit
    # 15 bis 25 m² ist mit etwa 4 bis 8 Stunden zu rechnen."
    # DE band 25-136 €/m² at the app's 32.5 m²: 30 / 1.19 = 25 to
    # 90 + 1,500 / 32.5 = 136. No Austrian page: no AT band.
    # Default DE ≈ 86 €/m².
    J(key="heizung.fbh_fraesen", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Fußbodenheizung einfräsen", unit="m2",
      setup_hours=(1.0, 1.5), typical_size=(15, 50),
      market_band_at=None, market_band_de=(25, 136), band_basis="per_unit",
      confidence="medium",
      note_keys=["fbh_fraesen_pruefung"],
      guided_form=[
          Q("ff_flaeche", "Beheizte Fläche", "number", unit="m2", affects="qty",
            default=32.5),
          # co2online: alten Bodenbelag entfernen 5-20 €/m².
          Q("ff_belag", "Alter Bodenbelag muss vorher entfernt werden", "bool",
            affects="variant", default=False, adds={"True": ["belag"]},
            note_if={"True": "asbest_vor_1990"}),
      ],
      operations=[
          Op("belag", "Alten Bodenbelag entfernen", "m2", (0.06, 0.15),
             debris_kg_per_unit=(5, 15)),
          Op("fraesen", "Rohrkanäle in den Estrich fräsen und absaugen", "m2",
             (0.18, 0.28), material_per_unit=(3, 6), debris_kg_per_unit=(5, 10)),
          Op("rohr", "Heizrohr einlegen und befestigen", "m2", (0.04, 0.08),
             material_per_unit=(5, 9), waste_factor=0.05),
          Op("verfuellen", "Kanäle verfüllen und glätten", "m2", (0.04, 0.07),
             material_per_unit=(2, 4)),
          Op("anschluss", "Heizkreisverteiler setzen, an die Heizung anschließen, "
                          "Druckprobe", "Stk", (3.0, 6.0), material_per_unit=(250, 700),
             qty_from="once"),
      ]),

    # ══ Heizungsprüfung und -optimierung (bundles_upsell-13) ══════════════
    #
    # One water-based heating system that is not a heat pump. § 60b of the
    # Gebäudemodernisierungsgesetz (GModG; the GEG renamed by the amendment of
    # 23.07.2026, in force 29.07.2026 per Verbraucherzentrale and Viessmann),
    # read 24.12.2026 on lxgesetze.de/gmodg/60b (gesetze-im-internet.de
    # answered 503): in Gebäuden mit mindestens sechs
    # Wohnungen oder Nutzungseinheiten; eingebaut nach dem 30.09.2009 binnen
    # eines Jahres nach Ablauf von 15 Jahren, davor bis zum 30.09.2027. Die
    # Prüfung umfasst (Abs. 1 Satz 3) die Einstellung des Wärmeerzeugers, die
    # Umwälzpumpe, die Dämmung von Rohrleitungen und Armaturen und die
    # Absenkung der Vorlauftemperatur; das Ergebnis ist schriftlich
    # festzuhalten (Abs. 5). The legal sentence is printed only on German
    # quotes (note `heizungspruefung_60b`, de_country DE), with "bitte
    # prüfen" because the law was amended in July 2026.
    # DE band 84-180: EnBW "Heizungscheck" (22.01.2026, VAT not stated) "Für
    # die reine Prüfung ... zwischen 100 und 180 Euro". AT: no page, no band.
    # Default DE ≈ 162.
    J(key="heizung.heizungspruefung", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Heizungsprüfung und Heizungsoptimierung", unit="Stk", messy=False,
      setup_hours=(0.4, 0.6), typical_size=(1, 1), setup_label_de="Anfahrt",
      market_band_at=None, market_band_de=(84, 180), band_basis="total",
      confidence="medium",
      note_keys=["heizungspruefung_60b"],
      guided_form=[
          # Reasoned: EnBW's range depends "je nach Region und Anlagengröße";
          # a larger plant room takes longer to check.
          Q("hp_anlage", "Größe der Anlage", "choice", affects="variant",
            options=[("klein", "Bis etwa 50 kW (bis mittleres Mehrfamilienhaus)"),
                     ("gross", "Größer, mehrere Kessel oder Heizkreise")],
            default="klein", uplift={"gross": (0.30, 0.60)}),
          # Reasoned: the optimisation the check finds (Heizkurve, Pumpe,
          # Absenkung) set on the same visit, about an hour.
          Q("hp_optimierung", "Einstellungen gleich beim Termin optimieren", "bool",
            affects="variant", default=False, adds={"True": ["optimierung"]}),
      ],
      operations=[
          Op("pruefung", "Prüfung von Wärmeerzeuger, Umwälzpumpe, Dämmung und "
                         "Vorlauftemperatur", "Stk", (0.8, 1.1)),
          Op("bericht", "Prüfergebnis schriftlich dokumentieren", "Stk", (0.2, 0.3),
             uplift_exempt=True),
          Op("optimierung", "Heizkurve, Pumpe und Absenkzeiten einstellen", "Stk",
             (0.8, 1.2)),
      ]),
]

GOLD_KEYS = {j.key for j in HEIZUNG_GOLD}

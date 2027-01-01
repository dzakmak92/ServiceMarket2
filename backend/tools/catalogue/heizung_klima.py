"""Heizung und Klima — new templates (catalogue Wave D; cov-01, cov-02, int-16).

Heizung is a STRATEGY pilot trade and had no emergency job, no service job
and no Klima job at all: the winter call ("die Heizung geht nicht"), the
autumn call ("Heizkörper entlüften") and the summer call ("Klimaanlage
einbauen") — the most-requested job on daibau.at — could not be priced.

Every source below was opened for this change (24.12.2026). Sources are in
the structured form all Wave D agents share: url, the figure as the page
states it, unit, date, VAT basis ("unknown" where the page does not say),
country.

**How a band is set when the page does not say net or gross.** The band's
lower end reads the figure as gross (÷ 1.20 AT, ÷ 1.19 DE) and its upper end
as net, so either reading lies inside it. A figure that is stated as gross
is converted.

**AT where only a German price exists.** Thermostatventile and the
hydraulischer Abgleich have no Austrian price page. Their AT band keeps the
DE lower end and scales the DE upper end by 1.29, the ratio of the AK Wien
2026 Installateur Monteur average (123.56 gross = 102.97 net) to the middle
of the ADAC 10/2026 German Heizungsmonteur rate (60-100 EUR/h). That is a
derivation from two sourced rates, not a price survey, and the job's
`confidence` says so.

Hours are fitted so that the default answers land inside both bands at the
catalogue's own Heizung rates (AT 77-125, DE 68-112). Where an answer adds a
position, the position is fitted to the page that prices it (named beside
it); where no page prices it the comment says "reasoned".

No new rate class: the AK Wien "Installateur" survey is HKLS, and Klima
split systems in AT are fitted by the same trade, so the Klima jobs price at
the Heizung rate.

Question keys carry a job prefix (kl_, kw_, hn_, he_, tv_, ha_, be_) so that
no generic entry in `pricing.py` can overwrite them; `zeit` is the one
exception, because the estimator reads the Notdienst slot from that key.
"""
from schema import JobType as J, Operation as Op, Question as Q

G_HZ, S_HZ = "Heizung", "Heizungsinstallateur"

# ── Sources (structured, Wave D contract) ─────────────────────────────────


def _src(url, figure, unit, as_of, vat, country):
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


# Klima
SRC_DAIBAU_KLIMA = _src(
    "https://www.daibau.at/baukostenrechner/klimaanlagen",
    "Split mit Montage 1.550–4.500 €; Montage 1.200–2.500 € (bis 5 m Leitungen, "
    "1 Wanddurchbruch); Gerät 350–1.800 €; jeder weitere Meter 80–120 €/m; "
    "Wartung 200–500 €/kpl", "Stk", "2025-11-21", "unknown", "AT")
SRC_VIESSMANN_KLIMA = _src(
    "https://a.storyblok.com/f/279935/x/f7656a7969/leistungsbeschreibung_klima_montagen.pdf",
    "Viessmann Ges.m.b.H Leistungsbeschreibung Split-Klimaanlagen: Single-Split "
    "pauschal 2.960 € (Leitungen bis 5 m, 1 Wandbohrung bis 40 cm); Kältemittelleitung "
    "je weiterem Meter 110 €; Kondensatpumpe 289 €; zusätzliche Wandbohrung 148 €; "
    "Wandkonsole 240 €", "Stk", "2026-06", "gross", "AT")
SRC_AROUNDHOME_KLIMA = _src(
    "https://www.aroundhome.de/klimaanlage/preise-kosten/",
    "Single-Split inkl. Montage 2.100–3.500 €; Einbau ca. 1.500 €; Wartung ca. "
    "200–400 € alle zwei Jahre", "Stk", "2026-10-05", "unknown", "DE")
SRC_CI_KLIMA = _src(
    "https://www.clean-invoice.com/kaelte-klima/kosten-und-kalkulation-kaelte-klima",
    "Beispiel 3,5 kW: Gerät 1.200 €, Montage + Leitungen (5 m) 800 €, Kernbohrung "
    "120 €, Elektrik + Inbetriebnahme 300 €; Kältemittelleitung 15–25 €/lfm; "
    "Wanddurchbruch 80–150 €; Wartung 120–250 € jährlich", "Stk", "2026-02-11",
    "unknown", "DE")
SRC_ADAC_KLIMA = _src(
    "https://www.adac.de/rund-ums-haus/wohnen/haushalt/klimaanlage-mit-einbau-kosten/",
    "Monosplit inkl. Montage 2.000–5.000 €; Wartung 100–200 € je Termin, einmal im Jahr",
    "Stk", "2026-06-30", "unknown", "DE")

# Heizung
SRC_AK_WIEN_2026 = _src(
    "https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
    "preiseundprodukte/Handwerkerkosten_2026.pdf",
    "Installateure Gas-Wasser (Stand 8/2026), Werktag: Monteur 93,60–173,69, Ø 123,56 €/h, "
    "Anfahrt eigener Bezirk Ø 42,15 €; 20:00 Uhr: Monteur Ø 243,89 €/h, Anfahrt Ø 101,60 €; "
    "Thermen-Werkskundendienst (Stand 10/2026) Werktag: Techniker Ø 175,85 €/h, "
    "Anfahrt Ø 140,78 €", "h", "2026-11", "gross", "AT")
SRC_ADAC_NOTDIENST = _src(
    "https://www.adac.de/der-adac/ueber-uns-se/zuhause/heizung-notdienst-kosten/",
    "Heizungsmonteur Basisstundensatz 60–100 €/h; Abend bis +50 %, Nacht, Samstagabend, "
    "Sonn- und Feiertag bis +100 %", "h", "2026-10", "unknown", "DE")
SRC_CI_WARTUNG = _src(
    "https://www.clean-invoice.com/wissen/allgemein/heizungswartung-kosten",
    "Notdienst am Wochenende ohne Vertrag schnell 300–500 €", "psch", "2026-02-13",
    "unknown", "DE")
SRC_REDUCO_REPARATUR = _src(
    "https://reduco.ai/blog/heizung/heizung-kaputt-reparieren-oder-tauschen",
    "Zünd-/Ionisationselektrode 150–300 €; Umwälzpumpe 300–500 €; Ausdehnungsgefäß "
    "200–400 € (Reparatur inkl. Anfahrt und Arbeit)", "Stk", "2026-09-07", "unknown", "DE")
SRC_ISTA_CHECK = _src(
    "https://www.ista.com/de/blog/vermieten-verwalten/heizungscheck-pflichten-fristen-und-"
    "tipps-fuer-eigentuemer-und-vermieter/",
    "Heizungscheck zwischen 100 und 180 €", "psch", "2025-10-02", "unknown", "DE")
SRC_CI_HEIZKOERPER = _src(
    "https://www.clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten",
    "Thermostatventil je Stk: manuell 8–20, voreinstellbar 15–35, programmierbar 20–45, "
    "Smart 40–80 €; Thermostatventil montieren 15–40 €, 10–15 Min.; Entlüften + "
    "Dichtheitsprüfung 20–40 €, 10–20 Min.", "Stk", "2026-07-21", "gross", "DE")
SRC_ENPAL_THERMOSTAT = _src(
    "https://www.enpal.de/waermepumpe/thermostat-wechseln",
    "Ventilwechsel 80–150 € pro Heizkörper (Material + Arbeit)", "Stk", "2026-02-02",
    "unknown", "DE")
SRC_VZ_ABGLEICH = _src(
    "https://www.verbraucherzentrale.de/wissen/energie/heizen-und-warmwasser/"
    "hydraulischer-abgleich-macht-ihre-heizung-effizienter-30110",
    "EFH mit 10 Heizkörpern: Grundpaket 750–1.200 € (Heizlast Verfahren A 300–450, "
    "Berechnung 250–400, Ventileinstellung je 20–35); Verfahren B zzgl. 400–600; "
    "Ventiltausch zzgl. 50–100 € pro Heizkörper; Hocheffizienzpumpe zzgl. 350–550",
    "Stk", "2025-11-10", "unknown", "DE")
SRC_CO2ONLINE_ABGLEICH = _src(
    "https://www.co2online.de/energie-sparen/heizenergie-sparen/hydraulischer-abgleich/"
    "hydraulischer-abgleich-kosten-amortisationszeit/",
    "EFH etwa 925 € (650–1.250) inkl. Thermostatventile; Pumpe im Schnitt 400 € brutto",
    "psch", "2026-03-03", "unknown", "DE")
SRC_BEG_EM_2026 = _src(
    "https://www.energiewechsel.de/KAENEF/Redaktion/DE/PDF-Anlagen/BEG/"
    "beg-richtlinien-juli-2026/20260720-beg-einzelmassnahmen.pdf",
    "BEG EM vom 17.07.2026, in Kraft 21.07.2026: Heizungsoptimierung 15 % (+5 % iSFP), "
    "höchstens 5 Wohneinheiten, Mindestinvestition 300 € brutto, Verfahren B",
    "%", "2026-07-21", "gross", "DE")
SRC_HAUSJOURNAL_BOILER = _src(
    "https://www.hausjournal.net/warmwasserspeicher-entkalken-kosten",
    "Entkalken Speicher unter 100 l 100–250 €, über 100 l 150–400 €; Opferanode 70–150 €; "
    "Beispiel 80 l: Anfahrt 45 + Entkalken 180 = 225 €", "Stk", "2021-11-26",
    "unknown", "DE")
SRC_MJ_BOILER = _src(
    "https://meister-job.de/was-kosten-boiler-installieren/",
    "80-l-Tausch: Sicherheitsgruppe und Kleinteile 100 €", "Stk", "2026-09-02",
    "gross", "DE")

# The Notdienst time slot. Same keys and German as the Sanitär jobs, so the
# estimator's `notdienst_slot` reads it and the AT Notdienst-Anfahrt
# (economics.py) is added to the job.
Q_ZEIT = Q("zeit", "Einsatzzeit", "choice", affects="variant",
           options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend/Samstag"),
                    ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
           default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"})


HEIZUNG_KLIMA = [

    # ══ Klima ═════════════════════════════════════════════════════════════

    # The montage of one single-split system (cov-01). Default: the customer
    # supplies the unit, so the band is the montage band — daibau's Montage
    # 1,200-2,500 (incl. 5 m lines and one wall opening, VAT not stated)
    # gives AT 1,000-2,500; DE has no montage range, so it is the
    # clean-invoice example (montage + 5 m 800, Kernbohrung 120, Elektrik +
    # Inbetriebnahme 300 = 1,220, VAT not stated, ±20 % regional per the
    # page) to aroundhome's "Einbau ca. 1,500": 1,220 x 0.8 = 976 to
    # 1,500 x 1.2 = 1,800.
    # Default AT ≈ 1,350, DE ≈ 1,230; with the unit (daibau 350-1,800)
    # ≈ 2,420 AT (Viessmann single-split 2,960 gross = 2,467 net) and ≈ 2,300
    # DE (aroundhome 2,100-3,500, clean-invoice 2,420).
    J(key="klima.split_montage", trade="heizung", group=G_HZ, segment="Klimatechnik",
      label_de="Split-Klimaanlage montieren", unit="Stk", messy=False,
      # Typical size one system: the band is the montage of one Split
      # system ("total"), and the harness holds a total band to (1, 1)
      # (int-04, Wave D merge); it was (1, 3).
      setup_hours=(0.6, 1.0), typical_size=(1, 1),
      market_band_at=(1000, 2500), market_band_de=(976, 1800), band_basis="total",
      confidence="medium",
      sources=[SRC_DAIBAU_KLIMA, SRC_VIESSMANN_KLIMA, SRC_AROUNDHOME_KLIMA,
               SRC_CI_KLIMA, SRC_ADAC_KLIMA],
      note_keys=["klima_leitung_5m", "klima_elektro_bauseits"],
      guided_form=[
          Q("kl_geraet", "Gerät mitliefern?", "bool", affects="variant", default=False,
            note_if={"False": "klima_geraet_bauseits"},
            # Wave E P09b: with the unit supplied, each further indoor unit
            # of a Multisplit brings its device share.
            adds={"True": ["geraet", "geraet_weitere"]}),
          Q("kl_mehrmeter", "Leitungslänge über 5 m hinaus", "number", unit="lfm",
            affects="variant", default=0),
          Q("kl_aussen", "Außengerät", "choice", affects="variant",
            options=[("boden", "Am Boden auf Gummipuffern"),
                     ("wand", "An einer Wandkonsole")],
            default="boden", adds={"wand": ["wandkonsole"]}),
          Q("kl_wand2", "Zweiter Wanddurchbruch nötig", "bool", affects="variant",
            default=False, adds={"True": ["wanddurchbruch2"]}),
          Q("kl_pumpe", "Kondensatpumpe nötig (kein natürliches Gefälle)", "bool",
            affects="variant", default=False, adds={"True": ["kondensatpumpe"]}),
          # Wave E P09b (heizung-11): Multisplit — one outdoor unit for
          # several rooms. daibau.at (21.11.2025): "Multisplit-Klimaanlage
          # 1.500-5.500 €" (2-4 indoor units), Montage "1200-2.500 €",
          # "Gesamtkosten 2.700-8.000 €", "etwa ab 300 Euro für jedes
          # zusätzliche Innengerät", table "300-500 € (optional)"; ADAC
          # (30.06.2026) Multisplit "circa 4000 bis 8000 Euro". Default 0, so
          # the single-split band is untouched.
          Q("kl_weitere", "Weitere Innengeräte (Multisplit)", "number", unit="Stk",
            affects="variant", default=0),
          # Wave E P09b (heizung-11): heating with the split unit is a
          # Luft-Luft-Wärmepumpe; ADAC names a heating function as the
          # condition for the KfW grant. No amount is printed (not_doing).
          Q("kl_heizen", "Soll die Anlage auch heizen?", "bool", affects="note",
            default=False, note_if={"True": "klima_heizen"}),
      ],
      operations=[
          Op("montage_innen", "Innengerät montieren", "Stk", (2.0, 3.0),
             material_per_unit=(20, 40)),
          Op("montage_aussen", "Außengerät aufstellen", "Stk", (1.5, 2.5),
             material_per_unit=(30, 60)),
          # clean-invoice: 15-25 EUR/lfm line; 5 m plus Kondensatleitung
          # and Kabelkanal.
          Op("leitungen", "Kältemittel-, Kondensat- und Steuerleitung bis 5 m mit Kabelkanal",
             "Stk", (2.0, 3.0), material_per_unit=(120, 220)),
          Op("wanddurchbruch", "Wanddurchbruch Ø 50 mm bis 40 cm", "Stk", (0.8, 1.2),
             material_per_unit=(5, 15)),
          Op("inbetriebnahme", "Vakuum, Dichtheitsprüfung und Inbetriebnahme", "Stk",
             (1.5, 2.5)),
          # daibau: Gerät 350-1,800 EUR.
          Op("geraet", "Split-Klimagerät (Innen- und Außengerät)", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(350, 1800)),
          # Per metre ≈ 0.6 h + 20 EUR: AT ≈ 81, DE ≈ 74 EUR (daibau 80-120,
          # Viessmann 110 gross = 91.67 net).
          Op("mehrmeter", "Leitungen über 5 m hinaus", "lfm", (0.5, 0.7),
             material_per_unit=(15, 25), qty_from="kl_mehrmeter"),
          # Viessmann 240 gross = 200 net: AT ≈ 201.
          Op("wandkonsole", "Wandkonsole für das Außengerät", "Stk", (0.6, 1.0),
             material_per_unit=(100, 140)),
          # Viessmann 148 gross = 123 net; clean-invoice 80-150.
          Op("wanddurchbruch2", "Zweiter Wanddurchbruch", "Stk", (1.0, 1.4),
             material_per_unit=(5, 15)),
          # Viessmann 289 gross = 240.83 net: AT ≈ 241. DE has no figure.
          Op("kondensatpumpe", "Kondensatpumpe einbauen", "Stk", (0.8, 1.2),
             material_per_unit=(120, 160)),
          # Wave E P09b (heizung-11). Per further indoor unit: daibau "300-500
          # €" montage → 3.1 h + 60 EUR ≈ 373 AT, 339 DE (line set and wall
          # opening for that room included). The device share: daibau's
          # Multisplit set 1,500-5,500 against a single split 350-1,800 is
          # ≈ 1,210 more per further unit at 3 indoor units (mid against
          # mid, (3,500 - 1,075) / 2) and ≈ 383 at the low end with 4
          # ((1,500 - 350) / 3), so 400-1,200. With the unit supplied, 3
          # rooms come to ≈ 4,770 AT / 4,580 DE (daibau 2,700-8,000, ADAC
          # 4,000-8,000).
          Op("innen_weitere", "Weiteres Innengerät montieren, Leitungen und Wanddurchbruch",
             "Stk", (2.6, 3.6), material_per_unit=(40, 80), qty_from="kl_weitere"),
          Op("geraet_weitere", "Weiteres Innengerät (Multisplit, Mehrpreis Gerät)", "Stk",
             (0.0, 0.0), kind="material", material_per_unit=(400, 1200),
             qty_from="kl_weitere"),
      ]),

    # Per unit at the app's 2.5 units: AT ≈ 193, DE ≈ 173. AT band: daibau
    # Wartung 200-500 (VAT not stated) → 167-500. DE: ADAC 100-200 and
    # clean-invoice 120-250 (VAT not stated) → 84-250; aroundhome's
    # 200-400 every two years is the deeper service (`kw_tief`).
    J(key="klima.wartung", trade="heizung", group=G_HZ, segment="Klimatechnik",
      label_de="Klimaanlage warten", unit="Stk", messy=False,
      setup_hours=(0.5, 0.8), typical_size=(1, 4),
      market_band_at=(167, 500), market_band_de=(84, 250), band_basis="per_unit",
      confidence="medium",
      sources=[SRC_DAIBAU_KLIMA, SRC_ADAC_KLIMA, SRC_CI_KLIMA, SRC_AROUNDHOME_KLIMA],
      # How often it comes back: recur.RECURRENCE (yearly, ADAC 30.06.2026
      # "einmal im Jahr"); the Wave D merge folded the text hint into it.
      guided_form=[
          # Reasoned: aroundhome's 200-400 against ADAC's 100-200 per visit
          # is about double for the service that strips the indoor unit.
          Q("kw_tief", "Tiefenreinigung des Innengeräts (Lüfterwalze ausgebaut)", "bool",
            affects="variant", default=False, uplift={"True": (0.5, 0.9)}),
          # Reasoned: a pressure and leak test with protocol, per unit.
          Q("kw_dichtheit", "Dichtheitsprüfung des Kältekreises mit Protokoll", "bool",
            affects="variant", default=False, adds={"True": ["dichtheit"]}),
          # Wave E P09b (heizung-12): daibau.at (21.11.2025) "Das Befüllen
          # einer standardmäßigen Split-Klimaanlage (3,5 kW) kostet je nach
          # nachgefüllter Kältemittelmenge zwischen 100 und 200 Euro". Per
          # unit 1.0 h + 45 EUR ≈ 146 AT, 135 DE. Default 0.
          Q("kw_nachfuellen", "Geräte, bei denen Kältemittel nachgefüllt wird", "number",
            unit="Stk", affects="variant", default=0),
      ],
      operations=[
          Op("wartung", "Filter, Verdampfer und Kondensatablauf reinigen, Funktionsprüfung",
             "Stk", (1.2, 1.8), material_per_unit=(10, 20)),
          Op("dichtheit", "Dichtheitsprüfung des Kältekreises mit Protokoll", "Stk",
             (0.4, 0.6)),
          Op("kaeltemittel", "Kältemittel nachfüllen", "Stk", (0.8, 1.2),
             material_per_unit=(30, 60), qty_from="kw_nachfuellen",
             note_keys=["klima_kaeltemittel_undicht"]),
      ]),

    # ══ Heizung: Störung und Service ══════════════════════════════════════

    # "Heizung geht nicht" (cov-02). Weekday band AT 138-340 net: one hour of
    # an Installateur with Anfahrt at the AK Wien average ((123.56 + 42.15)
    # / 1.2 = 138) to 1.5 hours of a Thermen-Werkskundendienst with Anfahrt
    # ((1.5 x 175.85 + 140.78) / 1.2 = 337). DE 120-330: two hours at the
    # ADAC 60 EUR/h low end to clean-invoice's weekend 500 / 1.5, the lower
    # Notdienst factor. Default AT ≈ 192, DE ≈ 172; at night AT ≈ 415 with the
    # Notdienst-Anfahrt (AK 20:00 one hour with Anfahrt 288 net, Sunday 324),
    # DE ≈ 290 (clean-invoice weekend 300-500).
    J(key="heizung.notdienst_ausfall", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Heizungsausfall: Notdienst und Störungssuche", unit="Stk",
      messy=False, emergency_capable=True,
      setup_hours=(0.4, 0.7), typical_size=(1, 1), setup_label_de="Anfahrt",
      market_band_at=(138, 340), market_band_de=(120, 330), band_basis="total",
      confidence="medium",
      sources=[SRC_AK_WIEN_2026, SRC_ADAC_NOTDIENST, SRC_CI_WARTUNG, SRC_REDUCO_REPARATUR],
      note_keys=["heizung_teile_nach_befund"],
      guided_form=[
          Q_ZEIT,
          # reduco.ai (07.09.2026): repair incl. Anfahrt and labour —
          # Elektrode 150-300, Umwälzpumpe 300-500, Ausdehnungsgefäß 200-400.
          # Each part is the difference to the default call-out (DE ≈ 172).
          Q("hn_reparatur", "Reparatur vor Ort", "choice", affects="variant",
            options=[("keine", "Störung finden, zurücksetzen, entlüften"),
                     ("elektrode", "Zünd- oder Ionisationselektrode tauschen"),
                     ("pumpe", "Umwälzpumpe tauschen"),
                     ("ausdehnung", "Ausdehnungsgefäß tauschen")],
            default="keine",
            adds={"elektrode": ["elektrode"], "pumpe": ["pumpe"],
                  "ausdehnung": ["ausdehnungsgefaess"]}),
          # Reasoned: topping up and setting the pressure, 20-30 minutes.
          Q("hn_nachfuellen", "Heizungswasser nachfüllen und Druck einstellen", "bool",
            affects="variant", default=False, adds={"True": ["nachfuellen"]}),
      ],
      operations=[
          Op("stoerungssuche", "Störungssuche an Heizung oder Therme", "Stk", (1.0, 1.5)),
          Op("kleinmaterial", "Kleinmaterial", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(5, 15)),
          Op("elektrode", "Zünd- oder Ionisationselektrode tauschen", "Stk", (0.3, 0.5),
             material_per_unit=(20, 40)),
          Op("pumpe", "Umwälzpumpe tauschen", "Stk", (0.8, 1.2),
             material_per_unit=(120, 200)),
          Op("ausdehnungsgefaess", "Ausdehnungsgefäß tauschen", "Stk", (0.6, 1.0),
             material_per_unit=(60, 100)),
          Op("nachfuellen", "Heizungswasser nachfüllen und Druck einstellen", "Stk",
             (0.3, 0.5)),
      ]),

    # "Heizkörper entlüften" (cov-02). Per system. DE band 84-180: ista's
    # Heizungscheck 100-180 (VAT not stated) — an inspection of about the
    # same hour, not the same service, hence `low`. AT 103-232 from AK Wien
    # 2026: one Monteur hour without Anfahrt (Ø 123.56 / 1.2) to one hour
    # with Anfahrt at the maximum ((173.69 + 104.40) / 1.2). Default (8
    # radiators) AT ≈ 182, DE ≈ 162. clean-invoice's "Entlüften +
    # Dichtheitsprüfung 10-20 Min." bounds the 3-6 minutes per radiator.
    J(key="heizung.entlueften_check", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Heizung entlüften und Anlagencheck", unit="Stk", messy=False,
      setup_hours=(0.5, 0.8), typical_size=(1, 1), setup_label_de="Anfahrt",
      market_band_at=(103, 232), market_band_de=(84, 180), band_basis="total",
      confidence="low",
      sources=[SRC_AK_WIEN_2026, SRC_ISTA_CHECK, SRC_CI_HEIZKOERPER],
      guided_form=[
          Q("he_heizkoerper", "Anzahl Heizkörper", "number", unit="Stk",
            affects="variant", default=8),
          # Reasoned, both.
          Q("he_nachfuellen", "Heizungswasser nachfüllen und Druck einstellen", "bool",
            affects="variant", default=False, adds={"True": ["nachfuellen"]}),
          Q("he_ausdehnung", "Vordruck des Ausdehnungsgefäßes einstellen", "bool",
            affects="variant", default=False, adds={"True": ["ausdehnung"]}),
      ],
      operations=[
          Op("check", "Anlagendruck, Ausdehnungsgefäß und Regelung prüfen", "Stk",
             (0.4, 0.6)),
          Op("entlueften", "Heizkörper entlüften", "Stk", (0.05, 0.10),
             qty_from="he_heizkoerper"),
          Op("kleinmaterial", "Kleinmaterial", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(3, 8)),
          Op("nachfuellen", "Heizungswasser nachfüllen und Druck einstellen", "Stk",
             (0.3, 0.5)),
          Op("ausdehnung", "Vordruck des Ausdehnungsgefäßes einstellen", "Stk",
             (0.5, 0.8)),
      ]),

    # ══ Heizung: Wärme verteilen und Anlage optimieren ═════════════════════

    # Per valve at the app's 6. DE band 42-150: VZ "Ventiltausch zzgl. 50-100
    # EUR pro Heizkörper" and enpal "80-150 EUR pro Heizkörper (Material +
    # Arbeit)", VAT not stated → 50 / 1.19 = 42. AT 42-194 (DE scaled, see
    # the module docstring). Default DE ≈ 113, AT ≈ 122. Material from
    # clean-invoice (gross): voreinstellbares Ventil 15-35, manueller Kopf
    # 8-20; programmierbar 20-45 and Smart 40-80 are the `tv_kopf` shares.
    J(key="heizung.thermostatventile", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Thermostatventile tauschen", unit="Stk", messy=False,
      setup_hours=(0.5, 0.8), typical_size=(2, 10),
      market_band_at=(42, 194), market_band_de=(42, 150), band_basis="per_unit",
      confidence="medium",
      sources=[SRC_VZ_ABGLEICH, SRC_ENPAL_THERMOSTAT, SRC_CI_HEIZKOERPER],
      guided_form=[
          Q("tv_umfang", "Umfang", "choice", affects="variant",
            options=[("ventil", "Ventilunterteil und Thermostatkopf"),
                     ("kopf", "Nur Thermostatkopf")],
            default="ventil", note_if={"ventil": "anlage_entleeren"},
            drops={"kopf": ["entleeren", "ventil"]}),
          Q("tv_kopf", "Thermostatkopf", "choice", affects="variant",
            options=[("manuell", "Manuell"), ("programmierbar", "Programmierbar"),
                     ("smart", "Smart (App-gesteuert)")],
            default="manuell",
            # Heizung audit: on the head only. The shares were on valve and
            # head together (38.50 EUR); the same money on the head's 14.
            material_uplift={"programmierbar": (0.85, 1.75), "smart": (2.20, 4.10)},
            material_uplift_ops={"programmierbar": ["kopf"], "smart": ["kopf"]}),
          # Reasoned: the return fitting sits on the same drained system.
          Q("tv_verschraubung", "Rücklaufverschraubung mittauschen", "bool",
            affects="variant", default=False, adds={"True": ["verschraubung"]},
            ignored_if={"tv_umfang": ["kopf"]}),
      ],
      operations=[
          Op("entleeren", "Anlage entleeren, wieder befüllen und entlüften", "Stk",
             (0.8, 1.2), qty_from="once"),
          Op("ventil", "Thermostatventil (Unterteil) tauschen", "Stk", (0.3, 0.5),
             material_per_unit=(15, 35)),
          Op("kopf", "Thermostatkopf montieren und einstellen", "Stk", (0.1, 0.2),
             material_per_unit=(8, 20)),
          Op("verschraubung", "Rücklaufverschraubung tauschen", "Stk", (0.2, 0.3),
             material_per_unit=(8, 20)),
      ]),

    # Per radiator at the app's 10 — the VZ example house. DE band 55-125:
    # VZ Grundpaket 750-1,200 and co2online 650-1,250 for 10 radiators, VAT
    # not stated → 650 / 1.19 / 10 = 55. AT 55-161 (DE scaled, see the module
    # docstring). Default DE ≈ 95, AT ≈ 106. The calculation once per job is
    # VZ's Heizlast A 300-450 + Berechnung 250-400 at ≈ 90 EUR/h; the
    # per-valve setting VZ's 20-35 EUR.
    J(key="heizung.hydraulischer_abgleich", trade="heizung", group=G_HZ, segment=S_HZ,
      label_de="Hydraulischer Abgleich", unit="Stk", messy=False,
      setup_hours=(0.5, 1.0), typical_size=(4, 16),
      market_band_at=(55, 161), market_band_de=(55, 125), band_basis="per_unit",
      confidence="medium",
      sources=[SRC_VZ_ABGLEICH, SRC_CO2ONLINE_ABGLEICH, SRC_BEG_EM_2026],
      note_keys=["foerderung_abgleich"],
      guided_form=[
          # VZ: Verfahren B zzgl. 400-600 EUR.
          Q("ha_verfahren", "Berechnungsverfahren", "choice", affects="variant",
            options=[("a", "Verfahren A (vereinfacht)"),
                     ("b", "Verfahren B (raumweise Heizlast)")],
            default="a", adds={"b": ["verfahren_b"]}),
          # VZ: Ventiltausch zzgl. 50-100 EUR pro Heizkörper, plus draining
          # the system once.
          Q("ha_ventile", "Thermostatventile", "choice", affects="variant",
            options=[("vorhanden", "Voreinstellbare Ventile vorhanden"),
                     ("tauschen", "Ventile müssen getauscht werden")],
            default="vorhanden", adds={"tauschen": ["entleeren", "ventiltausch"]}),
          # VZ: Hocheffizienzpumpe zzgl. 350-550; co2online 400 gross.
          Q("ha_pumpe", "Heizungspumpe", "choice", affects="variant",
            options=[("bestand", "Vorhandene Pumpe bleibt"),
                     ("neu", "Neue Hocheffizienzpumpe")],
            default="bestand", adds={"neu": ["pumpe"]}),
      ],
      operations=[
          Op("berechnung", "Bestandsaufnahme und Berechnung", "Stk",
             (5.5, 8.5), qty_from="once"),
          Op("einstellen", "Ventile voreinstellen, Pumpe und Heizkurve einregulieren", "Stk",
             (0.2, 0.35)),
          Op("verfahren_b", "Mehraufwand raumweise Heizlast (Verfahren B)", "Stk", (4.5, 6.5),
             qty_from="once"),
          Op("entleeren", "Anlage entleeren, wieder befüllen und entlüften", "Stk",
             (0.8, 1.2), qty_from="once"),
          Op("ventiltausch", "Voreinstellbares Thermostatventil tauschen", "Stk", (0.3, 0.5),
             material_per_unit=(25, 50)),
          Op("pumpe", "Hocheffizienzpumpe einbauen", "Stk", (1.0, 1.5), qty_from="once",
             material_per_unit=(200, 320)),
      ]),
]

# The boiler (Warmwasserspeicher) belongs to the Installateur's Sanitär side,
# beside `sanitaer.boiler`. DE band 84-250: hausjournal (26.11.2021, update
# 2022 — old, hence `low`) "unter 100 l 100-250 EUR", VAT not stated. AT
# 138-271 from AK Wien 2026: one Monteur hour with Anfahrt at the average
# (138) to two hours with Anfahrt ((2 x 123.56 + 42.15) / 1.2 = 241) plus
# gasket and descaler (≤ 30). Default AT ≈ 242, DE ≈ 222.
BOILER = [
    J(key="boiler.entkalken", trade="sanitaer", group="Sanitär", segment="Sanitär- / Klempner",
      label_de="Boiler entkalken", unit="Stk", messy=False,
      setup_hours=(0.5, 0.8), typical_size=(1, 1),
      market_band_at=(138, 271), market_band_de=(84, 250), band_basis="total",
      confidence="low",
      sources=[SRC_AK_WIEN_2026, SRC_HAUSJOURNAL_BOILER, SRC_MJ_BOILER],
      # How often it comes back: recur.RECURRENCE (every 24 months, from
      # "alle 2 bis 4 Jahre", megabad.com 09.11.2026); folded in the merge.
      guided_form=[
          # hausjournal: über 100 l 150-400 against unter 100 l 100-250,
          # midpoints +57 %.
          Q("be_groesse", "Speichergröße", "choice", affects="variant",
            options=[("bis_100", "Bis 100 Liter"), ("ueber_100", "Über 100 Liter")],
            default="bis_100", uplift={"ueber_100": (0.40, 0.70)}),
          # hausjournal: Opferanode 70-150 EUR.
          Q("be_anode", "Schutzanode tauschen", "bool", affects="variant",
            default=False, adds={"True": ["anode"]}),
          # meister-job: Sicherheitsgruppe und Kleinteile 100 EUR gross.
          Q("be_sicherheit", "Sicherheitsgruppe erneuern", "bool", affects="variant",
            default=False, adds={"True": ["sicherheitsgruppe"]}),
      ],
      operations=[
          Op("entkalken", "Speicher entleeren, Flansch öffnen, entkalken und befüllen", "Stk",
             (1.2, 1.8)),
          Op("dichtung", "Flanschdichtung und Entkalkungsmittel", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(15, 35)),
          Op("anode", "Schutzanode tauschen", "Stk", (0.3, 0.5),
             material_per_unit=(40, 90)),
          Op("sicherheitsgruppe", "Sicherheitsgruppe erneuern", "Stk", (0.4, 0.6),
             material_per_unit=(60, 100)),
      ]),
]

WAVE_D_KEYS = {j.key for j in HEIZUNG_KLIMA + BOILER}

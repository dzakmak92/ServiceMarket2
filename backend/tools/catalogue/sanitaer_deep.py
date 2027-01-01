"""Sanitär in depth — 18 job types with guided forms.

Bands sourced from AT price radars: Installateur 68-112 EUR/h, Notdienst
125-160; Rohrreinigung Waschbecken 80-180, WC 150-300, Kamerabefahrung
120-250; Sanitärerneuerung (WC/Waschtisch/Dusche) 3.500-7.000, Komplettumbau
mit Fliesen 9.000-16.000; Thermenwartung 170-280.
(werkflow.at, daibau.at, gecheckt.at, installateur-hilfe.at)
"""
from schema import JobType as J, Operation as Op, Question as Q

G, S = "Sanitär", "Sanitär- / Klempner"
# Wave C (san-17): the three pages above were cited by every job, and two of
# them hold none of the figures for a WC, a boiler, a bath, a shower screen or
# a camera survey. Each job now names (in `sources.py`) the pages that carry
# its own figure —
# url, date, the figure, net or gross — and a job without one says so through
# a lower `confidence`. The pages were opened by the catalogue review
# (catalogue/sanitaer/jobs.md, sources S1-S25); "USt n. a." means the page
# does not say whether its figure is net or gross.

# Questions reused across jobs. Every one changes a number; none are asked for
# decoration.
Q_BAUJAHR = Q("baujahr", "Baujahr des Gebäudes", "number", unit="Jahr",
              affects="note", help_de="Vor 1990: Asbest- und Bleiprüfung nötig.")
Q_ABSPERR = Q("absperrventil", "Funktionierendes Absperrventil vorhanden?", "bool",
              affects="note", default=True,
              note_if={True: "absperrventil", False: "kein_absperrventil"},
              help_de="Ohne Absperrventil muss der Steigstrang abgesperrt werden.")

# Wave C (san-02): who supplies the thing being fitted. The default is the
# installer, which is what every market figure the bands are checked against
# includes; "kunde" removes the product line (pricing.py) and prints that the
# customer supplies it.
Q_LIEFERT = Q("liefert", "Wer liefert das Produkt?", "choice", affects="variant",
              options=[("installateur", "Installateur liefert"),
                       ("kunde", "Kunde stellt bei")],
              default="installateur", note_if={"kunde": "produkt_bauseits"})

# The heat-pump answers of `sanitaer.boiler`: each brings its own tank.
WP = ["wp_110", "wp_150", "waermepumpe", "wp_300"]

SANITAER_DEEP = [
    # ── Notdienst und Rohrreinigung — the emergency segment ────────────
    J(key="sanitaer.notdienst_anfahrt", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Notdienst-Anfahrt und Erstdiagnose", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      # The band is the one the unanswered form is checked at: a weekday
      # call-out, AT 90-180 net (san-03). Night and weekend, with the
      # Notdienst factor and the Notdienst-Anfahrt, the same job should land
      # in AT 190-350 net, which contains werkflow.at's "Notdienst-Einsatz
      # (Anfahrt + 1 h) 190-320 netto" (2026). DE has no source of its own;
      # its old band (125-280, unsourced) was the night band too, so it takes
      # the same weekday band.
      market_band_at=(90, 180), market_band_de=(90, 180), band_basis="total",
      confidence="medium", emergency_capable=True,
      note_keys=["notdienst_pauschale"],
      guided_form=[
          Q("zeit", "Einsatzzeit", "choice", affects="variant",
            options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend/Samstag"),
                     ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
            default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"})],
      # No "Anfahrt" operation: the setup line is the Anfahrt, and the night
      # surcharge on the travel is the Notdienst-Anfahrt (economics.py). Both
      # together billed the journey twice (rates-11, int-12).
      operations=[Op("diagnose", "Erstdiagnose vor Ort", "Stk", (0.4, 0.8))]),

    J(key="sanitaer.rohrreinigung_waschbecken", messy=False, trade="sanitaer", group=G,
      segment="Rohrreinigung", label_de="Verstopfung Waschbecken/Dusche lösen",
      unit="Stk", setup_hours=(0.3, 0.5), typical_size=(1, 1),
      # AT: daibau Rohrreinigung 80-240 weekday; DE: trustlocal 80-200.
      market_band_at=(80, 240), market_band_de=(80, 200), band_basis="total",
      confidence="high", emergency_capable=True,
      note_keys=["folgeschaeden"],
      guided_form=[
          Q("art", "Was ist verstopft?", "choice", affects="variant",
            options=[("waschbecken", "Waschbecken"), ("dusche", "Dusche/Wanne"),
                     ("kueche", "Küchenspüle")], default="waschbecken"),
          Q("zeit", "Einsatzzeit", "choice", affects="variant",
            options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend oder Samstag"),
                     ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
            default="regulaer"),
          Q("dauer", "Seit wann?", "choice", affects="note",
            options=[("akut", "Seit heute"), ("wiederkehrend", "Wiederkehrend")],
            default="akut", note_if={"wiederkehrend": "kamera_empfohlen"})],
      operations=[Op("reinigung", "Mechanische Reinigung, Siphon", "Stk", (0.5, 1.0)),
                  Op("material", "Dichtungen, Kleinmaterial", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(8, 25))]),

    J(key="sanitaer.rohrreinigung_wc", messy=False, trade="sanitaer", group=G,
      segment="Rohrreinigung", label_de="Verstopfung WC/Fallstrang lösen", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      # DE: trustlocal WC 80-250. AT keeps its old band: daibau's 80-240 is
      # for any blockage, not a WC or a stack.
      market_band_at=(150, 300), market_band_de=(80, 250), band_basis="total",
      confidence="medium", emergency_capable=True,
      note_keys=["folgeschaeden", "fremdkoerper"],
      guided_form=[
          Q("umfang", "Betroffen ist", "choice", affects="variant",
            options=[("einzeln", "Nur ein WC"), ("mehrere", "Mehrere Abläufe")],
            default="einzeln", note_if={"mehrere": "fallstrang_verdacht"})],
      operations=[Op("spirale", "Rohrspirale einsetzen", "Stk", (0.8, 1.6)),
                  Op("kontrolle", "Funktionskontrolle und Spülung", "Stk", (0.3, 0.6))]),

    J(key="sanitaer.kamerabefahrung", messy=False, trade="sanitaer", group=G,
      segment="Rohrreinigung", label_de="Kanal-Kamerabefahrung mit Protokoll",
      unit="Stk", setup_hours=(0.4, 0.8), typical_size=(1, 1),
      # DE: trustlocal Kamera 150-300 (per job). AT keeps 120-250: daibau
      # gives Kanal-TV 120-250 per hour, not per job (confidence medium).
      market_band_at=(120, 250), market_band_de=(150, 300),
      band_basis="total", confidence="medium",
      note_keys=["protokoll_versicherung"],
      # san-11: the length was recorded and priced nothing — 15 m and 80 m
      # both cost the same. The survey is now per metre run (`qty_from`),
      # the old 0.6-1.1 h spread over the default 15 m, so the default
      # price does not move; 40 m of an EFH network lands near the bottom of
      # the Verbraucherzentrale NRW figure (300-600 EUR, 03/2026).
      guided_form=[Q("laenge", "Zu befahrende Länge", "number", unit="lfm",
                     affects="variant", default=15)],
      operations=[Op("befahrung", "Befahrung und Aufzeichnung", "lfm", (0.04, 0.0733),
                     qty_from="laenge"),
                  Op("protokoll", "Protokoll erstellen", "Stk", (0.2, 0.5))]),

    # ── Sanitärobjekte ────────────────────────────────────────────────
    J(key="sanitaer.armatur", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Armatur tauschen", unit="Stk", setup_hours=(0.3, 0.6),
      # AT: daibau Armatur tauschen 100-500 (VAT not stated). DE: aroundhome
      # Waschtischarmatur 250-600 gross including fitting = 210-504 net.
      # The labour is unchanged (san-08: werkflow "Wasserhahn tauschen
      # 90-220 netto"); the tap itself is now a line (san-02).
      typical_size=(1, 3), market_band_at=(100, 500), market_band_de=(210, 504),
      band_basis="total", confidence="medium",
      note_keys=[], guided_form=[Q_ABSPERR, Q_BAUJAHR, Q_LIEFERT],
      operations=[Op("demontage", "Altarmatur demontieren", "Stk", (0.3, 0.6)),
                  Op("montage", "Neue Armatur montieren", "Stk", (0.5, 1.0)),
                  Op("material", "Anschlussschläuche, Dichtungen", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(18, 45)),
                  Op("armatur", "Armatur (Einhebelmischer)", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(60, 250))]),

    J(key="sanitaer.spuelkasten", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Spülkasten reparieren", unit="Stk", setup_hours=(0.3, 0.6),
      # AT: daibau Spülkasten-Reparatur 80-240. DE: no source; old band.
      typical_size=(1, 1), market_band_at=(80, 240), market_band_de=(160, 400),
      band_basis="total", confidence="medium",
      note_keys=[],
      guided_form=[Q("typ", "Bauart", "choice", affects="variant",
                     options=[("up", "Unterputz (Vorwand)"), ("ap", "Aufputz")],
                     default="up"),
                   Q("hersteller", "Hersteller bekannt?", "bool", affects="note",
                     default=True, note_if={False: "ersatzteil_verfuegbarkeit"})],
      # san-08: 1.4-3.4 h for a fill or flush valve was about twice the
      # work; the cistern is reached through the flush plate in minutes.
      # Hours and parts as the review proposed (jobs.md).
      operations=[Op("oeffnen", "Revisionsöffnung, Diagnose", "Stk", (0.1, 0.3)),
                  Op("reparatur", "Spülventil/Füllventil tauschen", "Stk", (0.4, 0.9)),
                  Op("material", "Ersatzteile", "Stk", (0.0, 0.0), kind="material",
                     material_per_unit=(25, 90)),
                  # daibau 03/2026: Betätigungsplatte 30-180 EUR.
                  Op("platte", "Drückerplatte bzw. Gestänge tauschen", "Stk", (0.2, 0.4),
                     material_per_unit=(30, 180), optional=True)]),

    J(key="sanitaer.badewanne_tausch", trade="sanitaer", group=G, segment=S,
      label_de="Badewanne tauschen", unit="Stk", setup_hours=(1.0, 1.8),
      # AT: infina.at Badewanne 900-3,300 including installation (VAT not
      # stated). DE: aroundhome Wannentausch 2,000-4,500 gross = 1,681-3,782
      # net.
      typical_size=(1, 1), market_band_at=(900, 3300), market_band_de=(1681, 3782),
      band_basis="total", confidence="medium",
      note_keys=["altgeraet_entsorgung"],
      # san-13: "Fliesen im Anschlussbereich erhalten?" opened on "nein" and
      # priced nothing either way, so the quote silently left out the tiles
      # the removal breaks. The question now asks whether they are made good
      # — yes by default, as a line at the tiler's rate — and "nein" removes
      # the line and says the tiling is not included.
      guided_form=[Q("fliesen", "Fliesen im Anschlussbereich beiarbeiten?", "bool",
                     affects="variant", default=True,
                     drops={False: ["beiarbeiten"]},
                     note_if={False: "fliesen_anschluss"}),
                   Q("wannenarmatur", "Neue Wannenarmatur?", "bool", affects="variant",
                     default=False, adds={True: ["armatur"]},
                     note_if={False: "wannenarmatur_bestand"})],
      operations=[Op("demontage", "Altwanne ausbauen", "Stk", (2.0, 3.5),
                     debris_kg_per_unit=(40, 120)),
                  # Audit: the apron is a line of its own, so "stays as it is"
                  # and "bricked in" can take it away. daibau: Wanne 250-680.
                  Op("wanne", "Wanne inkl. Träger und Ablauf", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(250, 680)),
                  Op("montage", "Einbau, Anschluss, Abdichtung", "Stk", (2.8, 4.6),
                     material_per_unit=(45, 120)),
                  # Estimate of this audit (no page prices an apron alone).
                  Op("schuerze", "Wannenschürze (Fertigelement) montieren", "Stk", (0.8, 1.3),
                     material_per_unit=(60, 150)),
                  # daibau 11/2025: bath bricked in and tiled incl.
                  # waterproofing 350-800 EUR per m²; the front is about 1 m².
                  Op("einmauern", "Wanne einmauern und verfliesen (Front, etwa 1 m²)", "Stk",
                     (5.0, 9.0), material_per_unit=(60, 160), rate_trade="fliesen",
                     optional=True),
                  # daibau 03/2026: Armatur, Lieferung 20-400, Montage 60-120.
                  Op("armatur", "Wannenarmatur liefern und montieren", "Stk", (0.6, 1.2),
                     material_per_unit=(80, 250), optional=True),
                  # The review's figure (finding san-13): 2-4 h + 40-120 EUR.
                  Op("beiarbeiten", "Fliesen im Anschlussbereich beiarbeiten", "Stk",
                     (2.0, 4.0), material_per_unit=(40, 120), rate_trade="fliesen")]),

    J(key="sanitaer.wanne_zu_dusche", trade="sanitaer", group=G, segment=S,
      label_de="Wanne raus, bodengleiche Dusche rein", unit="Stk",
      setup_hours=(1.5, 2.5), typical_size=(1, 1),
      # san-09: aroundhome 02/2026 Umbau Wanne → bodengleiche Dusche
      # 4,000-7,000 gross incl. Abdichtung and Fliesen = 3,361-5,882 net (DE);
      # Walk-in 4,500-8,500 gross incl. Gefälleestrich, Ablauf, Abdichtung
      # and Glaswand. AT: the review's 3,500-7,000 net (no AT source).
      market_band_at=(3500, 7000), market_band_de=(3361, 5882), band_basis="total",
      confidence="medium",
      note_keys=["abdichtung_nassbereich", "gefaelle_ablauf",
                 "foerderung_barrierefrei"],
      guided_form=[Q_BAUJAHR,
                   Q("aufbauhoehe", "Aufbauhöhe für Ablauf ausreichend?", "choice",
                     affects="variant",
                     options=[("ja", "Ja, > 12 cm"), ("nein", "Nein / unbekannt")],
                     default="nein",
                     # Audit: a floor that is high enough saves work on the
                     # screed and the drain, not on the glass and the tap.
                     uplift={"ja": (-0.50, -0.35)}, uplift_ops={"ja": ["estrich", "ablauf"]},
                     material_uplift={"ja": (-0.40, -0.20)},
                     material_uplift_ops={"ja": ["estrich", "ablauf"]},
                     note_if={"nein": "aufbauhoehe_kritisch"}),
                   Q("barrierefrei", "Barrierefrei nach ÖNORM B 1600?", "bool",
                     affects="variant", default=False,
                     adds={True: ["haltegriffe", "klappsitz"]}),
                   # san-09: point drain or channel; the review's figure for
                   # a Duschrinne, +250-600 EUR (jobs.md), as a share of the
                   # job's material (pricing.py).
                   Q("ablauf_art", "Ablauf", "choice", affects="variant",
                     options=[("punkt", "Punktablauf"), ("rinne", "Duschrinne")],
                     default="punkt",
                     # +250-600 EUR, on the drain line (180-420); daibau
                     # 03/2026 prices a whole Duschrinne at 460-1,070.
                     material_uplift={"rinne": (1.39, 1.43)},
                     material_uplift_ops={"rinne": ["ablauf"]},
                     op_labels={"rinne": {"ablauf": "Duschrinne setzen und Gefälle herstellen"}}),
                   Q("fliesenflaeche", "Fliesenfläche Boden und Wand", "number",
                     unit="m2", affects="variant", default=8),
                   Q("fliesen_folgegewerk", "Fliesen durch Folgegewerk?", "bool",
                     affects="variant", default=False,
                     note_if={True: "fliesen_folgt"})],
      operations=[Op("demontage", "Wanne und Fliesen entfernen", "Stk", (4.0, 7.0),
                     debris_kg_per_unit=(180, 400)),
                  # The review's figure (jobs.md): 1.5-3 h + 60-150 EUR.
                  Op("estrich", "Gefälleestrich herstellen", "Stk", (1.5, 3.0),
                     material_per_unit=(60, 150)),
                  Op("ablauf", "Ablauf und Gefälle herstellen", "Stk", (3.0, 5.5),
                     material_per_unit=(180, 420)),
                  Op("abdichtung", "Verbundabdichtung", "Stk", (2.0, 3.5),
                     material_per_unit=(90, 190)),
                  # A level-access shower is not handed over untiled. Per m²
                  # at the tiler's rate, with the hours and the adhesive of
                  # `fliesen.verlegen_wand` (verlegen 0.40-0.62 + verfugen
                  # 0.10-0.18 h/m², Kleber und Fuge 4.50-8.00 EUR/m²); the
                  # tiles themselves follow the customer's choice.
                  Op("fliesen", "Fliesen verlegen und verfugen (Dusche)", "m2", (0.5, 0.8),
                     material_per_unit=(4.5, 8.0), qty_from="fliesenflaeche",
                     rate_trade="fliesen", note_keys=["belag_nicht_enthalten"]),
                  Op("dusche", "Duschelemente, Armatur, Tür", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(700, 1900)),
                  Op("montage", "Montage und Anschluss", "Stk", (4.0, 7.0)),
                  # Two grab bars as on barrierefrei.haltegriffe (30-80 EUR
                  # each, 0.6-1.0 h here because the fitter is on site).
                  Op("haltegriffe", "Zwei Haltegriffe montieren", "psch", (1.2, 2.0),
                     material_per_unit=(65, 175), optional=True),
                  # Estimate of this audit: no page opened prices the seat.
                  Op("klappsitz", "Duschklappsitz montieren", "psch", (0.7, 1.2),
                     material_per_unit=(100, 250), optional=True)]),

    J(key="sanitaer.duschkabine", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Duschkabine montieren", unit="Stk", setup_hours=(0.5, 1.0),
      # meister-job 09/2026 (gross): with removal of the old cabin 458-590,
      # plus a standard cabin 219-600 = 677-1,190 gross = 569-1,000 net (DE).
      # No AT source: the DE figure is used for both.
      typical_size=(1, 1), market_band_at=(569, 1000), market_band_de=(569, 1000),
      band_basis="total", confidence="medium",
      note_keys=["silikonfuge_pflege"],
      guided_form=[Q("wand", "Wände lot- und fluchtgerecht?", "bool",
                     affects="note", default=True,
                     note_if={True: "wand_lot", False: "wand_schief"}),
                   Q("alt_ausbauen", "Alte Duschabtrennung ausbauen?", "bool",
                     affects="variant", default=True),
                   Q_LIEFERT],
      # san-08: 3.2-7 h of labour against a market fit of 2-3 h; montage
      # 1.5-2.5 h and the old cabin's removal 0.5-1 h, as the review proposed.
      operations=[Op("demontage", "Alte Duschabtrennung ausbauen", "Stk", (0.5, 1.0)),
                  Op("montage", "Kabine montieren und ausrichten", "Stk", (1.5, 2.5)),
                  Op("silikon", "Verfugen", "Stk", (0.4, 0.8),
                     material_per_unit=(12, 30)),
                  # meister-job: Standardkabine 219-600 (gross, 184-504 net).
                  Op("kabine", "Duschabtrennung", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(184, 504))]),

    # ── Warmwasser und Leitungen ──────────────────────────────────────
    J(key="sanitaer.boiler", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Warmwasserspeicher tauschen", unit="Stk", setup_hours=(0.5, 0.9),
      # san-06: AT 650-1,400 net (the review, from meister-job and daibau
      # Boiler-Montage 80-120 l 210-400 labour); DE 600-1,300 net (meister-
      # job: 80-l swap ≈ 1,056 gross = 887 net).
      typical_size=(1, 1), market_band_at=(650, 1400), market_band_de=(600, 1300),
      band_basis="total", confidence="medium",
      note_keys=["altgeraet_entsorgung"],
      # san-11: the size was a number nobody priced — 30 l and 300 l cost the
      # same. It is a device class now, priced on the device line
      # (pricing.py). The default class is the one the band describes.
      guided_form=[Q("liter", "Speichergröße", "choice", affects="variant",
                     options=[("bis_30", "Bis 30 l (Kleinspeicher)"),
                              ("80_120", "50 bis 120 l"),
                              ("150_200", "150 bis 200 l"),
                              ("250_300", "250 bis 300 l")],
                     default="80_120",
                     # On the device (80-120 l: 400-800): up to 30 l 200-400,
                     # 150-200 l 800-1,500 (the review, jobs.md); 250-300 l
                     # 1,100-2,000 is an estimate of this audit.
                     material_uplift={"bis_30": (-0.50, -0.50), "150_200": (0.90, 0.93),
                                      "250_300": (1.55, 1.62)},
                     material_uplift_ops={"bis_30": ["geraet"], "150_200": ["geraet"],
                                          "250_300": ["geraet"]},
                     ignored_if={"energie": WP}),
                   Q("anschluss", "Elektroanschluss vorhanden und ausreichend?",
                     "bool", affects="note", default=True,
                     ignored_if={"energie": ["indirekt"]},
                     note_if={False: "elektro_anschluss"})],
      band_by_answer={"energie": {k: {"AT": (2000, 6500), "DE": None} for k in WP},
                      "liter": {"250_300": {"AT": None, "DE": None}}},
      # san-06: 5.3-10.7 h for a like-for-like wall boiler was 2-4x
      # meister-job's 2.5 h; hours as the review proposed, and no
      # renovation setup (messy=False).
      operations=[Op("demontage", "Altgerät entleeren und ausbauen", "Stk", (0.6, 1.2),
                     debris_kg_per_unit=(30, 80), debris_type="metall"),
                  # 80-120 l: 400-800 (the review; meister-job's 80-l
                  # device is 600 gross).
                  Op("geraet", "Warmwasserspeicher", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(400, 800)),
                  # meister-job: Sicherheitsgruppe und Kleinteile 100 gross.
                  Op("sicherheitsgruppe", "Sicherheitsgruppe und Kleinteile", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(84, 84)),
                  Op("montage", "Montage, Anschluss, Inbetriebnahme", "Stk", (1.5, 2.5)),
                  # daibau (2027), delivery of a hot-water heat pump: 110 l
                  # 750-1,500, 150 l 850-2,000, 200 l 1,500-3,000, 300 l
                  # 1,900-4,000; installed 2,000-6,500 (AT, VAT not stated).
                  *[Op(f"wp_{n}", f"Warmwasser-Wärmepumpe {n} l", "Stk", (0.0, 0.0),
                       kind="material", material_per_unit=rng, optional=True)
                    for n, rng in ((110, (750, 1500)), (150, (850, 2000)),
                                   (200, (1500, 3000)), (300, (1900, 4000)))],
                  # Estimate of this audit.
                  Op("wp_montage", "Wärmepumpe: Kondensatablauf und Luftführung herstellen",
                     "Stk", (2.5, 4.5), material_per_unit=(50, 150), optional=True)]),

    J(key="sanitaer.steigleitung", trade="sanitaer", group=G, segment=S,
      label_de="Wasserleitung erneuern (Strang)", unit="lfm",
      setup_hours=(1.5, 3.0), typical_size=(8, 40),
      # DE: clean-invoice 02/2026 Unterputz 70-120 + Stemmen 20-50 + Dämmung
      # 5-15 = 95-185 EUR/m (VAT not stated). AT keeps 85-190: daibau's
      # 60-120 EUR/m is not reached at the sourced Sanitär rate with these
      # hours (confidence low).
      market_band_at=(85, 190), market_band_de=(95, 185), confidence="low",
      note_keys=["abstimmung_hausgemeinschaft"],
      guided_form=[Q_BAUJAHR, Q("verlegung", "Verlegeart", "choice", affects="variant",
                     options=[("unterputz", "Unterputz (stemmen)"),
                              ("aufputz", "Aufputz / Vorwand")],
                     default="unterputz",
                     # Audit: on the surface nothing is chased, closed or
                     # carted away. Visible clips and elbows cost a little.
                     drops={"aufputz": ["stemmen", "verschliessen"]},
                     material_uplift={"aufputz": (0.05, 0.15)},
                     material_uplift_ops={"aufputz": ["verlegen"]}),
                   # Audit: cold, hot and circulation side by side.
                   Q("rohre", "Leitungen nebeneinander (kalt, warm, Zirkulation)", "number",
                     unit="Stk", affects="variant", default=1),
                   Q("material_alt", "Altmaterial", "choice", affects="note",
                     options=[("kunststoff", "Kunststoff"), ("kupfer", "Kupfer"),
                              ("verzinkt", "Verzinkter Stahl"), ("blei", "Blei"),
                              ("unbekannt", "Unbekannt")],
                     default="unbekannt",
                     note_if={"blei": "blei_strang", "unbekannt": "blei_strang"}),
                   # san-10: a riser crosses a slab on every floor, and every
                   # crossing needs fire-stopping.
                   Q("deckendurchfuehrungen", "Deckendurchführungen (Geschosse)", "number",
                     unit="Stk", affects="variant", default=2)],
      # Wave B re-fit (rates-07): -18 % on the wall work. Wave C (san-10):
      # the pressure test is one per section, not per metre; stemmen and
      # verlegen trimmed to the review's 0.20-0.35 and 0.25-0.45 h/lfm.
      operations=[Op("stemmen", "Schlitze stemmen", "lfm", (0.20, 0.35),
                     debris_kg_per_unit=(8, 18), note_keys=["staub", "oeffnung_wand"]),
                  Op("verlegen", "Rohr verlegen und pressen", "lfm", (0.25, 0.45),
                     material_per_unit=(14, 30), qty_from="each:rohre"),
                  Op("daemmung", "Dämmung nach ÖNORM", "lfm", (0.08, 0.15),
                     material_per_unit=(3, 8), qty_from="each:rohre"),
                  Op("verschliessen", "Schlitze verschließen", "lfm", (0.16, 0.30),
                     material_per_unit=(3, 7)),
                  # The review's figures (jobs.md): Abschottung 0.5-1 h +
                  # 40-120 EUR per Geschoss, Druckprobe 1-2 h per section.
                  Op("abschottung", "Brandschutz-Abschottung Deckendurchführung", "Stk",
                     (0.5, 1.0), material_per_unit=(40, 120), qty_from="deckendurchfuehrungen"),
                  Op("druckprobe", "Druckprobe und Protokoll", "psch", (1.0, 2.0),
                     qty_from="once")]),

    J(key="sanitaer.waschmaschinenanschluss", trade="sanitaer", group=G, segment=S,
      label_de="Waschmaschinenanschluss setzen", unit="Stk",
      setup_hours=(0.5, 0.9), typical_size=(1, 1),
      # DE: clean-invoice 02/2026 Waschbecken-Anschluss 250-500 is the
      # nearest figure and the old band contains it; no AT source.
      market_band_at=(280, 700), market_band_de=(300, 750), band_basis="total",
      # `oeffnung_wand` comes from the "Unterputz" answer (extra_forms.py);
      # fixed here, it was printed for a surface-mounted connection too.
      confidence="low", note_keys=[],
      # san-11: the distance was recorded and priced nothing — 3 m and 15 m
      # cost the same. The supply and drain run is now per metre
      # (`qty_from`), the old 1.4-2.8 h spread over the default 3 m: about
      # 120 EUR/m at the Sanitär rate, inside clean-invoice's Unterputz
      # 70-120 EUR/m plus Stemmen 20-50 EUR/m.
      guided_form=[Q("entfernung", "Entfernung zur nächsten Leitung", "number",
                     unit="lfm", default=3, affects="variant")],
      operations=[Op("leitung", "Zu- und Ablauf herstellen, Wand öffnen und schließen", "lfm", (0.467, 0.933),
                     material_per_unit=(20, 50), debris_kg_per_unit=(5, 13.3),
                     qty_from="entfernung"),
                  Op("armatur", "Geräteanschlussventil und Siphon", "Stk", (0.4, 0.8),
                     material_per_unit=(35, 80)),
                  # hausjournal (2022): Hebeanlage Grauwasser klein 300-500
                  # EUR; fitting is an estimate of this audit.
                  Op("hebeanlage", "Kleinhebeanlage für Grauwasser liefern und anschließen",
                     "psch", (1.0, 2.0), material_per_unit=(300, 500), qty_from="once",
                     optional=True)]),

    # ── Wartung und Prüfung — the recurring revenue ───────────────────
    J(key="sanitaer.therme_wartung", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Thermenwartung (jährlich)", unit="Stk", setup_hours=(0.2, 0.4),
      typical_size=(1, 1), market_band_at=(170, 280), market_band_de=(175, 300),
      band_basis="total", confidence="medium",
      note_keys=["rauchfangkehrer", "wartungsvertrag"],
      guided_form=[Q("typ", "Gerätetyp", "choice", affects="variant",
                     options=[("gas", "Gastherme"), ("brennwert", "Brennwertgerät")],
                     default="gas"),
                   Q("letzte", "Letzte Wartung", "choice", affects="variant",
                     options=[("unter_2j", "Vor unter 2 Jahren"),
                              ("ueber_2j", "Vor über 2 Jahren / unbekannt")],
                     default="unter_2j", note_if={"ueber_2j": "wartungsstau"})],
      # Wave B re-fit (rates-07): 285.69 EUR AT at the sourced Sanitär rate
      # against 170-280.
      operations=[Op("wartung", "Wartung und Reinigung", "Stk", (0.84, 1.51)),
                  # Audit: its own line, because the customer can leave it
                  # out (it was 12-20 % of the 1.0-1.8 h).
                  Op("abgasmessung", "Abgasmessung mit Protokoll", "Stk", (0.16, 0.29)),
                  Op("material", "Dichtungen und Verschleißteile", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(25, 65))]),

    # san-14: one key held three services with three norms and three kinds of
    # equipment — drinking water, gas and sewer. It is the drinking-water
    # pressure test now; the sewer option is gone (a camera survey is
    # `kamerabefahrung`), and a gas or sewer test needs its own job with its
    # own sourced band, which this wave does not have.
    J(key="sanitaer.dichtheitspruefung", messy=False, trade="sanitaer", group=G, segment=S,
      label_de="Druckprobe Trinkwasserleitung mit Protokoll", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      # No page prices it (the ones found price sewers): no range.
      market_band_at=None, market_band_de=None, band_basis="total",
      offer_without_band=["AT", "DE"],
      confidence="low", note_keys=["protokoll_versicherung"],
      guided_form=[Q("umfang", "Umfang", "choice", affects="variant",
                     options=[("wohnung", "Wohnung"), ("haus", "Ganzes Haus")],
                     default="wohnung")],
      operations=[Op("pruefung", "Druckprobe durchführen", "Stk", (1.2, 2.5)),
                  Op("protokoll", "Protokoll erstellen", "Stk", (0.3, 0.7))]),

    # ── Komplettsanierung ─────────────────────────────────────────────
    J(key="sanitaer.bad_basis", trade="sanitaer", group=G, segment=S,
      label_de="Sanitärerneuerung (WC, Waschtisch, Dusche)", unit="Stk",
      setup_hours=(2.0, 4.0), typical_size=(1, 1),
      # AT: werkflow Sanitärerneuerung 3,500-7,000 net. DE: no source of its
      # own; the old band.
      market_band_at=(3500, 7000), market_band_de=(3700, 7500), band_basis="total",
      confidence="medium",
      # This job prices no Abdichtung; "ist enthalten" was wrong here too.
      note_keys=["fliesen_nicht_enthalten", "abdichtung_nicht_enthalten"],
      # The bathroom's size does not change how many objects are renewed, so
      # it is not asked (audit: it moved nothing).
      guided_form=[Q_BAUJAHR,
                   Q("leitungen", "Leitungen erneuern?", "bool", affects="variant",
                     default=False, adds={True: ["leitungen"]},
                     note_if={True: "steigleitung_zusatz"})],
      operations=[Op("demontage", "Altbestand demontieren", "Stk", (6, 11),
                     debris_kg_per_unit=(280, 600)),
                  # Wave B re-fit: 7,134 EUR AT at the sourced Sanitär rate,
                  # with the strip-out now tipped as Baumischabfall, against
                  # 3,500-7,000.
                  Op("rohinstallation", "Rohinstallation Wasser/Abwasser", "Stk", (9, 16),
                     material_per_unit=(280, 620)),
                  Op("objekte", "Sanitärobjekte und Armaturen", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(900, 2200)),
                  Op("montage", "Montage und Anschluss", "Stk", (7, 13)),
                  Op("abnahme", "Dichtheitsprüfung und Übergabe", "Stk", (1.0, 2.0)),
                  # Estimate of this audit: what a whole bathroom's first fix
                  # takes (audit_sanitaer.ROHINSTALLATION) beyond the line
                  # "Rohinstallation" above.
                  Op("leitungen", "Wasser- und Abwasserleitungen im Bad erneuern", "psch",
                     (8.0, 11.0), material_per_unit=(500, 1100), debris_kg_per_unit=(80, 150),
                     qty_from="once", optional=True)]),

    # san-05: priced per job, the full refit cost 13,692.88 for 3.5, 7 and
    # 14 m² alike, and billed the tiling at the plumber's rate. It is priced
    # per m² of floor now: the strip-out, the waterproofing and the tiling
    # scale with the room (the old per-bathroom hours spread over the default
    # 7 m²), the plumbing block, the sanitaryware and the final fitting are
    # one per bathroom (`qty_from="once"`), and the waterproofing and tiling
    # are at the tiler's rate. The electrical work had no hours of its own and
    # no source; it left the plumber's "Rohinstallation und Elektro" and is
    # excluded by `koordination_gewerke` (the electrician's trade). Estrich, Vorwand, ceiling and
    # final clean have no sourced figure yet and are not added.
    J(key="sanitaer.bad_komplett", trade="sanitaer", group=G, segment=S,
      label_de="Badsanierung komplett (inkl. Fliesen und Heizkörper)", unit="m2",
      setup_hours=(3.0, 5.0), typical_size=(4, 10),
      # AT: infina.at 800-3,000 EUR/m² (VAT not stated); werkflow Komplett-
      # umbau 9,000-16,000 net. DE: aroundhome Komplettbad 5 m² 6,000-17,500
      # and 8 m² 9,600-28,000 = 1,200-3,500 EUR/m² gross = 1,008-2,941 net.
      # Both provisional (REPORT 4.2).
      market_band_at=(800, 3000), market_band_de=(1008, 2941),
      confidence="medium",
      # `asbest_vor_1990`: estimator.ASBEST_UNLESS_NEWER, by the year given.
      note_keys=["abdichtung_nassbereich", "koordination_gewerke"],
      guided_form=[Q_BAUJAHR,
                   Q("groesse", "Badgröße", "number", unit="m2", default=7,
                     affects="qty"),
                   Q("fliesen_alt", "Aufbau der alten Fliesen", "choice",
                     affects="variant",
                     options=[("duennbett", "Dünnbett"), ("dickbett", "Dickbett"),
                              ("unbekannt", "Unbekannt")],
                     default="unbekannt",
                     # Audit: only the strip-out and its debris. A mortar bed
                     # is 0.12-0.20 h and 25-49 kg per m² of tiles more
                     # (fliesen.entfernen_dickbett), about 4 m² of tiles per
                     # m² of floor.
                     uplift={"dickbett": (0.24, 0.30), "duennbett": (-0.10, -0.05)},
                     uplift_ops={"dickbett": ["demontage"], "duennbett": ["demontage"]},
                     debris_uplift={"dickbett": (0.65, 0.78)},
                     note_if={"unbekannt": "dickbett_mehraufwand"}),
                   Q("zweitbad", "Zweites Bad/WC vorhanden?", "bool", affects="note",
                     default=False, note_if={False: "bad_nicht_nutzbar"})],
      operations=[Op("demontage", "Komplettdemontage inkl. Fliesen", "m2", (1.71, 3.29),
                     debris_kg_per_unit=(129, 300)),
                  Op("rohinstallation", "Rohinstallation Wasser/Abwasser", "psch", (14, 24),
                     material_per_unit=(420, 900), qty_from="once"),
                  Op("abdichtung", "Verbundabdichtung", "m2", (0.43, 0.86),
                     material_per_unit=(17, 40), rate_trade="fliesen"),
                  Op("fliesen", "Fliesenarbeiten", "m2", (2.57, 4.57),
                     material_per_unit=(100, 229), rate_trade="fliesen"),
                  Op("objekte", "Sanitärobjekte, Armaturen, Heizkörper", "psch", (0.0, 0.0),
                     kind="material", material_per_unit=(1400, 3200), qty_from="once"),
                  Op("montage", "Endmontage und Übergabe", "psch", (10, 18),
                     qty_from="once")]),
]

"""Maler audit (1 January 2027): ten jobs the trade was missing.

Regie by the hour, the small repair of a wall or ceiling, tiles, kitchen
fronts, wooden ceilings, entrance doors, wooden stairs, Stuckleisten,
Klimaplatten and shutters. What was wrong in the jobs that existed is fixed
where it stood (maler_deep.py, maler_gold.py, extra_forms.py, pricing.py).

**Bands.** Only where a page prices the job in that country. Every page was
opened on 1 January 2027; the figure is what the page states. Where a country
has no page the band stays None, the confidence is "low" there and the job
names the country in `offer_without_band`: a painter needs the calculation,
and the card then shows no market range instead of an invented one.

**Hours and material** without a figure behind them are estimates of this
audit, marked "est." below, and the job is "low" where the whole line-up rests
on them. Every one is corrected by the business's own accepted quotes.

**Keys.** Question keys are prefixed per job. The only shared ones are the
trade's own room questions (SHARED), which `pricing.py` prices for every
Maler job alike; alljobs.py asserts that no other key is priced there.
"""
from schema import JobType as J, Operation as Op, Question as Q
from maler_deep import G, S, Q_BAUJAHR, Q_MOEBEL, Q_RAUMHOEHE

SHARED = {"moebel", "raumhoehe"}


def _s(url, figure, unit, as_of, vat, country):
    """One structured source (see sources.py)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


AK_WIEN = _s("https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
             "preiseundprodukte/Handwerkerkosten_2026.pdf",
             "Maler Facharbeiter 64,80–120,00 €/h (Ø 81,70), Facharbeiter mit Helfer "
             "108,00–195,00 €/h (Ø 143,62); 15 Betriebe, 12.10.–4.11.2026",
             "h", "2026-11", "gross", "AT")
TL_MALER = _s("https://trustlocal.de/kosten/maler-kosten/",
              "Maler Standard 45–70 €/h, Meisterbetrieb 65–90 €/h", "h",
              "2026-12-31", "net", "DE")
HJ_FLIESEN = _s("https://www.hausjournal.net/fliesen-streichen-kosten",
                "Fliesen streichen lassen 50–70 €/m²; je weiterer Anstrich 10–20 €/m²; "
                "Beispiel Kreidefarbe mit Versiegelung 99 €/m²", "m²", "2022-02-16",
                "unknown", "DE")
LS_KUECHE = _s("https://leospardo.de/ratgeber/kueche-renovieren-kosten/",
               "Küchenfronten lackieren 80–150 €/m² Frontfläche", "m²", "2026-08-14",
               "unknown", "DE")
MJ_HOLZDECKE = _s("https://meister-job.de/was-kosten-holzdecke-lackieren/",
                  "Holzdecke komplett deckend weiß inkl. Isoliergrund 25–40 €/m²; Abschleifen "
                  "40–90 €/m²; Lasur 12–20 €/m²", "m²", "2026-10-18", "net", "DE")
HJ_HOLZDECKE = _s("https://www.hausjournal.net/holzdecke-streichen-kosten",
                  "Holzdecke streichen, ein Anstrich 15–25 €/m²", "m²", "2022-02-05",
                  "unknown", "DE")
DB_MALER = _s("https://www.daibau.at/baukostenrechner/maler",
              "Holzelemente streichen: Lasur 23–38 €/m², Acryllack 27–42 €/m²", "m²",
              "2026-06-08", "unknown", "AT")
MJ_TUER = _s("https://meister-job.de/was-kosten-tuer-lackieren/",
             "Haustür außen lackieren 250–600 €; Abbeizen +30–50 € (bis 150 €), Glas "
             "abkleben ca. 50 €", "Stk", "2026-10-18", "gross", "DE")
MJ_TREPPE = _s("https://meister-job.de/was-kosten-treppe-renovieren/",
               "Treppe abschleifen und lackieren 30–60 €/Stufe", "Stufe", "2026-10-18",
               "gross", "DE")
CI_TREPPE = _s("https://www.clean-invoice.com/wissen/allgemein/treppe-renovieren-kosten",
               "Je Stufe: Schleifen 40–70 €, Grundierung 10–20 €, Lackieren oder Ölen "
               "20–40 €; gewendelt +20–40 %", "Stufe", "2026-03", "unknown", "DE")
CI_STUCK = _s("https://www.clean-invoice.com/lexikon/stuckleisten",
              "PU-Leisten 10–25 €/lfm + Montage 5–15 €/lfm; Styropor 3–8 €/lfm; Gips "
              "15–50 €/lfm + Montage 15–30 €/lfm; Rosette 15–80 €/Stk; LED-Kanal "
              "+5–15 €/lfm", "lfm", "2026-02-11", "unknown", "DE")
HJ_INNENDAEMMUNG = _s("https://www.hausjournal.net/innendaemmung-kosten",
                      "Diffusionsoffene Innendämmung 100–200 €/m²; Beispiel Kalziumsilikat "
                      "85 m²: Material 6.550 €, Arbeit 7.800 €", "m²", "2022-04-23",
                      "unknown", "DE")


# ── Regie ────────────────────────────────────────────────────────────────
# One hour ordered is one hour billed (axes.FITTED_WITHOUT_HIDDEN_UPLIFT, like
# montage.stunde). AK Wien is gross: / 1.2 = 54-100 net. The helper: the
# survey's averages 143.62 - 81.70 = 61.92 gross = 51.60 net, which is 0.83 h
# at the catalogue's 62 EUR/h. No German page prices the helper alone.
REGIE = J(
    key="maler.regie", trade="maler", group=G, segment=S,
    label_de="Malerarbeiten nach Stunden (Regie)", unit="h",
    messy=False, setup_hours=(0.3, 0.6), typical_size=(2, 6),
    market_band_at=(54, 100), market_band_de=(45, 90), confidence="medium",
    sources=[AK_WIEN, TL_MALER],
    note_keys=["regie_abrechnung"],
    guided_form=[
        Q("rg_stunden", "Geschätzte Arbeitszeit", "number", unit="h", affects="qty",
          default=4),
        Q("rg_personen", "Wer arbeitet?", "choice", affects="variant",
          options=[("einer", "Ein Facharbeiter"),
                   ("mit_helfer", "Facharbeiter mit Helfer")],
          default="einer", adds={"mit_helfer": ["helfer"]}),
        Q("rg_material", "Farbe und Material", "choice", affects="note",
          options=[("betrieb", "Bringt der Betrieb mit, nach Verbrauch"),
                   ("kunde", "Stellt der Auftraggeber")],
          default="betrieb", note_if={"betrieb": "regie_material",
                                      "kunde": "farbe_beigestellt"}),
        Q("rg_hoehe", "Arbeitshöhe", "choice", affects="note",
          options=[("bis_3", "Bis 3 m"), ("darueber", "Über 3 m")],
          default="bis_3", note_if={"darueber": "leiter_grenze"}),
    ],
    operations=[
        Op("arbeit", "Facharbeiter, Arbeitszeit", "h", (1.0, 1.0)),
        Op("helfer", "Helfer, Arbeitszeit", "h", (0.83, 0.83)),
    ],
)

# ── Kleinreparatur ───────────────────────────────────────────────────────
# No page prices this job, so no band. Every hour is an estimate (est.).
KLEINREPARATUR = J(
    key="maler.kleinreparatur", trade="maler", group=G, segment=S,
    label_de="Wasserfleck oder Wandschaden ausbessern", unit="Stk",
    setup_hours=(0.8, 1.5), typical_size=(1, 5),
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=["AT", "DE"], sources=[],
    note_keys=["ansatz_sichtbar"],
    guided_form=[
        Q("kr_anzahl", "Anzahl Schadstellen", "number", unit="Stk", affects="qty",
          default=1),
        Q("kr_art", "Was ist zu tun?", "choice", affects="variant",
          options=[("wasserfleck", "Wasserfleck"),
                   ("duebelloecher", "Dübellöcher (bis etwa 10 Löcher je Stelle)"),
                   ("loch", "Loch oder Schlitz"),
                   ("putz", "Abgeplatzter Putz")],
          default="wasserfleck",
          drops={a: ["isoliergrund"] for a in ("duebelloecher", "loch", "putz")},
          adds={"putz": ["putz"]},
          uplift={"duebelloecher": (-0.50, -0.30), "loch": (0.30, 0.60)},
          uplift_ops={a: ["spachteln"] for a in ("duebelloecher", "loch")}),
        Q("kr_groesse", "Größe je Stelle", "choice", affects="variant",
          options=[("klein", "Bis 0,1 m² (etwa ein Blatt Papier)"),
                   ("mittel", "Bis 0,5 m²"), ("gross", "Bis 1 m²")],
          default="klein",
          uplift={"mittel": (0.25, 0.45), "gross": (0.60, 1.00)},
          uplift_ops={a: ["loesen", "putz", "spachteln", "isoliergrund", "anstrich"]
                      for a in ("mittel", "gross")},
          material_uplift={"mittel": (0.50, 1.00), "gross": (1.00, 2.00)},
          material_uplift_ops={a: ["mat"] for a in ("mittel", "gross")}),
        Q("kr_ort", "Wo ist der Schaden?", "choice", affects="variant",
          options=[("wand", "Wand"), ("decke", "Decke")], default="wand",
          uplift={"decke": (0.10, 0.20)}),
        Q("kr_ursache", "Ursache behoben und Stelle trocken", "bool", affects="note",
          default=True, note_if={"False": "wasser_ursache_offen"}),
        Q("kr_ganze_flaeche", "Ganze Wand oder Decke mitstreichen", "number", unit="m2",
          affects="variant", default=0,
          help_de="0 heißt: nur die Stelle wird gestrichen."),
        Q("kr_farbton", "Farbton und Hersteller bekannt", "bool", affects="note",
          default=True, note_if={"False": "farbton_unbekannt"}),
        Q("kr_versicherung", "Schaden wird der Versicherung gemeldet", "bool",
          affects="note", default=False, note_if={"True": "versicherung_maler"}),
    ],
    operations=[
        Op("abdecken", "Boden und Umgebung abdecken", "Stk", (0.10, 0.20)),
        Op("loesen", "Lose Teile entfernen", "Stk", (0.10, 0.20)),
        Op("putz", "Putz ergänzen", "Stk", (0.15, 0.40),
           material_per_unit=(1.00, 3.00)),
        Op("spachteln", "Zweimal spachteln und schleifen", "Stk", (0.20, 0.45)),
        Op("isoliergrund", "Isoliergrund gegen Flecken auftragen", "Stk", (0.08, 0.15)),
        Op("anstrich", "Stelle zweimal streichen", "Stk", (0.12, 0.25)),
        Op("mat", "Spachtel, Grund und Farbe", "Stk", (0, 0), kind="material",
           material_per_unit=(3.00, 8.00), waste_factor=0.10),
        # The hours and the paint of maler.innenanstrich.
        Op("flaeche", "Ganze Fläche zweimal streichen", "m2", (0.055, 0.085),
           material_per_unit=(1.20, 2.40), waste_factor=0.08,
           qty_from="kr_ganze_flaeche"),
    ],
)

# ── Fliesen lackieren ────────────────────────────────────────────────────
# hausjournal: 50-70 EUR/m². The silicone line has the hours of
# fliesen.silikonfugen; the other hours are est., their sum is the page's.
FLIESEN = J(
    key="maler.fliesen_lackieren", trade="maler", group=G, segment=S,
    label_de="Fliesen lackieren", unit="m2",
    setup_hours=(0.8, 1.5), typical_size=(6, 18),
    market_band_at=None, market_band_de=(50, 70), confidence="medium",
    offer_without_band=["AT"], sources=[HJ_FLIESEN],
    note_keys=["fliesenlack_aushaerten"],
    guided_form=[
        Q("fl_flaeche", "Fliesenfläche", "number", unit="m2", affects="qty", default=12),
        Q("fl_bereich", "Wo sind die Fliesen?", "choice", affects="note",
          options=[("kueche", "Wand in der Küche"), ("bad", "Wand im Bad"),
                   ("boden", "Boden"), ("dusche", "In der Dusche")],
          default="bad", note_if={"boden": "fliesenlack_belastung",
                                  "dusche": "fliesenlack_belastung"}),
        Q("fl_zustand", "Sitzen die Fliesen fest?", "choice", affects="note",
          options=[("fest", "Alle fest"), ("lose", "Einige lose oder gerissen")],
          default="fest", note_if={"lose": "fliesen_lose"}),
        Q("fl_system", "Beschichtung", "choice", affects="variant",
          options=[("lack", "2K-Fliesenlack"),
                   ("kreide", "Kreidefarbe mit Versiegelung")],
          default="lack",
          # The page's own example: 99 against 63 EUR/m².
          uplift={"kreide": (0.30, 0.50)}, uplift_ops={"kreide": ["lackieren"]},
          material_uplift={"kreide": (0.80, 1.40)}, material_uplift_ops={"kreide": ["mat"]},
          op_labels={"kreide": {"lackieren": "Kreidefarbe und Versiegelung auftragen",
                                "mat": "Haftgrund, Kreidefarbe und Versiegelung"}}),
        Q("fl_farbwechsel", "Von dunkel auf hell (ein Anstrich mehr)", "bool",
          affects="variant", default=False, adds={"True": ["zusatzanstrich"]}),
        Q("fl_silikon", "Silikonfugen erneuern", "number", unit="lfm", affects="variant",
          default=0),
        Q("fl_miete", "Wohnung ist gemietet", "bool", affects="note", default=False,
          note_if={"True": "miete_zustimmung"}),
    ],
    operations=[
        Op("abdecken", "Abdecken und abkleben", "m2", (0.06, 0.12)),
        Op("anschleifen", "Entfetten und anschleifen", "m2", (0.10, 0.18)),
        Op("haftgrund", "Haftgrund auftragen", "m2", (0.05, 0.09)),
        Op("lackieren", "Zweimal lackieren", "m2", (0.14, 0.26)),
        Op("mat", "Haftgrund und 2K-Fliesenlack", "m2", (0, 0), kind="material",
           material_per_unit=(10.00, 18.00), waste_factor=0.10),
        # hausjournal: 10-20 EUR/m² per further coat, 5-10 of it paint.
        Op("zusatzanstrich", "Dritter Anstrich", "m2", (0.07, 0.13),
           material_per_unit=(5.00, 8.00), waste_factor=0.10),
        Op("silikon", "Silikonfuge entfernen und neu ziehen", "lfm", (0.14, 0.28),
           material_per_unit=(0.80, 1.60), waste_factor=0.10, qty_from="fl_silikon"),
    ],
)

# ── Küchenfronten ────────────────────────────────────────────────────────
# leospardo: 80-150 EUR/m² of front. aroundhome's 240-350 is a new lacquered
# front, not a repaint, and is not used. Hours est., their sum the page's.
KUECHE = J(
    key="maler.kuechenfronten", trade="maler", group=G, segment=S,
    label_de="Küchenfronten oder Möbel lackieren", unit="m2",
    setup_hours=(1.0, 2.0), typical_size=(4, 10),
    market_band_at=None, market_band_de=(80, 150), confidence="medium",
    offer_without_band=["AT"], sources=[LS_KUECHE],
    note_keys=["lack_aushaerten"],
    guided_form=[
        Q("kf_flaeche", "Frontfläche (eine Seite)", "number", unit="m2", affects="qty",
          default=7, help_de="Türen, Schubladen und Blenden zusammen. Eine Küche hat meist "
                             "6 bis 8 m²."),
        Q("kf_material", "Oberfläche jetzt", "choice", affects="note",
          options=[("lackiert", "Lackiert"), ("holz", "Holz oder Furnier"),
                   ("folie", "Folie oder Kunststoff")],
          default="lackiert", note_if={"folie": "lack_haftprobe"}),
        Q("kf_seiten", "Welche Seiten?", "choice", affects="variant",
          options=[("aussen", "Nur außen"), ("beide", "Außen und innen")],
          default="aussen",
          uplift={"beide": (0.70, 0.90)},
          uplift_ops={"beide": ["schleifen", "haftgrund", "lackieren",
                                "schleifen_ws", "haftgrund_ws", "lackieren_ws"]},
          material_uplift={"beide": (0.80, 1.00)}, material_uplift_ops={"beide": ["mat"]}),
        Q("kf_verfahren", "Wie wird lackiert?", "choice", affects="variant",
          options=[("rolle", "Mit Rolle und Pinsel vor Ort"),
                   ("spritzen", "Gespritzt, vor Ort"),
                   ("werkstatt", "Gespritzt, in der Werkstatt")],
          default="rolle", adds={"spritzen": ["spritzkabine"],
                                 "werkstatt": ["transport", "schleifen_ws", "haftgrund_ws",
                                               "lackieren_ws"]},
          drops={"werkstatt": ["schleifen", "haftgrund", "lackieren"]},
          op_labels={"spritzen": {"lackieren": "Zweimal lackieren, gespritzt"}}),
        Q("kf_rahmen", "Fronten mit Rahmen oder Profil", "bool", affects="variant",
          default=False, uplift={"True": (0.20, 0.35)},
          uplift_ops={"True": ["schleifen", "haftgrund", "lackieren",
                                "schleifen_ws", "haftgrund_ws", "lackieren_ws"]}),
        Q("kf_griffe", "Neue Griffe montieren", "number", unit="Stk", affects="variant",
          default=0, help_de="Nur die Montage. Die Griffe stellt der Auftraggeber."),
    ],
    operations=[
        Op("aushaengen", "Fronten aushängen und wieder einhängen", "m2", (0.25, 0.45)),
        Op("schleifen", "Reinigen und anschleifen", "m2", (0.25, 0.40)),
        Op("haftgrund", "Haftgrund auftragen", "m2", (0.15, 0.25)),
        Op("lackieren", "Zweimal lackieren", "m2", (0.35, 0.60)),
        # The same work in the workshop: not covered by § 35a EStG there.
        Op("schleifen_ws", "Reinigen und anschleifen", "m2", (0.25, 0.40), offsite=True),
        Op("haftgrund_ws", "Haftgrund auftragen", "m2", (0.15, 0.25), offsite=True),
        Op("lackieren_ws", "Zweimal lackieren, gespritzt", "m2", (0.35, 0.60), offsite=True),
        Op("mat", "Haftgrund und Möbellack", "m2", (0, 0), kind="material",
           material_per_unit=(12.00, 25.00), waste_factor=0.15),
        # est., once per job.
        Op("spritzkabine", "Spritzbereich einrichten und abdichten", "psch", (1.50, 3.00),
           qty_from="once"),
        Op("transport", "Fronten in die Werkstatt und zurück bringen", "psch",
           (1.50, 3.00), qty_from="once", uplift_exempt=True),
        Op("griffe", "Griff montieren", "Stk", (0.08, 0.15), qty_from="kf_griffe"),
    ],
)

# ── Holzdecke ────────────────────────────────────────────────────────────
# meister-job (net): covering 0.50-6.50, sanding 2-9.50, priming and painting
# 14-30, insulating primer 3-6 of material, white complete 25-40. Hours are
# those at 67 EUR/h, at the lower half so the sum stays the complete price.
HOLZDECKE = J(
    key="maler.holzdecke", trade="maler", group=G, segment=S,
    label_de="Holzdecke oder Paneele streichen", unit="m2",
    setup_hours=(0.8, 1.5), typical_size=(12, 28),
    market_band_at=(23, 42), market_band_de=(25, 40), confidence="medium",
    sources=[DB_MALER, MJ_HOLZDECKE, HJ_HOLZDECKE],
    note_keys=[],
    guided_form=[
        Q("hd_flaeche", "Holzfläche", "number", unit="m2", affects="qty", default=20,
          help_de="Länge × Breite. Dachschrägen und Wandpaneele zählen dazu."),
        Q("hd_ausfuehrung", "Wie soll es werden?", "choice", affects="variant",
          options=[("deckend", "Deckend, zum Beispiel weiß"),
                   ("lasur", "Lasiert, Maserung bleibt sichtbar")],
          default="deckend", drops={"lasur": ["isoliergrund"]},
          op_labels={"lasur": {"streichen": "Zweimal lasieren"}},
          note_if={"deckend": "holz_inhaltsstoffe"}),
        Q("hd_oberflaeche", "Oberfläche jetzt", "choice", affects="note",
          options=[("lasiert", "Lasiert oder lackiert"), ("roh", "Roh"),
                   ("gewachst", "Gewachst oder geölt")],
          default="lasiert", note_if={"gewachst": "lack_haftprobe"}),
        # meister-job: 40-90 EUR/m² for stripping; hausjournal's example with
        # an old thick glaze comes to 41.80 complete. est. between the two.
        Q("hd_zustand", "Alter Anstrich", "choice", affects="variant",
          options=[("fest", "Fest"), ("abschleifen", "Muss ganz herunter")],
          default="fest", adds={"abschleifen": ["abschleifen"]},
          drops={"abschleifen": ["anschleifen"]}),
        Q("hd_nut", "Tiefe Nuten oder Kassetten", "bool", affects="variant", default=False,
          uplift={"True": (0.15, 0.30)},
          uplift_ops={"True": ["isoliergrund", "streichen"]}),
        Q_MOEBEL, Q_RAUMHOEHE, Q_BAUJAHR,
    ],
    operations=[
        Op("abdecken", "Abdecken und abkleben", "m2", (0.02, 0.05)),
        Op("anschleifen", "Reinigen und anschleifen", "m2", (0.05, 0.11)),
        Op("abschleifen", "Alten Anstrich abschleifen", "m2", (0.40, 0.80),
           debris_kg_per_unit=(0.2, 0.5)),
        Op("isoliergrund", "Isoliergrund auftragen", "m2", (0.04, 0.07),
           material_per_unit=(3.00, 6.00), waste_factor=0.10),
        Op("streichen", "Zweimal streichen", "m2", (0.13, 0.23),
           material_per_unit=(1.60, 3.80), waste_factor=0.10),
    ],
)

# ── Haustür ──────────────────────────────────────────────────────────────
# meister-job (gross): 250-600 / 1.19 = 210-504 net. Sides, metal and the
# flat's door are est. from the same page (Zimmertür 150-450).
HAUSTUER = J(
    key="maler.haustuer_lackieren", trade="maler", group=G, segment=S,
    label_de="Haustür oder Wohnungstür lackieren", unit="Stk",
    setup_hours=(0.6, 1.2), typical_size=(1, 3),
    market_band_at=None, market_band_de=(210, 504), confidence="medium",
    offer_without_band=["AT"], sources=[MJ_TUER],
    note_keys=["tuer_offen"],
    guided_form=[
        Q("ht_anzahl", "Anzahl Türen", "number", unit="Stk", affects="qty", default=1),
        Q("ht_tuer", "Welche Tür?", "choice", affects="variant",
          options=[("haustuer", "Haustür im Freien"),
                   ("wohnungstuer", "Wohnungstür innen im Haus")],
          default="haustuer", uplift={"wohnungstuer": (-0.35, -0.20)},
          uplift_ops={"wohnungstuer": ["schleifen", "lackieren"]}),
        Q("ht_seiten", "Welche Seiten?", "choice", affects="variant",
          options=[("eine", "Nur eine Seite"), ("beide", "Beide Seiten")],
          default="eine", uplift={"beide": (0.60, 0.80)},
          uplift_ops={"beide": ["schleifen", "grundieren", "lackieren"]},
          material_uplift={"beide": (0.60, 0.80)}, material_uplift_ops={"beide": ["mat"]}),
        Q("ht_material", "Woraus ist die Tür?", "choice", affects="note",
          options=[("holz", "Holz"), ("metall", "Metall"), ("kunststoff", "Kunststoff")],
          default="holz", note_if={"kunststoff": "lack_haftprobe"}),
        Q("ht_zustand", "Alter Anstrich", "choice", affects="variant",
          options=[("fest", "Fest"), ("blaettert", "Blättert ab, muss herunter")],
          default="fest", adds={"blaettert": ["abbeizen"]}),
        Q("ht_system", "Anstrich", "choice", affects="variant",
          options=[("lack", "Deckend lackiert"), ("lasur", "Lasur, Maserung sichtbar")],
          default="lack",
          op_labels={"lasur": {"lackieren": "Zweimal lasieren",
                               "mat": "Holzgrund und Lasur"}},
          note_if={"lasur": "lasur_intervall"}),
        Q("ht_glas", "Glaseinsatz abkleben", "bool", affects="variant", default=False,
          adds={"True": ["glas"]}),
        Q("ht_brandschutz", "Brandschutztür", "bool", affects="note", default=False,
          note_if={"True": "brandschutztuer_lack"}),
        Q_BAUJAHR,
    ],
    operations=[
        Op("beschlaege", "Beschläge abnehmen und wieder montieren", "Stk", (0.40, 0.70)),
        Op("schleifen", "Schleifen und ausbessern", "Stk", (0.90, 1.60)),
        # +30-50, up to 150 EUR (gross): 0.4-1.2 h and the stripper.
        Op("abbeizen", "Alten Anstrich entfernen", "Stk", (0.40, 1.20),
           material_per_unit=(5.00, 10.00)),
        Op("grundieren", "Grundieren", "Stk", (0.35, 0.60)),
        Op("lackieren", "Zweimal lackieren", "Stk", (1.00, 1.80)),
        # About 50 EUR gross.
        Op("glas", "Glaseinsatz abkleben", "Stk", (0.50, 0.70)),
        Op("mat", "Grundierung und Lack", "Stk", (0, 0), kind="material",
           material_per_unit=(25.00, 50.00), waste_factor=0.10),
    ],
)

# ── Holztreppe ───────────────────────────────────────────────────────────
# The hours per step are those of boden.treppe_renovieren, the same work
# sold by the floor layer: 25 (meister-job 30 gross) to 130 (clean-invoice).
TREPPE = J(
    key="maler.treppe_lackieren", trade="maler", group=G, segment=S,
    label_de="Holztreppe lackieren", unit="Stufe",
    setup_hours=(1.0, 2.0), typical_size=(10, 18),
    market_band_at=None, market_band_de=(25, 130), confidence="medium",
    offer_without_band=["AT"], sources=[MJ_TREPPE, CI_TREPPE],
    note_keys=["treppe_gesperrt"],
    guided_form=[
        Q("tl_stufen", "Anzahl Stufen", "number", unit="Stufe", affects="qty", default=14),
        Q("tl_methode", "Was wird gemacht?", "choice", affects="variant",
          options=[("schleifen", "Ganz abschleifen und klar lackieren"),
                   ("deckend", "Anschleifen und deckend lackieren")],
          default="schleifen", drops={"deckend": ["schleifen"]},
          adds={"deckend": ["anschleifen"]},
          op_labels={"deckend": {"lackieren": "Zweimal deckend lackieren"}}),
        # est.: a riser is about half the face of a tread.
        Q("tl_flaechen", "Welche Flächen?", "choice", affects="variant",
          options=[("tritt", "Nur Trittstufen"),
                   ("setz", "Tritt- und Setzstufen")],
          default="tritt", uplift={"setz": (0.30, 0.50)},
          uplift_ops={"setz": ["schleifen", "anschleifen", "grundieren", "lackieren"]},
          material_uplift={"setz": (0.40, 0.60)},
          material_uplift_ops={"setz": ["grundieren", "lackieren"]}),
        Q("tl_form", "Treppenform", "choice", affects="variant",
          options=[("gerade", "Gerade"), ("gewendelt", "Gewendelt")],
          default="gerade", uplift={"gewendelt": (0.20, 0.40)}),
        Q("tl_gelaender", "Geländer mitlackieren", "number", unit="lfm", affects="variant",
          default=0),
        Q("tl_gelaender_art", "Geländer aus", "choice", affects="variant",
          options=[("staebe", "Holz mit geraden Stäben"),
                   ("gedrechselt", "Holz, gedrechselt oder verziert")],
          default="staebe", uplift={"gedrechselt": (0.30, 0.60)},
          uplift_ops={"gedrechselt": ["gelaender"]}),
        Q("tl_rutsch", "Rutschhemmung gewünscht", "bool", affects="variant",
          default=False, adds={"True": ["rutschhemmung"]}),
    ],
    operations=[
        Op("schleifen", "Stufe abschleifen (3 Durchgänge)", "Stufe", (0.40, 0.70)),
        Op("anschleifen", "Stufe reinigen und anschleifen", "Stufe", (0.10, 0.20)),
        Op("grundieren", "Grundieren", "Stufe", (0.10, 0.20),
           material_per_unit=(1.00, 2.00), waste_factor=0.10),
        Op("lackieren", "Zweimal mit Treppenlack lackieren", "Stufe", (0.25, 0.40),
           material_per_unit=(3.00, 6.00), waste_factor=0.10),
        # hausjournal: 30-70 EUR/lfm.
        Op("gelaender", "Geländer schleifen und zweimal lackieren", "lfm", (0.40, 0.90),
           material_per_unit=(3.00, 7.00), waste_factor=0.10, qty_from="tl_gelaender"),
        # est.
        Op("rutschhemmung", "Rutschhemmenden Zusatz einarbeiten", "Stufe", (0.02, 0.05),
           material_per_unit=(0.50, 1.50)),
    ],
)

# ── Stuckleisten ─────────────────────────────────────────────────────────
# clean-invoice: PU 10-25 + Montage 5-15 = 15-40 EUR/lfm.
STUCK = J(
    key="maler.stuckleisten", trade="maler", group=G, segment=S,
    label_de="Stuckleisten montieren", unit="lfm",
    setup_hours=(0.5, 1.0), typical_size=(10, 30),
    market_band_at=None, market_band_de=(15, 40), confidence="medium",
    offer_without_band=["AT"], sources=[CI_STUCK],
    note_keys=[],
    guided_form=[
        Q("sl_laenge", "Länge", "number", unit="lfm", affects="qty", default=20,
          help_de="Raumumfang: 2 × (Länge + Breite)."),
        Q("sl_material", "Material", "choice", affects="variant",
          options=[("pu", "Hartschaum (PU)"), ("styropor", "Styropor"),
                   ("gips", "Gips")],
          default="pu",
          # The middle of each range against PU 17.50; Gips is mounted at
          # 15-30 against 5-15.
          material_uplift={"styropor": (-0.75, -0.60), "gips": (0.70, 1.00)},
          material_uplift_ops={a: ["leiste"] for a in ("styropor", "gips")},
          drops={"gips": ["kleben"]}, adds={"gips": ["ansetzen"]},
          op_labels={"styropor": {"leiste": "Styroporleiste und Kleber"},
                     "gips": {"leiste": "Gipsleiste und Ansetzgips"}},
          note_if={"gips": "stuck_gips_besichtigung"}),
        Q("sl_ecken", "Anzahl Ecken", "number", unit="Stk", affects="variant", default=4),
        Q("sl_rosetten", "Rosetten", "number", unit="Stk", affects="variant", default=0),
        Q("sl_streichen", "Leisten nach der Montage streichen", "bool", affects="variant",
          default=False, adds={"True": ["streichen"]}),
        Q("sl_led", "Mit Lichtkanal (LED-Profil)", "bool", affects="variant",
          default=False, adds={"True": ["led_kanal"]},
          note_if={"True": "led_elektriker"}),
        Q("sl_beistellen", "Leisten stellt der Auftraggeber", "bool", affects="variant",
          default=False, drops={"True": ["leiste"]}, adds={"True": ["kleber"]},
          note_if={"True": "leisten_beigestellt"}),
    ],
    operations=[
        Op("anzeichnen", "Anzeichnen und Untergrund reinigen", "lfm", (0.02, 0.04)),
        Op("kleben", "Zuschneiden und kleben", "lfm", (0.06, 0.11)),
        Op("ansetzen", "Zuschneiden und ansetzen", "lfm", (0.13, 0.26)),
        Op("fugen", "Stöße und Fugen füllen", "lfm", (0.02, 0.05)),
        Op("ecke", "Ecke auf Gehrung schneiden", "Stk", (0.05, 0.10), qty_from="sl_ecken"),
        Op("leiste", "PU-Leiste und Kleber", "lfm", (0, 0), kind="material",
           material_per_unit=(10.00, 25.00), waste_factor=0.10),
        Op("kleber", "Kleber und Acryl", "lfm", (0, 0), kind="material",
           material_per_unit=(0.80, 1.60), waste_factor=0.10),
        Op("rosette", "Rosette liefern und montieren", "Stk", (0.30, 0.60),
           material_per_unit=(15.00, 80.00), qty_from="sl_rosetten"),
        Op("streichen", "Leisten zweimal streichen", "lfm", (0.04, 0.08),
           material_per_unit=(0.30, 0.60), waste_factor=0.10),
        # The page's +5-15 EUR/lfm is the channel, without lights or wiring.
        Op("led_kanal", "Profil mit Lichtkanal, Aufpreis", "lfm", (0, 0), kind="material",
           material_per_unit=(5.00, 15.00), waste_factor=0.10),
    ],
)

# ── Klimaplatten ─────────────────────────────────────────────────────────
# hausjournal's example: 85 m², material 6,550 = 77 EUR/m², labour 7,800 =
# 92 EUR/m². The page does not say how thick the board is: 30 mm is est.
KLIMAPLATTEN = J(
    key="maler.klimaplatten", trade="maler", group=G, segment=S,
    label_de="Klimaplatten innen anbringen (Kalziumsilikat)", unit="m2",
    setup_hours=(1.5, 3.0), typical_size=(6, 24),
    market_band_at=None, market_band_de=(100, 200), confidence="medium",
    offer_without_band=["AT"], sources=[HJ_INNENDAEMMUNG],
    note_keys=["klimaplatten_anstrich", "klimaplatten_waermeschutz"],
    guided_form=[
        Q("kp_flaeche", "Wandfläche", "number", unit="m2", affects="qty", default=15),
        Q("kp_staerke", "Plattenstärke", "choice", affects="variant",
          options=[("25", "25 mm"), ("30", "30 mm"), ("50", "50 mm")], default="30",
          material_uplift={"25": (-0.12, -0.06), "50": (0.25, 0.45)},
          material_uplift_ops={a: ["platte"] for a in ("25", "50")}),
        Q("kp_untergrund", "Untergrund", "choice", affects="variant",
          options=[("putz", "Putz, fest"),
                   ("tapete", "Tapete oder Dispersionsfarbe"),
                   ("gips", "Gipsputz")],
          default="putz", adds={"tapete": ["altbelag"]},
          note_if={"gips": "gipsputz_klimaplatten"}),
        Q("kp_laibungen", "Fensterlaibungen mitdämmen", "number", unit="lfm",
          affects="variant", default=0),
        Q("kp_oberflaeche", "Oberfläche", "choice", affects="variant",
          options=[("silikat", "Mit Silikatfarbe gestrichen"),
                   ("glatt", "Nur gespachtelt")],
          default="silikat", drops={"glatt": ["streichen"]}),
        Q("kp_schimmel", "Schimmel an der Wand", "bool", affects="note", default=False,
          note_if={"True": "schimmel_vorher"}),
        Q("kp_ursache", "Ursache der Feuchte geklärt", "bool", affects="note",
          default=True, note_if={"False": "klimaplatten_ursache"}),
    ],
    operations=[
        Op("altbelag", "Tapete oder Farbe entfernen", "m2", (0.12, 0.22),
           debris_kg_per_unit=(0.3, 1.0)),
        Op("reinigen", "Untergrund reinigen und ausgleichen", "m2", (0.10, 0.20)),
        Op("kleben", "Platten zuschneiden und vollflächig kleben", "m2", (0.40, 0.70),
           debris_kg_per_unit=(0.5, 1.0)),
        Op("armieren", "Kalkspachtel mit Gewebe auftragen", "m2", (0.22, 0.36)),
        Op("streichen", "Zweimal mit Silikatfarbe streichen", "m2", (0.07, 0.11),
           material_per_unit=(2.00, 4.00), waste_factor=0.08),
        Op("platte", "Kalziumsilikatplatte, Kleber und Spachtel", "m2", (0, 0),
           kind="material", material_per_unit=(55.00, 85.00), waste_factor=0.08),
        Op("laibung", "Laibungsplatte zuschneiden und kleben", "lfm", (0.25, 0.45),
           material_per_unit=(12.00, 20.00), waste_factor=0.10, qty_from="kp_laibungen"),
    ],
)

# ── Fensterläden ─────────────────────────────────────────────────────────
# No page prices this job, so no band; hausjournal describes the steps and
# the two to three coats. Every hour is est.
FENSTERLAEDEN = J(
    key="maler.fensterlaeden", trade="maler", group=G, segment=S,
    label_de="Fensterläden streichen", unit="Stk",
    setup_hours=(0.8, 1.5), typical_size=(4, 12),
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=["AT", "DE"],
    note_keys=["witterung"],
    guided_form=[
        Q("fd_anzahl", "Anzahl Flügel", "number", unit="Stk", affects="qty", default=8,
          help_de="Jeden Flügel einzeln zählen: ein Fenster hat meist zwei."),
        Q("fd_bauart", "Bauart", "choice", affects="variant",
          options=[("glatt", "Glatt oder mit Brettern"), ("lamellen", "Mit Lamellen")],
          default="glatt", uplift={"lamellen": (0.60, 1.00)},
          uplift_ops={"lamellen": ["schleifen", "altanstrich", "grundieren", "streichen"]},
          material_uplift={"lamellen": (0.30, 0.60)},
          material_uplift_ops={"lamellen": ["mat"]}),
        Q("fd_groesse", "Größe", "choice", affects="variant",
          options=[("fenster", "Für ein Fenster"), ("tuer", "Für eine Balkon- oder Terrassentür")],
          default="fenster", uplift={"tuer": (0.40, 0.70)},
          uplift_ops={"tuer": ["schleifen", "altanstrich", "grundieren", "streichen"]},
          material_uplift={"tuer": (0.50, 0.80)}, material_uplift_ops={"tuer": ["mat"]}),
        Q("fd_zustand", "Alter Anstrich", "choice", affects="variant",
          options=[("fest", "Fest"), ("blaettert", "Blättert ab")],
          default="fest", adds={"blaettert": ["altanstrich"]},
          note_if={"blaettert": "holz_morsch"}),
        Q("fd_abnehmen", "Läden können abgenommen werden", "bool", affects="variant",
          default=True, drops={"False": ["abnehmen"]},
          note_if={"False": "laeden_montiert"}),
        Q("fd_anstrich", "Anstrich", "choice", affects="variant",
          options=[("deckend", "Deckend, in Farbe"), ("lasur", "Lasur, Maserung sichtbar")],
          default="deckend",
          op_labels={"lasur": {"streichen": "Zweimal lasieren",
                               "mat": "Holzgrund und Lasur"}},
          note_if={"lasur": "lasur_intervall"}),
        Q_BAUJAHR,
    ],
    operations=[
        Op("abnehmen", "Fensterladen aushängen und wieder einhängen", "Stk", (0.15, 0.30)),
        Op("schleifen", "Reinigen und schleifen", "Stk", (0.35, 0.70)),
        Op("altanstrich", "Losen Altanstrich entfernen", "Stk", (0.30, 0.60)),
        Op("grundieren", "Grundieren", "Stk", (0.20, 0.35)),
        Op("streichen", "Zweimal streichen", "Stk", (0.50, 0.90)),
        Op("mat", "Grundierung und Lack", "Stk", (0, 0), kind="material",
           material_per_unit=(8.00, 18.00), waste_factor=0.10),
    ],
)

JOBS = [REGIE, KLEINREPARATUR, FLIESEN, KUECHE, HOLZDECKE, HAUSTUER, TREPPE, STUCK,
        KLIMAPLATTEN, FENSTERLAEDEN]


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced) - SHARED)
    assert not clash, f"audit_maler question keys priced by pricing.PRICING: {clash}"

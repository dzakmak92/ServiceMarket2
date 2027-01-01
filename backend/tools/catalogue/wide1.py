from schema import JobType as J, Operation as Op, Question as Q
from gebaeude_forms import GEBAEUDE_FORMS as GF

# ══ Bauen & Renovieren (1,224 businesses — largest building group) ════
BAUEN = [
    # inn-12: tragend vs nichttragend is the driver (sanier.de 27.10.2025,
    # netto: labour from 80 EUR/m² non-bearing, from 400 bearing; example
    # 2 m² bearing 1,350 EUR without Statiker and disposal). AT says Pölzung.
    J(key="maurer.durchbruch", trade="maurer", group="Bauen & Renovieren",
      segment="Maurer & Betonbau", label_de="Wanddurchbruch mit Sturz", unit="Stk",
      setup_hours=(1.5, 2.5), typical_size=(1, 1),
      market_band_at=(900, 2600), market_band_de=(950, 2800), band_basis="total",
      confidence="low",
      note_keys=["staub", "abtransport"],
      guided_form=[
          Q("wand", "Wand", "choice", affects="variant",
            options=[("tragend", "Tragende Wand"), ("nichttragend", "Nichttragende Wand"),
                     ("leicht", "Leichtbauwand aus Gipskarton")],
            default="tragend",
            note_if={"tragend": "statik_pflicht", "nichttragend": "statik_nicht_tragend",
                     "leicht": "recyclinggips"}),
      ],
      operations=[
          Op("statik", "Abstützung stellen", "Stk", (1.5, 3.0)),
          Op("durchbruch", "Durchbruch herstellen", "Stk", (4.0, 8.0)),
          Op("sturz", "Sturz einbauen", "Stk", (2.0, 4.0),
             material_per_unit=(180, 420)),
          Op("sturz_klein", "Fertigsturz einsetzen", "Stk", (0.8, 1.5),
             material_per_unit=(25, 60), optional=True),
          Op("durchbruch_gk", "Öffnung in Gipskartonwand schneiden und einfassen", "Stk",
             (1.5, 2.5), material_per_unit=(20, 45), optional=True,
             debris_kg_per_unit=(40, 70), debris_type="baumischabfall"),
          # sanier.de: disposal at least 100 €/m², so 200 for a door opening of
          # 2 m²; the wide openings of 5 m² and 8 m² and a thick wall go by
          # the answer (newbuild.py).
          Op("entsorgung", "Bauschutt abtransportieren und entsorgen", "Stk", (0.0, 0.0),
             kind="disposal", material_per_unit=(170, 230)),
          Op("laibung", "Laibungen verputzen", "Stk", (2.0, 4.0),
             material_per_unit=(40, 90)),
      ]),
    J(key="maurer.wand_mauern", trade="maurer", group="Bauen & Renovieren",
      segment="Maurer & Betonbau", label_de="Wand mauern (nichttragend)", unit="m2",
      setup_hours=(1.0, 2.0), typical_size=(6, 25),
      market_band_at=None, market_band_de=(55, 115), confidence="low",
      offer_without_band=["AT"],
      note_keys=["statik_nicht_tragend"],
      operations=[
          Op("mauern", "Mauerwerk herstellen", "m2", (0.40, 0.68),
             material_per_unit=(18, 32)),
          Op("tuersturz", "Türöffnung anlegen, Sturz einbauen", "Stk", (0.5, 0.9),
             material_per_unit=(15, 35), qty_from="mw_tueren"),
          Op("verputzen", "Verputzen beidseitig", "m2", (0.24, 0.42),
             material_per_unit=(6, 12)),
      ]),
    J(key="metallbau.gelaender", trade="metallbau", group="Bauen & Renovieren",
      segment="Metallbau", label_de="Geländer fertigen und montieren", unit="lfm",
      # geb-11: the Aufmaß is one visit per job, not 0.10-0.20 h per metre;
      # it moves into the setup (1-2 h on top of the 1.5-3 h). A railing
      # fitted to a finished slab makes no dust to protect against (geb-10).
      messy=False, setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
      setup_hours=(2.5, 5.0), typical_size=(3, 15),
      # clean-invoice.com "Kosten und Kalkulation Metallbau" (11.02.2026, DE):
      # Stahl verzinkt 200-350 EUR/lfm at the default answer; Edelstahl
      # 350-600 and Glas +100-200 are reached through `mb_ausfuehrung`. The
      # page calls only its hourly rate net, so the lower end is / 1.19. AT
      # has no page: no band there (roof audit).
      market_band_at=None, market_band_de=(168, 350), confidence="low",
      offer_without_band=["AT"],
      band_by_answer={"mb_ausfuehrung": {"edelstahl": {"AT": None, "DE": (294, 600)}}},
      note_keys=["aufmass_vor_fertigung", "absturzsicherung_norm"],
      guided_form=GF["metallbau.gelaender"],
      operations=[
          Op("fertigung", "Fertigung in der Werkstatt", "lfm", (0.6, 1.2),
             material_per_unit=(70, 160), offsite=True),
          # Estimate, no page.
          Op("altes_gelaender", "Altes Geländer demontieren und entsorgen", "lfm", (0.3, 0.6),
             debris_kg_per_unit=(15, 30), debris_type="metall", optional=True),
          Op("montage", "Montage und Verankerung", "lfm", (0.6, 1.2)),
      ]),
    J(key="geruest.standard", trade="geruest", group="Bauen & Renovieren",
      segment="Gerüstbau", label_de="Fassadengerüst (Auf-/Abbau + 4 Wochen)",
      # geb-14, per the review (jobs.md §11): no protective setup for a
      # scaffold (messy False); the fixed block is the lorry and the crew's
      # drive (4-7 h), and DE has the 1,200 EUR minimum (schema.py).
      unit="m2", messy=False, setup_label_de="Transport und Anfahrt",
      setup_hours=(4.0, 7.0), typical_size=(80, 300),
      # meister-job.de "Was kostet ein Baugerüst" (02.09.2026, net example):
      # 5-9 EUR/m² incl. Auf-/Abbau and 4 weeks, worked example 8.50; the
      # review's DE band 6-11. Roof audit: the one Austrian page (an article
      # whose own figures do not add up) is no evidence, and no Austrian
      # price list was found, so Austria shows no market band.
      market_band_at=None, market_band_de=(6, 11), confidence="medium",
      offer_without_band=["AT"],
      note_keys=["standzeit", "geruest_oeffentlich"],
      guided_form=GF["geruest.standard"],
      operations=[
          Op("aufbau", "Gerüst aufbauen", "m2", (0.05, 0.08)),
          Op("miete", "Gerüstmiete 4 Wochen", "m2", (0.0, 0.0), kind="material",
             material_per_unit=(1.50, 3.00)),
          Op("abbau", "Gerüst abbauen", "m2", (0.03, 0.05)),
          Op("netz", "Staubschutznetz", "m2", (0.0, 0.0), kind="material",
             material_per_unit=(4, 4), optional=True),
          Op("plane", "Wetterschutzplane", "m2", (0.0, 0.0), kind="material",
             material_per_unit=(6, 6), optional=True),
          Op("verlaengerung", "Verlängerung der Standzeit (je m² und Woche)", "m2",
             (0.0, 0.0), kind="material", material_per_unit=(0.40, 1.40),
             qty_from="each:gr_wochen"),
          Op("konsolen", "Konsolen zur Verbreiterung", "lfm", (0.0, 0.0), kind="material",
             material_per_unit=(7, 9), qty_from="gr_konsolen"),
          Op("fangnetz", "Dachfangnetz an der Traufe", "lfm", (0.0, 0.0), kind="material",
             material_per_unit=(15, 15), qty_from="gr_fangnetz"),
      ]),
    # Priced as AK Wien surveys it: one price per opening, and the time of
    # day and the lock as surcharges on that price (svc-03, mon-05; the
    # uplifts and their sources are in pricing.py). It is deliberately not
    # `emergency_capable`: the Notdienst hourly rate on every hour priced a
    # night opening at 359 EUR net against AK Wien's 145-160. The separate
    # "Anfahrt" operation is gone (E8, rates-11): the setup line is already
    # the Anfahrt, and the opening keeps the travel hours it carried, so the
    # weekday price (117.27 EUR AT against AK Wien Ø 111 net) is unchanged.
    J(key="schluessel.tueroeffnung", messy=False,
      trade="montage", group="Bauen & Renovieren",
      segment="Schlüsseldienst", label_de="Türöffnung (zugefallen)", unit="Stk",
      setup_hours=(0.8, 1.4), typical_size=(1, 1),
      market_band_at=(90, 250), market_band_de=(95, 280), band_basis="total",
      confidence="medium",
      note_keys=["identitaetsnachweis"],
      operations=[
          Op("oeffnung", "Tür zerstörungsfrei öffnen", "Stk", (0.7, 1.7)),
          # svc-10: only when the cylinder may be drilled out (`beschaedigung`
          # = Nein). The review's figure: 0.2 h and the 25-80 EUR cylinder
          # material `montage.schliesszylinder` prices.
          Op("zylinder", "Neuer Schließzylinder nach Aufbohren", "Stk", (0.15, 0.25),
             material_per_unit=(25, 80), optional=True),
      ]),
    # inn-07: 406 EUR for one bank was labour at 2-3x the market. Per lfm
    # now, from meister-job.de (02.09.2026, DE, Beispiel brutto): Naturstein
    # innen 17-50 EUR/lfm material, Montage 21-45, Demontage und Entsorgung
    # 20-25 EUR/lfm; two 1.5 m banks about 320 EUR brutto, 90 EUR/lfm net.
    # Bau audit: the page's figures are gross, so every one is divided by 1.19
    # (material 14.3-42, Montage 17.6-37.8, Demontage und Entsorgung
    # 16.8-21); the disposal is inside the last one and no longer a second
    # line. Hours are those figures at the Maurer mid rate. Band: the three
    # lines and the page's 30 € travel over 3 m, net. No Austrian page.
    J(key="steinmetz.fensterbank", trade="maurer", group="Bauen & Renovieren",
      segment="Steinmetz", label_de="Fensterbank Naturstein tauschen", unit="lfm",
      setup_hours=(0.5, 0.8), typical_size=(1.5, 6),
      market_band_at=None, market_band_de=(57.14, 109.24),
      confidence="low", offer_without_band=["AT"],
      note_keys=["aufmass_vor_fertigung"],
      operations=[
          Op("demontage", "Alte Bank entfernen und entsorgen", "lfm", (0.26, 0.33)),
          Op("platte", "Steinplatte nach Maß", "lfm", (0.0, 0.0), kind="material",
             material_per_unit=(14.3, 42)),
          Op("montage", "Versetzen und verfugen", "lfm", (0.28, 0.60)),
      ]),
]

# ══ Möbel & Einrichtung — Tischler (839) ══════════════════════════════
TISCHLER = [
    J(key="tischler.innentuer", trade="tischler", group="Möbel & Einrichtung",
      segment="Tischler & Schreiner",
      label_de="Innentür liefern und montieren (inkl. Zarge)",
      unit="Stk", setup_hours=(0.6, 1.2), typical_size=(1, 5),
      # Holz audit: the page's whole job, 350-760 gross with removal and
      # disposal, net per country. The old band was above its own source.
      market_band_at=(292, 633), market_band_de=(294, 639), band_basis="total",
      confidence="medium",
      # mon-10/mon-15: 1-2 h of fitting per door, not 4-8. Demontage 0.4-0.8,
      # Montage 1.2-2.0, Anschluss 0.2-0.4 (the review's figures); default
      # about 531 EUR net AT (clean-invoice complete 294-639 net).
      # The disposal note moves to the answer `ti_alttuer` (newbuild.py).
      note_keys=["aufmass_vor_fertigung", "element_enthalten"],
      operations=[
          Op("demontage", "Alte Tür und Zarge ausbauen", "Stk", (0.4, 0.8),
             debris_kg_per_unit=(30, 55)),
          # Holz audit: clean-invoice's own parts list (gross): Türblatt 70-150,
          # Zarge 80-180, Drücker 20-80, Bänder 15-40 = 185-450, net 155-378.
          Op("tuerblatt", "Türblatt, Zarge, Bänder und Drückergarnitur", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(155, 378)),
          Op("montage", "Zarge setzen, Tür einhängen, justieren", "Stk", (1.2, 2.0)),
          Op("anschluss", "Anschlussfugen schließen", "Stk", (0.2, 0.4),
             material_per_unit=(8, 18)),
      ]),
    J(key="tischler.einbauschrank", trade="tischler", group="Möbel & Einrichtung",
      segment="Tischler & Schreiner", label_de="Einbauschrank nach Maß", unit="lfm",
      # mon-14/mon-10: Aufmaß und Planung is once per job, 2-4 h, so it sits
      # in the setup (1.5-3.0 + 2-4 h) rather than at 0.4-0.9 h per lfm.
      setup_hours=(3.5, 7.0), typical_size=(2, 6),
      market_band_at=(650, 1600), market_band_de=(700, 1700), confidence="low",
      note_keys=["aufmass_vor_fertigung", "untergrund_eben"],
      operations=[
          Op("korpus", "Korpus und Fronten", "lfm", (0.0, 0.0), kind="material",
             material_per_unit=(320, 800), waste_factor=0.06),
          # Holz audit: workshop hours are no § 35a work, and what is built
          # moves them (`answers_apply`); stairs and an occupied flat do not.
          Op("fertigung", "Fertigung in der Werkstatt", "lfm", (2.5, 5.0),
             offsite=True, answers_apply=True),
          Op("montage", "Montage vor Ort", "lfm", (1.5, 3.0)),
          # clean-invoice, Stand 11.02.2026: Schubladen mit Vollauszug 40-120,
          # LED 50-200 €, Schiebetüren +100-300 € je Tür. VAT is not stated:
          # the lower end is read as gross, the upper end as it stands.
          Op("schiebetuer", "Schiebetür statt Drehtüren", "Stk", (0.3, 0.6),
             material_per_unit=(70, 260), qty_from="te_schiebe"),
          Op("schublade", "Schublade mit Vollauszug", "Stk", (0.1, 0.2),
             material_per_unit=(30, 110), qty_from="te_laden"),
          Op("led", "LED-Beleuchtung im Schrank", "Stk", (0.2, 0.4),
             material_per_unit=(35, 175), qty_from="te_led", note_keys=["led_steckdose"]),
      ]),
    J(key="tischler.moebelmontage", messy=False, trade="tischler", group="Möbel & Einrichtung",
      segment="Tischler & Schreiner", label_de="Möbelmontage (Kaufmöbel)", unit="h",
      setup_hours=(0.5, 1.0), typical_size=(2, 8),
      market_band_at=(50, 85), market_band_de=(50, 90), confidence="medium",
      note_keys=["montageanleitung_bauseits"],
      operations=[Op("montage", "Möbel montieren", "h", (1.0, 1.0))]),
]

# ══ Küche (139) ═══════════════════════════════════════════════════════
KUECHE = [
    J(key="kueche.montage", trade="kueche", group="Küche", segment="Küchenbau",
      label_de="Küche montieren inkl. Arbeitsplatte (Möbel bauseits)", unit="lfm",
      setup_hours=(1.5, 3.0), typical_size=(3, 8),
      market_band_at=(190, 420), market_band_de=(200, 450), confidence="medium",
      note_keys=["anschluesse_vorhanden", "wand_lot", "element_bauseits"],
      # mon-10: labour 1.6-3.0 h/lfm in all (was 2.25-4.2), each operation
      # scaled by the same 0.71; default about 274 EUR/lfm AT (Küchenstudio
      # 200-350 gross, 168-294 net).
      operations=[
          Op("unterschraenke", "Unterschränke stellen und ausrichten", "lfm", (0.53, 0.93)),
          Op("oberschraenke", "Oberschränke montieren", "lfm", (0.39, 0.71)),
          Op("arbeitsplatte", "Arbeitsplatte zuschneiden und montieren", "lfm", (0.46, 0.86),
             material_per_unit=(60, 160), waste_factor=0.08),
          Op("anschluss", "Geräte anschließen (E/Wasser)", "lfm", (0.21, 0.50)),
      ]),
    J(key="kueche.demontage", trade="kueche", group="Küche", segment="Küchenbau",
      label_de="Alte Küche demontieren und entsorgen", unit="lfm",
      setup_hours=(0.8, 1.5), typical_size=(3, 8),
      market_band_at=(55, 130), market_band_de=(58, 140), confidence="medium",
      note_keys=["abtransport", "altgeraet_entsorgung"],
      # mon-19: the "Entsorgung" operation (kind disposal, all zero) never
      # produced a position; the Sperrmüll is priced on `demontage`.
      operations=[
          Op("demontage", "Küche demontieren", "lfm", (0.6, 1.1),
             debris_kg_per_unit=(55, 110), debris_type="sperrmuell"),
      ]),
]

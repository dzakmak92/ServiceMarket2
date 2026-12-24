from schema import JobType as J, Operation as Op
from gebaeude_forms import GEBAEUDE_FORMS as GF

# ══ Fahrzeuge (2,839 — the largest group in the directory) ════════════
#
# Deliberately shallow, and the reason matters.
#
# Vehicle repair is not estimated from area and condition. It is priced from
# manufacturer Arbeitswerte — AW units of 5-6 minutes, published per model and
# operation through AUDATEX, DAT or the maker's own system. A workshop looks up
# "Zahnriemen, Golf VII 1.6 TDI = 34 AW" and multiplies by its AW rate. That
# data is licensed, model-specific, and revised continuously.
#
# A generic h/m2 catalogue cannot compete with it and should not pretend to.
# What follows covers only the handful of operations that genuinely are flat
# across models, all marked low confidence. Anything model-specific belongs in
# an AW lookup, which is a licensing decision rather than a modelling one.
FAHRZEUGE = [
    J(key="kfz.service_klein", messy=False, trade="kfz", group="Fahrzeuge",
      segment="KFZ-Werkstatt", label_de="Kleines Service (Öl und Filter)", unit="Stk",
      # geb-18: a workshop job has no Anfahrt and no protective measures.
      setup_label_de="Fahrzeugannahme und Dokumentation",
      setup_hours=(0.2, 0.4), typical_size=(1, 1),
      market_band_at=(120, 320), market_band_de=(130, 340), band_basis="total",
      confidence="low",
      sources=["ooe.arbeiterkammer.at Werkstätten-Preise (23.09.2026): Mechaniker-"
               "Stundensatz Ø 139 EUR (50-225.90), VAT not stated, AT"],
      note_keys=["aw_modellabhaengig", "altoel_entsorgung"],
      guided_form=GF["kfz.service_klein"],
      operations=[
          # geb-02: an oil change at 0.8-1.5 h hid a rate a third of the
          # market's (AK OÖ 23.09.2026 Mechaniker Ø 139 EUR/h).
          Op("arbeit", "Ölwechsel, Filter, Sichtprüfung", "Stk", (0.3, 0.6)),
          Op("material", "Öl und Filter", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(55, 150)),
      ]),
    # geb-15: "Reifenwechsel (4 Räder, mit Wuchten)" named one service and
    # priced another. The default is the Räderwechsel (complete wheels
    # swapped, 0.3-0.5 h per the review); mounting and balancing tyres is an
    # answer (`kfz_leistung`). adac.de "Kosten Radwechsel" (30.10.2026):
    # Räderwechsel in the workshop about 100 EUR and more, VAT not stated.
    J(key="kfz.reifenwechsel", messy=False, trade="kfz", group="Fahrzeuge",
      segment="KFZ-Werkstatt", label_de="Räder- oder Reifenwechsel (4 Räder)",
      unit="Stk", setup_hours=(0.1, 0.2), typical_size=(1, 1),
      setup_label_de="Fahrzeugannahme und Dokumentation",
      market_band_at=(50, 120), market_band_de=(55, 130), band_basis="total",
      confidence="medium",
      sources=["adac.de/…/kosten-radwechsel (30.10.2026): Räderwechsel in der Werkstatt "
               "ca. 100 EUR und mehr; RDKS anlernen 20-50 EUR, DE"],
      note_keys=["rdks_sensoren"],
      guided_form=GF["kfz.reifenwechsel"],
      operations=[Op("wechsel", "Räder umstecken und Luftdruck prüfen", "Stk", (0.3, 0.5))]),
    # geb-16: the "großer Service" at 1.2-2.5 h came to ≈176 EUR gross
    # against a German standard inspection of 82.35 EUR on average. Canyon
    # survey via stuttgarter-zeitung.de "Preisvergleich: So viel kostet die
    # Fahrradinspektion in Stuttgart" (32 cities, >300 workshops, surveyed
    # March/April 2026): standard inspection Ø 82.35 EUR, from
    # 49.30 (Oldenburg) to 114.30 (Ingolstadt), without parts, consumer i.e.
    # gross prices. Net 41.43-96.05 for the labour; plus the 10-30 EUR of
    # Kleinteile the inspection line carries, the DE band is 51-126. AT has
    # no source; the DE band is used and the job stays "low".
    J(key="fahrrad.service", messy=False, trade="fahrrad", group="Fahrzeuge",
      segment="Fahrradwerkstatt", label_de="Fahrrad-Inspektion", unit="Stk",
      setup_label_de="Fahrradannahme und Probefahrt",
      setup_hours=(0.1, 0.2), typical_size=(1, 1),
      market_band_at=(51, 126), market_band_de=(51, 126), band_basis="total",
      confidence="low",
      sources=["stuttgarter-zeitung.de Preisvergleich Fahrradinspektion (Canyon-Erhebung "
               "März/April 2026): Standardinspektion Ø 82.35 EUR, 49.30-114.30, ohne "
               "Material, gross, DE",
               "bike-magazin.de Leitfaden zur Fahrrad-Reparatur (31.10.2025): Ø 85 EUR/h, "
               "max. ca. 120, DE"],
      note_keys=["verschleissteile_extra"],
      guided_form=GF["fahrrad.service"],
      operations=[
          Op("service", "Inspektion: Schaltung, Bremsen und Lager einstellen", "Stk", (0.5, 0.9)),
          Op("kleinteile", "Kleinteile und Schmiermittel", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(10, 30)),
      ]),
]

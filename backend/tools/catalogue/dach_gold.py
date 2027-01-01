"""Wave E P12-data-dach-bau: Dach, Überdachung and the roof's maintenance.

New jobs (dach_fassade-06/07/08/10/12/13/17/18, market_de-01/06/22,
market_at-01/10, service-04, garten-20, buyer_vu-12/20) and the options the
findings asked for on the roofing jobs that exist (dach_fassade-01/05/10/11).

**Sources.** Every source is a dict in the Wave D form, and every page was
opened by this package or by the finding's verifier; the figure is what the
page states. A page that states its prices "inkl. MwSt." is "gross" and is
converted (/1.19 DE, /1.2 AT) where it sets a band (`G`), with the
conversion in the comment beside the band, and the band is declared net in
`sources.BAND_VAT_DECLARED`: the shipped catalogue carries net bands only. A page that does not
state its VAT basis is "unknown" and its figure is used as stated.

**Hours.** A source prices the work, not the hours. So the hours are the
sourced price divided by the job's mid catalogue rate, and by the default
condition uplift (1.185) where the job carries one; each operation says what
it was fitted to. Where a page gives only a total, the split between material
and labour is reasoned and says so.

**Countries.** Most pages are German. Where no Austrian page was opened, the
Austrian band is empty (`market_band_at=None`): the job is priced at the
Austrian rate, shows no market band in Austria, and its AT confidence is
"low" by derivation (sources.py).

**Keys.** Question keys are prefixed per job, so no bare `pricing.PRICING`
entry can attach a price to them (asserted in `apply`).

Not built here, with the reason:
  · garage.fertiggarage (market_de-22): no page opened prices one.
  · fenster.wintergarten (market_de-22): fenster.* belongs to P11.
  · A Mindestauftrag for Rinnenreinigung (meister-job 80-125 €): the minimum
    is per rate trade (`schema.MIN_CALLOUT_NET`), and a "dach" row would
    change the small-quantity price of every existing Dach job.
"""
from schema import JobType as J, Operation as Op, Question as Q


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}

def G(band):
    """A band read from a page that states its prices inkl. MwSt. (DE 19 %),
    stored net: the shipped catalogue carries net bands only."""
    return None if band is None else (round(band[0] / 1.19, 2), round(band[1] / 1.19, 2))



# ── Sources (opened 24.12.2026 by this package or the finding's verifier) ──

RP_ASBEST = S("https://rechner-portal.de/bau-handwerk/beton-mauerwerk/asbest-entsorgen-kosten-rechner",
              "Asbestzement: Demontage 35 €/m², Verpackung 3–5 €/m², Gerüst 10 €/m², "
              "Deponie 180 €/t bei ca. 15 kg/m², Schutzmaßnahmen 450 €, Baustelleneinrichtung "
              "400 €, Transport 150 €; Beispiel 80 m² 5.136 €", "m²", "2026-11-23", "gross", "DE")
W42_ZWISCHEN = S("https://42watt.de/magazin/zwischensparrendaemmung",
                 "Zwischensparrendämmung 60–120 €/m² inkl. Dampfbremse und Innenverkleidung; "
                 "Material Mineralwolle 15–35, Holzfaser 25–45, Zellulose 20–35 €/m²; "
                 "Aufdopplung der Sparren +30–80 €/m²", "m²", "2026-12-22", "unknown", "DE")
W42_AUFSPARREN = S("https://42watt.de/magazin/aufsparrendaemmung",
                   "Aufsparrendämmung 150–350 €/m² inkl. Neueindeckung; Material PIR 20–40 €/m²",
                   "m²", "2026-12", "unknown", "DE")
W42_DACH = S("https://42watt.de/magazin/dachdaemmung",
             "Aufsparren 130–200 €/m² zzgl. Gerüst, Zwischensparren 70–120, Untersparren 30–80 €/m²; "
             "§ 36 GModG: Erneuerung von mehr als 10 % der Fläche → U ≤ 0,24 (Steildach)",
             "m²", "2026-12", "unknown", "DE")
DAIBAU_DACH = S("https://www.daibau.at/baukostenrechner/dachdecker",
                "Dachschrägen dämmen 95–145 €/m²; Mineralwolle Dachgeschoss 21–60 €/m²; "
                "Dachreparatur 60–130 €/h", "m²", "2026-03-12", "unknown", "AT")
CI_SCHNEE = S("https://www.clean-invoice.com/lexikon/schneefanggitter",
              "Schneefanggitter 30–60 €/lfm, Halter 5–15 €/Stk, Montage 20–40 €/lfm, "
              "gesamt 40–100 €/lfm; Nachrüstung +20–30 %", "lfm", "2026-03-30", "unknown", "DE")
GREENOX_FD = S("https://greenox-group.de/flachdach-abdichten/",
               "Material + Arbeit je m²: Bitumen 2–13 + 20–40, PVC/FPO 5–25 + 20–40, "
               "EPDM 10–40 + 25–50, Flüssigkunststoff 20–40 + 20–40 €/m²",
               "m²", "2026-08", "unknown", "DE")
CI_GRUEN = S("https://www.clean-invoice.com/lexikon/gruendach",
             "Gründach extensiv 30–60 €/m², intensiv ab 80 €/m²; Gewicht extensiv 60–150, "
             "intensiv 300–1.000 kg/m²", "m²", "2026-12-25", "unknown", "DE")
MJ_RINNE = S("https://meister-job.de/dachrinnenreinigung/",
             "leicht 3–5, mittel 5–8, stark 8–12 €/lfm netto; Fallrohr 25–60 €/Stk; Anfahrt 35–50 €; "
             "Mindestauftrag 80–125 €; Laubschutz vorhanden +3–7 €/lfm, Laubschutz montieren "
             "Material 1–2 + Montage 2–3 €/lfm; Hubsteiger ca. 250 €; 1× jährlich im Spätherbst, "
             "2× bei großem Baumbestand", "lfm", "2026-09-02", "net", "DE")
HEROLD_RINNE = S("https://www.herold.at/blog/dachrinnenreinigung",
                 "2,50–3,50 €/m zzgl. ca. 40 € Anfahrt (2019, veraltet)", "lfm", "2019",
                 "unknown", "AT")
MJ_REPARATUR = S("https://meister-job.de/was-kosten-dachschaden-reparieren/",
                 "Ziegel tauschen 150–500 € pauschal; undichte Stelle 200–800 €; Sturmschaden "
                 "Teilbereich 800–3.500 €; Dachdecker 60–80 €/h", "psch", "2026-09-02", "unknown", "DE")
CI_WARTUNG = S("https://www.clean-invoice.com/wissen/dachdecker/dachwartung-protokoll-vorteile",
               "Sichtprüfung mit Protokoll 150–350 € (1–2 h); mit Kleinreparaturen 300–800 € (2–4 h); "
               "Drohne 200–500 €; Wartungsvertrag 250–500 €/Jahr; EFH 1× jährlich, Flachdach 2×",
               "psch", "2026-03-05", "unknown", "DE")
MJ_REINIGUNG = S("https://meister-job.de/was-kosten-dach-reinigen/",
                 "einfach 5–15, intensiv mit Moos 8–22, mit Imprägnierung 15–30, mit Farbbeschichtung "
                 "20–45 €/m²; Gerüst 5–12 €/m² Fassade", "m²", "2026-09-02", "unknown", "DE")
AH_TERRASSE = S("https://www.aroundhome.de/terrassenueberdachung/preise/",
                "je m²: Holz+Kunststoff 150–600, Holz+Glas 210–900, Alu+Kunststoff 210–1.000, "
                "Alu+Glas 250–1.200, Alu-Lamellendach 330–1.400 €; 12 m² Alu+VSG Wandanbau "
                "3.000–13.000, freistehend 3.500–14.500 €; Montage 700–3.000 (Alu 1.000–2.500); "
                "Lieferung 100–300; Punktfundament 200–400 €/Pfosten; Seitenwand ab 1.800; "
                "Glasschiebewand ab 2.000; Unterdachmarkise ab 1.900; Elektro/LED ca. 500 €",
                "m²", "2026-02-16", "unknown", "DE")
DAIBAU_HOLZ = S("https://www.daibau.at/baukostenrechner/holzdaecher",
                "Terrassendach Pultdach Leimbinder 220–320 €/m²; Carport Holz 220–320 €/m² "
                "(Punktfundamente nicht enthalten), mit Abstellraum 300–400 €/m²",
                "m²", "2026", "unknown", "AT")
DAIBAU_METALL = S("https://www.daibau.at/baukostenrechner/metalldaecher",
                  "Carport Stahl/Alu 440×300 cm 5.000–8.000 €/Stk, Doppelcarport 11.000–17.000 €; "
                  "Punktfundamente 250–550 €; LED 800–1.200 €; Entwässerung 500–900 €",
                  "Stk", "2026", "unknown", "AT")
CI_CARPORT = S("https://www.clean-invoice.com/wissen/allgemein/carport-aufbauen-kosten",
               "inkl. MwSt., ohne Fundament: Einzel Holz 2.500–5.500, Einzel Alu 3.500–7.000, "
               "Doppel Holz 4.500–9.000, Doppel Alu 6.000–12.000, mit Abstellraum 6.500–15.000 €; "
               "Fundament: 6 Punktfundamente 200–600, Streifen 500–1.500, Platte 1.500–3.500 €; "
               "Dachrinne 100–300 €; Zimmerer für einen Bausatz 800–1.500 €",
               "Stk", "2026-02", "gross", "DE")
DAIBAU_PERGOLA = S("https://www.daibau.at/baukostenrechner/pergola",
                   "bioklimatische Pergola 900–2.500 €/m²; 3×3 m 7.000–13.000, 3×4 m 8.000–15.000 €; "
                   "Motor 800–3.500 €; Montage separat 400–800, motorisiert 1.000–1.800 €; "
                   "ZIP-Screen 400–1.800 €; LED 800–5.000 €", "Stk", "2026-10-22", "unknown", "AT")
CI_VORDACH = S("https://www.clean-invoice.com/lexikon/vordach",
               "Glas (VSG) 300–1.200 + Montage 200–400; Edelstahl-Glas 500–1.800 + 200–400; "
               "Holz 200–800 + 150–350; Aluminium Material 300–1.200; Montage allgemein 150–400 €",
               "Stk", "2026-03-30", "unknown", "DE")
CI_GAUBE = S("https://www.clean-invoice.com/lexikon/dachgaube",
             "3 m breit, mit Dämmung und Eindeckung: Schleppgaube 5.000–10.000, Satteldachgaube "
             "8.000–15.000, Fertiggaube 15.000–30.000 €; zusätzlich Fenster 1.200–4.000, "
             "Innenausbau 2.000–5.000, Statik 500–1.500, Genehmigung 200–500 €", "Stk",
             "2026-12-25", "unknown", "DE")


# ── Shared questions ────────────────────────────────────────────────────

def _zeit():
    """The Notdienst answer (heizung_klima.Q_ZEIT's wording): the estimator
    prices it through `notdienst_slot`, the harness counts it as live."""
    return Q("zeit", "Einsatzzeit", "choice", affects="variant",
             options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend/Samstag"),
                      ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
             default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"})


# ── Dachrinne reinigen (dach_fassade-07) ────────────────────────────────
# meister-job (net): mittel 5-8 €/lfm, the default. Fitted at the opening
# size (30 lfm): DE reinigen 0.065 h x 60 x 1.185 = 4.62 + Einrichten
# 0.375 h x 60 / 30 = 0.75 + Anfahrt 42.50 / 30 = 1.42 → 6.79 €/lfm. The
# Fallrohre are a count the customer gives (default none). AT: only herold
# 2019, too old to set a band; the job is priced at the AT rate, no AT band.
RINNE_REINIGEN = J(
    key="dach.rinne_reinigen", trade="dach", group="Dacharbeiten",
    segment="Spengler / Klempner", label_de="Dachrinne reinigen", unit="lfm",
    messy=False, setup_hours=(0.25, 0.5), typical_size=(20, 40),
    setup_label_de="Leiter stellen, sichern und Einrichten",
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(5, 8), confidence="medium",
    sources=[MJ_RINNE, HEROLD_RINNE],
    note_keys=["rinne_reinigen_umfang"],
    guided_form=[
        Q("rr_verschmutzung", "Verschmutzung", "choice", affects="variant",
          options=[("leicht", "Leicht, Laub obenauf"),
                   ("mittel", "Mittel, Laub und Schlamm"),
                   ("stark", "Stark, verstopft oder bewachsen")],
          default="mittel",
          # 3-5 and 8-12 against 5-8 €/lfm, end to end.
          uplift={"leicht": (-0.40, -0.375), "stark": (0.50, 0.60)},
          uplift_ops={"leicht": ["reinigen"], "stark": ["reinigen"]}),
        Q("rr_fallrohre", "Fallrohre mitreinigen", "number", unit="Stk",
          affects="variant", default=0),
        Q("rr_laubschutz", "Laubschutz", "choice", affects="variant",
          options=[("keiner", "Kein Laubschutz"),
                   ("vorhanden", "Laubschutzgitter vorhanden, abnehmen und wieder einsetzen"),
                   ("montieren", "Laubschutzgitter neu montieren")],
          default="keiner",
          # +3-7 €/lfm on 6.50 for the cleaning (meister-job).
          uplift={"vorhanden": (0.46, 1.08)}, uplift_ops={"vorhanden": ["reinigen"]},
          adds={"montieren": ["laubschutz"]}),
        # Roof audit: one question for how the gutter is reached. The access
        # axis asked it a second time for 15 EUR next to the 250 EUR lift.
        Q("rr_zugang", "Wie ist die Rinne erreichbar?", "choice", affects="variant",
          options=[("leiter", "Vom Boden oder von der Leiter"),
                   ("hubsteiger", "Nur mit Hubsteiger"),
                   ("geruest", "Nur über ein Gerüst")],
          default="leiter", adds={"hubsteiger": ["hubsteiger"]},
          note_if={"geruest": "geruest_erforderlich"}),
    ],
    operations=[
        Op("reinigen", "Rinne reinigen, Laub und Schlamm entsorgen", "lfm", (0.05, 0.08)),
        # 25-60 €/Stk = 0.35-0.85 h at the DE mid rate with the uplift.
        Op("fallrohr", "Fallrohr reinigen und durchspülen", "Stk", (0.35, 0.85),
           qty_from="rr_fallrohre"),
        # Montage 2-3 €/lfm (0.028-0.042 h) and Material 1-2 €/lfm.
        Op("laubschutz", "Laubschutzgitter liefern und montieren", "lfm", (0.028, 0.042),
           material_per_unit=(1.0, 2.0), optional=True),
        Op("hubsteiger", "Hubsteiger mit Bedienung", "psch", (0.0, 0.0), kind="other",
           fee_net={"AT": [250, 250], "DE": [250, 250]}, optional=True, qty_from="once"),
        # meister-job: Anfahrt 35-50 €. AT carries the German figure (herold
        # 2019 states about 40 €).
        Op("anfahrt", "Anfahrt", "psch", (0.0, 0.0), kind="travel",
           fee_net={"AT": [35, 50], "DE": [35, 50]}, qty_from="once"),
    ],
)

# ── Dachreparatur (dach_fassade-06) ─────────────────────────────────────
# meister-job: Ziegel tauschen 150-500 € pauschal (the default). DE:
# Einrichten 1.25 h x 60 = 75 + 2.75 h x 60 x 1.185 = 195.53 + material 40
# → 310.53. A leak and a storm-damaged section are their own bands
# (`band_by_answer`). Out of hours the Notdienst factors of the catalogue
# apply (`zeit`), not a figure of this page. AT: daibau gives only the rate.
REPARATUR = J(
    key="dach.reparatur", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Dach reparieren (Ziegel, undichte Stelle, Sturmschaden)", unit="Stk",
    messy=False, emergency_capable=True, setup_hours=(1.0, 1.5), typical_size=(1, 1),
    band_basis="total", setup_label_de="Anfahrt, Leiter oder Dachzugang sichern",
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(150, 500), confidence="medium",
    sources=[MJ_REPARATUR, DAIBAU_DACH],
    note_keys=["folgeschaeden_dach"],
    band_by_answer={"dr_art": {
        "undicht": {"AT": None, "DE": (200, 800)},
        "sturm": {"AT": None, "DE": (800, 3500)}}},
    guided_form=[
        Q("dr_art", "Schaden", "choice", affects="variant",
          options=[("ziegel", "Einzelne Ziegel kaputt oder verrutscht"),
                   ("undicht", "Undichte Stelle suchen und abdichten"),
                   ("sturm", "Sturmschaden an einem Teilbereich")],
          default="ziegel",
          # undicht: 200-800 (mid 500) against 310 — the search takes the
          # time, the material little more.
          uplift={"undicht": (0.70, 1.05)}, material_uplift={"undicht": (0.30, 0.80)},
          material_uplift_ops={"undicht": ["reparatur"]},
          note_if={"ziegel": "geruest_falls_noetig", "undicht": "geruest_falls_noetig",
                   "sturm": "geruest_erforderlich"},
          drops={"sturm": ["reparatur"]}, adds={"sturm": ["teilbereich"]}),
        Q("dr_plane", "Schadstelle sofort mit Plane abdecken", "bool", affects="variant",
          default=False, adds={"True": ["notabdichtung"]}),
        _zeit(),
    ],
    operations=[
        Op("reparatur", "Schadstelle reparieren, Ziegel tauschen", "Stk", (2.0, 3.5),
           material_per_unit=(20, 60)),
        # 800-3,500 (mid 2,150): 22.5 h x 71.10 + material 500.
        Op("teilbereich", "Teilfläche neu eindecken, Lattung und Unterspannbahn ergänzen",
           "Stk", (15.0, 30.0), material_per_unit=(300, 700), optional=True,
           # Roof audit: a section of roof is re-laid on a working day, at the
           # normal rate, even when the call came on a Sunday night.
           weekday_rate=True, note_keys=["dach_werktag"]),
        # Estimate, no page prices it.
        Op("notabdichtung", "Notabdichtung mit Plane", "Stk", (1.0, 2.0),
           material_per_unit=(20, 50), optional=True),
    ],
)

# ── Dachwartung (dach_fassade-08) ───────────────────────────────────────
# clean-invoice: Sichtprüfung mit Protokoll 150-350 € (the default). The page
# says 1-2 h on the roof; the line carries 1.5-3.0 h because it holds the
# way there and the protocol as well (DE 30 + 2.25 h x 71.10 = 189.98).
WARTUNG = J(
    key="dach.wartung", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Dachwartung mit Protokoll", unit="Stk",
    messy=False, setup_hours=(0.3, 0.7), typical_size=(1, 1), band_basis="total",
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(150, 350), confidence="medium",
    sources=[CI_WARTUNG],
    band_by_answer={"dw_umfang": {"kleinreparatur": {"AT": None, "DE": (300, 800)}}},
    guided_form=[
        Q("dw_umfang", "Umfang", "choice", affects="variant",
          options=[("sicht", "Sichtprüfung mit Protokoll"),
                   ("kleinreparatur", "Prüfung mit kleinen Reparaturen")],
          default="sicht", adds={"kleinreparatur": ["kleinreparatur"]}),
        Q("dw_dachart", "Dachart", "choice", affects="variant",
          options=[("steildach", "Steildach"), ("flachdach", "Flachdach")],
          default="steildach", note_if={"flachdach": "flachdach_zweimal"}),
        # The shared roof-access question, asked only of a pitched roof: a
        # flat roof was charged for "sehr steil (über 45°)". Same shares.
        Q("dw_neigung", "Dachneigung", "choice", affects="variant",
          options=[("normal", "Normal geneigt, begehbar"),
                   ("steil", "Steil, mit Dachhaken und Seilsicherung"),
                   ("sehr_steil", "Sehr steil (über 45°) oder viele Gauben")],
          default="normal", ignored_if={"dw_dachart": ["flachdach"]},
          uplift={"steil": (0.08, 0.18), "sehr_steil": (0.15, 0.30)}),
    ],
    operations=[
        Op("pruefung", "Dach begehen, prüfen und Protokoll erstellen", "Stk", (1.5, 3.0)),
        # 300-800 (mid 550) against 190: 3 h x 71.10 + material 65 = 278.
        Op("kleinreparatur", "Kleine Reparaturen (Ziegel, Anschlüsse, Rinnenhalter)", "Stk",
           (2.0, 4.0), material_per_unit=(30, 100), optional=True),
    ],
)

# ── Dach reinigen (dach_fassade-17) ─────────────────────────────────────
# meister-job: einfach 5-15 €/m² (the default). DE at 140 m²: reinigen
# 0.115 h x 71.10 = 8.18 + Einrichten 1.5 h x 60 / 140 = 0.64 → 8.82.
REINIGUNG = J(
    key="dach.reinigung", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Dach reinigen (Moos entfernen)", unit="m2",
    messy=False, setup_hours=(1.0, 2.0), typical_size=(80, 200),
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(5, 15), confidence="medium",
    sources=[MJ_REINIGUNG],
    note_keys=["geruest_falls_noetig"],
    band_by_answer={"dre_art": {
        "moos": {"AT": None, "DE": (8, 22)},
        "impraegnierung": {"AT": None, "DE": (15, 30)},
        "beschichtung": {"AT": None, "DE": (20, 45)}}},
    guided_form=[
        Q("dre_art", "Umfang", "choice", affects="variant",
          options=[("einfach", "Reinigen"),
                   ("moos", "Intensiv reinigen, starker Moosbewuchs"),
                   ("impraegnierung", "Reinigen und imprägnieren"),
                   ("beschichtung", "Reinigen und farbig beschichten")],
          default="einfach",
          # Moos 8-22 against 5-15 €/m², end to end.
          uplift={"moos": (0.47, 0.60)}, uplift_ops={"moos": ["reinigen"]},
          adds={"impraegnierung": ["impraegnierung"],
                "beschichtung": ["beschichtung"]}),
    ],
    operations=[
        Op("reinigen", "Dachfläche reinigen, Moos und Ablagerungen entfernen", "m2",
           (0.09, 0.14)),
        # 15-30 (mid 22.50) less the cleaning: about 13 €/m².
        Op("impraegnierung", "Imprägnierung auftragen", "m2", (0.10, 0.14),
           material_per_unit=(3.0, 6.0), optional=True),
        # 20-45 (mid 32.50) less the cleaning: about 23 €/m².
        Op("beschichtung", "Dachbeschichtung in zwei Lagen", "m2", (0.15, 0.21),
           material_per_unit=(6.0, 12.0), optional=True),
    ],
)

# ── Schneefang (dach_fassade-10) ────────────────────────────────────────
# clean-invoice: gesamt 40-100 €/lfm; Gitter 30-60, Halter 5-15/Stk (about
# 1.3 per m), Montage 20-40 €/lfm. DE at 12.5 lfm: Montage 0.42 h x 71.10 =
# 29.86 + material 58 + Einrichten 1 h x 60 / 12.5 = 4.80 → 92.66. The
# page's own line items add up to 58-120; the result sits inside its total.
def _schneefang_op(qty_from="", optional=False):
    return Op("schneefang", "Schneefanggitter mit Haltern montieren", "lfm", (0.28, 0.56),
              material_per_unit=(36.5, 79.5), qty_from=qty_from, optional=optional)


SCHNEEFANG = J(
    key="dach.schneefang", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Schneefanggitter nachrüsten", unit="lfm",
    messy=False, setup_hours=(0.7, 1.3), typical_size=(5, 20),
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(40, 100), confidence="medium",
    sources=[CI_SCHNEE],
    note_keys=["geruest_erforderlich"],
    guided_form=[
        Q("sf_laenge", "Länge", "number", unit="lfm", affects="qty", default=12),
    ],
    operations=[_schneefang_op()],
)

# ── Dachbegrünung (market_de-01 demand DE 13,870 / AT 1,340) ───────────
# clean-invoice Gründach (25.12.2026): extensiv 30-60 €/m² (the default),
# intensiv from 80 with no upper end, so no band for it. On a roof that is already sealed (Garage, Carport,
# Flachdach); the split into labour and material is reasoned. DE at 30 m²:
# 0.17 h x 71.10 + 18 + Wurzelschutz 0.03 h x 71.10 + 3.75 + Einrichten
# 1.5 h x 60 / 30 → about 39 €/m²; intensiv about 88.
BEGRUENUNG = J(
    key="dach.begruenung", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Flachdach begrünen (Gründach)", unit="m2",
    messy=False, setup_hours=(1.0, 2.0), typical_size=(15, 45),
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(25.21, 60), confidence="low",
    sources=[CI_GRUEN],
    note_keys=["gruendach_statik"],
    band_by_answer={"gb_art": {"intensiv": {"AT": None, "DE": None}}},
    guided_form=[
        Q("gb_flaeche", "Dachfläche", "number", unit="m2", affects="qty", default=30),
        Q("gb_art", "Begrünung", "choice", affects="variant",
          options=[("extensiv", "Extensiv (Sedum, Kräuter)"),
                   ("intensiv", "Intensiv (Stauden, Rasen, Gehölze)")],
          default="extensiv",
          # From 80 against 39: deeper substrate, more planting.
          uplift={"intensiv": (1.00, 1.40)}, uplift_ops={"intensiv": ["aufbau"]},
          material_uplift={"intensiv": (1.40, 2.20)},
          material_uplift_ops={"intensiv": ["aufbau"]}),
    ],
    operations=[
        Op("wurzelschutz", "Wurzelschutzbahn und Schutzvlies", "m2", (0.02, 0.04),
           material_per_unit=(2.5, 5)),
        Op("aufbau", "Drainage, Filtervlies, Substrat und Bepflanzung", "m2", (0.12, 0.22),
           material_per_unit=(12, 24)),
    ],
)

# ── Terrassenüberdachung (dach_fassade-12/13, market_de-06, garten-20) ──
# aroundhome: Alu+Glas 250-1,200 €/m² (the default, Wandanbau). Fitted at
# 15 m²: Einrichten 0.75 h x 60 = 45 + Montage 24.5 h x 71.10 = 1,741.95 +
# Lieferung 200 → 132.46 €/m² + the system's material 517.50 = 649.96. The
# material is aroundhome's per-m² price less the Montage and Lieferung it
# lists separately (reasoned split). AT: daibau prices a Holz-Pultdach only
# (220-320 €/m²), not the Alu default; no AT band.
TERRASSENDACH = J(
    key="ueberdachung.terrassendach", trade="dach", group="Dacharbeiten",
    segment="Dachdecker", label_de="Terrassenüberdachung liefern und montieren", unit="m2",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(10, 20),
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(250, 1200), confidence="medium",
    sources=[AH_TERRASSE, DAIBAU_HOLZ],
    note_keys=["ueberdachung_genehmigung", "aufmass_vor_fertigung"],
    band_by_answer={"tu_material": {
        "alu_stegplatte": {"AT": None, "DE": (210, 1000)},
        "holz_stegplatte": {"AT": None, "DE": (150, 600)},
        "holz_glas": {"AT": None, "DE": (210, 900)},
        "alu_lamelle": {"AT": None, "DE": (330, 1400)}}},
    guided_form=[
        Q("tu_flaeche", "Dachfläche", "number", unit="m2", affects="qty", default=15),
        # aroundhome per m², each against Alu+Glas 250-1,200, end to end.
        Q("tu_material", "Konstruktion und Eindeckung", "choice", affects="variant",
          options=[("alu_glas", "Aluminium mit Glas (VSG)"),
                   ("alu_stegplatte", "Aluminium mit Stegplatten"),
                   ("holz_stegplatte", "Holz mit Stegplatten"),
                   ("holz_glas", "Holz mit Glas"),
                   ("alu_lamelle", "Aluminium-Lamellendach")],
          default="alu_glas",
          material_uplift={"alu_stegplatte": (-0.17, -0.16),
                           "holz_stegplatte": (-0.50, -0.40),
                           "holz_glas": (-0.25, -0.16),
                           "alu_lamelle": (0.17, 0.32)},
          material_uplift_ops={k: ["system"] for k in (
              "alu_stegplatte", "holz_stegplatte", "holz_glas", "alu_lamelle")}),
        # aroundhome, 12 m²: freistehend 3,500-14,500 against Wandanbau
        # 3,000-13,000 = +11.5 to +16.7 %.
        Q("tu_bauart", "Bauart", "choice", affects="variant",
          options=[("wand", "An der Hauswand befestigt"),
                   ("freistehend", "Freistehend")],
          default="wand",
          material_uplift={"freistehend": (0.115, 0.167)},
          material_uplift_ops={"freistehend": ["system"]}),
        # Roof audit: a roof on posts needs foundations; the quote says so
        # when they are not in the price.
        Q("tu_fundament", "Fundamente für die Pfosten", "choice", affects="variant",
          options=[("vorhanden", "Vorhanden oder bauseits"),
                   ("neu", "Punktfundamente herstellen")],
          default="vorhanden", note_if={"vorhanden": "fundament_bauseits"},
          adds={"neu": ["punktfundament"]}),
        Q("tu_fundamente", "Anzahl der Punktfundamente", "number", unit="Stk",
          affects="variant", default=3, ignored_if={"tu_fundament": ["vorhanden"]},
          help_de="Anzahl der Pfosten, für die ein Fundament gegossen wird."),
        Q("tu_seitenwand", "Seitenwand", "bool", affects="variant", default=False,
          adds={True: ["seitenwand"]}),
        Q("tu_schiebewand", "Glasschiebewand", "bool", affects="variant", default=False,
          adds={True: ["schiebewand"]}),
        Q("tu_markise", "Unterdachmarkise", "bool", affects="variant", default=False,
          adds={True: ["markise"]}),
    ],
    operations=[
        Op("system", "Überdachung (Konstruktion, Eindeckung, Rinne) liefern", "m2", (0.0, 0.0),
           kind="material", material_per_unit=(300, 735)),
        # aroundhome Montage Alu 1,000-2,500 € = 14-35 h at the DE mid rate
        # with the uplift.
        Op("montage", "Montage der Überdachung (zwei Monteure)", "psch", (14.0, 35.0),
           qty_from="once"),
        Op("lieferung", "Lieferung", "psch", (0.0, 0.0), kind="material",
           material_per_unit=(100, 300), qty_from="once"),
        Op("punktfundament", "Punktfundament je Pfosten", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(200, 400), optional=True, qty_from="tu_fundamente"),
        Op("seitenwand", "Seitenwand (Glas oder Stegplatte)", "psch", (0.0, 0.0),
           kind="material", material_per_unit=(1800, 1800), optional=True, qty_from="once"),
        Op("schiebewand", "Glasschiebewand", "psch", (0.0, 0.0), kind="material",
           material_per_unit=(2000, 2000), optional=True, qty_from="once"),
        Op("markise", "Unterdachmarkise", "psch", (0.0, 0.0), kind="material",
           material_per_unit=(1900, 1900), optional=True, qty_from="once"),
    ],
)

# ── Carport (dach_fassade-12/13, market_de-01) ──────────────────────────
# clean-invoice (inkl. MwSt., ohne Fundament): Einzel Holz 2,500-5,500 (the
# default); the band is stored net (G: the gross figure / 1.19)
# (2,100.84-4,621.85 net). DE: Einrichten 1.5 h x 60 = 90 + Montage 13.5 h
# x 71.10 = 959.85 + Bausatz 2,300 = 3,349.85 net. The Montage hours are the
# page's Zimmerer for a Bausatz (800-1,500 gross = 672-1,261 net); the kit is
# the rest of the price (reasoned split). AT: daibau prices per m² (Holz) or
# a 440 x 300 Stahl/Alu carport at 5,000-8,000, which the German material
# does not reach; no AT band. (Roof audit: the page refuses to open, so the
# band the checker asked for was not set.)
CARPORT = J(
    key="ueberdachung.carport", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Carport aufbauen (inkl. Bausatz)", unit="Stk",
    messy=False, setup_hours=(1.0, 2.0), typical_size=(1, 1), band_basis="total",
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=G((2500, 5500)), confidence="medium",
    band_vat={"DE": "net"},
    sources=[CI_CARPORT, DAIBAU_HOLZ, DAIBAU_METALL],
    note_keys=["ueberdachung_genehmigung"],
    band_by_answer={"cp_typ": {
        "einzel_alu": {"AT": None, "DE": G((3500, 7000))},
        "doppel_holz": {"AT": None, "DE": G((4500, 9000))},
        "doppel_alu": {"AT": None, "DE": G((6000, 12000))},
        "abstellraum": {"AT": None, "DE": G((6500, 15000))}}},
    guided_form=[
        # Each against the gross mid of its own clean-invoice range, net:
        # Alu 4,411.76, Doppel Holz 5,672.27, Doppel Alu 7,563.03, mit
        # Abstellraum 9,033.61.
        Q("cp_typ", "Carport", "choice", affects="variant",
          options=[("einzel_holz", "Einzelcarport aus Holz"),
                   ("einzel_alu", "Einzelcarport aus Aluminium"),
                   ("doppel_holz", "Doppelcarport aus Holz"),
                   ("doppel_alu", "Doppelcarport aus Aluminium"),
                   ("abstellraum", "Carport mit Abstellraum")],
          default="einzel_holz",
          uplift={"doppel_holz": (0.30, 0.50), "doppel_alu": (0.30, 0.50),
                  "abstellraum": (0.50, 0.80)},
          material_uplift={"einzel_alu": (0.35, 0.55), "doppel_holz": (0.70, 1.00),
                           "doppel_alu": (1.50, 1.80), "abstellraum": (2.00, 2.40)},
          material_uplift_ops={k: ["bausatz"] for k in (
              "einzel_alu", "doppel_holz", "doppel_alu", "abstellraum")}),
        # clean-invoice, gross / 1.19: 6 Punktfundamente 168-504, Streifen
        # 420-1,261, Platte 1,261-2,941.
        Q("cp_fundament", "Fundament", "choice", affects="variant",
          options=[("vorhanden", "Vorhanden oder bauseits"),
                   ("punkt", "Punktfundamente"),
                   ("streifen", "Streifenfundament"),
                   ("platte", "Bodenplatte")],
          default="vorhanden", note_if={"vorhanden": "fundament_bauseits"},
          adds={"punkt": ["fund_punkt"], "streifen": ["fund_streifen"],
                "platte": ["fund_platte"]}),
        # Roof audit: each foundation by its own size. A double carport has
        # more points, a longer strip and twice the slab; the price was that
        # of a single one (3 x 5 m: 6 points, 16 m, 15 m²).
        Q("cp_punkte", "Punktfundamente je Carport", "number", unit="Stk", affects="variant",
          default=6, ignored_if={"cp_fundament": ["vorhanden", "streifen", "platte"]}),
        Q("cp_streifen", "Streifenfundament je Carport", "number", unit="lfm",
          affects="variant", default=16,
          ignored_if={"cp_fundament": ["vorhanden", "punkt", "platte"]},
          help_de="Einzelcarport etwa 16 m, Doppelcarport etwa 22 m."),
        Q("cp_platte", "Bodenplatte je Carport", "number", unit="m2", affects="variant",
          default=15, ignored_if={"cp_fundament": ["vorhanden", "punkt", "streifen"]},
          help_de="Einzelcarport etwa 15 m², Doppelcarport etwa 30 m²."),
        Q("cp_rinne", "Dachrinne mit Fallrohr", "bool", affects="variant", default=False,
          adds={True: ["rinne"]}),
    ],
    operations=[
        Op("bausatz", "Carport-Bausatz mit Dacheindeckung liefern", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(1600, 3000)),
        Op("montage", "Carport aufstellen und eindecken", "Stk", (9.5, 17.5)),
        # The page's totals for a single carport, divided by 6 / 16 m / 15 m².
        Op("fund_punkt", "Punktfundament", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(28, 84), optional=True, qty_from="each:cp_punkte"),
        Op("fund_streifen", "Streifenfundament", "lfm", (0.0, 0.0), kind="material",
           material_per_unit=(26.25, 78.81), optional=True, qty_from="each:cp_streifen"),
        Op("fund_platte", "Bodenplatte", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(84.07, 196.07), optional=True, qty_from="each:cp_platte"),
        Op("rinne", "Dachrinne mit Fallrohr", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(84, 252), optional=True),
    ],
)

# ── Lamellenpergola (market_de-06 Pergola DE 90,500) ────────────────────
# daibau (AT): bioklimatische Pergola 3 x 3 m 7,000-13,000 € (the default),
# 3 x 4 m 8,000-15,000; Montage separat 400-800 (manuell). AT: Einrichten
# 0.75 h x 57.50 = 43.13 + Montage 8.8 h x 68.14 = 599.60 + Pergola 9,400 =
# 10,042.73. DE: aroundhome Alu-Lamellendach 330-1,400 €/m², times the
# answer's own area (9 m² = 2,970-12,600; 12 m² = 3,960-16,800).
PERGOLA = J(
    key="ueberdachung.lamellenpergola", trade="dach", group="Dacharbeiten",
    segment="Dachdecker", label_de="Lamellenpergola (bioklimatisch) montieren", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=(7000, 13000), market_band_de=(2970, 12600), confidence="medium",
    sources=[DAIBAU_PERGOLA, AH_TERRASSE],
    note_keys=["ueberdachung_genehmigung", "fundament_bauseits"],
    band_by_answer={"lp_groesse": {"3x4": {"AT": (8000, 15000), "DE": (3960, 16800)}}},
    guided_form=[
        Q("lp_groesse", "Größe", "choice", affects="variant",
          options=[("3x3", "3 x 3 m"), ("3x4", "3 x 4 m")],
          default="3x3",
          # 8,000-15,000 against 7,000-13,000, on the pergola itself.
          material_uplift={"3x4": (0.10, 0.22)}, material_uplift_ops={"3x4": ["pergola"]}),
        # daibau: Motor 800-3,500 €; motorised Montage 1,000-1,800 against
        # 400-800 — about 9-15 h more at the AT rate.
        Q("lp_motor", "Motorisierte Lamellen", "bool", affects="variant", default=False,
          adds={True: ["motor"]}, note_if={True: "stromanschluss_bauseits"}),
        Q("lp_zip", "ZIP-Screens (Seiten)", "number", unit="Stk", affects="variant",
          default=0),
        Q("lp_led", "LED-Beleuchtung", "bool", affects="variant", default=False,
          adds={True: ["led"]}),
    ],
    operations=[
        Op("pergola", "Lamellenpergola aus Aluminium liefern", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(6600, 12200)),
        Op("montage", "Pergola aufstellen, ausrichten und verankern", "Stk", (5.9, 11.7)),
        Op("motor", "Motor mit Steuerung, Montage und Einstellen", "Stk", (8.8, 14.7),
           material_per_unit=(800, 3500), optional=True),
        Op("zip", "ZIP-Screen je Seite", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(400, 1800), qty_from="lp_zip"),
        Op("led", "LED-Beleuchtung", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(800, 5000), optional=True),
    ],
)

# ── Montage einer Überdachung als Bausatz (dach_fassade-13) ─────────────
# The kit is the customer's. aroundhome: Montage 700-3,000 € (the default,
# Terrassendach). DE at the Montage rate: Einrichten 0.75 h x 47.50 = 35.63
# + 26 h x 56.29 = 1,463.54 + Befestigung 80 = 1,579.17. Carport:
# clean-invoice Zimmerer 800-1,500 gross = 672-1,261 net. Pergola: daibau
# Montage separat 400-800 (AT; a proxy for a kit, low).
MONTAGE_BAUSATZ = J(
    key="montage.ueberdachung_bausatz", trade="montage", group="Dacharbeiten",
    segment="Montageservice & Allroundhandwerker",
    label_de="Überdachung oder Carport aus Bausatz montieren", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=(700, 3000), confidence="low",
    sources=[AH_TERRASSE, CI_CARPORT, DAIBAU_PERGOLA],
    note_keys=["element_bauseits", "fundament_bauseits"],
    band_by_answer={"mb_art": {
        "carport": {"AT": None, "DE": (672, 1261)},
        "pergola": {"AT": (400, 800), "DE": None}}},
    guided_form=[
        Q("mb_art", "Bausatz", "choice", affects="variant",
          options=[("terrassendach", "Terrassenüberdachung"),
                   ("carport", "Carport"),
                   ("pergola", "Pergola oder Lamellendach")],
          default="terrassendach",
          uplift={"carport": (-0.45, -0.30), "pergola": (-0.68, -0.62)},
          uplift_ops={"carport": ["montage"], "pergola": ["montage"]}),
    ],
    operations=[
        Op("montage", "Bausatz aufbauen, ausrichten und befestigen (zwei Monteure)", "Stk",
           (20.0, 32.0)),
        Op("befestigung", "Befestigungs- und Kleinmaterial", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(40, 120)),
    ],
)

# ── Vordach (dach_fassade-18, market_de-06 Vordach) ─────────────────────
# clean-invoice: Glas (VSG) 300-1,200 + Montage 200-400 (the default) =
# 500-1,600. DE: Einrichten 0.75 h x 47.50 = 35.63 + 5 h x 56.29 = 281.44 +
# Vordach 750 = 1,067.07.
VORDACH = J(
    key="vordach.montage", trade="montage", group="Dacharbeiten",
    segment="Montageservice & Allroundhandwerker",
    label_de="Vordach liefern und montieren", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=(500, 1600), confidence="medium",
    sources=[CI_VORDACH],
    note_keys=["element_enthalten", "hoehe_hilfsmittel_aussen"],
    band_by_answer={"vd_material": {
        "edelstahl_glas": {"AT": None, "DE": (700, 2200)},
        "holz": {"AT": None, "DE": (350, 1150)},
        "alu": {"AT": None, "DE": (450, 1600)}}},
    guided_form=[
        Q("vd_material", "Ausführung", "choice", affects="variant",
          options=[("glas", "Glas (VSG) mit Wandhaltern"),
                   ("edelstahl_glas", "Edelstahl mit Glas"),
                   ("holz", "Holz"),
                   ("alu", "Aluminium")],
          default="glas",
          # Edelstahl-Glas 500-1,800, Holz 200-800 (+ Montage 150-350),
          # Alu 300-1,200 against Glas 300-1,200 + 200-400.
          uplift={"holz": (-0.25, -0.10)},
          material_uplift={"edelstahl_glas": (0.40, 0.60), "holz": (-0.40, -0.25)},
          op_labels={"edelstahl_glas": {"vordach": "Vordach aus Edelstahl mit Glas, Lieferung"},
                     "holz": {"vordach": "Vordach aus Holz, Lieferung"},
                     "alu": {"vordach": "Vordach aus Aluminium, Lieferung"}}),
        Q("vd_wdvs", "Gedämmte Fassade (WDVS)", "bool", affects="variant", default=False,
          note_if={True: "vordach_wdvs"}),
    ],
    operations=[
        Op("vordach", "Vordach aus Glas (VSG), Lieferung", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(300, 1200)),
        Op("montage", "Bohren, Wandhalter setzen, Vordach montieren und abdichten", "Stk",
           (4.0, 6.0)),
    ],
)

# ── Dachgaube (market_de-22 Dachgaube DE 18,730) ────────────────────────
# clean-invoice (25.12.2026, 3 m wide, VAT not stated: lower end / 1.19):
# Schleppgaube 5,000-10,000 € (the default). DE: Einrichten 360 + opening
# 25 h + 3 m x 10 h x 71.10 = 3,910.50 + material 3 x 950 = 2,850 → 7,120.
# The split is reasoned, and so is the step per metre of width. AT: infina
# "ab ca. 12.000" and daibau disagree, so no band. Fenster and
# Innenausbau the page lists as extra; the note says so.
GAUBE = J(
    key="dach.gaube", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Dachgaube einbauen (Schleppgaube)", unit="Stk",
    messy=False, setup_hours=(4.0, 8.0), typical_size=(1, 1), band_basis="total",
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(4202, 10000), confidence="low",
    sources=[CI_GAUBE],
    note_keys=["statik_pflicht", "gaube_extras", "geruest_erforderlich"],
    band_by_answer={"dg_art": {
        "satteldach": {"AT": None, "DE": (6723, 15000)},
        "fertig": {"AT": None, "DE": (12605, 30000)}}},
    guided_form=[
        Q("dg_art", "Gaubenart", "choice", affects="variant",
          options=[("schlepp", "Schleppgaube"), ("satteldach", "Satteldachgaube"),
                   ("fertig", "Fertiggaube")],
          default="schlepp",
          uplift={"satteldach": (0.35, 0.60), "fertig": (-0.30, -0.10)},
          material_uplift={"satteldach": (0.40, 0.70), "fertig": (4.60, 6.00)},
          material_uplift_ops={"satteldach": ["material"], "fertig": ["material"]}),
        Q("dg_breite", "Breite der Gaube", "number", unit="lfm", affects="variant", default=3),
    ],
    operations=[
        Op("oeffnung", "Dach öffnen, Sparren auswechseln, Gaube abbinden und aufstellen",
           "Stk", (20.0, 30.0)),
        Op("breite", "Gaube zimmern, dämmen und eindecken (je Meter Breite)", "lfm",
           (8.0, 12.0), qty_from="each:dg_breite"),
        Op("material", "Holz, Dämmung, Eindeckung und Verblechung", "lfm", (0.0, 0.0),
           kind="material", material_per_unit=(750, 1150), qty_from="each:dg_breite"),
    ],
)

NEW_JOBS = [RINNE_REINIGEN, REPARATUR, WARTUNG, REINIGUNG, SCHNEEFANG, BEGRUENUNG,
            TERRASSENDACH, CARPORT, PERGOLA, MONTAGE_BAUSATZ, VORDACH, GAUBE]


# ── Options on the roofing jobs that exist ──────────────────────────────

# dach_fassade-01: the Faserzement answer dropped the removal and priced
# nothing for it, so an asbestos roof came out cheaper than a tile roof
# (165 m²: AT 11,148-22,730 against 12,474-26,603). It now adds the removal
# by a TRGS 519 firm, from rechner-portal (gross / 1.19):
#  · Demontage 35 €/m² = 29.41 net: 0.35-0.50 h x 60 x 1.185 (DE 30.22);
#  · Verpackung (Big Bags, Plattensäcke) 3-5 = 2.52-4.20 net;
#  · 15 kg/m² to the Deponie at 180 €/t = 151.26 net (`asbestzement`);
#  · Schutzmaßnahmen 450 + Baustelleneinrichtung 400 + Transport 150 =
#    1,000 gross = 840.34 net, once.
ASBEST_OPS = [
    Op("asbest_rueckbau", "Asbestzement-Altdeckung emissionsarm abnehmen und verpacken", "m2",
       (0.35, 0.50), material_per_unit=(2.52, 4.20), debris_kg_per_unit=(15, 15),
       debris_type="asbestzement", optional=True),
    Op("asbest_einrichtung", "Schutzmaßnahmen, Baustelleneinrichtung und Transport Asbest",
       "psch", (0.0, 0.0), kind="material", material_per_unit=(840.34, 840.34),
       optional=True, qty_from="once"),
]

# dach_fassade-05 / market_de-03: insulation when the roof is open. The
# default is "unbekannt" and costs nothing (COMMON: never default DE to
# Aufsparren, 21-33 k€); its note tells a German owner of § 36 GModG.
#  · Zwischensparren from outside: 42watt material Mineralwolle 15-35 €/m²
#    plus laying and the Dampfbremse, 0.35-0.60 h (reasoned): DE 25 + 0.475
#    x 71.10 = 58.77 €/m², the low end of 42watt's 60-120 with the inner
#    lining (which stays) left out.
#  · Aufsparren: 42watt 150-350 incl. Neueindeckung (mid 250) less this
#    job's own DE band mid (132.50) ≈ 117 €/m²: PIR 20-40 plus Dampfbremse,
#    and long screws, 0.8-1.6 h (reasoned): 1.2 x 71.10 + 36 = 121 (BKI
#    Q3/2026: 126 gross). The Konterlattung is the job's own line.
DZ_DAEMMUNG_OPS = [
    Op("daemmung_zwischen", "Zwischensparrendämmung (Mineralwolle) mit Dampfbremse", "m2",
       (0.35, 0.60), material_per_unit=(17, 33), optional=True),
    Op("daemmung_auf", "Aufsparrendämmung (PIR) mit Dampfbremse, verschraubt", "m2",
       (0.80, 1.60), material_per_unit=(26, 46), optional=True),
]
DZ_QUESTIONS = [
    Q("dz_daemmung", "Dämmung beim Umdecken", "choice", affects="variant",
      options=[("unbekannt", "Noch offen, bitte beraten"),
               ("bestand", "Bestehende Dämmung bleibt"),
               ("zwischensparren", "Zwischensparrendämmung von außen"),
               ("aufsparren", "Aufsparrendämmung")],
      default="unbekannt",
      note_if={"unbekannt": "gmodg_36_daemmpflicht", "bestand": "gmodg_36_daemmpflicht"},
      adds={"zwischensparren": ["daemmung_zwischen"], "aufsparren": ["daemmung_auf"]}),
    Q("dz_schneefang_lfm", "Schneefanggitter", "number", unit="lfm", affects="variant",
      default=0, help_de="Laufmeter Schneefanggitter, die mit montiert werden."),
]

# dach_fassade-11: the waterproofing system. greenox, against Bitumen (2-13 +
# 20-40): PVC/FPO +7.50, EPDM +17.50, Flüssigkunststoff +22.50 €/m² material,
# EPDM +5 labour, as shares of this job's Abdichtung (material 21, labour
# 0.35 h). Gründach (clean-invoice): extensiv 30-60, intensiv from 80 €/m²
# on top of the sealed roof, as on dach.begruenung.
FD_QUESTIONS = [
    Q("fd_system", "Abdichtung", "choice", affects="variant",
      options=[("bitumen", "Bitumenbahnen, zweilagig"),
               ("pvc_fpo", "Kunststoffbahn (PVC oder FPO)"),
               ("epdm", "EPDM-Kautschukbahn"),
               ("fluessig", "Flüssigkunststoff")],
      default="bitumen",
      uplift={"epdm": (0.10, 0.25)}, uplift_ops={"epdm": ["abdichtung"]},
      material_uplift={"pvc_fpo": (0.15, 0.55), "epdm": (0.50, 1.15),
                       "fluessig": (0.80, 1.35)},
      # The quote names what is laid: only bitumen is two layers on a primer.
      op_labels={"pvc_fpo": {"abdichtung": "Abdichtung mit Kunststoffbahn (PVC oder FPO)"},
                 "epdm": {"abdichtung": "Abdichtung mit EPDM-Kautschukbahn"},
                 "fluessig": {"abdichtung": "Abdichtung mit Flüssigkunststoff"}},
      material_uplift_ops={"pvc_fpo": ["abdichtung"], "epdm": ["abdichtung"],
                           "fluessig": ["abdichtung"]}),
    Q("fd_gruendach", "Dachbegrünung", "choice", affects="variant",
      options=[("nein", "Keine"), ("extensiv", "Extensiv begrünen"),
               ("intensiv", "Intensiv begrünen")],
      default="nein", note_if={"extensiv": "gruendach_statik", "intensiv": "gruendach_statik"},
      adds={"extensiv": ["gruen_wurzelschutz", "gruen_extensiv"],
            "intensiv": ["gruen_wurzelschutz", "gruen_intensiv"]}),
]
FD_OPS = [
    Op("gruen_wurzelschutz", "Wurzelschutzbahn und Schutzvlies", "m2", (0.02, 0.04),
       material_per_unit=(2.5, 5), optional=True),
    Op("gruen_extensiv", "Extensive Begrünung (Drainage, Substrat, Sedum)", "m2",
       (0.12, 0.22), material_per_unit=(12, 24), optional=True),
    Op("gruen_intensiv", "Intensive Begrünung (Drainage, Substrat, Bepflanzung)", "m2",
       (0.30, 0.50), material_per_unit=(32, 58), optional=True),
]

EXTRA_SOURCES = {
    "dach.ziegel_umdecken": [RP_ASBEST, W42_AUFSPARREN, W42_DACH, W42_ZWISCHEN, CI_SCHNEE],
    "dach.flachdach": [GREENOX_FD, CI_GRUEN],
}


def apply(jobs) -> None:
    """The options above onto the roofing jobs that exist. Every operation
    is optional and every default costs nothing, so no default price moves."""
    import pricing
    by = {j.key: j for j in jobs}
    uz, fd = by["dach.ziegel_umdecken"], by["dach.flachdach"]
    have = {o.key for o in uz.operations}
    new_ops = ASBEST_OPS + DZ_DAEMMUNG_OPS + [_schneefang_op("dz_schneefang_lfm")]
    assert not have & {o.key for o in new_ops}
    uz.operations = list(uz.operations) + new_ops
    alt = next(q for q in uz.guided_form if q.key == "dz_altdeckung")
    alt.adds = {**alt.adds, "faserzement": ["asbest_rueckbau", "asbest_einrichtung"]}
    assert not {q.key for q in uz.guided_form} & {q.key for q in DZ_QUESTIONS}
    uz.guided_form = list(uz.guided_form) + list(DZ_QUESTIONS)
    assert not {o.key for o in fd.operations} & {o.key for o in FD_OPS}
    fd.operations = list(fd.operations) + list(FD_OPS)
    assert not {q.key for q in fd.guided_form} & {q.key for q in FD_QUESTIONS}
    fd.guided_form = list(fd.guided_form) + list(FD_QUESTIONS)
    for key, src in EXTRA_SOURCES.items():
        by[key].sources = list(by[key].sources) + list(src)
    ours = [q.key for q in DZ_QUESTIONS + FD_QUESTIONS]
    ours += [q.key for j in NEW_JOBS for q in j.guided_form if q.key != "zeit"]
    clash = sorted(k for k in ours if k in pricing.PRICING)
    assert not clash, f"P12 question keys priced by pricing.PRICING: {clash}"

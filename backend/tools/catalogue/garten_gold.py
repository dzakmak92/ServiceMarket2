"""Catalogue Wave E P13 (data: Garten): new garden jobs and answers.

Stubbenfräsen, Hecke roden, Mähroboter, Zisterne, Stützmauer, Gartenteich,
Pflaster reinigen, Minibagger in Regie, Grünschnitt-Abholung, Garten roden,
Kiesweg, Gartenhaus, Baum pflanzen, Sträucher schneiden, Kunstrasen and
Beetpflege, from the findings of the P13 package (garten-01..-21,
market_at-16, market_de-18, service-19). Every page below was opened for
this package on 24.12.2026; the figure is what the page states, not what the
catalogue made of it.

**Bands.** Only where a page prices the job. A country without a page has
no band, so the job is not offered there (`estimator.jobs(country=...)`):
the Stützmauer, the pond, Kunstrasen, tree planting and shrub cutting are
Austrian (daibau.at), Hecke roden, Mähroboter, Pflaster reinigen, the
Minibagger hour, Garten roden, Kiesweg, Gartenhaus and Beetpflege German.
A page that gives no VAT basis says "unknown" and its figures are used as
stated, like the rest of the garden family.

**Answers.** The default answer costs nothing (the band is checked there).
Where an answer is priced it is scoped (`material_uplift_ops` /
`uplift_ops`) to the operation it is about, and its range comes from the
same page's figure for that variant.

**Keys.** Question keys are prefixed per job, so no bare `pricing.PRICING`
entry can attach a price by accident; alljobs.py asserts it. The jobs are
added after `pricing.apply`, like Wave E P11's.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from garten_deep import G, S_GALA, S_PFL, S_BAUM, Q_LEITUNGEN


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


def _fee(key, label, fee):
    return Op(key, label, "psch", (0.0, 0.0), kind="other", fee_net=fee)


def _leitungen():
    return replace(Q_LEITUNGEN)


def _weg(key, label="Grünschnitt", drops=(), verbleibt="Verbleibt vor Ort",
         note_ab="gruenschnitt_entsorgung", note_vb="gruenschnitt_verbleibt"):
    """Abtransport or not: the tip fee of `drops` goes, the work stays."""
    return Q(key, label, "choice", affects="variant",
             options=[("abtransport", "Wird abtransportiert"), ("verbleibt", verbleibt)],
             default="abtransport", drops_disposal={"verbleibt": list(drops)},
             note_if={a: n for a, n in (("abtransport", note_ab), ("verbleibt", note_vb))
                      if n})


# ── Sources (opened for P13, 24.12.2026) ─────────────────────────────────
MJ_STUBBEN = S("https://meister-job.de/was-kosten-baumstumpf-entfernen/",
               "Stubbenfräse nach Durchmesser 50–100 €, Fräsen insgesamt 80–350 €; Anfahrt "
               "ca. 50, Entsorgung 50–80 € pauschal; Beispiel 40 cm: 50 + 95 + 65 = ca. 210 € "
               "brutto", "Stk", "2026-09-02", "unknown", "DE")
RP_STUBBEN = S("https://rechner-portal.de/garten-natur/garten-aussenbereich/"
               "baum-faellen-kosten-rechner",
               "Stubbenfräsen 2,00–3,00 €/cm Durchmesser (40 cm = 80–120 €), Angebote "
               "1,50–3,50 €/cm", "Stk", "2026-12", "unknown", "DE")
CI_STUBBEN = S("https://www.clean-invoice.com/wissen/gewerke/baum-faellen-kosten",
               "Baumstumpf fräsen 100–400 €; Baumstumpf roden komplett 300–1.500 €",
               "Stk", "2026-03-05", "unknown", "DE")
DAIBAU_STUBBEN = S("https://www.daibau.at/baukostenrechner/hochbau",
                   "Baumstumpf entfernen 120–200 €/Stk (Wurzelstock fräsen 1–3 €/cm)",
                   "Stk", "2026", "unknown", "AT")
HJ_HECKE = S("https://www.hausjournal.net/hecke-entfernen-lassen-kosten",
             "Hecke mit Wurzelfräsen 100–200 €/m; Beispiele 15 m: 1.270, 1.900, 2.955 €; nur "
             "oberirdisch 10–30 €/lfm; Wurzelfräsen 60–100 €/lfm; Grünschnitt 30–60 €/m³",
             "lfm", "2022-02-10", "unknown", "DE")
MJ_MAEHROBOTER = S("https://meister-job.de/was-kosten-maehroboter-installieren/",
                   "Installation ca. 400 m² 300–400 €, Arbeit 200–500 €; Baumarkt 800 m² knapp "
                   "620 €; Draht 500 m ca. 245 €; Geräte 450–1.590 €; Beispiel 400 m²: "
                   "Installationspauschale 350 + Kleinmaterial 20 €", "Stk", "2026-09-02",
                   "unknown", "DE")
MJ_ZISTERNE = S("https://meister-job.de/was-kosten-zisterne-einbauen/",
                "Zisterne gesamt 3.000–6.500 €; Tank 5.000 l 800–2.500 (8.000 l 1.500–3.200); "
                "Filter/Anschluss 200–550; Pumpe Garten 100–300, Hauswasserwerk 500–1.000; "
                "Beispiel 5.000 l Kunststoff 3.150 €", "Stk", "2026-09-02", "unknown", "DE")
DAIBAU_ZISTERNE = S("https://www.daibau.at/baukostenrechner/regenwasserspeicher",
                    "Einbau unterirdisch 2.000–4.000 l 1.800–3.000 €; Speicher mit Verrohrung "
                    "2.250–3.750 €; Wörterberg 5.000 l 3.150–5.250 €; Behälter 3.500–5.000 l "
                    "1.500–2.200 €/Stk", "Stk", "2026", "unknown", "AT")
DAIBAU_STUETZ = S("https://www.daibau.at/baukostenrechner/stuetzmauern",
                  "Betonmauer 330–450 €/m² (1 m hoch, inkl. Aushub, Fundament, Schalung, "
                  "Bewehrung); Schalsteinmauer 220–350 €/m²; Projekte Gresten 20 m² "
                  "5.400–9.000 €, Würnitz 24 m² 5.400–9.000 €", "m²", "2026", "unknown", "AT")
DAIBAU_TEICH = S("https://www.daibau.at/baukostenrechner/teiche",
                 "Teich anlegen 150–300 €/m² (ca. 200), inkl. Aushub, Folie, Steine, Pflanzen; "
                 "Teichfolie 7,50–10 €/m²; Teichpumpe 200–450 €/Stk; Satteins 6 m² "
                 "1.080–1.800 €", "m²", "2026", "unknown", "AT")
HJ_PFLASTER = S("https://www.hausjournal.net/pflastersteine-reinigen-und-versiegeln-kosten",
                "Nur Reinigung 5–10 €/m² (stark verschmutzt bis 20); Versiegelung 5–15 €/m²; "
                "Fugensand 5–10 €/m² zusätzlich; Beispiel 80 m²: Reinigung 480 €",
                "m²", "2022-02-03", "unknown", "DE")
HJ_BAGGER = S("https://www.hausjournal.net/baggerarbeiten-kosten-pro-stunde",
              "Minibagger 2,8 t GaLaBau, ein Tag: Transport 25 + Tagessatz 195 + Fahrer 256 + "
              "Treibstoff 90 = 566 € (70,75 €/h); Fahrer 30–60 €/h", "h", "2022-02-23",
              "unknown", "DE")
DAIBAU_GARTNEREI = S("https://www.daibau.at/baukostenrechner/gartnerei",
                     "Grünschnitt entsorgen 80–200 €/kpl; Sträucher schneiden 100–200 cm 10–30, "
                     "200–300 cm 20–50, über 300 cm 40–120 €/kpl; Bäume pflanzen klein 80–220, "
                     "mittel 160–420, groß 300–720 €/kpl; Kunstrasen 35–85 €/m²; Erde "
                     "(Mutterboden) für Rollrasen liefern 20 cm 26–40 €/m²", "Stk", "2026-05-29",
                     "unknown", "AT")
MJ_ROHDEN = S("https://meister-job.de/was-kosten-verwilderten-garten-herrichten/",
              "Komplettherrichtung 10–100 €/m²; Abholung Grünschnitt 100–500 €; Beispiel "
              "200 m²: 32 h Arbeit 1.440 + Maschine 150 + 2 Container 450 € (netto)",
              "m²", "2026-09-02", "net", "DE")
DAIBAU_GRUEN = S("https://www.daibau.at/baukostenrechner/hochbau",
                 "Grünschnitt entsorgen 20–35 €/m³", "m³", "2027", "unknown", "AT")
AM_GRUEN = S("https://angebots-meister.de/blog/galabau-preise-2026",
             "Grünschnitt entsorgen 20–100 €/m³", "m³", "2026-12-21", "net", "DE")
CI_WEG = S("https://www.clean-invoice.com/wissen/gewerke/gartenweg-anlegen-kosten",
           "Kiesweg komplett 20–45 €/m²; Kantensteine 8–20 €/lfm; Betonpflaster 80–130, "
           "Klinker 100–180, Naturstein Granit 150–280 €/m²", "m²", "2026-03-05",
           "unknown", "DE")
MJ_GARTENHAUS = S("https://meister-job.de/was-kosten-gartenhaus-bauen/",
                  "Fundament 400–3.000; Aufbau/Montage 500–2.000; Elektrik 400–1.500 €; "
                  "Beispiel 5 m²: Fundamentmaterial 400 + Montage 800 + Lasur 100 €",
                  "Stk", "2026-09-02", "unknown", "DE")
CI_BEET = S("https://www.clean-invoice.com/wissen/gewerke/gartenpflege-kosten",
            "Beet pflegen komplett 5–15 €/m²", "m²", "2026-03-05", "unknown", "DE")


# ── garten-01 (DEMAND: Wurzelstock fräsen DE 5,880) ──────────────────────
# A stump of about 40 cm: rechner-portal 2-3 EUR/cm = 80-120 EUR for the
# milling alone, meister-job's 40 cm example 210 EUR with Anfahrt and
# Entsorgung, clean-invoice 100-400. Bands per Stk at the app's 2 stumps.
# AT: daibau "Baumstumpf entfernen 120-200 €/Stk". The diameter answers
# follow the per-cm price (25 cm and 65 cm against 40 cm), on the milling.
STUBBENFRAESEN = J(
    key="garten.stubbenfraesen", trade="garten", group=G, segment=S_BAUM,
    messy=False, rate_trade="galabau",
    label_de="Baumstumpf fräsen (Wurzelstock)", unit="Stk",
    setup_hours=(0.5, 0.9), typical_size=(1, 3),
    market_band_at=(100, 220), market_band_de=(80, 350), confidence="medium",
    sources=[MJ_STUBBEN, RP_STUBBEN, CI_STUBBEN, DAIBAU_STUBBEN],
    note_keys=[],
    guided_form=[
        Q("anzahl", "Anzahl Baumstümpfe", "number", unit="Stk", affects="qty", default=1),
        Q("sf_durchmesser", "Stammdurchmesser", "choice", affects="variant",
          options=[("30_50", "30 bis 50 cm"), ("bis_30", "Bis 30 cm"),
                   ("50_80", "50 bis 80 cm"), ("ueber_80", "Über 80 cm")],
          default="30_50",
          uplift={"bis_30": (-0.45, -0.30), "50_80": (0.45, 0.75), "ueber_80": (1.00, 1.50)},
          uplift_ops={"bis_30": ["fraesen"], "50_80": ["fraesen"], "ueber_80": ["fraesen"]},
          debris_uplift={"bis_30": (-0.50, -0.30), "50_80": (0.60, 1.00),
                         "ueber_80": (1.50, 2.50)}),
        _weg("sf_fraesgut", "Fräsgut", drops=["fraesen"]),
        _leitungen()],
    operations=[
        Op("fraesen", "Wurzelstock ausfräsen, ca. 20–30 cm tief", "Stk", (1.2, 1.8),
           debris_kg_per_unit=(40, 90), debris_type="gruenschnitt"),
        # meister-job: the Stubbenfräse is the price driver (50-100 EUR by
        # diameter); a day's hire spread over the stumps.
        Op("maschine", "Stubbenfräse", "Stk", (0.0, 0.0), kind="other",
           material_per_unit=(25, 45)),
        Op("verfuellen", "Loch mit Erde verfüllen", "Stk", (0.15, 0.25),
           material_per_unit=(5, 10))],
)

# ── garten-02 ────────────────────────────────────────────────────────────
# hausjournal: "mit Wurzelfräsen 100-200 €/m", the three 15 m examples
# 85-197 €/m; above ground only 10-30 €/lfm. German only.
HECKE_RODEN = J(
    key="garten.hecke_roden", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="galabau",
    label_de="Hecke entfernen (roden, mit Wurzeln)", unit="lfm",
    setup_hours=(1.0, 1.5), typical_size=(5, 30),
    market_band_at=None, market_band_de=(80, 200), confidence="medium",
    sources=[HJ_HECKE],
    note_keys=["gehoelz_beseitigen", "baumschutz_satzung"],
    guided_form=[
        Q("laenge", "Heckenlänge", "number", unit="lfm", affects="qty", default=15),
        Q("hr_wurzeln", "Wurzeln", "choice", affects="variant",
          options=[("fraesen", "Wurzelstöcke ausfräsen"),
                   ("bleiben", "Nur oberirdisch entfernen")],
          default="fraesen", drops={"bleiben": ["wurzeln", "maschine"]}),
        _weg("hr_gruenschnitt", drops=["rueckschnitt", "wurzeln"]),
        _leitungen()],
    operations=[
        Op("rueckschnitt", "Hecke abschneiden und häckseln", "lfm", (0.30, 0.50),
           debris_kg_per_unit=(120, 240), debris_type="gruenschnitt"),
        Op("wurzeln", "Wurzelstöcke ausfräsen", "lfm", (0.90, 1.40),
           debris_kg_per_unit=(30, 60), debris_type="gruenschnitt"),
        Op("maschine", "Wurzelfräse bzw. Minibagger", "lfm", (0.0, 0.0), kind="other",
           material_per_unit=(10, 20))],
)

# ── garten-03 ────────────────────────────────────────────────────────────
# meister-job: "Installation ca. 400 m² 300-400 €", Arbeit 200-500, the
# 400 m² example 350 + 20 Kleinmaterial; the device (450-1,590) is not in
# the price. 800 m²: "knapp 620" against about 370 for 400 m² (+0.68).
MAEHROBOTER = J(
    key="garten.maehroboter_installation", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="garten_pflege",
    label_de="Mähroboter installieren (Begrenzungsdraht, Ladestation)", unit="Stk",
    band_basis="total", setup_hours=(0.5, 1.0), typical_size=(1, 1),
    market_band_at=None, market_band_de=(200, 500), confidence="medium",
    sources=[MJ_MAEHROBOTER],
    note_keys=["leitungen_im_boden"],
    guided_form=[
        Q("anzahl", "Anzahl Mähroboter", "number", unit="Stk", affects="qty", default=1),
        Q("mr_flaeche", "Rasenfläche", "choice", affects="variant",
          options=[("bis_400", "Bis etwa 400 m²"), ("bis_800", "Etwa 400 bis 800 m²"),
                   ("ueber_800", "Über 800 m² (Richtwert, nach Besichtigung)")],
          default="bis_400",
          uplift={"bis_800": (0.55, 0.85), "ueber_800": (1.20, 1.70)},
          uplift_ops={"bis_800": ["draht", "karte"], "ueber_800": ["draht", "karte"]},
          material_uplift={"bis_800": (0.80, 1.20), "ueber_800": (1.80, 2.40)},
          material_uplift_ops={"bis_800": ["draht"], "ueber_800": ["draht"]},
          note_if={"ueber_800": "maehroboter_gross"}),
        # audit: meister-job (02.09.2026): models with camera or GPS need no
        # wire, which lowers the fitting cost "drastisch". It gives no figure.
        Q("mr_draht", "Begrenzung", "choice", affects="variant",
          options=[("draht", "Mit Begrenzungsdraht"),
                   ("ohne", "Ohne Draht (Kamera oder GPS)")],
          default="draht", drops={"ohne": ["draht"]},
          adds={"ohne": ["karte"]}),
        Q("mr_geraet", "Mähroboter", "choice", affects="note",
          options=[("vorhanden", "Gerät ist vorhanden"),
                   ("liefern", "Gerät soll mitgeliefert werden")],
          default="vorhanden", note_if={"liefern": "maehroboter_geraet"})],
    operations=[
        Op("draht", "Begrenzungs- und Suchdraht verlegen", "Stk", (3.5, 5.0),
           material_per_unit=(60, 110)),
        Op("station", "Ladestation setzen, Mähroboter einrichten", "Stk", (0.8, 1.2)),
        # est.: walking the edges with the device and setting the zones.
        Op("karte", "Fläche einlernen, Grenzen und Sperrzonen anlegen", "Stk", (1.8, 3.2))],
)

# ── garten-09, market_at-16 (DEMAND: Zisterne DE 27,100) ────────────────
# A 5,000 l plastic tank in the ground with filter, garden pump and pipes.
# meister-job: 3,000-6,500 in all, its example 3,150 (tank 1,300,
# accessories 250, pump 200, excavation 15 m³ x 40, disposal 10 m³ x 35,
# install 450). daibau: Wörterberg 5,000 l 3,150-5,250, "Speicher mit
# Verrohrung" 2,250-3,750. 8,000 l: meister-job 1,500-3,200 against
# 800-2,500 (+0.40 to +0.45 on the tank); a Hauswasserwerk 500-1,000
# against a garden pump 100-300.
ZISTERNE = J(
    key="garten.zisterne", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="galabau",
    label_de="Zisterne einbauen (Erdtank)", unit="Stk",
    band_basis="total", setup_hours=(1.0, 2.0), typical_size=(1, 1),
    market_band_at=(2500, 5300), market_band_de=(2800, 6500), confidence="medium",
    sources=[MJ_ZISTERNE, DAIBAU_ZISTERNE],
    note_keys=[],
    guided_form=[
        Q("anzahl", "Anzahl Zisternen", "number", unit="Stk", affects="qty", default=1),
        Q("zi_volumen", "Tankgröße", "choice", affects="variant",
          options=[("5000", "Etwa 5.000 l"), ("3000", "Bis 4.000 l"), ("8000", "Etwa 8.000 l")],
          default="5000",
          material_uplift={"3000": (-0.40, -0.25), "8000": (0.35, 0.55)},
          material_uplift_ops={"3000": ["tank"], "8000": ["tank"]},
          uplift={"3000": (-0.25, -0.15), "8000": (0.25, 0.45)},
          uplift_ops={"3000": ["aushub"], "8000": ["aushub"]},
          debris_uplift={"3000": (-0.35, -0.20), "8000": (0.35, 0.60)},
          op_labels={"3000": {"tank": "Erdtank aus Kunststoff, bis 4.000 l"},
                     "8000": {"tank": "Erdtank aus Kunststoff, etwa 8.000 l"}}),
        Q("zi_pumpe", "Pumpe", "choice", affects="variant",
          options=[("garten", "Gartenpumpe"), ("hauswasserwerk", "Hauswasserwerk (Haus und Garten)")],
          default="garten",
          material_uplift={"hauswasserwerk": (0.70, 1.10)},
          material_uplift_ops={"hauswasserwerk": ["technik"]},
          op_labels={"hauswasserwerk": {"technik": "Filter, Hauswasserwerk und Anschlussteile"}},
          note_if={"hauswasserwerk": "zisterne_hausnutzung"}),
        _weg("zi_aushub", "Aushub", drops=["aushub"], verbleibt="Verbleibt am Grundstück",
             note_ab="abtransport", note_vb="aushub_verbleibt"),
        _leitungen()],
    operations=[
        Op("aushub", "Baugrube ausheben (Minibagger)", "Stk", (6.0, 9.0),
           debris_kg_per_unit=(12000, 18000), debris_type="aushub"),
        Op("maschine", "Minibagger", "Stk", (0.0, 0.0), kind="other",
           material_per_unit=(150, 250)),
        Op("tank", "Erdtank aus Kunststoff, 5.000 l", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(1000, 1600)),
        Op("einbau", "Tank setzen, verfüllen, Zulauf und Überlauf anschließen", "Stk",
           (6.0, 9.0), material_per_unit=(200, 500)),
        Op("technik", "Filter, Pumpe und Anschlussteile", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(350, 650))],
)

# ── garten-07 ────────────────────────────────────────────────────────────
# daibau: Schalsteinmauer 220-350 €/m², Betonmauer 330-450 (1 m high, with
# excavation, foundation, formwork and reinforcement); projects 225-600
# €/m². Priced per m² of wall face. The German pages price material only,
# so there is no German band and the job is Austrian.
STUETZMAUER = J(
    key="garten.stuetzmauer", trade="garten", group=G, segment=S_GALA,
    rate_trade="galabau",
    label_de="Stützmauer bauen", unit="m2",
    setup_hours=(2.0, 3.0), typical_size=(10, 40),
    market_band_at=(220, 480), market_band_de=None, confidence="medium",
    sources=[DAIBAU_STUETZ],
    note_keys=[],
    guided_form=[
        Q("flaeche", "Mauerfläche (Länge mal Höhe)", "number", unit="m2", affects="qty",
          default=25),
        # daibau: Betonmauer 330-450 against Schalstein 220-350 (+105 on the
        # mid), on the wall itself.
        Q("sm_bauart", "Bauart", "choice", affects="variant",
          options=[("schalstein", "Schalsteinmauer"), ("beton", "Betonmauer, geschalt")],
          default="schalstein",
          uplift={"beton": (0.55, 0.85)}, uplift_ops={"beton": ["mauer"]},
          material_uplift={"beton": (0.55, 0.85)}, material_uplift_ops={"beton": ["mauer"]},
          op_labels={"beton": {"mauer": "Mauer schalen, bewehren und betonieren"}}),
        Q("sm_hoehe", "Mauerhöhe", "choice", affects="note",
          options=[("bis_1m", "Bis etwa 1 m"), ("ueber_1m", "Über 1 m")],
          default="bis_1m", note_if={"ueber_1m": "stuetzmauer_statik"}),
        _weg("sm_aushub", "Aushub", drops=["aushub"], verbleibt="Verbleibt am Grundstück",
             note_ab="abtransport", note_vb="aushub_verbleibt"),
        _leitungen()],
    operations=[
        Op("aushub", "Aushub für Fundament und Hinterfüllung", "m2", (0.5, 0.7),
           debris_kg_per_unit=(600, 1000), debris_type="aushub"),
        Op("fundament", "Streifenfundament betonieren", "m2", (0.5, 0.7),
           material_per_unit=(40, 70)),
        Op("mauer", "Schalsteine setzen, bewehren und verfüllen", "m2", (1.2, 1.6),
           material_per_unit=(60, 100)),
        Op("hinterfuellung", "Drainage und Hinterfüllung", "m2", (0.4, 0.6),
           material_per_unit=(20, 40))],
)

# ── garten-08 ────────────────────────────────────────────────────────────
# daibau: "Teich anlegen 150-300 €/m² (ca. 200), inkl. Aushub, Folie,
# Steine, Pflanzen"; Teichpumpe 200-450 €/Stk. Austrian only.
TEICH = J(
    key="garten.teich", trade="garten", group=G, segment=S_GALA,
    rate_trade="galabau",
    label_de="Gartenteich anlegen (Folienteich)", unit="m2",
    setup_hours=(1.5, 2.5), typical_size=(6, 20),
    market_band_at=(150, 300), market_band_de=None, confidence="medium",
    sources=[DAIBAU_TEICH],
    note_keys=[],
    guided_form=[
        Q("flaeche", "Wasserfläche", "number", unit="m2", affects="qty", default=12),
        Q("te_pumpe", "Pumpe", "choice", affects="variant",
          options=[("mit", "Mit Teichpumpe"), ("ohne", "Ohne Pumpe")],
          default="mit", drops={"ohne": ["pumpe"]}),
        _weg("te_aushub", "Aushub", drops=["aushub"], verbleibt="Verbleibt am Grundstück",
             note_ab="abtransport", note_vb="aushub_verbleibt"),
        _leitungen()],
    operations=[
        Op("aushub", "Teichmulde ausheben und Stufen modellieren", "m2", (0.9, 1.3),
           debris_kg_per_unit=(500, 900), debris_type="aushub"),
        Op("folie", "Schutzvlies und Teichfolie verlegen", "m2", (0.3, 0.5),
           material_per_unit=(14, 22)),
        Op("rand", "Uferrand mit Steinen gestalten", "m2", (0.6, 1.0),
           material_per_unit=(15, 30)),
        Op("pflanzen", "Wasserpflanzen setzen", "m2", (0.2, 0.4),
           material_per_unit=(10, 20)),
        Op("pumpe", "Teichpumpe", "psch", (0.0, 0.0), kind="material",
           material_per_unit=(200, 450), qty_from="once")],
)

# ── garten-13, service-19 ────────────────────────────────────────────────
# hausjournal: cleaning only 5-10 €/m² (light/medium), heavy soiling up to
# 20 (the soiling axis carries it), sealing 5-15 €/m², Fugensand 5-10 €/m²
# on top. German only.
PFLASTER_REINIGUNG = J(
    key="garten.pflaster_reinigung", trade="garten", group=G, segment=S_PFL,
    messy=False, rate_trade="garten_pflege",
    label_de="Pflaster und Terrasse reinigen", unit="m2",
    setup_hours=(0.6, 1.0), typical_size=(40, 150),
    market_band_at=None, market_band_de=(4, 12), confidence="medium",
    sources=[HJ_PFLASTER],
    note_keys=[],
    guided_form=[
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=80),
        # audit: the shared soiling axis tops out at 1.75x. hausjournal's 80 m²:
        # 480 EUR medium, 1,520 EUR massive (3.2x), 5-10 against up to 20 €/m².
        Q("pr_schmutz", "Verschmutzung", "choice", affects="variant",
          options=[("normal", "Normal (Staub, leichter Belag)"),
                   ("stark", "Stark (Moos, Algen)"),
                   ("extrem", "Sehr stark (jahrelang nicht gereinigt)")],
          default="normal",
          uplift={"stark": (0.70, 1.10), "extrem": (1.60, 2.00)},
          uplift_ops={"stark": ["reinigen"], "extrem": ["reinigen"]},
          material_uplift={"stark": (0.50, 1.00), "extrem": (1.50, 2.50)},
          material_uplift_ops={"stark": ["reinigen"], "extrem": ["reinigen"]}),
        Q("pr_versiegeln", "Anschließend versiegeln", "bool", affects="variant",
          default=False, adds={"True": ["versiegeln"]}),
        Q("pr_fugen", "Fugen neu einsanden", "bool", affects="variant",
          default=False, adds={"True": ["fugen"]})],
    operations=[
        Op("reinigen", "Fläche mit Flächenreiniger reinigen, Schmutz aufnehmen", "m2",
           (0.12, 0.18), material_per_unit=(0.30, 0.60)),
        Op("versiegeln", "Versiegelung auftragen", "m2", (0.04, 0.06),
           material_per_unit=(5, 9)),
        Op("fugen", "Fugen mit Fugensand neu füllen", "m2", (0.03, 0.05),
           material_per_unit=(4, 8))],
)

# ── garten-16 ────────────────────────────────────────────────────────────
# hausjournal: a 2.8 t Minibagger with driver for a GaLaBau day, 566 EUR
# with transport and fuel, 70.75 €/h. Priced per hour ordered: the hour is
# the quantity, so neither the ground nor the access moves it (no axis) and
# the hour line takes no uplift.
ERDARBEITEN_REGIE = J(
    key="garten.erdarbeiten_regie", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="galabau",
    label_de="Minibagger mit Fahrer (Regiestunde)", unit="h",
    setup_hours=(0.3, 0.5), typical_size=(4, 8),
    market_band_at=None, market_band_de=(65, 130), confidence="medium",
    sources=[HJ_BAGGER],
    note_keys=[],
    guided_form=[
        Q("stunden", "Stunden", "number", unit="h", affects="qty", default=6),
        _leitungen()],
    operations=[
        Op("bagger", "Minibagger mit Fahrer", "h", (1.0, 1.0), uplift_exempt=True,
           material_per_unit=(20, 30)),
        Op("transport", "Maschinentransport", "psch", (0.0, 0.0), kind="other",
           material_per_unit=(25, 50), qty_from="once")],
)

# ── garten-17 ────────────────────────────────────────────────────────────
# daibau: "Grünschnitt entsorgen 80-200 €/kpl"; meister-job: Abholung
# 100-500. The tip fee per m³ is hausjournal's 30-60 €/m³, a price per
# volume, so it is a line of its own rather than a tonnage guessed from a
# density. Per collection; how many m³ each is asked. audit: 20-40 €/m³.
# daibau (AT, 2027) 20-35, angebots-meister (DE, 21.12.2026, net) 20-100;
# the old 30-60 is a German figure of 2022.
GRUENSCHNITT_ABHOLUNG = J(
    key="garten.gruenschnitt_abholung", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="garten_pflege",
    label_de="Grünschnitt abholen und entsorgen", unit="Stk",
    band_basis="total", setup_hours=(0.6, 1.0), typical_size=(1, 1),
    market_band_at=(80, 200), market_band_de=(100, 500), confidence="medium",
    sources=[DAIBAU_GARTNEREI, MJ_ROHDEN, DAIBAU_GRUEN, AM_GRUEN],
    note_keys=[],
    guided_form=[
        Q("anzahl", "Anzahl Abholungen", "number", unit="Stk", affects="qty", default=1),
        Q("gs_menge", "Menge Grünschnitt je Abholung", "number", unit="m³",
          affects="variant", default=2)],
    operations=[
        Op("aufladen", "Grünschnitt aufladen und abtransportieren", "m³", (0.25, 0.40),
           qty_from="each:gs_menge"),
        Op("entsorgung", "Entsorgung Grünschnitt je m³", "m³", (0.0, 0.0), kind="other",
           material_per_unit=(20, 40), qty_from="each:gs_menge")],
)

# ── garten-18 ────────────────────────────────────────────────────────────
# meister-job: Komplettherrichtung 10-100 €/m²; its 200 m² example without
# the trees: 32 h 1,440 + Maschine 150 + 2 Container 450 = 2,040 net, about
# 10 €/m². Trees and stumps are their own jobs (Baumfällung, Stubbenfräsen).
GARTEN_RODEN = J(
    key="garten.garten_roden", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="galabau",
    label_de="Verwilderten Garten roden und räumen", unit="m2",
    setup_hours=(1.0, 2.0), typical_size=(100, 300),
    market_band_at=None, market_band_de=(8, 30), confidence="medium",
    sources=[MJ_ROHDEN],
    note_keys=["leitungen_im_boden", "gehoelz_beseitigen", "baumschutz_satzung"],
    guided_form=[
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=200),
        # audit: its own steps. The source's 200 m² (2,040 EUR net, strongly
        # overgrown) is the middle one; the other two are estimates.
        Q("gr_bewuchs", "Bewuchs", "choice", affects="variant",
          options=[("gestruepp", "Gestrüpp, Brombeeren, Unkraut"),
                   ("wiese", "Hohes Gras und Unkraut"),
                   ("verholzt", "Verholzt, mit vielen Wurzeln")],
          default="gestruepp",
          uplift={"wiese": (-0.50, -0.35), "verholzt": (0.40, 0.70)},
          debris_uplift={"wiese": (-0.50, -0.30), "verholzt": (0.40, 0.70)}),
        _weg("gr_gruenschnitt", drops=["roden"])],
    operations=[
        Op("roden", "Gestrüpp, Unkraut und Wurzeln entfernen", "m2", (0.09, 0.13),
           debris_kg_per_unit=(20, 40), debris_type="gruenschnitt"),
        Op("maschine", "Freischneider, Häcksler, Wurzelfräse", "m2", (0.0, 0.0),
           kind="other", material_per_unit=(0.5, 1.0))],
)

# ── garten-19 ────────────────────────────────────────────────────────────
# clean-invoice: "Kiesweg 20-45 €/m²" complete; Kantensteine 8-20 €/lfm.
KIESWEG = J(
    key="garten.kiesweg", trade="garten", group=G, segment=S_PFL,
    rate_trade="galabau",
    label_de="Kiesweg anlegen", unit="m2",
    setup_hours=(1.0, 2.0), typical_size=(10, 40),
    market_band_at=None, market_band_de=(20, 45), confidence="medium",
    sources=[CI_WEG],
    note_keys=[],
    guided_form=[
        Q("flaeche", "Wegfläche", "number", unit="m2", affects="qty", default=25),
        Q("kw_kante", "Randeinfassung (Meter)", "number", unit="lfm", affects="variant",
          default=0),
        _weg("kw_aushub", "Aushub", drops=["aushub"], verbleibt="Verbleibt am Grundstück",
             note_ab="abtransport", note_vb="aushub_verbleibt"),
        _leitungen()],
    operations=[
        Op("aushub", "Boden ca. 15 cm ausheben", "m2", (0.07, 0.10),
           debris_kg_per_unit=(150, 250), debris_type="aushub"),
        Op("unterbau", "Unkrautvlies und Schotter einbauen, verdichten", "m2", (0.05, 0.07),
           material_per_unit=(6, 10)),
        Op("kies", "Kies aufbringen und abziehen", "m2", (0.03, 0.05),
           material_per_unit=(5, 9)),
        Op("kante", "Randeinfassung (Kantensteine) setzen", "lfm", (0.0, 0.0),
           kind="other", material_per_unit=(8, 20), qty_from="kw_kante")],
)

# ── garten-21, market_de-18 ──────────────────────────────────────────────
# meister-job: Fundament 400-3,000, Aufbau 500-2,000, the 5 m² example
# Fundamentmaterial 400 + Montage 800 + Lasur 100. The kit is the
# customer's (Bausatz 600 in the example); Elektrik 400-1,500 is a note.
GARTENHAUS = J(
    key="garten.gartenhaus", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="galabau",
    label_de="Gartenhaus aufbauen (Bausatz, mit Fundament)", unit="Stk",
    band_basis="total", setup_hours=(0.8, 1.2), typical_size=(1, 1),
    market_band_at=None, market_band_de=(900, 2600), confidence="medium",
    sources=[MJ_GARTENHAUS],
    note_keys=["gartenhaus_bausatz", "gartenhaus_genehmigung"],
    guided_form=[
        Q("anzahl", "Anzahl Gartenhäuser", "number", unit="Stk", affects="qty", default=1),
        # audit: the size was not asked. meister-job's example is about 5 m²;
        # its ranges (foundation 400-3,000, assembly 500-2,000 "je nach Größe")
        # hold the two larger steps, whose shares are estimates.
        Q("gh_groesse", "Grundfläche", "choice", affects="variant",
          options=[("bis_6", "Bis etwa 6 m²"), ("bis_12", "6 bis 12 m²"),
                   ("bis_20", "12 bis 20 m² (Richtwert)")],
          default="bis_6",
          uplift={"bis_12": (0.45, 0.75), "bis_20": (1.00, 1.50)},
          material_uplift={"bis_12": (0.70, 1.10), "bis_20": (1.80, 2.40)},
          material_uplift_ops={"bis_12": ["fundament", "aufbau", "lasur"],
                               "bis_20": ["fundament", "aufbau", "lasur"]}),
        Q("gh_fundament", "Fundament", "choice", affects="variant",
          options=[("neu", "Wird neu gemacht"), ("vorhanden", "Ist vorhanden")],
          default="neu", drops={"vorhanden": ["fundament"]}),
        Q("gh_lasur", "Holz lasieren", "bool", affects="variant", default=True,
          drops={"False": ["lasur"]}),
        Q("gh_strom", "Strom im Gartenhaus gewünscht", "bool", affects="note",
          default=False, note_if={"True": "gartenhaus_strom"}),
        _leitungen()],
    operations=[
        Op("fundament", "Punkt- oder Plattenfundament herstellen", "Stk", (6.0, 9.0),
           material_per_unit=(200, 350)),
        Op("aufbau", "Bausatz aufbauen, Dach eindecken", "Stk", (8.0, 12.0),
           material_per_unit=(20, 40)),
        Op("lasur", "Holzschutzlasur auftragen", "Stk", (2.0, 3.0),
           material_per_unit=(60, 100))],
)

# ── garten-12: planting and shrub cutting (daibau Gärtnerei) ─────────────
# Bäume pflanzen klein (bis 2 m) 80-220, mittel (2-4 m) 160-420, groß
# (über 4 m) 300-720 €/kpl; the default is the middle one. The answers move
# the pit and the tree to the other two figures. Austrian only.
BAUM_PFLANZEN = J(
    key="garten.baum_pflanzen", trade="garten", group=G, segment=S_BAUM,
    messy=False, rate_trade="galabau",
    label_de="Baum pflanzen (mit Pflanzware)", unit="Stk",
    setup_hours=(0.8, 1.2), typical_size=(1, 3),
    market_band_at=(160, 420), market_band_de=None, confidence="medium",
    sources=[DAIBAU_GARTNEREI],
    note_keys=[],
    guided_form=[
        Q("anzahl", "Anzahl Bäume", "number", unit="Stk", affects="qty", default=1),
        Q("bp_groesse", "Baumgröße", "choice", affects="variant",
          options=[("mittel", "2 bis 4 m"), ("klein", "Bis 2 m"), ("gross", "Über 4 m")],
          default="mittel",
          uplift={"klein": (-0.40, -0.30), "gross": (0.70, 1.00)},
          uplift_ops={"klein": ["pflanzgrube"], "gross": ["pflanzgrube"]},
          material_uplift={"klein": (-0.60, -0.45), "gross": (1.00, 1.50)},
          material_uplift_ops={"klein": ["pflanzware"], "gross": ["pflanzware"]},
          op_labels={"klein": {"pflanzware": "Baum, bis 2 m"},
                     "gross": {"pflanzware": "Baum, über 4 m"}}),
        Q("bp_pflanzware", "Baum", "choice", affects="variant",
          options=[("liefern", "Wird mitgeliefert"), ("bauseits", "Ist vorhanden")],
          default="liefern", drops={"bauseits": ["pflanzware"]}),
        _leitungen()],
    operations=[
        Op("pflanzgrube", "Pflanzgrube ausheben, Baum setzen, angießen", "Stk", (1.2, 1.8)),
        Op("substrat", "Pflanzerde, Baumpfahl und Bindung", "Stk", (0.2, 0.3),
           material_per_unit=(30, 50)),
        Op("pflanzware", "Baum, 2 bis 4 m", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(80, 180))],
)

# Sträucher schneiden 100-200 cm 10-30, 200-300 cm 20-50, über 300 cm
# 40-120 €/kpl (+0.6 to +1.0 and +2.0 to +2.8 against the default).
STRAUCHSCHNITT = J(
    key="garten.strauchschnitt", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="garten_pflege",
    label_de="Sträucher schneiden", unit="Stk",
    setup_hours=(0.4, 0.8), typical_size=(3, 10),
    market_band_at=(10, 30), market_band_de=None, confidence="medium",
    sources=[DAIBAU_GARTNEREI],
    note_keys=["vogelschutz_zeitraum"],
    guided_form=[
        Q("anzahl", "Anzahl Sträucher", "number", unit="Stk", affects="qty", default=6),
        Q("st_hoehe", "Strauchhöhe", "choice", affects="variant",
          options=[("bis_200", "1 bis 2 m"), ("bis_300", "2 bis 3 m"), ("ueber_300", "Über 3 m")],
          default="bis_200",
          uplift={"bis_300": (0.60, 1.00), "ueber_300": (2.00, 2.80)},
          debris_uplift={"bis_300": (0.60, 1.00), "ueber_300": (2.00, 3.00)}),
        _weg("st_gruenschnitt", drops=["schnitt"])],
    operations=[
        Op("schnitt", "Strauch schneiden, Schnittgut aufnehmen", "Stk", (0.28, 0.40),
           debris_kg_per_unit=(10, 25), debris_type="gruenschnitt")],
)

# ── garten-11: Kunstrasen (daibau 35-85 €/m²) ────────────────────────────
KUNSTRASEN = J(
    key="garten.kunstrasen", trade="garten", group=G, segment=S_GALA,
    rate_trade="galabau",
    label_de="Kunstrasen verlegen", unit="m2",
    setup_hours=(1.0, 2.0), typical_size=(20, 80),
    market_band_at=(35, 85), market_band_de=None, confidence="medium",
    sources=[DAIBAU_GARTNEREI],
    note_keys=[],
    guided_form=[
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=50),
        Q("kr_unterbau", "Untergrund", "choice", affects="variant",
          options=[("neu", "Erdreich, Unterbau wird hergestellt"),
                   ("vorhanden", "Befestigte, ebene Fläche")],
          default="neu", drops={"vorhanden": ["unterbau"]}),
        # No "abtransport" note: on a paved base nothing is dug out.
        _weg("kr_aushub", "Aushub", drops=["unterbau"], verbleibt="Verbleibt am Grundstück",
             note_ab="", note_vb="aushub_verbleibt"),
        _leitungen()],
    operations=[
        Op("unterbau", "Aushub, Schotter und Splitt einbauen, verdichten", "m2",
           (0.15, 0.25), material_per_unit=(8, 14),
           debris_kg_per_unit=(100, 200), debris_type="aushub"),
        Op("verlegen", "Kunstrasen verlegen, verkleben und einsanden", "m2", (0.12, 0.18),
           material_per_unit=(18, 30), waste_factor=0.05)],
)

# ── garten-04: Beetpflege (clean-invoice "Beet pflegen komplett 5-15") ───
BEETPFLEGE = J(
    key="garten.beetpflege", trade="garten", group=G, segment=S_GALA,
    messy=False, rate_trade="garten_pflege",
    label_de="Beete pflegen (jäten, hacken, zurückschneiden)", unit="m2",
    setup_hours=(0.3, 0.5), typical_size=(10, 50),
    market_band_at=None, market_band_de=(5, 15), confidence="medium",
    sources=[CI_BEET],
    note_keys=["wartungsvertrag"],
    guided_form=[
        Q("flaeche", "Beetfläche", "number", unit="m2", affects="qty", default=30),
        _weg("bp_gruenschnitt", drops=["pflege"])],
    operations=[
        Op("pflege", "Unkraut jäten, Boden hacken, Stauden zurückschneiden", "m2",
           (0.15, 0.23), debris_kg_per_unit=(1, 3), debris_type="gruenschnitt")],
)

JOBS = [STUBBENFRAESEN, HECKE_RODEN, MAEHROBOTER, ZISTERNE, STUETZMAUER, TEICH,
        PFLASTER_REINIGUNG, ERDARBEITEN_REGIE, GRUENSCHNITT_ABHOLUNG, GARTEN_RODEN,
        KIESWEG, GARTENHAUS, BAUM_PFLANZEN, STRAUCHSCHNITT, KUNSTRASEN, BEETPFLEGE]

# The shared questions in their own words: the jobs that *are* the growth
# take `bewuchs`, pavement cleaning `verschmutzung`, the hour none.
AXES = {
    "garten.strauchschnitt": ("bewuchs", "grundstueck"),
    "garten.beetpflege": ("bewuchs", "grundstueck"),
    # audit: their own questions carry the growth, the dirt and the amount.
    "garten.garten_roden": ("none", "grundstueck"),
    "garten.gruenschnitt_abholung": ("none", "grundstueck"),
    "garten.hecke_roden": ("bewuchs", "grundstueck"),
    "garten.pflaster_reinigung": ("none", "grundstueck"),
    "garten.erdarbeiten_regie": ("none", "none"),
}


# ── Answers on existing jobs ─────────────────────────────────────────────
#
# Every one is off at the default answer, so no default price moves.
#
#  · garten.zaun (garten-10), clean-invoice Zaun bauen (07.04.2026, table
#    "inkl. MwSt.", 150-180 cm; VAT cancels in a ratio). Material per lfm:
#    Doppelstabmatte 30-70 (mid 50), Maschendraht 15-35 (25, -0.50), Holz
#    Lärche 40-100 (70, +0.40), WPC 70-160 (115, +1.30), on the mats.
#    Montage: DSM 30-55 (42.5), Maschendraht 20-35 (-0.35), Holz 35-65
#    (+0.18), WPC 40-70 (+0.29), on posts and mats. Sichtschutzstreifen
#    Hartschaum 6 €/lfm + 120 € einflechten for 30 lfm (4 €/lfm), gross:
#    5.04 + 3.36 net. Streifenfundament 40-80 €/lfm in place of the point
#    foundations, less their own 8-16 €/lfm concrete, which stays in the
#    post line. A gate drive: aroundhome Toröffner (23.08.2024)
#    Drehtorantrieb 500-1,000 + Montage 200-1,000 EUR, VAT not stated. The
#    sliding gate with a drive is aroundhome Zaun's own figure
#    (`garten_deep.py`). audit: the shares below are on the mats alone
#    (27 €/lfm), so that post concrete and product together meet the page:
#    Maschendraht 21, Holz 59, WPC 97 net; the strips are a kind of fence, so
#    that they cannot be ticked on wood.
#  · garten.pflaster (garten-06), clean-invoice Gartenweg (05.03.2026):
#    Betonpflaster 80-130, Klinker 100-180 (+20 to +50), Naturstein Granit
#    150-280 (+70 to +150) €/m² complete; on the laying line (material
#    18-38 €/m²), Granit also slower to lay.
#  · garten.rasen_neu / garten.rollrasen (garten-11), daibau Gärtnerei:
#    "Erde (Mutterboden) für Rollrasen liefern 20 cm 26-40 €/m²".
#  · garten.winterdienst (garten-15), meister-job Winterdienst (02.09.2026):
#    Handräumung 0.50-4.00 €/m² per Einsatz, Maschinenräumung 1.00-1.50,
#    Streugut 0.20-0.70 €/m²; Bereitschaft (Kombimodell) 20-60 €/Monat, here
#    over the job's own five-month season (November to March).
#  · garten.vertikutieren (garten-05, structure only: P05 owns its price):
#    a hired machine, OBI 36 € gross for 24 h (meister-job), 30.25 net.
MJ_WINTER = S("https://meister-job.de/was-kosten-winterdienst/",
              "Handräumung 0,50–4,00 €/m² je Einsatz, Maschinenräumung 1,00–1,50; Streugut "
              "0,20–0,70 €/m²; Bereitschaftspauschale 20–60 €/Monat; EFH je Einsatz 25–80 €",
              "m²", "2026-09-02", "unknown", "DE")
MJ_VERTIKUTIEREN = S("https://meister-job.de/was-kosten-rasen-vertikutieren/",
                     "Vertikutierer mieten (OBI) 18,80 € für 4 h, 36 € für 24 h; Anfahrt ab ca. 13 €",
                     "psch", "2026-09-02", "gross", "DE")
CI_ZAUN = S("https://www.clean-invoice.com/wissen/allgemein/zaun-bauen-kosten",
            "Je lfm inkl. MwSt. (Material/Montage): Maschendraht 15–35/20–35, Doppelstabmatte "
            "30–70/30–55, Holz Lärche 40–100/35–65, WPC 70–160/40–70; Sichtschutzstreifen 6 €/lfm "
            "+ einflechten 120 € (30 lfm); Streifenfundament 40–80 €/lfm",
            "lfm", "2026-04-07", "gross", "DE")
AH_ANTRIEB = S("https://www.aroundhome.de/garage/garagentore/toroeffner-torantriebe/",
               "Drehtorantrieb 500–1.000 €; Montage 200–1.000 €; Stromanschluss zusätzlich",
               "Stk", "2024-08-23", "unknown", "DE")

AH_TORE = S("https://www.aroundhome.de/zaun/preise-kosten/",
            "Tore ab: Einzeltor manuell 550, elektrisch 1.400; Doppeltor 1.000/2.000; "
            "Schiebetor 1.400/2.100 €", "Stk", "2026-01-12", "unknown", "DE")
DAIBAU_TOR = S("https://www.daibau.at/baukostenrechner/gartentor_einfahrtstor",
               "Schiebetor manuell inkl. Montage ab 2.000 €, automatisch ab ca. 3.000 €",
               "Stk", "2027", "unknown", "AT")

_MORE_ANSWERS = {
    "garten.zaun": [
        Q("za_typ", "Zaunart", "choice", affects="variant",
          options=[("dsm", "Doppelstabmatte"),
                   ("dsm_streifen", "Doppelstabmatte mit Sichtschutzstreifen"),
                   ("maschendraht", "Maschendraht"),
                   ("holz", "Holz (Lärche)"), ("wpc", "WPC")],
          default="dsm",
          adds={"dsm_streifen": ["za_streifen"]},
          op_labels={"maschendraht": {"matten": "Maschendraht spannen und befestigen"},
                     "holz": {"matten": "Zaunfelder aus Lärche montieren"},
                     "wpc": {"matten": "WPC-Zaunfelder montieren"}},
          material_uplift={"maschendraht": (-0.70, -0.50), "holz": (0.55, 0.90),
                           "wpc": (1.65, 2.05)},
          material_uplift_ops={"maschendraht": ["matten"], "holz": ["matten"],
                               "wpc": ["matten"]},
          uplift={"maschendraht": (-0.45, -0.25), "holz": (0.08, 0.28),
                  "wpc": (0.20, 0.40)},
          uplift_ops={"maschendraht": ["fundamente", "matten"],
                      "holz": ["fundamente", "matten"], "wpc": ["fundamente", "matten"]}),
        Q("za_fundament", "Fundament der Pfosten", "choice", affects="variant",
          options=[("punkt", "Punktfundamente"), ("streifen", "Streifenfundament")],
          default="punkt", adds={"streifen": ["za_streifenfundament"]}),
    ],
    "garten.pflaster": [
        Q("pf_belag", "Pflasterstein", "choice", affects="variant",
          options=[("beton", "Betonstein"), ("klinker", "Pflasterklinker"),
                   ("naturstein", "Naturstein (Granit)")],
          default="beton",
          material_uplift={"klinker": (0.90, 1.50), "naturstein": (2.40, 3.00)},
          material_uplift_ops={"klinker": ["pflastern"], "naturstein": ["pflastern"]},
          uplift={"naturstein": (0.30, 0.60)}, uplift_ops={"naturstein": ["pflastern"]}),
    ],
    "garten.rasen_neu": [
        Q("ra_oberboden", "Mutterboden liefern (ca. 20 cm)", "bool", affects="variant",
          default=False, adds={"True": ["ra_oberboden"]})],
    "garten.rollrasen": [
        Q("ra_oberboden", "Mutterboden liefern (ca. 20 cm)", "bool", affects="variant",
          default=False, adds={"True": ["ra_oberboden"]})],
    "garten.winterdienst": [
        Q("wd_abrechnung", "Abrechnung", "choice", affects="variant",
          options=[("saison", "Saisonpauschale"), ("pro_einsatz", "Je Einsatz"),
                   ("bereitschaft_plus_einsatz", "Monatliche Bereitschaft und je Einsatz")],
          default="saison",
          drops={"pro_einsatz": ["anfahrt", "raeumen", "streuen"],
                 "bereitschaft_plus_einsatz": ["anfahrt", "raeumen", "streuen"]},
          adds={"pro_einsatz": ["wd_einsatz"],
                "bereitschaft_plus_einsatz": ["wd_einsatz", "bereitschaft"]},
          note_if={"pro_einsatz": "winterdienst_je_einsatz",
                   "bereitschaft_plus_einsatz": "winterdienst_je_einsatz"})],
    "garten.vertikutieren": [
        Q("vk_geraet", "Vertikutierer", "choice", affects="variant",
          options=[("eigen", "Eigenes Gerät"), ("miete", "Gerät wird gemietet")],
          default="eigen", adds={"miete": ["vk_miete"]})],
}
_MORE_OPS = {
    "garten.zaun": [
        Op("za_streifen", "Sichtschutzstreifen einflechten", "lfm", (0.05, 0.07),
           material_per_unit=(4.5, 5.5), optional=True),
        # 40-80 €/lfm less the point foundations' own concrete (8-16 €/lfm),
        # which stays in the post line.
        Op("za_streifenfundament", "Streifenfundament, Mehrpreis zu Punktfundamenten", "lfm",
           (0.0, 0.0), kind="other", material_per_unit=(32, 64), optional=True),
        _fee("za_antrieb", "Torantrieb mit Montage", {"AT": [700, 2000], "DE": [700, 2000]}),
    ],
    "garten.pflaster": [],
    "garten.rasen_neu": [
        Op("ra_oberboden", "Mutterboden liefern, ca. 20 cm", "m2", (0.0, 0.0),
           kind="other", material_per_unit=(26, 40), optional=True)],
    "garten.rollrasen": [
        Op("ra_oberboden", "Mutterboden liefern, ca. 20 cm", "m2", (0.0, 0.0),
           kind="other", material_per_unit=(26, 40), optional=True)],
    "garten.winterdienst": [
        Op("wd_einsatz", "Räumen und Streuen, je Einsatz", "m2", (0.020, 0.035),
           material_per_unit=(0.20, 0.60), optional=True),
    ],
    "garten.vertikutieren": [
        _fee("vk_miete", "Vertikutierer, Miete ein Tag", {"AT": [30, 30], "DE": [30, 30]})],
}
_MORE_SOURCES = {
    "garten.zaun": [CI_ZAUN, AH_ANTRIEB, AH_TORE, DAIBAU_TOR],
    "garten.pflaster": [CI_WEG],
    "garten.rasen_neu": [DAIBAU_GARTNEREI],
    "garten.rollrasen": [DAIBAU_GARTNEREI],
    "garten.winterdienst": [MJ_WINTER],
    "garten.vertikutieren": [MJ_VERTIKUTIEREN],
}
# The gate: a swing gate with a drive, priced as the gate plus the drive.
_TOR_ANTRIEB = ("zweifluegelig_antrieb", "Tor zweiflügelig mit Antrieb")


def apply_existing(jobs) -> None:
    """The new answers on the existing garden jobs. After `pricing.apply`,
    which wrote the answer tables these sit beside; every one is off at the
    default answer."""
    by = {j.key: j for j in jobs}
    for key, qs in _MORE_ANSWERS.items():
        j = by[key]
        have_q = {q.key for q in j.guided_form}
        have_o = {o.key for o in j.operations}
        assert not have_q & {q.key for q in qs}, key
        assert not have_o & {o.key for o in _MORE_OPS[key]}, key
        j.guided_form = list(j.guided_form) + [replace(q) for q in qs]
        j.operations = list(j.operations) + [replace(o) for o in _MORE_OPS[key]]
        j.sources = list(j.sources) + _MORE_SOURCES[key]
    tor = next(q for q in by["garten.zaun"].guided_form if q.key == "tor")
    assert _TOR_ANTRIEB[0] not in {v for v, _ in tor.options}
    tor.options = list(tor.options) + [_TOR_ANTRIEB]
    tor.adds = {**tor.adds, _TOR_ANTRIEB[0]: ["tor_zweifluegelig", "za_antrieb"]}
    tor.note_if = {**tor.note_if, _TOR_ANTRIEB[0]: "tor_antrieb"}
    # The road-salt answer priced the one material line there was. With the
    # per-call line beside it, it is scoped to both spreading lines; at the
    # season default only `streuen` is on, so its price is the same.
    salz = next(q for q in by["garten.winterdienst"].guided_form if q.key == "streumittel")
    assert salz.material_uplift and not salz.material_uplift_ops
    salz.material_uplift_ops = {a: ["streuen", "wd_einsatz"] for a in salz.material_uplift}
    # audit: the pool's size moves every material line, its technique only
    # the basin (the shares are the old ones, carried by that line alone).
    pool = {q.key: q for q in by["garten.pool"].guided_form}
    q = pool["groesse"]
    q.material_uplift_ops = {a: ["becken", "bodenplatte", "hinterfuellung", "umgebung"]
                             for a in q.material_uplift}
    q = pool["technik"]
    q.material_uplift = {"basis": (-0.38, -0.22), "premium": (0.60, 1.20)}
    q.material_uplift_ops = {a: ["becken"] for a in q.material_uplift}

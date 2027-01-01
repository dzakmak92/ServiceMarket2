"""Wave E P14-data-service: Hausmeister, Haushaltsreinigung, Schädlinge,
Klavier, Einlagerung, Umzugshelfer and Teppichwäsche.

Findings service-01 to service-24 (catalogue review, service family) with the
critic's corrections: `reinigung.teppichwaesche` is the rug taken away and
washed; `reinigung.polster` stays the fitted carpet cleaned where it lies
(its label in `wide3.py` now says so). The changes to the existing Umzug and
Reinigung jobs are in `wide3.py` (blocks marked "Wave E P14-data-service").

Every figure below is from a page opened by this package's finding verifiers
(catalogue/cat-e search, 24.12.2026). The structured sources are in
`sources.py` (block "Wave E P14-data-service"); the figures are repeated here
only where a band or an hour is derived from them.

**How a band is set when the page does not say net or gross** (as in
`solar_gold.py`): the lower end reads the figure as gross (÷ 1.19 DE,
÷ 1.20 AT), the upper end as net, so either reading lies inside it.

**Austria.** Only the Wespennest, the Klavier and the Teppichwäsche have an
Austrian page with a price. Every other job here has no AT band and is not offered in Austria
(`estimator.jobs(country=...)`), whatever the Austrian demand: an AT band read
off a German page is what the catalogue rules forbid.

Hours are fitted so that the default answers land inside the bands at the
catalogue's own rates (reinigung AT 25-42 / DE 25-45, umzug AT 30-48 / DE
30-50). The jobs without a condition or access axis are listed in
`axes.FITTED_WITHOUT_HIDDEN_UPLIFT`: their hours are the fitted ones.

**Hidden.** Five jobs have no price on any page that was opened, so they ship
hidden, without a band and with a single "Besichtigung" line (0.5-1 h, the
visit that every one of them starts with): Sonderreinigung (Tatort, Messie),
Hartboden-Grundreinigung (WKO Tirol's Selbstkosten table gives hours, not a
market price), Taubenabwehr, Fettabscheider-Wartung and Feuerlöscher-Wartung.
A hidden job is not on the picker, has no lead form and has no band, so the
VortexUnit export carries no country for it and lists it as not offered.

Question keys carry a job prefix (hm_, hr_, wn_, kl_, el_, kh_, tw_, hb_) so
no generic entry in `pricing.py` can overwrite them.
"""
from schema import JobType as J, Operation as Op, Question as Q

G_REIN, G_UMZ = "Reinigung", "Umzug & Transport"


# ══ Hausmeisterservice, Pauschale je Wohneinheit (service-02) ═════════════
#
# clean-invoice.com "Kosten und Kalkulation Hausmeisterservice" (11.2.2026,
# DE): "6 WE 40-60", "20 WE 25-40", "ab 50 WE 20-30" EUR je Wohneinheit und
# Monat; "Pauschalvertrag WEG 25-60"; Stundensatz 30-50 EUR netto; regional
# ±20 %. VAT of the tiers not stated. Band DE 21-60 (the WEG range, low end
# ÷ 1.19) at the app-open 18 WE.
#
# The tiers fall with size because the walk-through is per house: a fixed
# share per month F plus a share per unit v fits all three. 6 WE: F/6 + v =
# 50; 20 WE: F/20 + v = 32.5, so F ≈ 150, v ≈ 25 EUR; 50 WE then gives 28,
# inside 20-30. At the cleaning rate (DE mid 35): F ≈ 4.3 h, v ≈ 0.7 h.
# Garden and winter service are their own jobs (cross-sell in links_gold.py),
# as clean-invoice prices them apart (Winterdienst 30-80 je Einsatz,
# Grünpflege 35-65 je h). No AT price.
HAUSMEISTER = J(
    key="hausmeister.pauschale_we", trade="reinigung", group=G_REIN,
    segment="Hausmeisterservice",
    label_de="Hausmeisterservice (Pauschale je Wohneinheit und Monat)",
    unit="Stk", setup_hours=(0.0, 0.0), typical_size=(6, 30), no_min_callout=True,
    market_band_at=None, market_band_de=(21, 60), confidence="medium",
    messy=False, note_keys=["hausmeister_umfang"],
    setup_label_de="",
    guided_form=[
        Q("hm_wohneinheiten", "Wohneinheiten", "number", unit="Stk", affects="qty",
          default=18, help_de="Wohnungen und Gewerbeeinheiten im Haus."),
        Q("hm_aussen", "Gartenpflege oder Winterdienst gewünscht", "bool",
          affects="variant", default=False,
          note_if={True: "hausmeister_module"}),
    ],
    operations=[
        Op("objekt", "Objektbegehungen und Kontrollgänge (je Monat)", "psch", (3.5, 5.0),
           qty_from="once"),
        Op("betreuung", "Betreuung je Wohneinheit (je Monat)", "Stk", (0.6, 0.85)),
    ])


# ══ Haushaltsreinigung regelmäßig (service-03) ═══════════════════════════
#
# trustlocal.de "Reinigungsfirma Kosten" (11.12.2026, DE): Unterhaltsreinigung
# 22-40 EUR je Stunde netto (Kleinunternehmer 20-32); regelmäßige
# Wohnungsreinigung 60-190 EUR pro Einsatz (VAT not stated), i.e. two to five
# hours at that rate. Band DE 22-40 per hour, as printed. ganz-wien.at gives
# Haushaltsreinigung "ab ca. 24 €/h" for Wien, a lower end only: no AT band.
# One hour of work per hour sold; no setup (the cleaner comes by public
# transport or on the way, and the market quotes the hour).
HAUSHALT = J(
    key="reinigung.haushalt_regelmaessig", trade="reinigung", group=G_REIN,
    segment="Reinigungsdienst", label_de="Haushaltsreinigung regelmäßig (je Stunde)",
    unit="h", setup_hours=(0.0, 0.0), typical_size=(2, 5), no_min_callout=True,
    market_band_at=None, market_band_de=(22, 40), confidence="medium",
    messy=False, note_keys=["haushalt_reinigungsmittel"],
    guided_form=[
        Q("hr_stunden", "Stunden je Termin", "number", unit="h", affects="qty",
          default=3.5),
        Q("hr_rhythmus", "Wie oft?", "choice", affects="variant",
          options=[("woechentlich", "Wöchentlich"),
                   ("vierzehntaegig", "Alle zwei Wochen")],
          default="woechentlich",
          note_if={"woechentlich": "haushalt_termine",
                   "vierzehntaegig": "haushalt_termine"}),
    ],
    operations=[
        Op("reinigung", "Haushaltsreinigung", "h", (1.0, 1.0)),
    ])


# ══ Wespennest entfernen (service-06) ════════════════════════════════════
#
# ADAC "Wann Kammerjäger für Wespennest" (06.2026, DE, VAT not stated):
# frei hängend 50-100, Rollladenkasten oder Fassade 100-180, unter
# Dachziegeln oder im Dachboden 150-250, mit Gerüst ab 250 EUR. Band DE
# 42-100 (frei hängend, the default). regionalsuche.at "Wespennest entfernen
# in Wien" (1.4.2025, AT): Mo-Sa 119 EUR ohne MwSt, So/Feiertag/nach 20 Uhr
# 145 EUR ohne MwSt; kleines Nest 80-120, großes 150-250 (VAT not stated);
# the page also names 195 and 100-150 elsewhere, so AT is declared low. Band
# AT 67-120 (kleines Nest; 119 netto inside). Service audit: one set of hours
# put Austria at 75 by day and 212 on a Sunday. The AT factor brings the day to
# about 110, and the evening and Sunday are the page's own 26 EUR (145 less
# 119) instead of the plumber's Notdienst. DE: clean-invoice's +50 to +100 %
# on the labour, 34-68 EUR. The scaffold case had no uplift and came out
# cheapest; it takes the roof's share (ADAC: "ab 250"). The location answers carry
# ADAC's ratio to the free-hanging nest (mid 75): Rollladen/Fassade 140
# (+0.6 to +1.1), Dach 200 (+1.3 to +2.0). The scaffold is quoted apart.
# Hornets: ADAC, relocation only "mit Genehmigung des zuständigen
# Umweltamts" (DE); for AT no page was read, so the AT note only says to ask.
WESPEN = J(
    key="schaedlinge.wespennest", trade="reinigung", group=G_REIN,
    segment="Schädlingsbekämpfung", label_de="Wespennest entfernen",
    unit="Stk", setup_hours=(0.45, 0.65), typical_size=(1, 1),
    market_band_at=(67, 120), market_band_de=(42, 100), band_basis="total",
    confidence="low", messy=False, hours_factor={"AT": 1.5},
    no_public_price={"wn_lage": ["geruest"], "wn_art": ["hornissen"]},
    # ADAC per place, VAT not stated (low end ÷ 1.19); "ab 250" is no range.
    band_by_answer={"wn_lage": {
        "rollladen": {"AT": None, "DE": (84.03, 180)}, "dach": {"AT": None, "DE": (126.05, 250)},
        "geruest": {"AT": None, "DE": None}},
        "wn_art": {"hornissen": {"AT": None, "DE": None}}},
    note_keys=["wespen_abstand"],
    guided_form=[
        Q("wn_lage", "Wo hängt das Nest?", "choice", affects="variant",
          options=[("frei", "Frei hängend, gut erreichbar"),
                   ("rollladen", "Im Rollladenkasten oder in der Fassade"),
                   ("dach", "Unter Dachziegeln oder im Dachboden"),
                   ("geruest", "Nur mit Gerüst oder Hubsteiger erreichbar")],
          default="frei",
          uplift={"rollladen": (0.6, 1.1), "dach": (1.3, 2.0), "geruest": (1.3, 2.0)},
          note_if={"geruest": "wespen_geruest"}),
        Q("wn_art", "Wespen oder Hornissen?", "choice", affects="variant",
          options=[("wespen", "Wespen"), ("hornissen", "Hornissen"),
                   ("unbekannt", "Weiß ich nicht")],
          default="wespen", note_if={"hornissen": "hornissen_genehmigung"},
          drops={"hornissen": ["entfernen"]}, adds={"hornissen": ["hornissen"]}),
        Q("wn_termin", "Wann soll jemand kommen?", "choice", affects="variant",
          options=[("werktag", "Montag bis Samstag bis 20 Uhr"),
                   ("sonntag", "Sonn- oder Feiertag oder nach 20 Uhr")],
          default="werktag", adds={"sonntag": ["zuschlag"]}),
    ],
    operations=[
        # One set of hours for both countries (no per-country factor): the
        # default lands inside both bands, AT about 74, DE about 80 net.
        Op("entfernen", "Nest entfernen oder behandeln", "Stk", (1.0, 1.8),
           material_per_unit=(5, 15)),
        # Moving a hornets' nest needs a permit: the visit is all that can be
        # quoted before.
        Op("hornissen", "Hornissennest begutachten und Umsiedlung planen", "Stk", (0.7, 1.2),
           optional=True),
        Op("zuschlag", "Zuschlag für Sonntag, Feiertag oder Abend", "psch", (0.0, 0.0),
           kind="other", optional=True, qty_from="once",
           fee_net={"AT": [26, 26], "DE": [34, 68]}),
    ])


# ══ Klaviertransport (service-09) ════════════════════════════════════════
#
# meister-job.de "Was kostet Klavier transportieren" (2.9.2026, DE, VAT not
# stated): Pianino ebenerdig innerstädtisch 120-180, Stutzflügel 280-450,
# Konzertflügel 400-700 EUR; Etagenzuschlag 25-100 EUR je Etage; Stimmen
# 80-120; Höherversicherung 50-150 (Wert über etwa 2.000 EUR); Beiladung
# auf Fernstrecken ab etwa 420 (Klavier) bzw. 480 EUR (Flügel). Band DE
# 101-180 (Pianino). herold.at (31.5.2022, AT): Klavier 120 EUR Erdgeschoss
# zu Erdgeschoss, +25 EUR je Stockwerk; band AT 100-120, the date shown.
# Montage audit: the grands are lines of their own. Their uplift was clamped
# at MAX_UPLIFT and the Austrian price came out at the German level: 410 EUR
# for a Konzertflügel against herold's 150 for a Flügel and 180 for a
# Stutzflügel (2022; 120-200 on the 2025 page). DE: 280-450 and 400-700 less
# the set-up, at 40 EUR: 5.3-10.7 and 7.8-16.9 h. AT: x 0.42 on the grand
# and floor lines, so the Stutzflügel comes to about 150 and a floor to 25
# (herold: +25 EUR je Stockwerk, 35-40 for a grand). The Pianino and the
# set-up keep their own hours (`sourced_hours`, `setup_sourced`).
# Floors DE: 25-100 EUR at 40 is 0.6-2.5 h a floor.
# Fernstrecke: the Beiladung is quoted apart (note), not priced here.
KLAVIER = J(
    key="umzug.klavier", trade="umzug", group=G_UMZ, segment="Umzugsunternehmen",
    hours_factor={"AT": 0.42}, setup_sourced=True,
    label_de="Klaviertransport", unit="Stk", setup_hours=(0.45, 0.7),
    typical_size=(1, 1), market_band_at=(100, 120), market_band_de=(101, 180),
    band_basis="total", confidence="medium", messy=False,
    note_keys=["klavier_fernstrecke"],
    guided_form=[
        Q("kl_art", "Instrument", "choice", affects="variant",
          options=[("pianino", "Klavier (Pianino)"), ("stutzfluegel", "Stutzflügel"),
                   ("konzertfluegel", "Konzertflügel")],
          default="pianino",
          adds={"stutzfluegel": ["stutzfluegel", "etage_fluegel"],
                "konzertfluegel": ["konzertfluegel", "etage_fluegel"]},
          drops={"stutzfluegel": ["transport", "etage"],
                 "konzertfluegel": ["transport", "etage"]},
          note_if={"konzertfluegel": "fluegel_gewicht"}),
        Q("kl_etagen", "Stockwerke ohne Lift (beide Adressen zusammen)", "number",
          unit="Stk", affects="variant", default=0),
        Q("kl_stimmen", "Nach dem Transport stimmen", "bool", affects="variant",
          default=False, adds={True: ["stimmen"]},
          note_if={True: "stimmen_angebot"}),
        Q("kl_versicherung", "Höherversicherung (Instrument über etwa 2.000 €)",
          "bool", affects="variant", default=False, adds={True: ["versicherung"]},
          note_if={True: "versicherung_angebot"}),
    ],
    band_by_answer={"kl_art": {
        "stutzfluegel": {"AT": (125, 200), "DE": (235, 450)},
        "konzertfluegel": {"AT": None, "DE": (336, 700)}}},
    operations=[
        # Sized so that the Pianino lands in the narrow AT band (herold) and
        # low in the DE one, with one set of hours (no per-country factor).
        Op("transport", "Klavier tragen, sichern und transportieren", "Stk", (1.85, 2.7),
           sourced_hours=True),
        Op("stutzfluegel", "Stutzflügel zerlegen, sichern und transportieren", "Stk",
           (5.3, 10.7), optional=True),
        Op("konzertfluegel", "Konzertflügel zerlegen, sichern und transportieren", "Stk",
           (7.8, 16.9), optional=True),
        Op("etage", "Tragen je Stockwerk ohne Lift", "Stk", (0.6, 2.5),
           qty_from="kl_etagen"),
        Op("etage_fluegel", "Flügel tragen je Stockwerk ohne Lift", "Stk", (1.6, 2.6),
           qty_from="kl_etagen", optional=True),
        # No AT price for either: no line in AT.
        Op("stimmen", "Klavier stimmen", "psch", (0.0, 0.0), kind="material",
           optional=True, fee_net={"DE": [67, 120]}),
        Op("versicherung", "Höherversicherung", "psch", (0.0, 0.0), kind="material",
           optional=True, fee_net={"DE": [42, 150]}),
    ])


# ══ Möbeleinlagerung (service-10) ════════════════════════════════════════
#
# hausjournal.net "Möbel einlagern Kosten" (22.3.2023, DE, VAT not stated):
# 20-50 EUR je m² Lagerfläche und Monat (Self Storage 10-60); Lagerfläche
# etwa 20 % der Wohnfläche. trustlocal.de: Einlagerung 30-50 EUR je m³ und
# Monat. Band DE 16.80-50 per m² and month. The rent is the line (a material
# line: nobody works by the month); Ein- und Auslagerung are a move of their
# own and quoted apart. Declared low: one dated page per unit.
EINLAGERUNG = J(
    key="umzug.einlagerung", trade="umzug", group=G_UMZ, segment="Umzugsunternehmen",
    label_de="Möbeleinlagerung (je m² Lagerfläche und Monat)", unit="m2",
    setup_hours=(0.0, 0.0), typical_size=(5, 20),
    market_band_at=None, market_band_de=(16.8, 50), confidence="low", messy=False,
    note_keys=["einlagerung_transport"],
    guided_form=[
        Q("el_wohnflaeche", "Wohnfläche der Wohnung", "number", unit="m2",
          affects="variant", default=0,
          derive={"qty_from_area": {"*": 0.2}},
          help_de="Ohne Angabe der Lagerfläche wird sie mit 20 % der Wohnfläche geschätzt."),
    ],
    operations=[
        Op("lagerung", "Lagerfläche (je Monat)", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(17, 50)),
    ])


# ══ Umzugshelfer (service-11 structure; the DE price level is P05's) ══════
#
# meister-job.de Umzug (2.9.2026, DE, VAT not stated): Möbelpacker 25-45 EUR
# je Stunde und Person; drei Personen mit 7,5-t-Lkw 90-180 EUR je Stunde;
# Privathelfer 13-20 EUR. Band DE 21-45 per helper hour. One hour of work per
# hour sold. The van is not priced (no page splits it from the crew).
HELFER = J(
    key="umzug.helfer_kleintransport", trade="umzug", group=G_UMZ,
    segment="Umzugsunternehmen", label_de="Umzugshelfer (je Helferstunde)",
    unit="h", setup_hours=(0.0, 0.0), typical_size=(4, 16),
    market_band_at=None, market_band_de=(21, 45), confidence="medium", messy=False,
    note_keys=["helfer_anfahrt"],
    guided_form=[
        Q("kh_stunden", "Helferstunden", "number", unit="h", affects="qty", default=10,
          help_de="Helfer mal Stunden: zwei Helfer für fünf Stunden sind zehn Helferstunden."),
        Q("kh_fahrzeug", "Fahrzeug", "choice", affects="variant",
          options=[("ohne", "Kein Fahrzeug nötig"),
                   ("transporter", "Mit Kleintransporter")],
          default="ohne", note_if={"transporter": "helfer_transporter"}),
    ],
    operations=[
        Op("helfen", "Tragen, Laden und Packen", "h", (1.0, 1.0)),
    ])


# ══ Teppichwäsche (critic: the rug taken away and washed) ═════════════════
#
# hausjournal.net "Teppichreinigung Kosten" (16.3.2023, DE, VAT not stated):
# Maschinenwäsche 15-20, Handwäsche 20-35, Seide oder Viskose 35-55 EUR je
# m²; Spannen oder Latexieren +20-30; the 3 x 4.5 m Orientteppich example
# 471.15 EUR (34.90 je m²) with Transport 0. Band DE 12.60-20 (Maschinenwäsche,
# the default). The other kinds carry the page's ratio to it (mid 17.50):
# Handwäsche 27.50, Seide/Viskose 45; on the labour share (pick-up is not
# scaled) +0.4 to +0.9 and +1.4 to +2.2.
# AT: herold.at "Teppichreinigung Wien" (updated 12.2.2019, list "inkl.
# Mwst"): Maschinenteppiche 8-13, Woll- und Hochflor 12-18 EUR/m² -> band
# AT 6.67-15 net. Service audit: the page has Orientteppich 14-18 and Seide
# 17-30 EUR gross; the AT factor brings all three kinds into its ranges. It
# dates from 2019, so the job is declared low. Pick-up and return are the
# setup line.
TEPPICH = J(
    key="reinigung.teppichwaesche", trade="reinigung", group=G_REIN,
    segment="Reinigungsdienst", label_de="Teppichwäsche (Abholung und Wäsche)",
    unit="m2", setup_hours=(0.3, 0.5), typical_size=(3, 12),
    market_band_at=(6.67, 15.0), market_band_de=(12.6, 20), confidence="low",
    hours_factor={"AT": 0.65}, setup_sourced=True,
    # Per kind, from the same two pages (gross ÷ 1.2; DE not stated, low end ÷ 1.19).
    band_by_answer={"tw_art": {"hand": {"AT": (11.67, 15), "DE": (16.81, 35)},
                               "seide": {"AT": (14.17, 25), "DE": (29.41, 55)}}},
    band_vat={"AT": "net"},  # herold's gross list ÷ 1.20
    messy=False, setup_label_de="Abholung und Rücklieferung",
    note_keys=["teppich_trocknung"],
    guided_form=[
        Q("tw_flaeche", "Teppichfläche", "number", unit="m2", affects="qty",
          default=7.5, help_de="Länge mal Breite; mehrere Teppiche zusammenzählen."),
        Q("tw_art", "Teppich", "choice", affects="variant",
          options=[("maschine", "Maschinell waschbar (Kurzflor, Synthetik, Wolle)"),
                   ("hand", "Handwäsche (Orient- oder Knüpfteppich)"),
                   ("seide", "Seide oder Viskose")],
          default="maschine",
          uplift={"hand": (0.4, 0.9), "seide": (1.4, 2.2)}),
    ],
    operations=[
        Op("waesche", "Teppich waschen und trocknen", "m2", (0.24, 0.36),
           material_per_unit=(0.5, 1.0)),
    ])


# ══ Hidden: no price on any opened page ══════════════════════════════════
def _hidden(key, trade, label, segment, group, note):
    return J(key=key, trade=trade, group=group, segment=segment, label_de=label,
             unit="Stk", setup_hours=(0.0, 0.0), typical_size=(1, 1),
             market_band_at=None, market_band_de=None, band_basis="total",
             confidence="low", messy=False, hidden=True, note_keys=[note],
             operations=[Op("besichtigung", "Besichtigung und Befund", "Stk", (0.5, 1.0))])


SONDER = _hidden("reinigung.sonderreinigung", "reinigung",
                 "Sonderreinigung (Tatort, Leichenfund, Messie)", "Reinigungsdienst",
                 G_REIN, "nach_besichtigung")
TAUBEN = _hidden("schaedlinge.taubenabwehr", "reinigung", "Taubenabwehr montieren",
                 "Schädlingsbekämpfung", G_REIN, "nach_besichtigung")
FETT = _hidden("gastro.fettabscheider_wartung", "sanitaer", "Fettabscheider warten",
               "Sanitär- / Klempner", "Sanitär", "nach_besichtigung")
LOESCHER = _hidden("brandschutz.feuerloescher_wartung", "montage",
                   "Feuerlöscher warten (Prüfung)", "Montage", "Montage",
                   "nach_besichtigung")

# WKO Tirol "Sonderreinigungsarbeiten: Quadratmeterleistung und Kosten"
# (2026, AT, Selbstkosten netto; Lohngruppe 2 EUR 13.30 + 92.2 % LNK, without
# Rüstzeit, Trocknung, Fahrt and Gewinn): PVC nass mit Einpflege 18 m²/h,
# Linoleum 12, Stein nass mit Einpflege 12, Fliesen nass 45, Parkett nachölen
# 35 m²/h. Hours per m² are those rates (PVC 0.056 h); the other floors carry
# the ratio (Linoleum and Stein 18/12 = +0.5, Fliesen 18/45 = -0.6, Parkett
# 18/35 = -0.49). The table is a cost calculation, not a market price, so the
# job shows no band. Service audit: offered all the same, with the page's cost
# of the cleaner and the floor polish (PVC 0.87, Linoleum and Stein 1.28,
# Fliesen 0.41, Parkett 1.61 EUR/m²).
HARTBODEN = J(
    key="reinigung.hartboden_grund", trade="reinigung", group=G_REIN,
    segment="Reinigungsdienst", label_de="Grundreinigung Hartboden mit Einpflege",
    unit="m2", setup_hours=(0.4, 0.8), typical_size=(20, 200),
    market_band_at=None, market_band_de=None, confidence="low", messy=False,
    offer_without_band=["AT", "DE"], note_keys=[],
    guided_form=[
        Q("hb_flaeche", "Bodenfläche", "number", unit="m2", affects="qty", default=110),
        Q("hb_belag", "Bodenbelag", "choice", affects="variant",
          options=[("pvc", "PVC oder Vinyl"), ("linoleum", "Linoleum"),
                   ("stein", "Naturstein"), ("fliesen", "Fliesen"),
                   ("parkett", "Parkett (nachölen)")],
          default="pvc",
          uplift={"linoleum": (0.5, 0.5), "stein": (0.5, 0.5),
                  "fliesen": (-0.6, -0.6), "parkett": (-0.49, -0.49)},
          material_uplift={"linoleum": (0.47, 0.47), "stein": (0.47, 0.47),
                           "fliesen": (-0.53, -0.53), "parkett": (0.85, 0.85)}),
        Q("hb_raeumen", "Möbel", "choice", affects="variant",
          options=[("leer", "Räume sind leer"), ("moebel", "Möbel werden gerückt")],
          default="leer", uplift={"moebel": (0.25, 0.50)}),
    ],
    operations=[
        Op("grundreinigung", "Grundreinigen und einpflegen", "m2", (0.056, 0.056),
           material_per_unit=(0.87, 0.87)),
    ])


NEW_JOBS = [HAUSMEISTER, HAUSHALT, WESPEN, KLAVIER, EINLAGERUNG, HELFER, TEPPICH,
            SONDER, TAUBEN, FETT, LOESCHER, HARTBODEN]

"""Elektrik, catalogue Wave E P10-data-elektrik.

New Elektrik jobs from the measured search demand (DEMAND.md, searches a
month DE / AT: Infrarotheizung 90,500 / 8,100, Alarmanlage 8,100 / 1,000,
Videoüberwachung 6,600 / 720, Blitzschutz 4,400 / 880, SAT-Anlage 2,900 /
320) and from the findings of the package (elektrik-02 ... -21,
dach_fassade-15, handwerker_klein-10/-11, market_at-08/-15). The figures are
from pages opened by the finding's verifier or by this package on
24.12.2026; each job's sources, with the figure as the page gives it, are in
`sources.py` (block "Wave E P10-data-elektrik").

Rule kept from Wave C: where no page gives the hours of a line, the line
reuses a coefficient the catalogue already carries for the same work (named
beside it), and the job's total is checked against the sourced band at the
size the app opens on (harness `bands_hold`). Where no page gives a band for
a country, the job has none there and is not offered there; where a band is
derived rather than read off a page, the comment beside it says how and the
job's confidence is "low".

`apply(jobs)` adds the questions and positions this package gives to jobs
that live in other files (`newbuild.py`: Zählerschrank; `extra_forms.py`:
the Herdanschluss answers). It runs after the extra forms and before
`pricing.apply`, so the answers carry their prices inline; every new
question key is job-prefixed and matches no shared `pricing.PRICING` key.
"""
from schema import JobType as J, Operation as Op, Question as Q

G, S = "Elektrik", "Elektriker"


# ── elektrik-02: Festanschluss mit eigener Zuleitung ─────────────────────
# Ten jobs in other trades print that the electrical connection is
# "bauseits" or "nicht enthalten" (klima_elektro_bauseits,
# stromanschluss_bauseits, elektro_festanschluss, elektro_anschluss). This
# job prices that connection, from coefficients the catalogue already has:
# Absicherung as `wallbox.absicherung`, FI as `aussensteckdose.fi`, the run
# per lfm as `leitung_verlegen` (Schlitz, Verlegen, Verschließen, Kabel NYM,
# Kanal), the wall penetration as `aussensteckdose.durchfuehrung` and the
# connection as `herdanschluss.anschluss`. No page prices it as one job, so
# it has no market band in either country: offered without one, and also
# reached from the notes that point at it (links_gold.NOTE_TARGETS).
GERAETE_ZULEITUNG = J(
    key="elektrik.geraete_zuleitung", trade="elektrik", group=G, segment=S,
    messy=False, label_de="Festanschluss mit eigener Zuleitung und Absicherung", unit="Stk",
    setup_hours=(0.4, 0.8), typical_size=(1, 1),
    market_band_at=None, market_band_de=None, band_basis="total", confidence="low",
    offer_without_band=["AT", "DE"],
    note_keys=["e_befund", "abschaltung", "gz_herstellerangabe"],
    guided_form=[
        Q("gz_laenge", "Leitungslänge vom Verteiler", "number", unit="lfm", default=10,
          affects="variant"),
        Q("gz_verlegung", "Verlegung", "choice", affects="variant",
          options=[("unterputz", "Unterputz, Schlitz fräsen"),
                   ("aufputz", "Aufputz oder im Kabelkanal")],
          default="unterputz",
          drops={"aufputz": ["schlitz", "verschliessen"]}, adds={"aufputz": ["kanal"]}),
        Q("gz_fi", "FI-Schutzschalter 30 mA vorhanden?", "bool", affects="variant",
          default=True, adds={False: ["fi"]}),
        Q("gz_durchbruch", "Wanddurchführung nach außen nötig?", "bool", affects="variant",
          default=False, adds={True: ["durchfuehrung"]}, note_if={True: "mauerdurchbruch"}),
    ],
    operations=[
        Op("absicherung", "Absicherung (LS) im Verteiler", "Stk", (0.5, 1.0),
           material_per_unit=(30, 80)),
        Op("fi", "FI-Schutzschalter 30 mA ergänzen", "Stk", (0.5, 0.5),
           material_per_unit=(40, 60), qty_from="once", optional=True),
        Op("schlitz", "Schlitz fräsen", "lfm", (0.06, 0.11),
           debris_kg_per_unit=(3, 8), qty_from="each:gz_laenge"),
        Op("verlegen", "Leitung verlegen", "lfm", (0.035, 0.065), qty_from="each:gz_laenge"),
        Op("verschliessen", "Schlitz verschließen", "lfm", (0.05, 0.09),
           material_per_unit=(1.20, 2.50), qty_from="each:gz_laenge"),
        Op("kabel", "Kabel NYM", "lfm", (0.0, 0.0), kind="material",
           material_per_unit=(1.80, 3.50), waste_factor=0.08, qty_from="each:gz_laenge"),
        Op("kanal", "Kabelkanal bzw. Leerrohr", "lfm", (0.0, 0.0), kind="material",
           material_per_unit=(1.50, 4.00), optional=True, qty_from="each:gz_laenge"),
        Op("durchfuehrung", "Wanddurchführung herstellen", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(3, 10), optional=True),
        Op("anschluss", "Gerät anschließen und prüfen", "Stk", (0.6, 1.2),
           material_per_unit=(12, 35)),
    ],
)


# ── elektrik-07: Einzelnen Raum neu verkabeln ────────────────────────────
# elektroklar.at (2026, inkl. 20 % USt): "Einzelner Raum neu verkabeln 690
# bis 1.490 €" = 575-1,242 net, the AT band. No DE page prices one room, so
# DE takes the AT band (stated, not sourced) and the job's confidence is low.
# Lines from the catalogue's own coefficients: the run as
# `leitung_verlegen` (20 lfm and 5 boxes opening), the boxes as `steckdose` (Dose +
# Anschluss 0.32-0.56 h, 12-35 EUR), the circuit as `verteiler_klein.montage`,
# the Rückbau as `wohnung_neuinstallation.rueckbau` per m².
RAUM_NEU_VERKABELN = J(
    key="elektrik.raum_neu_verkabeln", trade="elektrik", group=G, segment=S,
    label_de="Einzelnen Raum neu verkabeln", unit="Stk",
    setup_hours=(0.6, 1.0), typical_size=(1, 1),
    market_band_at=(575, 1242), market_band_de=(575, 1242), band_basis="total",
    confidence="low", note_keys=["staub", "abschaltung"],
    guided_form=[
        Q("rn_laenge", "Leitungslänge je Raum", "number", unit="lfm", default=20,
          affects="variant", help_de="Alle neuen Leitungen eines Raums zusammen."),
        Q("rn_dosen", "Steckdosen, Schalter und Auslässe je Raum", "number", unit="Stk", default=5,
          affects="variant"),
        Q("rn_rueckbau", "Alte Leitungen zurückbauen?", "bool", affects="variant",
          default=False, adds={True: ["rueckbau"]}),
        Q("rn_flaeche", "Fläche je Raum", "number", unit="m2", default=15, affects="variant",
          help_de="Nur für den Rückbau der alten Leitungen."),
    ],
    operations=[
        Op("rueckbau", "Altinstallation stilllegen und zurückbauen", "m2", (0.08, 0.15),
           optional=True, qty_from="each:rn_flaeche"),
        Op("schlitz", "Schlitz fräsen", "lfm", (0.06, 0.11),
           debris_kg_per_unit=(3, 8), qty_from="each:rn_laenge"),
        Op("verlegen", "Leitung verlegen", "lfm", (0.035, 0.065), qty_from="each:rn_laenge"),
        Op("verschliessen", "Schlitz verschließen", "lfm", (0.05, 0.09),
           material_per_unit=(1.20, 2.50), qty_from="each:rn_laenge"),
        Op("kabel", "Kabel NYM", "lfm", (0.0, 0.0), kind="material",
           material_per_unit=(1.80, 3.50), waste_factor=0.08, qty_from="each:rn_laenge"),
        Op("dosen", "Dosen setzen, verdrahten und anschließen", "Stk", (0.32, 0.56),
           material_per_unit=(12, 35), qty_from="each:rn_dosen"),
        Op("stromkreis", "Leitungsschutzschalter setzen und verdrahten", "Stk", (0.3, 0.5),
           material_per_unit=(8, 25)),
        Op("pruefung", "Messung und Prüfprotokoll", "Stk", (0.4, 0.7)),
    ],
)


# ── elektrik-09 / dach_fassade-15: Blitzschutz ──────────────────────────
# meister-job.de "Blitzableiter" (Stand 02.09.2026, VAT not stated; the
# worked example is gross): Neubau 2,000-3,000, Nachrüstung Bestand
# 4,200-5,700 = äußerer Blitzschutz (Fangeinrichtung und Ableitung)
# 2,000-2,500 + Erdungsanlage 1,200-1,700 + innerer Blitzschutz 600-1,600
# (Typ 2 199-409, Typ 3 40-109 je Steckdose). infina.at (18.08.2026, VAT not
# stated): Nachrüstung in Österreich "meist zwischen 3.000 und 6.000 Euro".
# No page splits a component into hours and material: each line is set so
# that it lands inside its own meister-job range at the catalogue's mid
# rate, which is what the harness checks the total against. Bands: DE the
# Nachrüstung range (default) and the Neubau range per answer; AT infina's
# range, with no AT figure for a Neubau. Confidence low (one page per
# country, VAT unknown).
BLITZSCHUTZ = J(
    key="elektrik.blitzschutz", trade="elektrik", group=G, segment=S, messy=False,
    label_de="Blitzschutzanlage errichten (Einfamilienhaus)", unit="Stk",
    setup_hours=(1.0, 1.5), typical_size=(1, 1),
    market_band_at=(3000, 6000), market_band_de=(4200, 5700), band_basis="total",
    band_by_answer={"bs_anlass": {"neubau": {"AT": None, "DE": (2000, 3000)}}},
    confidence="low",
    note_keys=["hoehenarbeit_sicherung", "bs_vorschrift"],
    guided_form=[
        Q("bs_anlass", "Anlass", "choice", affects="variant",
          options=[("nachruestung", "Nachrüstung am bestehenden Haus"),
                   ("neubau", "Neubau, Fundamenterder vorhanden")],
          default="nachruestung",
          drops={"neubau": ["erdung"]}, note_if={"neubau": "bs_fundamenterder"}),
        Q("bs_innen", "Innerer Blitzschutz (Überspannungsschutz)", "choice",
          affects="variant",
          options=[("ja", "Ja, mit Überspannungsschutz im Verteiler"),
                   ("vorhanden", "Überspannungsschutz Typ 1 schon vorhanden")],
          default="ja", drops={"vorhanden": ["innen"]}),
    ],
    operations=[
        Op("fangeinrichtung", "Fangeinrichtung und Ableitungen montieren", "Stk",
           (12.5, 15.0), material_per_unit=(550, 850)),
        Op("erdung", "Erdungsanlage (Tiefen- oder Ringerder) herstellen", "Stk",
           (9.0, 11.0), material_per_unit=(400, 600)),
        Op("innen", "Innerer Blitzschutz: Überspannungsschutz und Potentialausgleich",
           "Stk", (2.5, 4.0), material_per_unit=(199, 409)),
        Op("pruefung", "Messung, Prüfbericht und Übergabe", "Stk", (0.8, 1.2)),
    ],
)

# The repeat inspection. VDE "Blitzschutz" (Stand 28.01.2021): Prüfung EFH
# 100-250 EUR; Schutzklasse III "detaillierte Prüfung" every 4 years,
# Sichtprüfung every 2 years. The prices are six years old, so the band is
# kept and the confidence is low. DE only: no Austrian page with a figure.
# Hours: Sichtprüfung and Messung of a house, each 0.4-0.8 h as the
# catalogue's E-Befund Sichtprüfung (0.4-0.8 h); Bericht 0.2-0.4 h.
BLITZSCHUTZ_PRUEFUNG = J(
    key="elektrik.blitzschutz_pruefung", trade="elektrik", group=G, segment=S,
    messy=False, label_de="Blitzschutzanlage prüfen (Wiederholungsprüfung)", unit="Stk",
    setup_hours=(0.3, 0.5), typical_size=(1, 1),
    market_band_at=None, market_band_de=(100, 250), band_basis="total",
    confidence="low", note_keys=["befund_maengel_extra"],
    guided_form=[
        Q("bp_art", "Prüfung", "choice", affects="variant",
          options=[("detailliert", "Detaillierte Prüfung mit Messung"),
                   ("sicht", "Nur Sichtprüfung")],
          default="detailliert", drops={"sicht": ["messung"]}),
    ],
    operations=[
        Op("sichtpruefung", "Sichtprüfung der Fang-, Ableit- und Erdungsanlage", "Stk",
           (0.4, 0.8)),
        Op("messung", "Messung der Erdungs- und Übergangswiderstände", "Stk", (0.4, 0.8)),
        Op("bericht", "Prüfbericht", "Stk", (0.2, 0.4)),
    ],
)


# ── elektrik-10 / market_at-15: Videoüberwachung und Alarmanlage ─────────
# trustlocal.de "Sicherheitstechnik Kosten" (aktualisiert 23.11.2026, VAT not
# stated): "Videoüberwachung kostet meist zwischen 150 € und 500 € pro
# Kamera inklusive Installation" (Innen 150-300, Außen 250-500, IP 200-400);
# alboush-elektro.de: Überwachungskamera Installation ab 609. The verifier's
# DE band per camera: 150-600, VAT unknown. AT: daibau.at (2026, VAT not
# stated): Überwachungskamera 550-750 €/Stk, IP-Kamera 80-120 (device). The
# default camera of this job is the IP-Kamera, which daibau's 550-750 does
# not describe, so the AT band runs from the DE low end (stated, not
# sourced) to daibau's top. Lines: the camera from daibau's IP-Kamera price,
# the run per lfm as `datendose.leitung` (0.02-0.04 h, 1.2-2.5 EUR/lfm), the
# wall penetration as `aussensteckdose.durchfuehrung`.
VIDEOUEBERWACHUNG = J(
    key="elektrik.videoueberwachung", trade="elektrik", group=G, segment=S, messy=False,
    label_de="Überwachungskameras montieren und einrichten", unit="Stk",
    setup_hours=(0.5, 0.9), typical_size=(1, 6),
    market_band_at=(150, 750), market_band_de=(150, 600), band_basis="per_unit",
    confidence="low", note_keys=["video_erfassungsbereich", "video_rekorder_extra"],
    guided_form=[
        Q("anzahl", "Anzahl Kameras", "number", unit="Stk", default=2, affects="qty"),
        Q("vu_ort", "Montageort", "choice", affects="variant",
          options=[("aussen", "Außen an der Fassade"), ("innen", "Innen")],
          # Elektrik audit: outside, every camera's cable goes through a wall.
          default="aussen", drops={"innen": ["durchfuehrung"]},
          # trustlocal: Innen 150-300 against Außen 250-500 per camera; the
          # mounting line takes the difference of the ends' mids (-40 %).
          uplift={"innen": (-0.45, -0.35)}, uplift_ops={"innen": ["montage"]}),
        Q("vu_laenge", "Leitungslänge je Kamera", "number", unit="lfm", default=12,
          affects="variant", help_de="PoE-Netzwerkleitung vom Rekorder oder Switch."),
        Q("vu_wlan", "Kamera per WLAN statt Leitung?", "bool", affects="variant",
          default=False, drops={True: ["leitung"]}),
        Q("vu_liefern", "Kameras mitliefern?", "bool", affects="variant", default=True,
          drops={False: ["kamera"]}, note_if={False: "geraet_bauseits"}),
    ],
    operations=[
        Op("montage", "Kamera montieren und ausrichten", "Stk", (0.8, 1.4)),
        Op("durchfuehrung", "Wanddurchführung herstellen", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(3, 10)),
        Op("leitung", "Netzwerkleitung verlegen", "lfm", (0.02, 0.04),
           material_per_unit=(1.2, 2.5), qty_from="each:vu_laenge"),
        Op("kamera", "IP-Kamera liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(80, 120)),
        Op("einrichtung", "Rekorder bzw. App einrichten und einweisen", "Stk", (0.5, 1.0),
           qty_from="once"),
    ],
)

# daibau.at Alarmanlagen (2026, VAT not stated): "verkabelt" incl. Planung,
# Dokumentation, Anfahrt, Montage, Einschulung 2,500-5,000 €/Stk; Set
# (Hauptgerät, Sensoren, Kamera) 1,500-5,000; Bewegungsmelder außen 15-80,
# Innensirene 40-100, Tür-/Fensterkontakt 20-300 €/Stk. trustlocal (above):
# "Alarmanlage mit 8 Meldern (600 €)" complete; installation Funk 200-500,
# Kabel 400-800. alboush: Installation ab 1,750. AT band: daibau 1,500-5,000.
# DE band: trustlocal's complete 600 to daibau's 5,000 (the DE pages give no
# top; stated). Melder and Sirene from daibau's unit prices; the Zentrale
# with Bedienteil has no line price on any page and is set so that the
# opening system (Funk, 6 Melder) lands in daibau's set range (stated). The
# wired system adds the run per Melder: 10 m at `datendose.leitung`
# coefficients (0.2-0.4 h, 12-25 EUR) plus 0.2-0.4 h for the box — what the
# trustlocal installation ranges add for Kabel over Funk at 8 Melder
# (+200-300 EUR).
ALARMANLAGE = J(
    key="elektrik.alarmanlage", trade="elektrik", group=G, segment=S, messy=False,
    label_de="Alarmanlage installieren", unit="Stk",
    setup_hours=(0.6, 1.0), typical_size=(1, 1),
    market_band_at=(1500, 5000), market_band_de=(600, 5000), band_basis="total",
    confidence="low", note_keys=["alarm_aufschaltung"],
    guided_form=[
        Q("al_system", "System", "choice", affects="variant",
          options=[("funk", "Funk"), ("kabel", "Verkabelt")],
          default="funk", adds={"kabel": ["verkabelung"]}),
        Q("al_melder", "Melder und Kontakte", "number", unit="Stk", default=6,
          affects="variant", help_de="Bewegungsmelder sowie Tür- und Fensterkontakte."),
        Q("al_aussensirene", "Außensirene?", "bool", affects="variant", default=False,
          adds={True: ["aussensirene"]}),
    ],
    operations=[
        Op("zentrale", "Zentrale mit Bedienteil montieren und programmieren", "Stk",
           (2.0, 3.5), material_per_unit=(500, 1200)),
        Op("melder", "Melder bzw. Kontakt setzen und einlernen", "Stk", (0.3, 0.5),
           material_per_unit=(20, 80), qty_from="al_melder"),
        Op("verkabelung", "Melderleitung verlegen und auflegen", "Stk", (0.4, 0.8),
           material_per_unit=(12, 25), qty_from="al_melder", optional=True),
        Op("sirene", "Innensirene setzen", "Stk", (0.3, 0.6), material_per_unit=(40, 100)),
        Op("aussensirene", "Außensirene mit Blitzleuchte setzen", "Stk", (0.8, 1.5),
           material_per_unit=(40, 100), optional=True),
        Op("einweisung", "Funktionstest und Einweisung", "Stk", (0.5, 1.0)),
    ],
)


# ── elektrik-11: SAT-Anlage ─────────────────────────────────────────────
# meister-job.de "Satellitenschüssel montieren" (Stand 02.09.2026, net): a
# roof installation for four TVs is Schüssel 80 cm incl. Quad-LNB 80,
# Dachsparrenhalter 100, Koax 50 m 30, Erdung 40 (material 250), Arbeit 4 h
# x 85 = 340, Anfahrt 40: 630 net. Multischalter 39-112, Dachsparrenhalter
# 47-129. alboush: "SAT-Anlage installieren 399 €" (VAT unknown). DE band
# 400-630 net (verifier). No Austrian page: DE only.
SAT_ANLAGE = J(
    key="elektrik.sat_anlage", trade="elektrik", group=G, segment=S, messy=False,
    label_de="SAT-Anlage montieren und ausrichten", unit="Stk",
    setup_hours=(0.3, 0.6), typical_size=(1, 1),
    market_band_at=None, market_band_de=(400, 630), band_basis="total",
    confidence="low", note_keys=["sat_zustimmung"],
    guided_form=[
        Q("sat_ort", "Montageort", "choice", affects="note",
          options=[("dach", "Auf dem Dach"), ("wand", "An Wand oder Balkon")],
          default="dach", note_if={"dach": "hoehenarbeit_sicherung"}),
        Q("sat_teilnehmer", "Anschlüsse (Fernseher)", "choice", affects="variant",
          options=[("bis_4", "Bis 4 (Quad-LNB)"), ("mehr", "Mehr als 4 (mit Multischalter)")],
          default="bis_4", adds={"mehr": ["multischalter"]}),
        Q("sat_laenge", "Koaxleitung gesamt", "number", unit="lfm", default=30,
          affects="variant"),
    ],
    operations=[
        Op("halter", "Dachsparren- bzw. Wandhalter", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(47, 129)),
        Op("schuessel", "Schüssel 80 cm mit Quad-LNB", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(80, 80)),
        Op("montage", "Montieren, ausrichten und Leitungen anschließen", "Stk", (2.3, 3.3)),
        Op("koax", "Koaxleitung", "lfm", (0.0, 0.0), kind="material",
           material_per_unit=(0.6, 0.6), qty_from="sat_laenge"),
        Op("erdung", "Erdung und Potentialausgleich", "Stk", (0.4, 0.8),
           material_per_unit=(40, 40)),
        Op("multischalter", "Multischalter setzen", "Stk", (0.5, 1.0),
           material_per_unit=(39, 112), optional=True),
    ],
)


# ── elektrik-13: Elektroinstallation Neubau (Einfamilienhaus) ───────────
# EnBW (11.02.2026, VAT not stated): Neubau 50-100 EUR/m², the DE band.
# alboush: Neubau ab 109 EUR/m², ab 10,800 (a cross-check). No Austrian
# page: DE only. Lines from `wohnung_neuinstallation` (Leitungen, Verteiler,
# ÜSS, materials unchanged); in the Rohbau the chase and its closing are one
# position at 0.08-0.14 h/m² (against 0.27-0.495 for Schlitze plus
# Verschließen in an existing flat), nothing is torn out, and the other
# hours are the flat's at about 0.75 — EnBW's Neubau range sits that far
# below its Altbau range (60-150). Set so the default lands inside EnBW's
# range at the Elektrik condition default (stated).
NEUBAU_HAUS = J(
    key="elektrik.neubau_haus", trade="elektrik", group=G, segment=S,
    label_de="Elektroinstallation Neubau (Einfamilienhaus)", unit="m2",
    setup_hours=(4.0, 7.0), typical_size=(110, 200),
    # Elektrik audit. AT: werkflow.at (2026, net) Neubau 90-130 EUR/m². DE:
    # EnBW's 50-100 is the lowest of three pages; clean-invoice.com (03/2026)
    # Neubau 70-130 by level and meister-job.de (02.09.2026) 119-149, VAT not
    # stated on any of them: 70-149.
    market_band_at=(90, 130), market_band_de=(70, 149), confidence="low",
    note_keys=["maler_putz_nicht_enthalten", "nb_zaehlerschrank"],
    guided_form=[
        Q("wohnflaeche", "Wohnfläche", "number", unit="m2", default=150, affects="qty"),
        Q("nb_ausstattung", "Ausstattungsgrad", "choice", affects="variant",
          options=[("basic", "Einfach"), ("standard", "Standard"),
                   ("premium", "Gehoben")], default="standard",
          # As `wohnung_neuinstallation/ausstattung` (pricing.py), the
          # material scoped to the devices line.
          uplift={"basic": (-0.15, -0.08), "premium": (0.35, 0.70)},
          material_uplift={"basic": (-0.20, -0.12), "premium": (0.60, 1.20)},
          material_uplift_ops={"basic": ["geraete"], "premium": ["geraete"]}),
        Q("nb_wallbox", "Leerrohr und Zuleitung für eine Wallbox vorbereiten?", "bool",
          affects="variant", default=False, adds={True: ["wallbox_vorbereitung"]}),
    ],
    operations=[
        Op("rohbau", "Leerrohre, Schlitze und Dosen im Rohbau", "m2", (0.08, 0.14),
           material_per_unit=(2, 5), debris_kg_per_unit=(1, 3)),
        Op("leitungen", "Leitungen verlegen", "m2", (0.11, 0.20),
           material_per_unit=(7, 15)),
        Op("verteiler", "Verteiler neu", "m2", (0.035, 0.07),
           material_per_unit=(6, 14)),
        Op("uess", "Überspannungsschutz Typ 1+2", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(150, 300), qty_from="once"),
        Op("geraete", "Schalter, Steckdosen, Auslässe", "m2", (0.08, 0.15),
           material_per_unit=(9, 22)),
        Op("pruefung", "Messung, Prüfprotokoll, Übergabe", "m2", (0.03, 0.06)),
        # `wallbox.zuleitung` for 10 m (0.12-0.20 h and 7-9 EUR per lfm).
        Op("wallbox_vorbereitung", "Zuleitung 5×6 mm² für eine Wallbox vorbereiten", "Stk",
           (1.2, 2.0), material_per_unit=(70, 90), qty_from="once", optional=True),
    ],
)


# ── elektrik-15: Nachtspeicheröfen ausbauen ──────────────────────────────
# meister-job.de "Nachtspeicherofen entsorgen" (2026-08, net): schadstofffrei
# 100-300 EUR je Gerät, asbesthaltig 300-500 und mehr; Abklemmen durch den
# Elektriker 50-100; worked example 80 Abklemmen + 3 x 150 Ausbau + 60
# Schutzmaterial + 150 Entsorgung = 740 net. DE only (no Austrian page).
# Hours: Abklemmen 0.6-1.1 h and Ausbau 1.2-2.0 h je Gerät are the example's
# euros at the DE mid rate; the asbestos answer adds what the page's two
# ranges differ by on the removal (+0.9-1.4) and the example's 60 EUR of
# protection material.
NACHTSPEICHER_DEMONTAGE = J(
    key="elektrik.nachtspeicher_demontage", trade="elektrik", group=G, segment=S,
    label_de="Nachtspeicheröfen abklemmen und ausbauen", unit="Stk",
    setup_hours=(0.4, 0.6), typical_size=(1, 6),
    market_band_at=None, market_band_de=(100, 300), band_basis="per_unit",
    band_by_answer={"ns_asbest": {"ja": {"AT": None, "DE": (300, 500)}}},
    confidence="low", note_keys=["abschaltung"],
    guided_form=[
        Q("anzahl", "Anzahl Geräte", "number", unit="Stk", default=3, affects="qty"),
        Q("ns_asbest", "Asbest im Gerät?", "choice", affects="variant",
          options=[("nein", "Nein, laut Typenschild schadstofffrei"),
                   ("ja", "Ja, asbesthaltig (nur mit Zulassung nach TRGS 519)"),
                   ("unbekannt", "Unbekannt")],
          default="nein",
          uplift={"ja": (0.9, 1.4)}, uplift_ops={"ja": ["ausbau"]},
          adds={"ja": ["schutz"]},
          note_if={"ja": "nachtspeicher_asbest", "unbekannt": "nachtspeicher_ungeprueft"}),
    ],
    operations=[
        # Elektrik audit: one trip and one disposal were flat for any number of
        # heaters. The page's example (three heaters: Abklemmen 80, 60
        # Schutzmaterial, 150 Abtransport) is kept and split into a part per
        # job and a part per heater; the split is an estimate.
        Op("freischalten", "Stromkreise freischalten und sichern", "Stk", (0.3, 0.5),
           qty_from="once"),
        Op("abklemmen", "Gerät abklemmen", "Stk", (0.10, 0.20)),
        Op("ausbau", "Gerät ausbauen und zum Fahrzeug bringen", "Stk", (1.2, 2.0)),
        Op("schutz", "Schutzausrüstung und Verpackung", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(15, 25), optional=True),
        Op("abtransport", "Abtransport", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(75, 75), qty_from="once"),
        Op("entsorgung", "Entsorgung je Gerät", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(25, 25)),
    ],
)


# ── elektrik-17 / market_at-08: Infrarotheizung ─────────────────────────
# daibau.at Infrarotheizung (2026, VAT not stated): Infrarotheizkörper 350 W
# 140-1,000 €/Stk, Decke 350-600, Spiegel 370-500, 36 m² Wohnung inkl.
# Thermostat 900-1,500 — the AT band per panel. ADAC (02.11.2026): panels
# "zwischen rund 65 Euro und 650 Euro" (device) — the device line. DE band:
# ADAC's device range plus the mounting line at the DE rate (stated, not a
# page's installed price). Mounting as `leuchte_montieren.montage` (0.3-0.5 h,
# a ceiling or wall fixing), the fixed connection as `steckdose` Dose and
# Anschluss (0.32-0.56 h, 12-35 EUR). All hours are proxies: confidence low.
INFRAROTHEIZUNG = J(
    key="elektrik.infrarotheizung", trade="elektrik", group=G, segment=S, messy=False,
    label_de="Infrarotheizung montieren und anschließen", unit="Stk",
    setup_hours=(0.4, 0.8), typical_size=(1, 8),
    market_band_at=(140, 1000), market_band_de=(85, 710), band_basis="per_unit",
    confidence="low", note_keys=["ir_stromkreis"],
    guided_form=[
        Q("anzahl", "Anzahl Heizpaneele", "number", unit="Stk", default=3, affects="qty"),
        Q("ir_anschluss", "Anschluss", "choice", affects="variant",
          options=[("stecker", "Stecker an vorhandener Steckdose"),
                   ("fest", "Festanschluss an neuer Anschlussdose")],
          default="stecker", adds={"fest": ["festanschluss"]}),
        # Elektrik audit: one line from 65 to 650 EUR stood for every panel.
        # daibau.at (2027, VAT not stated) prices Decke 350-600 and Spiegel
        # 370-500; the plain wall panel takes ADAC's low end up to where
        # those begin (65-350, the top is stated, not sourced).
        Q("ir_geraet", "Heizpaneel", "choice", affects="variant",
          options=[("wand", "Einfaches Wandpaneel"), ("decke", "Deckenpaneel"),
                   ("spiegel", "Spiegelheizung"),
                   ("bauseits", "Stellt der Auftraggeber")],
          default="wand",
          drops={"decke": ["paneel"], "spiegel": ["paneel"], "bauseits": ["paneel"]},
          adds={"decke": ["paneel_decke"], "spiegel": ["paneel_spiegel"]},
          note_if={"bauseits": "geraet_bauseits"}),
    ],
    operations=[
        Op("montage", "Heizpaneel an Wand oder Decke montieren", "Stk", (0.3, 0.5),
           material_per_unit=(5, 18)),
        Op("festanschluss", "Anschlussdose setzen und fest anschließen", "Stk", (0.32, 0.56),
           material_per_unit=(12, 35), optional=True),
        Op("paneel", "Infrarot-Heizpaneel liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(65, 350)),
        Op("paneel_decke", "Infrarot-Deckenpaneel liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(350, 600), optional=True),
        Op("paneel_spiegel", "Infrarot-Spiegelheizung liefern", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(370, 500), optional=True),
    ],
)


# ── elektrik-18: Überspannungsschutz nachrüsten ──────────────────────────
# The device as `verteiler.uess` and `zaehlerschrank.uess` (0.5 h,
# 120-250 EUR, elek-07 review), the top raised to 300 against the online
# retail prices only (elektrikshop.de, 12/2026, inkl. 19 % MwSt: 8 Typ 1+2
# TN-S Kombiableiter 194.00-359.99 = 163-302.50 net; "Endkundenpreis
# Onlinehandel", not a trade price). Board space as
# `wallbox.verteiler_erweitern`. No page prices the installed job: the band
# is the device range plus the catalogue's hours at the two countries'
# rates (250-600, stated, not sourced), confidence low.
UEBERSPANNUNGSSCHUTZ = J(
    key="elektrik.ueberspannungsschutz", trade="elektrik", group=G, segment=S,
    messy=False, label_de="Überspannungsschutz im Verteiler nachrüsten", unit="Stk",
    setup_hours=(0.4, 0.7), typical_size=(1, 1),
    market_band_at=(250, 600), market_band_de=(250, 600), band_basis="total",
    confidence="low", note_keys=["abschaltung"],
    guided_form=[
        Q("ue_platz", "Platz im Verteiler frei?", "bool", affects="variant", default=True,
          adds={False: ["verteiler_erweitern"]}),
    ],
    operations=[
        Op("uess", "Überspannungsschutz Typ 1+2 setzen und anschließen", "Stk", (0.5, 1.0),
           material_per_unit=(120, 300)),
        Op("verteiler_erweitern", "Verteiler erweitern (Unterverteiler)", "Stk",
           (1.5, 3.0), material_per_unit=(150, 400), optional=True),
        Op("pruefung", "Prüfung und Beschriftung", "Stk", (0.25, 0.4)),
    ],
)


# ── handwerker_klein-11 / elektrik-19: Rauchwarnmelder-Wartung ───────────
# The yearly check (Verbraucherzentrale, 30.03.2026: "mindestens einmal im
# Jahr" prüfen, spätestens nach 10 Jahren tauschen). No page prices it (the
# Öko-Test line of 2014 is too old to use): no band, offered without
# one; it is the service job `recur.INSTALL_SERVICE` prices each visit with, and
# the pro sets the price. Hours: a fraction of `rauchmelder.montage`
# (0.14-0.26 h): the check 0.05-0.10 h per detector, as the finding
# proposed. At the Montage rate, like the battery detector it checks.
RAUCHMELDER_WARTUNG = J(
    key="elektrik.rauchmelder_wartung", trade="elektrik", group=G, segment=S,
    messy=False, label_de="Rauchwarnmelder warten (jährliche Prüfung)", unit="Stk",
    setup_hours=(0.2, 0.35), typical_size=(2, 12), rate_trade="montage",
    market_band_at=None, market_band_de=None, band_basis="per_unit", confidence="low",
    offer_without_band=["AT", "DE"],
    note_keys=["rauchmelder_pflicht", "rauchmelder_tausch_10j"],
    guided_form=[
        Q("anzahl", "Anzahl Melder", "number", unit="Stk", default=4, affects="qty"),
    ],
    operations=[
        Op("pruefung", "Sicht- und Funktionsprüfung je Melder", "Stk", (0.05, 0.10)),
        Op("protokoll", "Prüfprotokoll", "Stk", (0.1, 0.2), qty_from="once"),
        # Unticked: a detector at the end of its ten years, at the battery
        # detector's own lines (montage 0.14-0.26 h, material 10-25).
        Op("tausch", "Melder tauschen (nach 10 Jahren)", "Stk", (0.14, 0.26),
           material_per_unit=(10, 25), optional=True),
    ],
)


# ── Balkonkraftwerk (critic addition) ───────────────────────────────────
# Verbraucherzentrale Niedersachsen "Lohnt sich ein Balkonkraftwerk?" (Stand
# 24.08.2026), opened by this package: a system to DIN VDE V 0126-95 may use
# a Schuko socket; "über 960 Wp bis maximal 2000 Wp Modulleistung und 800 VA
# Wechselrichterleistung ist ein Wieland-Stecker vorgeschrieben"; "Anmeldung
# beim Netzbetreiber ist nicht mehr erforderlich ... Registrierung im
# Marktstammdatenregister genügt"; where the balcony has no outdoor socket,
# an electrician has to install one. No price on the page, and no other
# page priced the electrician's part. So the lines are the sourced
# `aussensteckdose` positions (Wanddurchführung 0.5-1.0 h, Zuleitung
# 0.08-0.15 h and 2-4 EUR per lfm, Dose 0.4-0.8 h and 22-55 EUR, FI 0.5 h
# and 40-60 EUR), the Wieland socket as that Dose with the material the
# finding gives no figure for left at the Schuko socket's (stated), and the
# module mounting as an optional line at the catalogue's `leuchte_montieren`
# fixing time per module (0.3-0.5 h). It takes `aussensteckdose`'s band,
# which describes the same work (AT 180-450, DE 190-480 total, low).
BALKONKRAFTWERK = J(
    key="elektrik.balkonkraftwerk", trade="elektrik", group=G, segment=S,
    label_de="Balkonkraftwerk: Außensteckdose oder Einspeisesteckdose setzen", unit="Stk",
    setup_hours=(0.4, 0.8), typical_size=(1, 1),
    market_band_at=(180, 450), market_band_de=(190, 480), band_basis="total",
    confidence="low", note_keys=["e_befund", "bkw_anmeldung", "bkw_anschluss"],
    guided_form=[
        # Elektrik audit: 960 and 2,000 Wp are German limits and stand in the
        # German note only. In Austria the Bundesinnung holds that a generator
        # must not be connected to a final circuit by plug and socket (Tirol
        # sheet, 19.03.2024), so the form opens on the Einspeisesteckdose (same
        # line, same price) and offers a fixed connection on its own circuit.
        Q("bk_stecker", "Anschluss", "choice", affects="variant",
          options=[("wieland", "Einspeisesteckdose (z. B. Wieland)"),
                   ("fest", "Festanschluss mit eigenem Stromkreis"),
                   ("schuko", "Schuko-Außensteckdose")],
          default="wieland", adds={"fest": ["absicherung"]},
          op_labels={"fest": {"dose": "Festanschluss im Freien setzen und anschließen"},
                     "schuko": {"dose": "Schuko-Außensteckdose setzen und anschließen"}}),
        Q("bk_durchbruch", "Wanddurchführung nötig?", "bool", affects="variant",
          default=True, drops={False: ["durchfuehrung"]}, note_if={True: "mauerdurchbruch"}),
        Q("bk_entfernung", "Leitungslänge", "number", unit="lfm", default=6,
          affects="variant", help_de="Vom Verteiler oder der nächsten abzweigbaren Dose."),
        Q("bk_fi", "FI-Schutzschalter 30 mA vorhanden?", "bool", affects="variant",
          default=True, adds={False: ["fi"]}),
        Q("bk_module", "Module mitmontieren", "number", unit="Stk", default=0,
          affects="variant", help_de="0, wenn Sie die Module selbst montieren."),
    ],
    operations=[
        Op("durchfuehrung", "Wanddurchführung herstellen", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(3, 10)),
        Op("leitung", "Zuleitung verlegen", "lfm", (0.08, 0.15),
           material_per_unit=(2, 4), qty_from="each:bk_entfernung"),
        Op("dose", "Einspeisesteckdose setzen und anschließen", "Stk", (0.4, 0.8),
           material_per_unit=(22, 55)),
        Op("fi", "FI-Schutzschalter 30 mA ergänzen", "Stk", (0.5, 0.5),
           material_per_unit=(40, 60), qty_from="once", optional=True),
        # As `geraete_zuleitung.absicherung`.
        Op("absicherung", "Absicherung (LS) im Verteiler", "Stk", (0.5, 1.0),
           material_per_unit=(30, 80), optional=True),
        Op("module", "Modul am Balkon bzw. an der Wand befestigen", "Stk", (0.3, 0.5),
           qty_from="each:bk_module"),
    ],
)


ELEKTRIK_GOLD = [GERAETE_ZULEITUNG, RAUM_NEU_VERKABELN, BLITZSCHUTZ, BLITZSCHUTZ_PRUEFUNG,
                 VIDEOUEBERWACHUNG, ALARMANLAGE, SAT_ANLAGE, NEUBAU_HAUS,
                 NACHTSPEICHER_DEMONTAGE, INFRAROTHEIZUNG, UEBERSPANNUNGSSCHUTZ,
                 RAUCHMELDER_WARTUNG, BALKONKRAFTWERK]


# ── Questions on jobs that live in other files ──────────────────────────
def apply(jobs) -> None:
    """Add this package's answers to `elektrik.zaehlerschrank` (newbuild.py)
    and `elektrik.herdanschluss` (the `geraet` question of extra_forms.py).
    Fails on a job, question or operation that is not where it is expected."""
    by = {j.key: j for j in jobs}
    zs = by["elektrik.zaehlerschrank"]
    have = {o.key for o in zs.operations}
    assert {"demontage", "schrank", "montage", "pruefung"} <= have, have
    assert not {"zs_umfang", "zs_anlass"} & {q.key for q in zs.guided_form}
    # elektrik-03. Ertüchtigung: the old cabinet stays, the Zählerplatz is
    # rebuilt. VZ Rheinland-Pfalz (via solar.red, Stand 07/2026, VAT not
    # stated): Zählerschrank-Umbau in 34 Wärmepumpen offers 350-7,765 EUR,
    # median 2,966. The 350 minimum includes material; 4.0-6.0 h is that
    # minimum at the DE mid rate and above (no page gives the hours; stated,
    # confidence stays low). Band for the answer: VZ's minimum to its median.
    zs.operations.insert(2, Op(
        "zaehlerplatz_umbau", "Zählerplatz umbauen und Bestand ertüchtigen", "Stk",
        (4.0, 6.0), material_per_unit=(60, 150), optional=True))
    zs.guided_form = list(zs.guided_form) + [
        Q("zs_umfang", "Umfang", "choice", affects="variant",
          options=[("neu", "Neuer Zählerschrank"),
                   ("ertuechtigung", "Bestehenden Zählerschrank ertüchtigen")],
          default="neu", drops={"ertuechtigung": ["demontage", "schrank", "montage"]},
          adds={"ertuechtigung": ["zaehlerplatz_umbau"]}),
        # §14a: the note, without the unverified Netzentgelt figure.
        Q("zs_anlass", "Anlass", "choice", affects="note",
          options=[("altanlage", "Alte Anlage erneuern"), ("waermepumpe", "Wärmepumpe"),
                   ("wallbox", "Wallbox"), ("pv", "Photovoltaik oder Speicher")],
          default="altanlage",
          note_if={"waermepumpe": "zs_14a", "wallbox": "zs_14a", "pv": "zs_14a"}),
    ]
    zs.band_by_answer = {**(zs.band_by_answer or {}),
                         "zs_umfang": {"ertuechtigung": {"AT": None, "DE": (350, 2966)}}}
    # The VZ figure is cited in sources.py (Wave E P10 block).

    # elektrik-21: Geschirrspüler und Waschmaschine on the appliance job.
    # elektroklar.at (2026, inkl. USt): "Waschmaschine oder Geschirrspüler
    # elektrisch anschließen 89 €" against "Herd oder Kochfeld anschließen
    # 129 €" — the connection at 89/129 = 0.69 of the Herd's (pricing.py).
    herd = by["elektrik.herdanschluss"]
    q = next(x for x in herd.guided_form if x.key == "geraet")
    assert [v for v, _ in q.options] == ["herd", "getrennt"], q.options
    q.options = list(q.options) + [("spueler", "Geschirrspüler oder Waschmaschine (230 V)")]
    # Elektrik audit: each answer on the lines it changes. Two connections
    # are two connections and two feeds, not two Anfahrten; the 230-V
    # appliance saves on its connection and takes a 3-core feed with a
    # 1-pole breaker (its material range; the time to lay it is the same).
    feed = ["absicherung", "zuleitung"]
    q.uplift = {"getrennt": (1.00, 1.00), "spueler": (-0.35, -0.27)}
    q.uplift_ops = {"getrennt": ["anschluss", *feed], "spueler": ["anschluss"]}
    q.material_uplift = {"getrennt": (1.00, 1.00), "spueler": (-0.35, -0.27)}
    q.material_uplift_ops = {"getrennt": ["anschluss", *feed],
                             "spueler": ["anschluss", *feed]}
    q.op_labels = {"spueler": {"absicherung": "Absicherung (LS 1-polig) im Verteiler",
                               "zuleitung": "Zuleitung 3×2,5 mm² verlegen"}}

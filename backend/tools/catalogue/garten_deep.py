"""Garten & Außenbereich in depth — 20 job types with guided forms.

Rates (Wave B, gar-10): garten_pflege AT/DE 30-45 EUR/h, galabau AT 45-62,
DE 48-68 (schema.HOURLY). Bands and coefficients were re-set in catalogue
Wave C from the sources below (catalogue/garten review, REPORT 4.2). Each job
names its own; a band without a source says so and kept its old value. None of
the price pages state VAT unless marked "net".

  S1  daibau.at/baukostenrechner/gartnerei (29.05.2026, AT, VAT not stated)
  S2  daibau.at/baukostenrechner/pflasterung (29.06.2026, AT)
  S3  daibau.at/baukostenrechner/winterdienst (2026, AT)
  S4  daibau.at/baukostenrechner/hochbau, Baumfällung (2026, AT)
  S5  daibau.at/baukostenrechner/schwimmbecken (2026, AT)
  S6  daibau.at/baukostenrechner/holzterrassen (2026, AT)
  S7  daibau.at/baukostenrechner/panel_zaune (2026, AT)
  S8  daibau.at/baukostenrechner/bewasserungssysteme (2026, AT)
  S9  daibau.at/baukostenrechner/gabionen (2026, AT)
  S10 daibau.at/baukostenrechner/landschaftsbau (2026, AT)
  S11 lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich (07.12.2026, AT)
  S12 clean-invoice.com/wissen/gewerke/gartenpflege-kosten (02-03/2026, DE)
  S13 angebots-meister.de/blog/galabau-preise-2026 (21.12.2026, DE, net)
  S14 garten-kalb.de/unsere-preise ("ab 2027", Erlangen DE, net)
  S15 aroundhome.de/gartenbau-landschaftsbau/pool-bauen-lassen-kosten (20.02.2026, DE)
  S16 aroundhome.de/zaun/preise-kosten (12.01.2026, DE)
  S17 aroundhome.de/gartenbau-landschaftsbau/kosten-preise (10.10.2025, DE)
  S18 bauprofessor.de/blockstufe (12/2026, Holzminden DE, net)
  S19 meister-job.de/was-kosten-drainage-verlegen (02.09.2026, DE)
  S20 hausjournal.net/winterdienst-kosten (16.03.2023, DE, old)

This is the group where the product's shape is least about a one-off quote.

**Most of the money is recurring.** Mowing, edging, scarifying, leaf clearance,
hedge trimming and winter service are the same customer twelve or twenty times
a year, and they are the jobs a Wartungsvertrag exists for. Six of these job
types are that kind of work and every one of them is `messy=False` — nobody
masks a garden to cut a lawn, and charging protection setup to a 40-minute
mowing visit was the same mistake that pushed a Rohrreinigung to 202 EUR.

**Setup dominates completely at small sizes.** Mowing is 0.002 h/m2; the travel
and unloading is 0.4-0.8 h. A 150 m2 lawn is nearly all setup, which is exactly
why the trade quotes a minimum call-out and why a flat EUR/m2 rate loses money
on every small garden. The catalogue produces that shape without being told to.

**Green waste is not Bauschutt and excavated soil is neither.** Grünschnitt runs
30-70 EUR/t and Aushub 8-26, against 75-130 for rubble. Pricing a paving job's
spoil at rubble rates overstated it by nearly 100 EUR/m2 in an earlier
revision; pricing hedge cuttings at rubble rates does the same in miniature,
several times a season.

**Season is a scheduling fact, not a price.** In Germany § 39 Abs. 5 Satz 1
Nr. 2 BNatSchG forbids cutting hedges and shrubs back hard or removing them
from 1 March to 30 September; gentle shaping cuts stay allowed. Austria has no
federal rule: each Land has its own, and none was read, so the Austrian note
names no dates. That is a note and a calendar constraint, not a surcharge.

**Garten audit (1 January 2027).** What was wrong in these jobs is corrected
in place and marked "audit"; the new jobs are in `audit_garten.py`.
"""
from schema import JobType as J, Operation as Op, Question as Q

G = "Garten & Außenbereich"
S_GALA, S_PFL, S_POOL = "Garten- & Landschaftsbau", "Pflaster- & Straßenbau", "Poolbau"
S_BAUM = "Baumpflege"
# Per job since Wave C (gar-20). The three generic sources every job used to
# cite included daibau.at/baukostenrechner/gartengestaltung, which returns 404.
# S1-S20 in the comments below are the review's ids (catalogue/garten/jobs.md);
# the pages and their figures are in `sources.py`.

# Fixed prices per quote (`fee_net`, EUR net, priced once at the middle of
# the range). Only the answers in pricing.py that `adds` them bring them in.
#  · Hubarbeitsbühne 430 EUR/day, garten-kalb.de (S14, net, Erlangen, prices
#    "ab 2027"). A DE firm's list price, used for AT as well for want of an
#    AT figure (gar-01, gar-06).
#  · Gates: aroundhome Zaun (S16, 12.01.2026, VAT not stated), "ab" 550
#    single, 1,000 double, 1,400 sliding by hand; 1,400 / 2,000 / 2,100 with a
#    drive. The swing gates are used for AT as well. Sliding gates have an
#    Austrian figure (daibau Gartentor, 2027): by hand with fitting from 2,000,
#    automatic from about 3,000 (audit).
#  · Bewässerungscomputer 585-975 EUR per system, daibau (S8, AT, installed
#    price). No DE source; the AT figure is used (gar-03).
#  · Kontrollschacht about 110 EUR, meister-job.de (S19, DE). Used for AT as
#    well for want of an AT figure (gar-09).
#  · Winter standby: daibau (S3) 40-60 EUR/month, x 5 months Nov-Mar =
#    200-300; meister-job (02.09.2026) 20-60 EUR/month = 100-300 for DE.
#
# The platform is charged by the day and the pro says how many days: one day
# was priced whatever the number of trees (audit).
Q_BUEHNE_TAGE = Q("buehne_tage", "Miettage der Hubarbeitsbühne", "number", unit="Tag",
                  affects="variant", default=1,
                  help_de="Nur bei großen Bäumen: Ein Tag reicht für etwa zwei Bäume.")


def _buehne():
    return Op("buehne", "Hubarbeitsbühne, Miete je Tag", "Tag", (0.0, 0.0), kind="other",
              material_per_unit=(430, 430), qty_from="buehne_tage")


def _fee(key, label, fee):
    return Op(key, label, "psch", (0.0, 0.0), kind="other", fee_net=fee)


Q_ABTRANSPORT = Q("gruenschnitt", "Grünschnitt", "choice", affects="variant",
                  options=[("abtransport", "Wird abtransportiert"),
                           ("verbleibt", "Verbleibt vor Ort")],
                  # Both answers carry their own note. "Abtransport … kalkuliert"
                  # sat in the jobs' fixed notes and kept printing beside
                  # "der Entsorgungsanteil entfällt" when the clippings stayed.
                  default="abtransport",
                  note_if={"abtransport": "gruenschnitt_entsorgung",
                           "verbleibt": "gruenschnitt_verbleibt"})
# audit: "Keine bekannt" took the warning off the quote although nobody had
# looked, and on ten jobs every answer printed the same text. Two answers, each
# with its own: surveyed, or not (the full warning).
Q_LEITUNGEN = Q("leitungen", "Erdleitungen im Bereich", "choice", affects="note",
                options=[("unbekannt", "Nicht bekannt oder nicht eingemessen"),
                         ("bekannt", "Bekannt und eingemessen")],
                default="unbekannt",
                note_if={"unbekannt": "leitungen_im_boden",
                         "bekannt": "leitungen_eingemessen"})
# Not asked on bewaesserung, drainage, zaun and pool any more (gar-09): those
# dig trenches or foundations whatever the answer, carry `leitungen_im_boden`
# as a fixed note, and so all three answers printed the same quote.

GARTEN_DEEP = [
    # ── Wiederkehrende Pflege — the contract revenue ───────────────────
    # Priced per visit. A season is n visits; the form does not multiply
    # (recurring billing is Wave D, E25), so the label says "pro Einsatz".
    J(key="garten.rasenmaehen", trade="garten", group=G, segment=S_GALA,
      messy=False, label_de="Rasen mähen (pro Einsatz)", unit="m2",
      setup_hours=(0.35, 0.65), typical_size=(150, 800),
      # AT 0.12-0.40: S1 0.20-0.40 EUR/m2 (500-600 m2: 162-270), S11 400 m2
      # about 45-50 EUR net per visit. DE 0.08-0.25: S12 0.10-0.25, 300 m2
      # 30-55, 500 m2 50-90 EUR (gar-19).
      market_band_at=(0.12, 0.40), market_band_de=(0.08, 0.25),
      confidence="medium",
      note_keys=["mindestpauschale"],
      guided_form=[
          Q("flaeche", "Rasenfläche", "number", unit="m2", affects="qty", default=400),
          Q("haeufigkeit", "Häufigkeit", "choice", affects="variant",
            options=[("einmalig", "Einmalig"), ("14_taegig", "14-tägig in der Saison"),
                     ("woechentlich", "Wöchentlich")],
            default="14_taegig",
            note_if={"14_taegig": "wartungsvertrag", "woechentlich": "wartungsvertrag"}),
          Q_ABTRANSPORT],
      operations=[
          # 0.0010-0.0018 h/m2 (was 0.0012-0.0025): the review's figure for a
          # ride-on or wide mower, which put DE at the top of S12 (gar-19).
          Op("maehen", "Rasen mähen", "m2", (0.0010, 0.0018)),
          Op("kanten", "Kanten und Ränder", "m2", (0.0003, 0.0007)),
          Op("schnittgut", "Schnittgut aufnehmen", "m2", (0.0003, 0.0007),
             debris_kg_per_unit=(0.05, 0.15), debris_type="gruenschnitt")]),

    J(key="garten.vertikutieren", trade="garten", group=G, segment=S_GALA,
      messy=False, label_de="Rasen vertikutieren", unit="m2",
      setup_hours=(0.6, 1.1), typical_size=(150, 500),
      # AT 0.9-2.2: S1 1-3 EUR/m2. DE 0.3-1.0: S12 0.30-0.80 (gar-19). One
      # template prices both, so it lands where they overlap.
      market_band_at=(0.90, 2.20), market_band_de=(0.30, 1.00),
      confidence="medium",
      note_keys=["bewaesserung_bauseits", "witterung"],
      guided_form=[
          Q("flaeche", "Rasenfläche", "number", unit="m2", affects="qty", default=300),
          Q("moos", "Starker Moosbefall", "bool", affects="variant", default=True),
          # The Nachsaat could not be left out; now it can (review, step 2).
          Q("nachsaat", "Mit Nachsaat und Startdünger", "bool", affects="variant",
            default=True),
          Q_ABTRANSPORT],
      operations=[
          Op("kurz_maehen", "Kurz mähen", "m2", (0.0012, 0.0022)),
          Op("vertikutieren", "Vertikutieren", "m2", (0.0040, 0.0075)),
          Op("abrechen", "Filz abrechen und aufnehmen", "m2", (0.0025, 0.0045),
             debris_kg_per_unit=(0.15, 0.35), debris_type="gruenschnitt"),
          Op("nachsaat", "Nachsaat und Startdünger", "m2", (0.0010, 0.0020),
             material_per_unit=(0.15, 0.35), waste_factor=0.05)]),

    J(key="garten.laub", trade="garten", group=G, segment=S_GALA,
      messy=False, label_de="Laub beseitigen (pro Einsatz)", unit="m2",
      setup_hours=(0.4, 0.8), typical_size=(150, 800),
      # DE 0.15-0.40: S12. AT: no source found; the old band is kept.
      market_band_at=(0.20, 0.65), market_band_de=(0.15, 0.40),
      confidence="low",
      note_keys=["mindestpauschale"],
      guided_form=[
          Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=400),
          Q("menge", "Laubmenge", "choice", affects="variant",
            options=[("leicht", "Leicht"), ("stark", "Stark, mehrere Bäume")],
            default="stark"),
          Q_ABTRANSPORT],
      operations=[
          Op("zusammen", "Laub zusammenblasen und aufnehmen", "m2", (0.0025, 0.0050),
             debris_kg_per_unit=(0.30, 0.90), debris_type="gruenschnitt"),
          Op("verladen", "Verladen", "m2", (0.0008, 0.0018))]),

    J(key="garten.hecke_schnitt", trade="garten", group=G, segment=S_GALA,
      messy=False, label_de="Hecke schneiden (pro Schnitt)", unit="lfm",
      setup_hours=(0.5, 1.0), typical_size=(15, 80),
      # AT 5-15: S1 5-15 EUR/m. DE 5-12: S12 1-2 m 5-8, 2-3 m 8-12 EUR/lfm
      # (the default is 1.5-2.5 m).
      market_band_at=(5, 15), market_band_de=(5, 12),
      confidence="medium",
      note_keys=["vogelschutz_zeitraum"],
      guided_form=[
          Q("laenge", "Heckenlänge", "number", unit="lfm", affects="qty", default=40),
          Q("hoehe", "Höhe", "choice", affects="variant",
            options=[("bis_150", "Bis 1,5 m"), ("bis_250", "1,5 bis 2,5 m"),
                     ("ueber_250", "Über 2,5 m")],
            default="bis_250", note_if={"ueber_250": "hoehenarbeit_sicherung"}),
          Q("seiten", "Schnitt", "choice", affects="variant",
            options=[("beidseitig", "Beidseitig und Oberkante"),
                     ("einseitig", "Nur eine Seite")],
            default="beidseitig"),
          Q_ABTRANSPORT],
      operations=[
          Op("schnitt", "Hecke schneiden", "lfm", (0.05, 0.11)),
          # audit: raking up happens either way, loading only when it leaves.
          Op("rechen", "Schnittgut zusammenrechen", "lfm", (0.010, 0.025)),
          Op("gruenschnitt", "Grünschnitt aufladen und entsorgen", "lfm", (0.010, 0.025),
             debris_kg_per_unit=(3, 9), debris_type="gruenschnitt")]),

    J(key="garten.baumschnitt", trade="garten", group=G, segment=S_BAUM,
      messy=False, label_de="Baumschnitt / Kronenpflege", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 6), band_basis="total",
      # Per tree at the default, 5-10 m. AT 250-700: S1 5-10 m 250-700
      # (<=5 m 80-250, 10-20 m 700-2,000). DE 250-800: S12 großer Baum
      # 250-800 (Obstbaum 80-250). Priced at the GaLaBau rate since Wave C:
      # crown work from a ladder or a lift; S4 puts Höhenarbeit at 40-60 EUR/h.
      market_band_at=(250, 700), market_band_de=(250, 800),
      confidence="medium",
      note_keys=["vogelschutz_zeitraum", "baumschutz_satzung"],
      guided_form=[
          Q("anzahl", "Anzahl Bäume", "number", unit="Stk", affects="qty", default=1),
          Q("groesse", "Baumgröße", "choice", affects="variant",
            options=[("obstbaum", "Obstbaum, vom Boden erreichbar"),
                     ("mittel", "Bis 10 m, mit Leiter"),
                     ("gross", "Über 10 m, Hubarbeitsbühne oder Seilklettertechnik")],
            default="mittel",
            note_if={"gross": "skt_erforderlich"}),
          Q_BUEHNE_TAGE,
          Q_ABTRANSPORT],
      operations=[
          Op("schnitt", "Kronenpflege bzw. Auslichten", "Stk", (1.4, 3.6)),
          # audit: split, so that wood left on site is chipped but not loaded.
          Op("haeckseln", "Schnittgut häckseln", "Stk", (0.5, 1.2)),
          Op("verladen", "Häckselgut aufladen und entsorgen", "Stk", (0.3, 0.7),
             debris_kg_per_unit=(90, 320), debris_type="gruenschnitt"),
          _buehne()]),

    J(key="garten.baumfaellung", trade="garten", group=G, segment=S_BAUM,
      messy=False, label_de="Baum fällen inkl. Entsorgung", unit="Stk",
      setup_hours=(1.2, 2.2), typical_size=(1, 4), band_basis="total",
      # DE 400-1,100: S13 Baumfällung ab 12 m (net). AT (audit): S4 gives
      # 250-600 per tree from 12 m without stump and disposal; S1 "Grünschnitt
      # entsorgen 80-200 €/kpl" on top = 330-800. The S4 projects: one tree of
      # 13-20 m 270-450, Klosterneuburg 15 m 405-675, two 540-900, three 810-
      # 1,350, three of 8-10 m with removal 900-1,500. The job sat at 758 for
      # one tree and 2,092 for three, so Austria works with 0.75 of the hours.
      market_band_at=(330, 800), market_band_de=(400, 1100),
      hours_factor={"AT": 0.75},
      confidence="low",
      # The permission question comes before the price question. Felling a
      # protected tree without a Bescheid is an administrative offence in both
      # markets and the fine lands on whoever cut it. The warning is printed
      # for "Noch zu klären" only: as a fixed note it said "ist bauseits
      # einzuholen" on a quote whose customer had answered "liegt vor" (gar-09).
      note_keys=["faellung_haftung", "stubben_extra"],
      guided_form=[
          Q("anzahl", "Anzahl Bäume", "number", unit="Stk", affects="qty", default=1),
          Q("groesse", "Baumgröße", "choice", affects="variant",
            options=[("bis_8", "Bis 8 m"), ("bis_15", "8 bis 15 m"),
                     ("ueber_15", "Über 15 m")],
            default="bis_15", note_if={"ueber_15": "skt_erforderlich"}),
          Q_BUEHNE_TAGE,
          Q("umfeld", "Umfeld", "choice", affects="variant",
            options=[("frei", "Freier Fallraum"),
                     ("beengt", "Beengt, Stückfällung nötig")],
            default="beengt", note_if={"beengt": "stueckfaellung"}),
          Q("genehmigung", "Fällgenehmigung", "choice", affects="note",
            options=[("liegt_vor", "Liegt vor"), ("nicht_noetig", "Nicht erforderlich"),
                     ("offen", "Noch zu klären")],
            default="offen", note_if={"offen": "baumschutz_satzung",
                                      "liegt_vor": "faellgenehmigung_auflagen"}),
          # S4: keeping or selling the firewood lowers the cost (gar-16).
          Q("holz", "Holz", "choice", affects="variant",
            options=[("abtransport", "Wird abtransportiert"),
                     ("verbleibt", "Bleibt als Brennholz vor Ort")],
            default="abtransport",
            note_if={"abtransport": "gruenschnitt_entsorgung",
                     "verbleibt": "holz_verbleibt"})],
      operations=[
          Op("sichern", "Fallbereich sichern und abseilen", "Stk", (1.2, 3.0)),
          Op("faellen", "Fällen bzw. Stückfällung", "Stk", (2.0, 5.5)),
          Op("aufarbeiten", "Aufarbeiten, häckseln, verladen", "Stk", (1.8, 4.5),
             debris_kg_per_unit=(600, 2500), debris_type="gruenschnitt"),
          _buehne()]),

    J(key="garten.winterdienst", trade="garten", group=G, segment=S_GALA,
      messy=False, label_de="Winterdienst (Saison)", unit="m2",
      setup_hours=(0.2, 0.4), typical_size=(50, 400),
      # audit: the season is its visits. It used to be one price per m2 with a
      # single route stop, so 30 m2 cost 178 EUR for the whole winter and 60
      # EUR for one visit. Now every visit has its stop and its area.
      # 15 visits: meister-job (02.09.2026) works a 30 m2 example with 5 + 10
      # visits = 890 EUR, as a flat season 600. The S3 projects contradict each
      # other (30 m2 445-743 and 1,350-2,250; 50 m2 225-375 and 1,350-2,250;
      # 100 m2 3,150-5,250). Band AT: the three near the app's 225 m2, Dornbirn
      # 250 m2 900-1,500, Dröschitz 400 m2 2,700-4,500, Graz 500 m2
      # 2,250-3,750 = 3.6-11.25 EUR/m2. DE: no page prices a season of this
      # size, so no band. Minutes per m2 and grit per visit are estimates.
      market_band_at=(3.60, 11.25), market_band_de=None,
      offer_without_band=["DE"], confidence="low",
      # Räum- und Streupflicht sits with the owner and is delegable by
      # contract, which is the reason this sells at all — and the reason the
      # contract, not the price, is what the customer is buying.
      note_keys=["raeumpflicht_uebertragung"],
      guided_form=[
          Q("flaeche", "Zu räumende Fläche", "number", unit="m2", affects="qty",
            default=150),
          Q("wd_einsaetze", "Einsätze in der Saison (November bis März)", "number",
            unit="Stk", affects="variant", default=15,
            help_de="Erwartete Zahl bei täglicher Räumung. Die Saisonpauschale rechnet "
                    "jeden Einsatz mit Anfahrt und Fläche."),
          Q("bereitschaft", "Umfang", "choice", affects="variant",
            options=[("werktags", "Werktags"),
                     ("taeglich", "Täglich inkl. Wochenende"),
                     ("bereitschaft_24", "24-Stunden-Bereitschaft")],
            default="taeglich",
            note_if={"bereitschaft_24": "bereitschaft_pauschale",
                     "werktags": "winterdienst_werktags"}),
          Q("streumittel", "Streumittel", "choice", affects="variant",
            options=[("splitt", "Splitt"), ("salz", "Auftausalz")],
            default="splitt", note_if={"salz": "streumittel_vorgabe"})],
      operations=[
          Op("anfahrt", "Anfahrt und Rüsten, je Einsatz", "Stk", (0.50, 0.70),
             qty_from="wd_einsaetze"),
          Op("raeumen", "Räumen (Fläche mal Einsätze)", "m2", (0.0050, 0.0080),
             qty_from="each:wd_einsaetze"),
          Op("streuen", "Streuen (Fläche mal Einsätze)", "m2", (0.0012, 0.0022),
             material_per_unit=(0.07, 0.15), waste_factor=0.05,
             qty_from="each:wd_einsaetze"),
          # One standby line, whether it is the 24-hour cover or the monthly
          # fee beside the single visits: both answers bring the same line.
          _fee("bereitschaft", "Bereitschaftspauschale, 5 Monate (November bis März)",
               {"AT": [200, 300], "DE": [100, 300]})]),

    # ── Rasen und Bepflanzung ─────────────────────────────────────────
    J(key="garten.rasen_neu", trade="garten", group=G, segment=S_GALA,
      label_de="Rasen neu anlegen (Saat)", unit="m2",
      setup_hours=(1.5, 3.0), typical_size=(80, 400),
      # AT 5-12: S1 Rasen säen 4-8 EUR/m2, widened by the review for soil
      # preparation. DE 8-20: S13 Rasenansaat 8-20 (net) (gar-19).
      market_band_at=(5, 12), market_band_de=(8, 20),
      confidence="medium",
      note_keys=["bewaesserung_bauseits", "witterung"],
      guided_form=[
          Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=250),
          Q("vorbereitung", "Ausgangslage", "choice", affects="variant",
            options=[("erdplanum", "Erdplanum vorhanden"),
                     ("altrasen", "Alter Rasen vorhanden"),
                     ("bauland", "Baustellenfläche, verdichtet")],
            default="altrasen", note_if={"bauland": "bodenaustausch_moeglich"}),
          Q_LEITUNGEN],
      operations=[
          Op("fraesen", "Boden fräsen und planieren", "m2", (0.020, 0.040)),
          Op("substrat", "Rasentragschicht", "m2", (0.010, 0.025),
             material_per_unit=(2.20, 4.50)),
          Op("saat", "Saat ausbringen und walzen", "m2", (0.008, 0.018),
             material_per_unit=(0.60, 1.40))]),

    J(key="garten.rollrasen", trade="garten", group=G, segment=S_GALA,
      label_de="Rollrasen verlegen", unit="m2",
      setup_hours=(1.5, 3.0), typical_size=(60, 300),
      # AT 16-24: S1 100-300 m2 16-24 EUR/m2 (<=100 18-30, >300 14-18); the
      # app opens at 180 m2. DE 15-47: S13 Rollrasen 15-47 (net).
      market_band_at=(16, 24), market_band_de=(15, 47),
      confidence="medium",
      note_keys=["bewaesserung_bauseits", "rollrasen_sofort_verlegen"],
      guided_form=[
          Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=180),
          Q("vorbereitung", "Ausgangslage", "choice", affects="variant",
            options=[("erdplanum", "Erdplanum vorhanden"),
                     ("altrasen", "Alter Rasen vorhanden"),
                     ("bauland", "Baustellenfläche, verdichtet")],
            default="altrasen", note_if={"bauland": "bodenaustausch_moeglich"}),
          Q_LEITUNGEN],
      operations=[
          Op("vorbereitung", "Boden vorbereiten", "m2", (0.025, 0.045),
             material_per_unit=(2.00, 4.00)),
          Op("verlegen", "Rollrasen verlegen", "m2", (0.030, 0.055),
             material_per_unit=(6.00, 11.00), waste_factor=0.05)]),

    J(key="garten.beet_anlegen", trade="garten", group=G, segment=S_GALA,
      label_de="Beet anlegen und bepflanzen", unit="m2",
      setup_hours=(1.0, 2.0), typical_size=(5, 40),
      # AT 40-80: S1 Beete anlegen. DE 60-95: S17 Beet bepflanzen inkl.
      # Pflanzen. AT was 90 EUR/m2, above S1; hours and plant material cut.
      market_band_at=(40, 80), market_band_de=(60, 95),
      confidence="medium",
      note_keys=["anwachsgarantie", "bewaesserung_bauseits"],
      guided_form=[
          Q("flaeche", "Beetfläche", "number", unit="m2", affects="qty", default=15),
          Q("bepflanzung", "Bepflanzung", "choice", affects="variant",
            options=[("bodendecker", "Bodendecker"), ("stauden", "Staudenbeet"),
                     ("gehoelze", "Gehölze und Solitäre")],
            default="stauden"),
          Q("vlies", "Mit Unkrautvlies und Mulch", "bool", affects="variant",
            default=True)],
      operations=[
          Op("aushub", "Boden lockern und Aushub", "m2", (0.08, 0.16),
             debris_kg_per_unit=(60, 140), debris_type="aushub"),
          Op("substrat", "Pflanzsubstrat einbringen", "m2", (0.06, 0.12),
             material_per_unit=(4.00, 9.00)),
          Op("pflanzen", "Pflanzen setzen", "m2", (0.15, 0.30),
             material_per_unit=(12.00, 32.00), waste_factor=0.05),
          Op("mulch", "Vlies und Mulchschicht", "m2", (0.06, 0.12),
             material_per_unit=(2.50, 5.50), tier_min="standard")]),

    J(key="garten.hecke_pflanzen", trade="garten", group=G, segment=S_GALA,
      label_de="Hecke pflanzen", unit="lfm",
      setup_hours=(1.0, 2.0), typical_size=(10, 60),
      # AT 40-100 for the default Zypresse: S1 per m incl. plants, Hainbuche
      # 25-75, Zypresse 40-100, Kirschlorbeer 45-125, Eibe 50-140 (gar-14).
      # DE: S17 gives plants only (10-40 EUR/lfm); the old DE band is kept.
      market_band_at=(40, 100), market_band_de=(30, 100),
      confidence="medium",
      note_keys=["grenzabstand", "anwachsgarantie", "bewaesserung_bauseits"],
      guided_form=[
          Q("laenge", "Länge", "number", unit="lfm", affects="qty", default=25),
          Q("art", "Heckenpflanze", "choice", affects="variant",
            options=[("hainbuche", "Hainbuche"), ("zypresse", "Zypresse"),
                     ("kirschlorbeer", "Kirschlorbeer"), ("eibe", "Eibe")],
            default="zypresse"),
          Q("hoehe", "Pflanzhöhe", "choice", affects="variant",
            options=[("bis_100", "Bis 100 cm"), ("bis_175", "100 bis 175 cm"),
                     ("ueber_175", "Über 175 cm")],
            default="bis_175"),
          Q_LEITUNGEN],
      operations=[
          # Most of the dug soil goes back round the root balls; what leaves
          # is what the substrate displaces. 120-260 kg/lfm put 4-9 t and
          # "Mehrere Mulden" on 35 m of hedge (gar-02).
          Op("graben", "Pflanzgraben ausheben", "lfm", (0.18, 0.35),
             debris_kg_per_unit=(30, 80), debris_type="aushub"),
          Op("substrat", "Substrat und Dünger", "lfm", (0.06, 0.12),
             material_per_unit=(3.00, 7.00)),
          Op("pflanzen", "Pflanzen setzen und wässern", "lfm", (0.22, 0.45),
             material_per_unit=(12.00, 38.00), waste_factor=0.05)]),

    J(key="garten.bewaesserung", trade="garten", group=G, segment=S_GALA,
      label_de="Bewässerungsanlage einbauen", unit="m2",
      setup_hours=(2.0, 4.0), typical_size=(100, 500),
      # AT 7.7-22.5 EUR/m2 at the app's 300 m2: S8 projects Ebenthal 200 m2
      # 2,700-4,500 and Wien 350 m2 2,700-4,500 (Wien 100 m2 13.5-22.5,
      # Böheimkirchen 500 m2 4.5-7.5). DE: no usable source (S13's 40-80 EUR
      # /m2 contradicts its own 100 m2 example); the old DE band is kept.
      market_band_at=(7.7, 22.5), market_band_de=(8, 24),
      confidence="low",
      note_keys=["leitungen_im_boden", "wasseranschluss_bauseits",
                 "winterfest_machen"],
      guided_form=[
          Q("flaeche", "Zu bewässernde Fläche", "number", unit="m2", affects="qty",
            default=250),
          Q("steuerung", "Steuerung", "choice", affects="variant",
            options=[("manuell", "Manuell"), ("automatik", "Zeitsteuerung"),
                     ("smart", "App- und wettergesteuert")],
            default="automatik"),
          # Both answers now print what each source needs and what is not in
          # the price: a backflow preventer on the drinking-water supply, a
          # pump on a well or cistern (gar-09, gar-18).
          Q("wasserquelle", "Wasserquelle", "choice", affects="note",
            options=[("hausanschluss", "Hausanschluss"), ("brunnen", "Brunnen"),
                     ("zisterne", "Zisterne")],
            default="hausanschluss",
            note_if={"hausanschluss": "rueckfluss_en1717",
                     "brunnen": "eigenwasser_pumpe", "zisterne": "eigenwasser_pumpe"})],
      operations=[
          # Per m2 (gar-03): pipes and sprinklers 2.5-6 EUR/m2, 0.02-0.04 h;
          # trenches 0.015-0.03 h, closed with their own soil (gar-02).
          Op("planung", "Verlegeplan und Einmessen", "m2", (0.006, 0.014)),
          Op("graben", "Gräben ziehen und schließen", "m2", (0.015, 0.030)),
          Op("rohre", "Rohre und Regner setzen", "m2", (0.020, 0.040),
             material_per_unit=(2.50, 6.00), waste_factor=0.08),
          # Once per system, not per m2: at 500 m2 the controller used to
          # cost 900-2,250 EUR in material alone. S8 Bewässerungscomputer
          # 585-975 EUR installed (gar-03).
          _fee("steuerung", "Steuergerät und Ventilbox, montiert",
               {"AT": [585, 975], "DE": [585, 975]})]),

    # ── Bauliche Anlagen ──────────────────────────────────────────────
    J(key="garten.pflaster", trade="garten", group=G, segment=S_PFL,
      label_de="Pflasterung (Betonstein)", unit="m2",
      setup_hours=(2.0, 4.0), typical_size=(25, 150),
      # AT 90-195: S2 projects incl. Unterbau, Pressbaum 50 m2 117-195,
      # Kindberg 100 m2 90-150, Graz 180 m2 108-180 (Gesamt 123-265 incl.
      # Randsteine). DE 70-160: S13 Betonpflaster inkl. Unterbau (net).
      market_band_at=(90, 195), market_band_de=(70, 160),
      confidence="medium",
      note_keys=["unterbau_tragfaehig", "abtransport"],
      guided_form=[
          Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=60),
          Q("belastung", "Belastung", "choice", affects="variant",
            options=[("fussweg", "Fußweg oder Terrasse"),
                     ("pkw", "PKW-Stellplatz oder Einfahrt"),
                     ("lkw", "Schwerlast")],
            default="pkw"),
          # gar-08: the two positions on almost every real paving quote.
          Q("altbelag", "Alter Belag", "choice", affects="variant",
            options=[("keiner", "Keiner, unbefestigter Boden"),
                     ("pflaster", "Altes Pflaster oder Platten"),
                     ("asphalt_beton", "Asphalt oder Beton")],
            default="keiner"),
          Q("rand", "Randeinfassung", "choice", affects="variant",
            options=[("neu", "Neue Randsteine setzen"),
                     ("vorhanden", "Vorhanden, bleibt")],
            default="neu"),
          Q("entwaesserung_vorhanden", "Entwässerung vorhanden", "bool",
            affects="note", default=False,
            note_if={"False": "entwaesserung", "True": "gefaelle"}),
          Q_LEITUNGEN],
      operations=[
          Op("aushub", "Aushub mit Minibagger", "m2", (0.09, 0.17),
             debris_kg_per_unit=(500, 750), debris_type="aushub"),
          # gar-01: the machines were in the label and nowhere in the price.
          # 2-4 EUR/m2 from a Microbagger at 160 EUR/day net (S14).
          Op("maschinen", "Minibagger und Rüttelplatte", "m2", (0.0, 0.0),
             kind="other", material_per_unit=(2.0, 4.0)),
          Op("unterbau", "Frostschutz und Tragschicht", "m2", (0.11, 0.20),
             material_per_unit=(12, 22)),
          Op("bettung", "Splittbettung", "m2", (0.05, 0.11),
             material_per_unit=(3, 6)),
          Op("pflastern", "Pflaster verlegen und rütteln", "m2", (0.28, 0.52),
             material_per_unit=(18, 38), waste_factor=0.05),
          # S2: Randsteine 30-90 EUR/m installed. Priced per m2 of paving at
          # an assumed 0.5 lfm of edge per m2 (a 25 x 3.5 m drive has 0.57,
          # a square terrace 0.4); the label says so, and the pro corrects
          # the quantity where the edge is longer or shorter.
          Op("rand", "Randeinfassung setzen (ca. 0,5 lfm je m² Fläche)", "m2",
             (0.0, 0.0), kind="other", material_per_unit=(15, 45)),
          # S2: removing old paving 30-70 EUR/m2, asphalt or concrete
          # (11-15 cm) 40-140 EUR/m2, both all-in. Only with that answer.
          Op("altpflaster", "Altpflaster aufnehmen und entsorgen", "m2",
             (0.0, 0.0), kind="other", material_per_unit=(30, 70)),
          Op("altasphalt", "Asphalt oder Beton aufbrechen und entsorgen", "m2",
             (0.0, 0.0), kind="other", material_per_unit=(40, 140))]),

    J(key="garten.terrasse_holz", trade="garten", group=G, segment=S_GALA,
      label_de="Holz- oder WPC-Terrasse bauen", unit="m2",
      setup_hours=(2.0, 3.5), typical_size=(12, 45),
      # AT 90-190: S6 komplett inkl. UK (projects 118-200). DE 90-180: S13
      # WPC/Holzterrasse (net). Was 204-212, above both; hours and decking
      # material cut.
      market_band_at=(90, 190), market_band_de=(90, 180),
      confidence="medium",
      note_keys=["unterbau_tragfaehig", "gefaelle"],
      guided_form=[
          Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=25),
          Q("material", "Belag", "choice", affects="variant",
            options=[("laerche", "Lärche"), ("bangkirai", "Bangkirai"),
                     ("wpc", "WPC")],
            default="wpc",
            note_if={"laerche": "holzpflege_intervall", "bangkirai": "holzpflege_intervall"}),
          # audit: one question. "Betonplatte" beside "Punktfundamente" could
          # both be ticked, and the slab was then priced with foundations.
          Q("unterkonstruktion", "Unterkonstruktion", "choice", affects="variant",
            options=[("splitt", "Auf Splitt und Platten"),
                     ("stelzlager", "Auf Erdreich, mit Stelzlagern"),
                     ("punktfundamente", "Auf Erdreich, mit Punktfundamenten"),
                     ("platte", "Auf bestehender Betonplatte")],
            default="stelzlager")],
      operations=[
          Op("unterbau", "Untergrund herstellen", "m2", (0.15, 0.30),
             material_per_unit=(8.00, 18.00),
             debris_kg_per_unit=(60, 160), debris_type="aushub"),
          Op("unterkonstruktion", "Unterkonstruktion setzen und ausrichten", "m2",
             (0.25, 0.45), material_per_unit=(12.00, 24.00)),
          Op("belag", "Dielen verlegen und verschrauben", "m2", (0.35, 0.60),
             material_per_unit=(40.00, 80.00), waste_factor=0.08)]),

    J(key="garten.zaun", trade="garten", group=G, segment=S_GALA,
      label_de="Zaun setzen", unit="lfm",
      setup_hours=(1.5, 2.5), typical_size=(20, 100),
      # audit. DE 75-150: S13 (net). AT 36-115: the S7 projects nearest the
      # app's 60 m, Villach 45 m 1,620-2,700, Mauerbach 100 m 3,600-6,000,
      # Bürmoos 90 m 2,700-4,500, Gerasdorf 30 m 2,070-3,450. The job asked 94
      # EUR/lfm for 100 m in Austria, so Austria works with 0.55 of the hours.
      market_band_at=(36, 115), market_band_de=(75, 150),
      hours_factor={"AT": 0.55}, confidence="medium",
      note_keys=["grenzabstand", "leitungen_im_boden"],
      guided_form=[
          Q("laenge", "Zaunlänge", "number", unit="lfm", affects="qty", default=50),
          Q("hoehe", "Höhe", "choice", affects="variant",
            options=[("100", "100 cm"), ("150", "150 cm"), ("200", "200 cm")],
            default="150"),
          # Was a yes/no that only printed "Tore … gesondert angeboten"
          # (gar-09). The gate is a price of its own, once per fence.
          Q("tor", "Tor oder Gartentür", "choice", affects="variant",
            options=[("kein", "Kein Tor"),
                     ("einfluegelig", "Gartentür, einflügelig"),
                     ("zweifluegelig", "Tor, zweiflügelig"),
                     ("schiebetor", "Schiebetor"),
                     ("einfluegelig_elektrisch", "Gartentür, einflügelig, mit Antrieb"),
                     ("schiebetor_antrieb", "Schiebetor mit Antrieb")],
            default="kein",
            note_if={"einfluegelig": "tor_standard", "zweifluegelig": "tor_standard",
                     "schiebetor": "tor_standard", "einfluegelig_elektrisch": "tor_antrieb",
                     "schiebetor_antrieb": "tor_antrieb"})],
      operations=[
          Op("fundamente", "Pfosten setzen und betonieren", "lfm", (0.30, 0.55),
             material_per_unit=(8, 16),
             debris_kg_per_unit=(40, 90), debris_type="aushub"),
          # audit: clean-invoice's material for a Doppelstabmatte, 30-70 EUR
          # gross = 25-59 net (middle 42), is mats, posts and concrete
          # together; 22-45 beside the concrete line sat above it.
          Op("matten", "Doppelstabmatten montieren", "lfm", (0.20, 0.40),
             material_per_unit=(18, 36)),
          _fee("tor_einfluegelig", "Gartentür einflügelig, handbetätigt",
               {"AT": [550, 550], "DE": [550, 550]}),
          _fee("tor_zweifluegelig", "Tor zweiflügelig, handbetätigt",
               {"AT": [1000, 1000], "DE": [1000, 1000]}),
          _fee("tor_schiebetor", "Schiebetor, handbetätigt",
               {"AT": [2000, 2000], "DE": [1400, 1400]}),
          _fee("tor_einfluegelig_elektrisch", "Gartentür einflügelig mit Antrieb",
               {"AT": [1400, 1400], "DE": [1400, 1400]}),
          _fee("tor_schiebetor_antrieb", "Schiebetor mit Antrieb",
               {"AT": [3000, 3000], "DE": [2100, 2100]})]),

    J(key="garten.sichtschutz", trade="garten", group=G, segment=S_GALA,
      label_de="Sichtschutzwand montieren", unit="lfm",
      setup_hours=(1.2, 2.2), typical_size=(6, 30),
      # DE 115-255: S16 WPC-Sichtschutz. AT: no source; old band kept.
      market_band_at=(90, 230), market_band_de=(115, 255),
      confidence="low",
      note_keys=["grenzabstand", "windlast_fest"],
      guided_form=[
          Q("laenge", "Länge", "number", unit="lfm", affects="qty", default=12),
          Q("material", "Material", "choice", affects="variant",
            options=[("holz", "Holz"), ("wpc", "WPC"), ("glas_alu", "Glas oder Alu")],
            default="wpc", note_if={"holz": "holzpflege_intervall"}),
          Q("hoehe", "Höhe", "choice", affects="variant",
            options=[("150", "150 cm"), ("180", "180 cm"), ("200", "200 cm")],
            default="180"),
          Q_LEITUNGEN],
      operations=[
          Op("fundamente", "Punktfundamente setzen", "lfm", (0.45, 0.85),
             material_per_unit=(12, 24),
             debris_kg_per_unit=(60, 130), debris_type="aushub"),
          Op("montage", "Pfosten und Elemente montieren", "lfm", (0.50, 0.95),
             material_per_unit=(55, 130), waste_factor=0.05)]),

    # Only baskets and fill are priced, so the label no longer promises a
    # Trockenmauer (gar-17).
    J(key="garten.mauer_gabione", trade="garten", group=G, segment=S_GALA,
      label_de="Gabionenmauer", unit="m2",
      setup_hours=(2.0, 3.5), typical_size=(6, 35),
      # AT 200-513 EUR/m2: S9 Wien 9 x 1.3 m 3,600-6,000 (308-513), 6.5 x
      # 1.8 m incl. Montage 2,340-3,900 (200-333). DE: S16 prices per lfm
      # (120-340), not per m2 of face, so no DE band (audit). The S9 projects
      # are fences of at most 25 cm; the wall here is 50 cm, so the AT figure
      # is a neighbour, not a match: confidence low.
      market_band_at=(200, 513), market_band_de=None,
      offer_without_band=["DE"], confidence="low",
      note_keys=["unterbau_tragfaehig", "abtransport"],
      guided_form=[
          Q("flaeche", "Ansichtsfläche", "number", unit="m2", affects="qty", default=15),
          Q("funktion", "Funktion", "choice", affects="variant",
            options=[("gestaltung", "Gestaltung, frei stehend"),
                     ("stuetz", "Stützmauer, Geländesprung")],
            default="gestaltung", note_if={"stuetz": "statik_stuetzmauer"}),
          # Half the depth is half the stone and a narrower basket (est.).
          Q("mg_dicke", "Mauerdicke", "choice", affects="variant",
            options=[("mauer_50", "Etwa 50 cm (Mauer)"),
                     ("zaun_25", "Bis 25 cm (Gabionenzaun)")],
            default="mauer_50",
            uplift={"zaun_25": (-0.45, -0.30)}, uplift_ops={"zaun_25": ["fuellen", "fundament"]},
            material_uplift={"zaun_25": (-0.50, -0.35)},
            material_uplift_ops={"zaun_25": ["aufbau", "fuellen"]},
            debris_uplift={"zaun_25": (-0.40, -0.30)}),
          Q_LEITUNGEN],
      operations=[
          Op("fundament", "Fundament herstellen", "m2", (0.55, 1.00),
             material_per_unit=(22, 45),
             debris_kg_per_unit=(280, 600), debris_type="aushub"),
          Op("aufbau", "Körbe stellen und ausrichten", "m2", (0.50, 0.95),
             material_per_unit=(35, 70)),
          Op("fuellen", "Füllsteine einbringen", "m2", (0.70, 1.30),
             material_per_unit=(45, 95), waste_factor=0.05)]),

    J(key="garten.drainage", trade="garten", group=G, segment=S_GALA,
      label_de="Drainage verlegen", unit="lfm",
      setup_hours=(1.5, 3.0), typical_size=(10, 60),
      # DE 50-150: S19 Drainage Fachbetrieb per lfm. AT: no source; old band.
      market_band_at=(45, 130), market_band_de=(50, 150),
      confidence="low",
      note_keys=["leitungen_im_boden", "entwaesserung", "abtransport",
                 "draenung_gebaeude"],
      guided_form=[
          Q("laenge", "Länge", "number", unit="lfm", affects="qty", default=25),
          Q("tiefe", "Grabentiefe", "choice", affects="variant",
            options=[("bis_60", "Bis 60 cm"), ("bis_100", "60 bis 100 cm"),
                     ("ueber_100", "Über 100 cm")],
            default="bis_100"),
          # The default "Sickerschacht" was in no line of the price (gar-09).
          # No source prices one, so the quote now says it is not included.
          Q("ableitung", "Ableitung", "choice", affects="note",
            options=[("sickerschacht", "Sickerschacht"), ("kanal", "Kanalanschluss"),
                     ("gelaende", "Freies Gefälle")],
            default="sickerschacht",
            note_if={"sickerschacht": "sickerschacht_separat",
                     "kanal": "kanalanschluss_genehmigung"}),
          Q("dr_schaechte", "Anzahl Kontroll- und Spülschächte", "number", unit="Stk",
            affects="variant", default=2,
            help_de="An jedem Richtungswechsel einer; für 20 m sind zwei üblich.")],
      operations=[
          # Only the soil the pipe and filter gravel displace leaves; the rest
          # goes back in under "Graben schließen und verdichten" (gar-02).
          Op("graben", "Graben ausheben", "lfm", (0.35, 0.70),
             debris_kg_per_unit=(150, 270), debris_type="aushub"),
          Op("verlegen", "Rohr, Vlies und Filterkies einbringen", "lfm", (0.30, 0.60),
             material_per_unit=(14, 30), waste_factor=0.05),
          Op("schliessen", "Graben schließen und verdichten", "lfm", (0.20, 0.40)),
          # S19: Kontrollschacht about 110 EUR each, one at every change of
          # direction; its 20 m example has two (audit: one for any length).
          Op("kontrollschacht", "Kontroll- und Spülschacht", "Stk", (0.0, 0.0), kind="other",
             material_per_unit=(110, 110), qty_from="dr_schaechte")]),

    J(key="garten.treppe_aussen", trade="garten", group=G, segment=S_PFL,
      label_de="Außentreppe bauen", unit="Stufe",
      setup_hours=(1.5, 2.5), typical_size=(3, 12),
      # DE 170-350 per step: S18 8 Beton-Blockstufen 80 cm incl. foundation
      # 1,495.58-1,648.86 EUR net = 187-206 per step, 13.02 h = 1.63 h per
      # step; widened up for wider steps and dearer regions (gar-07). AT
      # 180-450: S10 Hörgas 5-6 steps 1,350-2,250.
      market_band_at=(180, 450), market_band_de=(170, 350),
      confidence="medium",
      note_keys=["unterbau_tragfaehig", "gefaelle", "treppe_gelaender"],
      guided_form=[
          Q("stufen", "Anzahl Stufen", "number", unit="Stufe", affects="qty", default=5),
          Q("material", "Material", "choice", affects="variant",
            options=[("betonstein", "Legestufen aus Betonstein"),
                     ("naturstein", "Naturstein"),
                     ("blockstufen", "Blockstufen aus Beton")],
            default="blockstufen"),
          # S18's example is 80 cm wide; the price follows the width.
          Q("breite", "Stufenbreite", "choice", affects="variant",
            options=[("bis_100", "Bis 100 cm"), ("bis_150", "100 bis 150 cm"),
                     ("ueber_150", "Über 150 cm")],
            default="bis_100")],
      operations=[
          # 0.3-0.5 / 0.4-0.7 / 0.5-0.9 h per step (was 2.1-4.0 h in all),
          # against S18's 1.63 h per step incl. foundation (gar-07).
          Op("aushub", "Aushub und Planum", "Stufe", (0.30, 0.50),
             debris_kg_per_unit=(320, 700), debris_type="aushub"),
          Op("fundament", "Fundament und Tragschicht", "Stufe", (0.40, 0.70),
             material_per_unit=(28, 60)),
          # Beton-Blockstufe 100 cm 35-75 EUR (review, step 19).
          Op("setzen", "Stufen setzen und ausrichten", "Stufe", (0.50, 0.90),
             material_per_unit=(35, 75), waste_factor=0.05)]),

    J(key="garten.pool", trade="garten", group=G, segment=S_POOL,
      label_de="Pool einbauen (GFK-Becken, Standard)", unit="Stk",
      setup_hours=(4.0, 8.0), typical_size=(1, 1), band_basis="total",
      # DE 15,000-50,000: S15 GFK incl. Einbau 6 x 3 m 15-35k, 8 x 4 m
      # 20-50k (the default is 6 x 3 to 8 x 4). AT: S5 300-600 EUR/m2 of
      # water surface (3 x 6 Graz 8,100-13,500) is far below every other
      # figure and below S13's DE 300-500 net. The old AT band (18-45k) was
      # not from an Austrian page, so Austria shows none (audit); the price
      # does not move until an Austrian offer is at hand.
      market_band_at=None, market_band_de=(15000, 50000),
      offer_without_band=["AT"], confidence="low",
      note_keys=["pool_untergrund", "genehmigung_bau", "leitungen_im_boden"],
      guided_form=[
          Q("groesse", "Beckengröße", "choice", affects="variant",
            options=[("klein", "Bis 6 x 3 m"), ("mittel", "6 x 3 bis 8 x 4 m"),
                     ("gross", "Über 8 x 4 m")],
            default="mittel"),
          Q("technik", "Technik", "choice", affects="variant",
            options=[("basis", "Filter und Pumpe"),
                     ("komfort", "Mit Heizung"),
                     ("premium", "Heizung, Abdeckung, Gegenstromanlage")],
            default="komfort"),
          Q("aushub_abtransport", "Aushub", "choice", affects="note",
            options=[("abtransport", "Wird abtransportiert"),
                     ("verbleibt", "Verbleibt am Grundstück")],
            default="abtransport", note_if={"verbleibt": "aushub_verbleibt"}),
          Q("po_kran", "Kran zum Einheben nötig", "bool", affects="variant", default=True,
            drops={"False": ["kran"]})],
      operations=[
          Op("aushub", "Baugrube ausheben", "Stk", (14, 26),
             debris_kg_per_unit=(40000, 70000), debris_type="aushub"),
          # audit: slab, backfill and crane were in the note and in no line.
          # S15's example: Betonplatte 2,400, Hinterfüllung 1,500, Kran 800.
          # They come out of the basin's lump, so the total stays.
          Op("bodenplatte", "Betonplatte unter dem Becken", "Stk", (0, 0), kind="other",
             material_per_unit=(2400, 2400)),
          Op("becken", "Becken inkl. Technik", "Stk", (0, 0), kind="material",
             material_per_unit=(8200, 19400)),
          Op("hinterfuellung", "Hinterfüllen und verdichten", "Stk", (0, 0), kind="other",
             material_per_unit=(1500, 1500)),
          _fee("kran", "Kran zum Einheben des Beckens", {"AT": [800, 800], "DE": [800, 800]}),
          Op("einbau", "Einbau, Verrohrung, Technikraum", "Stk", (45, 90)),
          Op("umgebung", "Randgestaltung", "Stk", (12, 26),
             material_per_unit=(1200, 3500))]),
]


def _narrow(jobs, spread=0.25):
    """Hours ranges to about +/-25 % around their middle (gar-11).

    The ranges were 2.2-4.8x wide end to end; E10 stopped the rate spread
    multiplying the hours spread, and this narrows the hours themselves. The
    middle — what the positions are priced at and what the bands check —
    does not move, so no band result changes.
    """
    def n(r):
        lo, hi = r
        mid = (lo + hi) / 2
        if not mid or hi <= mid * (1 + spread):
            return r
        return (round(mid * (1 - spread), 6), round(mid * (1 + spread), 6))
    for j in jobs:
        j.setup_hours = n(j.setup_hours)
        for o in j.operations:
            o.hours_per_unit = n(o.hours_per_unit)


_narrow(GARTEN_DEEP)

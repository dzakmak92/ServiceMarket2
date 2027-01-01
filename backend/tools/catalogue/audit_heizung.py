"""Heizung, Solar and Rauchfangkehrer audit (1 January 2027): jobs the three
trades were missing.

A business sees only the catalogue of its own trades. Where a job belongs to
two of them (the gas check, the inverter swap, cleaning a stove) the second
trade gets a twin: the same lines and questions under its own key and rate.

**Bands.** Only where a page prices the job in that country. Pages were opened
on 1 January 2027, except those marked "checker": they refuse automatic
readers here and were opened by the audit's checker. A page that does not
state its VAT gives the lower end / 1.19 and the upper end as it stands.
Where a country has no page the band stays None, the confidence is "low" and
the country is in `offer_without_band`: the card then shows no market range.

**Hours.** No page states working times except where noted. Every hour range
is an estimate of this audit, fitted to the band where there is one. Material
without a page is an estimate too. Both are corrected by the business's own
accepted quotes.

**Tariffs.** In Austria each Land sets a maximum tariff for chimney sweeps, in
Germany the KÜO fixes the official inspection. Those lines are the tariff
divided by the trade's catalogue rate (AT 49.00, DE 60.00 EUR/h) and carry
`rate_trade`, so the business's own hourly rate does not move them.

**Keys.** Question keys are prefixed per job and priced inline; alljobs.py
asserts that no key here is priced in `pricing.PRICING`.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from sanitaer_gold_b import S as _s
from audit_sanitaer import GASPRUEFUNG, _mat, _menge, _num, _pick, _yes, _zeit
from audit_elektrik import NOTSTROM as _EL_NOTSTROM, WECHSELRICHTER as _EL_WR
from solar_gold import PV_CHECK

TRADES = {"heizung": ("Heizung", "Heizungsinstallateur"),
          "solar": ("Erneuerbare Energien", "Solarteur"),
          "rauchfangkehrer": ("Dacharbeiten", "Schornsteinfeger")}
BOTH = ("AT", "DE")


def _job(trade, key, label, unit, **kw):
    kw.setdefault("messy", False)
    kw.setdefault("setup_hours", (0.0, 0.0))
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if unit in ("Stk", "psch"):
        kw.setdefault("band_basis", "total")
    # The 66.48 EUR of schema.MIN_CALLOUT_NET are Vienna's yearly minimum tariff,
    # no call-out fee: only the yearly job may add them.
    if trade == "rauchfangkehrer" and key != "kehrung_tarif":
        kw.setdefault("no_min_callout", True)
    at, de = kw.pop("at", None), kw.pop("de", None)
    offer = kw.pop("offer", BOTH)
    group, seg = TRADES[trade]
    return J(key=f"{trade}.{key}", trade=trade, group=group, segment=kw.pop("segment", seg),
             label_de=label, unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de))
                                 if b is None and c in offer], **kw)


def _twin(job, trade, key, **kw):
    """`job` for a second trade: same lines and questions, its own key."""
    group, seg = TRADES[trade]
    kw.setdefault("no_min_callout", False)
    return replace(job, key=f"{trade}.{key}", trade=trade, group=group, segment=seg, **kw)


WIEN = _s("https://www.wko.at/wien/gewerbe-handwerk/lgbla-wi-20251209-66-kehrtarif-2026.pdf",
          "Kehrtarif 2026: Objekttarif 39,96, Wohnung 13,41, Fang bis 400 cm² 3,11/1,96 je m, "
          "bis 2.000 cm² 5,60/3,25 je m, Mindestjahrestarif 79,77; Kamera 142,01 + 3,11 je m; "
          "Ausschlagen 314,00 + 3,06 je m; Luftzahlmessung 32,76", "Tarif", "2025-12-09",
          "gross", "AT")
W42 = "https://42watt.de/magazin/schornsteinfeger-kosten"
MJ_NEU = "https://meister-job.de/was-kosten-schornstein-nachtraeglich-einbauen/"
CI_HK = "https://www.clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten"
SH = ("https://www.schwaebisch-hall.de/kosten-und-kredit/kosten-haustechnik/"
      "neue-heizung-kosten.html")
IKB = ("https://www.ikb.at/fileadmin/user_upload/Dokumente/Energie/Energieservices/"
       "2026_Preisblatt_Zusatzleistungen_Energieservices.pdf")
PI = "https://www.photovoltaik.info/"


def _t(gross):
    """Vienna's maximum tariff (gross) as hours at the AT rate."""
    h = gross / 1.2 / 49.0
    return (round(h, 4), round(h, 4))


def _aw(n):
    """KÜO Arbeitswerte (1.40 EUR net) as hours at the DE rate."""
    return (round(n * 1.40 / 60.0, 5), round(n * 1.40 / 60.0, 5))


_SWEEP = {"rate_trade": "rauchfangkehrer"}

# ══ Rauchfangkehrer ═══════════════════════════════════════════════════════

# The Austrian yearly tariff: Vienna's maximum, position by position. Default
# (one flat, 10 m, central heating) 39.96 + 13.41 + 31.10 = 84.47 gross = 70.39
# net; below 79.77 gross the Mindestjahrestarif applies (min. call-out 66.48).
_FANG = lambda g: (round(g / 3.11 - 1, 4),) * 2  # noqa: E731
KEHRUNG_TARIF = _job(
    "rauchfangkehrer", "kehrung_tarif", "Kehrung und Überprüfung nach Jahrestarif", "Stk",
    offer=("AT",), sources=[WIEN], note_keys=["kehrtarif_land"],
    guided_form=[
        _pick("kt_land", "Bundesland", [("wien", "Wien"), ("anderes", "Anderes Bundesland")],
              "wien", affects="note", note_if={"anderes": "kehrtarif_anderes_land"}),
        _num("kt_einheiten", "Wohnungen oder Betriebe am Kamin", "Stk", 1),
        _num("kt_meter", "Länge aller Kamine zusammen", "lfm", 10),
        _pick("kt_fang", "Kamin und Heizung",
              [("klein_zentral", "Bis 400 cm², Zentralheizung"),
               ("klein_einzel", "Bis 400 cm², Einzelofen oder Therme"),
               ("gross_zentral", "Über 400 cm², Zentralheizung"),
               ("gross_einzel", "Über 400 cm², Einzelofen oder Therme")], "klein_zentral",
              uplift={"klein_einzel": _FANG(1.96), "gross_zentral": _FANG(5.60),
                      "gross_einzel": _FANG(3.25)},
              uplift_ops={k: ["fang"] for k in ("klein_einzel", "gross_zentral",
                                                "gross_einzel")}),
        _num("kt_weitere", "Weitere Kehrungen im Jahr (Kaminlänge mal Anzahl)", "lfm", 0,
             ignored_if={"kt_fang": ["gross_zentral", "gross_einzel"]}),
        _num("kt_weitere_gross", "Weitere Kehrungen über 400 cm² (Kaminlänge mal Anzahl)",
             "lfm", 0, ignored_if={"kt_fang": ["klein_zentral", "klein_einzel"]}),
        _num("kt_verbindung", "Verbindungsstücke reinigen", "lfm", 0),
        _num("kt_ueber26", "Heizgeräte über 26 bis 50 kW", "Stk", 0),
        _yes("kt_luftzahl", "Luftzahlmessung am Gasgerät", "luftzahl"),
        _num("kt_luftzahl_mehr", "Weitere Gasgeräte in derselben Wohnung", "Stk", 0),
        _yes("kt_kessel", "Heizkessel von Hand reinigen (bis 26 kW)", "kessel"),
        _num("kt_ausser", "Unbenützte Kamine bestätigen", "Stk", 0)],
    operations=[
        Op("objekt", "Objekttarif", "Stk", _t(39.96), **_SWEEP),
        Op("einheit", "Überprüfung je Wohnung oder Betrieb", "Stk", _t(13.41),
           qty_from="kt_einheiten", **_SWEEP),
        Op("fang", "Kamin kehren und überprüfen", "lfm", _t(3.11), qty_from="kt_meter",
           **_SWEEP),
        Op("weitere", "Weitere Kehrung", "lfm", _t(1.56), qty_from="kt_weitere", **_SWEEP),
        Op("weitere_gross", "Weitere Kehrung über 400 cm²", "lfm", _t(2.79),
           qty_from="kt_weitere_gross", **_SWEEP),
        Op("verbindung", "Verbindungsstück reinigen", "lfm", _t(2.08), qty_from="kt_verbindung",
           **_SWEEP),
        Op("ueber26", "Überprüfung Heizgerät über 26 bis 50 kW", "Stk", _t(22.55),
           qty_from="kt_ueber26", **_SWEEP),
        Op("luftzahl", "Luftzahlmessung", "Stk", _t(32.76), **_SWEEP),
        Op("luftzahl_mehr", "Luftzahlmessung, weiteres Gasgerät", "Stk", _t(10.01),
           qty_from="kt_luftzahl_mehr", **_SWEEP),
        Op("kessel", "Heizkessel mit Handwerkzeug reinigen", "Stk", _t(36.47), **_SWEEP),
        Op("ausser", "Nichtbenützung bestätigen und Kamin bezeichnen", "Stk",
           _t(19.94 + 5.87), qty_from="kt_ausser", **_SWEEP)])

# DE: meister-job (VAT not stated) sweep's advice, calculation and acceptance
# 40-150, on average 100, up to 200. Austria: Land rules, no page.
ABNAHME = _job(
    "rauchfangkehrer", "abnahme", "Abnahme einer Feuerstätte mit Befund", "Stk",
    de=(34, 200), setup_hours=(0.2, 0.4), setup_label_de="Anfahrt",
    sources=[_s(MJ_NEU, "Beratung, Querschnittsberechnung und Abnahme 40–150 €, Ø 100 €, "
                "bis 200 €", "Stk", "2027-01", "unknown", "DE")],
    note_keys=["abnahme_maengel", "abnahme_zustaendig_de"],
    guided_form=[
        _pick("ab_anlass", "Anlass",
              [("neu", "Neue Feuerstätte"), ("tausch", "Gerät wurde getauscht"),
               ("wieder", "Kamin wird wieder benutzt")], "neu", affects="note",
              note_if={"wieder": "abnahme_wieder"}),
        _pick("ab_brennstoff", "Brennstoff",
              [("gas", "Gas"), ("oel", "Öl"), ("fest", "Holz oder Pellets")], "gas",
              adds={"fest": ["abstand"]}),
        _yes("ab_rohbau", "Vorabprüfung, bevor alles verkleidet ist", "rohbau"),
        _yes("ab_dichtheit", "Dichtheit des Kamins messen", "dichtheit"),
        _yes("ab_berechnung", "Querschnitt des Kamins berechnen", "berechnung")],
    operations=[
        Op("pruefung", "Feuerstätte, Verbindungsstück und Kamin prüfen", "Stk", (0.5, 1.0)),
        Op("abstand", "Abstände zu brennbaren Bauteilen und Zuluft prüfen", "Stk", (0.1, 0.2)),
        Op("rohbau", "Vorabprüfung mit eigenem Termin", "Stk", (0.5, 0.8)),
        Op("dichtheit", "Dichtheitsprüfung des Kamins", "Stk", (0.5, 1.0)),
        Op("berechnung", "Berechnung nach EN 13384", "Stk", (0.7, 1.1), uplift_exempt=True),
        Op("befund", "Befund ausstellen", "Stk", (0.25, 0.5), uplift_exempt=True)])

# DE: 42watt, a single gas visit 50-100; fine dust from 210 net at one firm.
ABGASMESSUNG = _job(
    "rauchfangkehrer", "abgasmessung", "Abgasmessung mit Messprotokoll", "Stk",
    de=(42, 100), setup_hours=(0.2, 0.4), setup_label_de="Anfahrt",
    sources=[_s(W42, "Einzeltermin Gas 50–100 €; Feinstaubmessung ab 210 € netto", "Stk",
                "2026-12-22", "unknown", "DE"), WIEN],
    note_keys=["messung_grenzwert"],
    band_by_answer={"am_brennstoff": {"fest": {"AT": None, "DE": None},
                                      "oel": {"AT": None, "DE": None}}},
    guided_form=[
        _pick("am_brennstoff", "Brennstoff",
              [("gas", "Gas"), ("oel", "Öl"), ("fest", "Holz oder Pellets (mit Feinstaub)")],
              "gas", drops={"fest": ["messung"]}, adds={"fest": ["staub"], "oel": ["russ"]}),
        _num("am_weitere", "Weitere Geräte am selben Ort", "Stk", 0),
        _yes("am_co_raum", "Kohlenmonoxid im Raum mitmessen", "co_raum")],
    operations=[
        Op("messung", "Abgaswerte messen", "Stk", (0.4, 0.7)),
        Op("russ", "Rußzahl und Ölderivate bestimmen", "Stk", (0.2, 0.3)),
        Op("staub", "Feinstaub und Kohlenmonoxid messen", "Stk", (1.8, 2.6),
           material_per_unit=(20, 40)),
        Op("weitere", "Messung am weiteren Gerät", "Stk", (0.3, 0.5), qty_from="am_weitere"),
        Op("co_raum", "Kohlenmonoxid im Raum messen", "Stk", (0.1, 0.2)),
        Op("protokoll", "Messprotokoll schreiben", "Stk", (0.15, 0.3), uplift_exempt=True)])

# Vienna 314.00 + 3.06 per metre gross = 5.34 h + 0.052 h/m at 49.00.
AUSSCHLAGEN = _job(
    "rauchfangkehrer", "ausschlagen", "Kamin ausschlagen oder ausbrennen", "Stk",
    sources=[WIEN], note_keys=["tarif_land_at", "ausbrennen_sicherheit"],
    guided_form=[
        _pick("au_art", "Verfahren", [("ausschlagen", "Ausschlagen (mechanisch)"),
                                      ("ausbrennen", "Ausbrennen")], "ausschlagen",
              adds={"ausbrennen": ["wache"]}),
        _num("au_meter", "Länge des Kamins", "lfm", 10),
        _yes("au_kamera", "Kamin danach mit der Kamera prüfen", "kamera")],
    operations=[
        Op("arbeit", "Glanzruß aus dem Kamin entfernen", "Stk", (4.8, 5.88)),
        Op("meter", "Zuschlag je Meter Kamin", "lfm", (0.052, 0.052), qty_from="au_meter"),
        Op("wache", "Brandwache und Nachkontrolle", "Stk", (1.0, 2.0)),
        Op("kamera", "Kamin mit der Kamera prüfen", "Stk", (1.0, 1.4),
           material_per_unit=(30, 40))])

# Vienna 142.01 + 3.11 per metre gross = 118.34 + 2.59 net.
KAMERA = _job(
    "rauchfangkehrer", "kamera", "Kamin mit der Kamera prüfen", "Stk",
    setup_hours=(0.2, 0.4), setup_label_de="Anfahrt", sources=[WIEN],
    note_keys=["tarif_land_at", "kamera_sanierung"],
    guided_form=[
        _num("ka_meter", "Länge des Kamins", "lfm", 10),
        _pick("ka_grund", "Warum wird geprüft?",
              [("zug", "Der Ofen zieht schlecht"), ("feucht", "Feuchte oder braune Flecken"),
               ("kauf", "Hauskauf oder neuer Ofen"), ("brand", "Nach einem Kaminbrand")],
              "zug", affects="note", note_if={"brand": "kaminbrand_sperre"}),
        _yes("ka_bericht", "Schriftlicher Bericht mit Bildern", "bericht")],
    operations=[
        Op("kamera", "Kamin mit der Kamera prüfen", "Stk", (1.2, 1.6),
           material_per_unit=(30, 40)),
        Op("meter", "Zuschlag je Meter Kamin", "lfm", (0.053, 0.053), qty_from="ka_meter"),
        Op("bericht", "Bericht mit Bildern schreiben", "Stk", (0.5, 1.0), uplift_exempt=True)])

# DE only: in Austria the tariff line `kessel` of `kehrung_tarif` is the same
# work, and a visit of its own would cost more than the tariff allows.
KESSEL_REINIGEN = _job(
    "rauchfangkehrer", "kessel_reinigen", "Heizkessel reinigen", "Stk", offer=("DE",),
    setup_hours=(0.2, 0.4), setup_label_de="Anfahrt", note_keys=["reinigung_keine_wartung"],
    guided_form=[
        _pick("kr_kessel", "Kessel", [("holz", "Holz- oder Pelletkessel"), ("oel", "Ölkessel")],
              "holz", uplift={"oel": (-0.20, -0.10)}),
        _num("kr_kw", "Leistung über 26 kW hinaus", "kW", 0),
        _yes("kr_rohr", "Rauchrohr mitreinigen", "rohr")],
    operations=[
        Op("reinigen", "Brennraum und Heizflächen reinigen", "Stk", (0.9, 1.5),
           material_per_unit=(3, 8)),
        Op("groesse", "Mehraufwand für größere Kessel", "kW", (0.007, 0.010), qty_from="kr_kw"),
        Op("rohr", "Rauchrohr abnehmen und reinigen", "Stk", (0.3, 0.5))])

# DE only, like the boiler: Vienna's tariff item 8a (36.47 gross, "Heizkesseln
# (Feuerstätten)") may cap it. An Austrian Heizung business has its own twin.
OFEN_REINIGEN = _job(
    "rauchfangkehrer", "ofen_reinigen", "Ofen reinigen und warten", "Stk", offer=("DE",),
    setup_hours=(0.3, 0.5), setup_label_de="Anfahrt",
    note_keys=["ofen_kalt", "ofen_teile"],
    guided_form=[
        _pick("or_ofen", "Ofen", [("kaminofen", "Kaminofen"), ("pellet", "Pelletofen"),
                                  ("kachelofen", "Kachelofen")], "kaminofen",
              uplift={"pellet": (0.45, 0.60), "kachelofen": (0.25, 0.60)},
              uplift_ops={"pellet": ["reinigen"], "kachelofen": ["reinigen"]}),
        _yes("or_rohr", "Rauchrohr mitreinigen", "rohr"),
        _yes("or_dichtung", "Türdichtung erneuern", "dichtung"),
        _yes("or_schamott", "Schamottsteine im Brennraum tauschen", "schamott")],
    operations=[
        Op("reinigen", "Brennraum, Züge und Scheibe reinigen, Funktion prüfen", "Stk",
           (0.8, 1.3), material_per_unit=(5, 12)),
        Op("rohr", "Rauchrohr abnehmen und reinigen", "Stk", (0.3, 0.5)),
        Op("dichtung", "Türdichtung erneuern", "Stk", (0.3, 0.5), material_per_unit=(15, 35)),
        Op("schamott", "Schamottsteine tauschen", "Stk", (1.5, 3.0),
           material_per_unit=(60, 180))])

# KÜO Anlage 3 (1.40 EUR per Arbeitswert since 21.01.2025, 42watt): building
# 11.7, further unit 4.0, fireplace 6.0, notice 10.0; travel is in the first.
# One gas boiler: 27.7 AW = 38.78 net = 46.15 gross, as the page computes it.
FEUERSTAETTENSCHAU = _job(
    "rauchfangkehrer", "feuerstaettenschau", "Feuerstättenschau mit Bescheid", "Stk",
    offer=("DE",),
    sources=[_s(W42, "KÜO: 1,40 € je Arbeitswert; Grundwert 11,7, weitere Einheit 4,0, "
                "Feuerstätte 6,0, Bescheid 10,0 AW; Haus mit Gastherme 46,15 € brutto", "AW",
                "2026-12-22", "net", "DE")],
    note_keys=["fss_hoheitlich"],
    guided_form=[
        _num("fs_feuer", "Anzahl Feuerstätten", "Stk", 1),
        _num("fs_einheiten", "Weitere Wohnungen im Haus", "Stk", 0),
        _num("fs_holz", "Holzfeuchte messen, Anzahl Öfen", "Stk", 0)],
    operations=[
        Op("grund", "Feuerstättenschau, Grundwert je Gebäude", "Stk", _aw(11.7), **_SWEEP),
        Op("feuer", "Zuschlag je Feuerstätte", "Stk", _aw(6.0), qty_from="fs_feuer", **_SWEEP),
        Op("einheit", "Zuschlag je weitere Wohnung", "Stk", _aw(4.0), qty_from="fs_einheiten",
           **_SWEEP),
        Op("holz", "Feuchte des Brennholzes prüfen", "Stk", _aw(6.0), qty_from="fs_holz",
           **_SWEEP),
        Op("bescheid", "Feuerstättenbescheid", "Stk", _aw(10.0), **_SWEEP)])

# meister-job: a chimney cover 20-180.
STILLLEGEN = _job(
    "rauchfangkehrer", "stilllegen", "Kamin stilllegen und verschließen", "Stk",
    setup_hours=(0.3, 0.5), setup_label_de="Anfahrt",
    sources=[_s("https://meister-job.de/was-kosten-schornstein-sanieren/",
                "Schornsteinabdeckung 20–180 €", "Stk", "2027-01", "unknown", "DE")],
    note_keys=["stilllegen_meldung"],
    guided_form=[
        _num("sl_oeffnungen", "Öffnungen, die verschlossen werden", "Stk", 1),
        _yes("sl_abdeckung", "Abdeckung oben auf den Kamin setzen", "abdeckung")],
    operations=[
        Op("reinigen", "Kamin letztmals kehren und prüfen", "Stk", (0.3, 0.5)),
        Op("verschliessen", "Öffnung dicht verschließen", "Stk", (0.5, 0.8),
           material_per_unit=(10, 25), qty_from="sl_oeffnungen"),
        Op("abdeckung", "Kaminabdeckung liefern und montieren", "Stk", (0.5, 1.0),
           material_per_unit=(20, 180)),
        Op("bestaetigung", "Stilllegung bestätigen", "Stk", (0.2, 0.3), uplift_exempt=True)])

# hausjournal (checker, 2022): ducts 500-1,000, filters 50-150, service 150-250
# a year, for houses of unstated size: too old and too wide for a band.
LUEFTUNG_REINIGEN = _job(
    "rauchfangkehrer", "lueftung_reinigen", "Lüftungsanlage reinigen", "Stk",
    setup_hours=(0.7, 1.0), setup_label_de="Anfahrt und Geräte aufbauen",
    sources=[_s("https://www.hausjournal.net/lueftungsanlage-reinigen-kosten",
                "Rohre reinigen 500–1.000 €, Filter 50–150 €, Wartung 150–250 €", "psch",
                "2022", "unknown", "DE")],
    note_keys=["lueftung_zugang"],
    guided_form=[
        _num("lu_ventile", "Anzahl Zu- und Abluftventile", "Stk", 8),
        _pick("lu_umfang", "Was wird gereinigt?",
              [("alles", "Gerät, Ventile und Rohre"), ("geraet", "Nur Gerät und Ventile")],
              "alles", drops={"geraet": ["rohre"]}),
        _yes("lu_filter", "Neue Filter einsetzen", "filter"),
        _yes("lu_einregeln", "Luftmengen messen und neu einstellen", "einregeln")],
    operations=[
        Op("geraet", "Lüftungsgerät und Wärmetauscher reinigen", "Stk", (0.8, 1.3),
           material_per_unit=(5, 15)),
        Op("ventile", "Ventil ausbauen, reinigen, einsetzen", "Stk", (0.1, 0.15),
           qty_from="lu_ventile"),
        Op("rohre", "Luftrohr mit Bürste und Absaugung reinigen", "Stk", (0.3, 0.5),
           qty_from="lu_ventile"),
        Op("filter", "Filtersatz liefern und einsetzen", "Stk", (0.1, 0.2),
           material_per_unit=(40, 120)),
        Op("einregeln", "Luftmengen messen und einstellen", "Stk", (0.08, 0.12),
           qty_from="lu_ventile")])

# Carinthia (LGBl. 59/2026) caps free work at 40.25 per half hour, 48.06 in
# the evening and at the weekend (gross or net is not stated here).
STOERUNG = _job(
    "rauchfangkehrer", "stoerung", "Rauch oder Störung am Kamin", "Stk",
    setup_hours=(0.3, 0.5), setup_label_de="Anfahrt", emergency_capable=True,
    sources=[_s("https://www.ris.bka.gv.at/Dokumente/LgblAuth/LGBLA_KA_20260903_59/"
                "LGBLA_KA_20260903_59.html", "Vereinbarte Leistungen höchstens 40,25 € je "
                "angefangene halbe Stunde, abends und am Wochenende 48,06 €", "1/2 h",
                "2026-09-03", "unknown", "AT")],
    note_keys=["tarif_land_at", "rauch_notruf"],
    guided_form=[
        _pick("so_art", "Was ist passiert?",
              [("zug", "Rauch kommt in den Raum"), ("verstopft", "Kamin ist verstopft"),
               ("vogel", "Vogel oder Nest im Kamin"), ("brand", "Kaminbrand ist gelöscht")],
              "zug", adds={"verstopft": ["frei"], "vogel": ["frei"], "brand": ["nachschau"]},
              note_if={"brand": "kaminbrand_sperre"}),
        _zeit()],
    operations=[
        Op("suche", "Ursache suchen, Zug und Kohlenmonoxid messen", "Stk", (0.7, 1.2)),
        Op("frei", "Kamin frei machen", "Stk", (0.6, 1.5)),
        Op("nachschau", "Kamin nach dem Brand prüfen", "Stk", (0.8, 1.5))])

# ══ Heizung ═══════════════════════════════════════════════════════════════

# meister-job (1.1.2027, VAT not stated): 1,500-2,500 for about 6 m; material
# 110-150/m, fitting 80-90/m, core drilling 150, roof passage 200-500.
EDELSTAHLKAMIN = _job(
    "heizung", "edelstahlkamin", "Edelstahlkamin außen montieren", "lfm", segment="Kaminbau",
    setup_hours=(1.0, 2.0), typical_size=(5, 7), de=(210, 417), band_basis="per_unit",
    sources=[_s(MJ_NEU, "Edelstahl außen 1.500–2.500 € (bis 4.000 €), Material 110–150 €/m, "
                "Montage 80–90 €/m, Kernbohrung 150 €, Dachdurchführung 200–500 €", "psch",
                "2027-01", "unknown", "DE")],
    note_keys=["rauchfangkehrer", "kamin_hoehe", "geruest_hoch"],
    guided_form=[
        _menge("ek_hoehe", "Höhe vom Anschluss bis zur Mündung", "lfm", 6),
        _pick("ek_weg", "Weg des Kamins",
              [("wand", "An der Außenwand am Dach vorbei"), ("dach", "Durch den Dachüberstand")],
              "wand", adds={"dach": ["dach"]}),
        _pick("ek_wand", "Außenwand",
              [("massiv", "Ziegel oder Beton"), ("daemmung", "Mit Wärmedämmung"),
               ("holz", "Holzbau")], "massiv",
              uplift={"daemmung": (0.30, 0.60), "holz": (0.50, 1.00)},
              material_uplift={"daemmung": (0.20, 0.50), "holz": (0.80, 1.80)},
              uplift_ops={"daemmung": ["bohrung"], "holz": ["bohrung"]},
              material_uplift_ops={"daemmung": ["bohrung"], "holz": ["bohrung"]},
              note_if={"holz": "brandschutz_abstand"})],
    operations=[
        Op("kamin", "Doppelwandigen Edelstahlkamin liefern und montieren", "lfm",
           (0.80, 1.00), material_per_unit=(110, 150)),
        Op("fuss", "Wandkonsole, Reinigungsöffnung und Mündung", "Stk", (0.8, 1.5),
           material_per_unit=(80, 180), qty_from="once"),
        Op("bohrung", "Wand durchbohren und Anschluss abdichten", "Stk", (1.0, 1.6),
           material_per_unit=(30, 60), qty_from="once"),
        Op("dach", "Dachdurchführung herstellen und abdichten", "Stk", (1.5, 3.0),
           material_per_unit=(70, 200), qty_from="once")])

# No band: OÖ's 15,000-30,000 and the German 8,000-15,000 are what the switch
# costs the owner, the supplier's connection fee included; this is the
# installer's part. Station and pipework are estimates.
FERNWAERME = _job(
    "heizung", "fernwaerme", "Auf Fernwärme umstellen", "Stk",
    setup_hours=(2.0, 4.0),
    sources=[_s("https://www.land-oberoesterreich.gv.at/files/publikationen/"
                "infoblatt_fernwaerme.pdf", "Gesamtkosten Einfamilienhaus rund 15.000–30.000 € "
                "inkl. Anschlusspauschale", "psch", "2024-09", "unknown", "AT"),
             _s("https://www.adac.de/rund-ums-haus/energie/versorgung/fernwaerme/",
                "Umstellungskosten kleineres Haus rund 8.000–15.000 € (Verbraucherzentrale)",
                "psch", "2026-07-23", "unknown", "DE")],
    note_keys=["fernwaerme_versorger", "foerderung"],
    guided_form=[
        _pick("fw_alt", "Was wird ersetzt?",
              [("kessel", "Gas- oder Ölkessel ohne Tank"), ("oeltank", "Ölkessel mit Tank"),
               ("keine", "Nichts, es gab keine Heizung")], "kessel",
              drops={"keine": ["demontage"]}, note_if={"oeltank": "oeltank_nicht_enthalten"}),
        _pick("fw_station", "Übergabestation",
              [("betrieb", "Liefern wir"), ("versorger", "Stellt der Fernwärmeversorger")],
              "betrieb", drops={"versorger": ["station"]}),
        _pick("fw_speicher", "Warmwasserspeicher",
              [("neu", "Neuer Warmwasserspeicher"),
               ("bestand", "Vorhandener Speicher bleibt oder eigene Lösung")], "neu",
              drops={"bestand": ["speicher"]}),
        Q("fw_abgleich", "Hydraulischer Abgleich", "bool", affects="variant", default=True,
          drops={"False": ["abgleich"]}),
        _num("fw_kreise", "Zusätzliche Heizkreise (zum Beispiel Fußbodenheizung)", "Stk", 0)],
    operations=[
        Op("demontage", "Altanlage demontieren", "Stk", (4.0, 8.0),
           debris_kg_per_unit=(150, 350), debris_type="metall"),
        _mat("station", "Übergabestation bis 20 kW", "Stk", (2500, 4500)),
        Op("montage", "Station montieren und an die Heizung anschließen", "Stk", (12.0, 20.0),
           material_per_unit=(400, 900)),
        Op("speicher", "Warmwasserspeicher einbauen und anschließen", "Stk", (3.0, 5.0),
           material_per_unit=(1500, 2500)),
        Op("abgleich", "Hydraulischer Abgleich", "Stk", (4.0, 8.0)),
        Op("kreise", "Weiteren Heizkreis mit Mischer und Pumpe anschließen", "Stk", (3.0, 5.0),
           material_per_unit=(450, 800), qty_from="fw_kreise"),
        Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (2.0, 4.0))])

# BKI Q3/2026 net (Schwäbisch Hall, opened 1.1.2027), boiler with buffer tank,
# without taking out the old one: gas up to 25 kW 13,400 (new) to 16,100
# (existing house), gas up to 70 kW 19,900-22,050, oil up to 25 kW
# 16,850-20,500, oil up to 70 kW 27,200-29,800. Labour is an estimate, the
# boiler's price is what is left of BKI's sum; the old boiler comes on top.
KESSEL_TAUSCH = _job(
    "heizung", "kessel_tausch", "Gas- oder Ölkessel tauschen", "Stk",
    setup_hours=(2.0, 4.0), de=(13400, 16100), confidence="medium",
    sources=[_s(SH, "BKI Q3/2026: Gas bis 25 kW 13.400–16.100, bis 70 kW 19.900–22.050; Öl bis "
                "25 kW 16.850–20.500, bis 70 kW 27.200–29.800 €", "psch", "2026-09", "net",
                "DE")],
    band_by_answer={"kc_kessel": {"gas_70": {"AT": None, "DE": (19900, 22050)},
                                  "oel_25": {"AT": None, "DE": (16850, 20500)},
                                  "oel_70": {"AT": None, "DE": (27200, 29800)}}},
    note_keys=["rauchfangkehrer", "heizlastberechnung"],
    guided_form=[
        _pick("kc_kessel", "Neuer Kessel",
              [("gas_25", "Gas-Brennwert bis 25 kW"), ("gas_70", "Gas-Brennwert bis 70 kW"),
               ("oel_25", "Öl-Brennwert bis 25 kW"), ("oel_70", "Öl-Brennwert bis 70 kW")],
              "gas_25",
              material_uplift={"gas_70": (0.60, 0.72), "oel_25": (0.28, 0.42),
                               "oel_70": (1.50, 1.80)},
              material_uplift_ops={k: ["kessel"] for k in ("gas_70", "oel_25", "oel_70")},
              note_if={"gas_25": "gas_gmodg_de", "gas_70": "gas_gmodg_de"}),
        _pick("kc_abgas", "Abgasweg",
              [("einziehen", "Neues Abgasrohr in den Kamin einziehen"),
               ("bestand", "Vorhandenes Abgasrohr passt")], "einziehen",
              drops={"bestand": ["abgas"]}),
        Q("kc_puffer", "Pufferspeicher", "bool", affects="variant", default=True,
          drops={"False": ["puffer"]}),
        _yes("kc_neutral", "Neutralisation für das Kondensat", "neutral"),
        _yes("kc_abgleich", "Hydraulischer Abgleich", "abgleich")],
    operations=[
        Op("demontage", "Altanlage demontieren", "Stk", (4.0, 8.0),
           debris_kg_per_unit=(150, 350), debris_type="metall"),
        _mat("kessel", "Brennwertkessel mit Regelung", "Stk", (7000, 9400)),
        Op("montage", "Kessel aufstellen und anschließen", "Stk", (14.0, 24.0),
           material_per_unit=(600, 1200)),
        Op("puffer", "Pufferspeicher einbinden", "Stk", (4.0, 6.0),
           material_per_unit=(700, 1800)),
        Op("abgas", "Abgasrohr in den Kamin einziehen und anschließen", "Stk", (3.0, 5.0),
           material_per_unit=(350, 800)),
        Op("neutral", "Neutralisationsbox einbauen", "Stk", (0.5, 1.0),
           material_per_unit=(250, 600)),
        Op("abgleich", "Hydraulischer Abgleich", "Stk", (4.0, 8.0)),
        Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (2.0, 4.0))])

# hausjournal (checker, 16.02.2022): 5-10 per m², with heavy sludge 15-20;
# 130 m² 786-2,450. One circuit per 12-15 m².
FBH_SPUELEN = _job(
    "heizung", "fbh_spuelen", "Fußbodenheizung spülen", "m2", setup_hours=(1.0, 1.5),
    typical_size=(50, 140), de=(4.2, 20),
    sources=[_s("https://www.hausjournal.net/fussbodenheizung-spuelen-kosten",
                "5–10 €/m², stark verschlammt 15–20 €/m²; 130 m² 786–2.450 €", "m²",
                "2022-02-16", "unknown", "DE")],
    note_keys=["fbh_spuelen_rohr"],
    guided_form=[
        _menge("fu_flaeche", "Beheizte Fläche", "m2", 95),
        _pick("fu_zustand", "Zustand",
              [("normal", "Wird ungleich warm, Wasser leicht trüb"),
               ("schlamm", "Wasser schwarz, Kreise kaum durchströmt")], "normal",
              uplift={"schlamm": (1.00, 1.80)}, uplift_ops={"schlamm": ["kreise"]}),
        _yes("fu_abscheider", "Schlammabscheider einbauen", "abscheider"),
        _yes("fu_schutz", "Wasser mit Korrosionsschutz füllen", "schutz")],
    operations=[
        # 0.35-0.55 h per circuit of 13.5 m².
        Op("kreise", "Heizkreise mit Wasser und Luft spülen", "m2", (0.026, 0.041)),
        Op("fuellen", "Anlage neu füllen, entlüften und einstellen", "Stk", (1.0, 1.5),
           material_per_unit=(30, 70), qty_from="once"),
        Op("abscheider", "Schlammabscheider einbauen", "Stk", (1.0, 1.5),
           material_per_unit=(150, 250), qty_from="once"),
        Op("schutz", "Korrosionsschutz dosieren", "Stk", (0.2, 0.3),
           material_per_unit=(40, 90), qty_from="once")])

# IKB prices the laboratory analysis at 201.00 net; the rest has no page.
HEIZUNGSWASSER = _job(
    "heizung", "heizungswasser", "Heizungswasser prüfen und aufbereiten", "Stk",
    setup_hours=(0.4, 0.6), setup_label_de="Anfahrt",
    sources=[_s(IKB, "Heizungswasseranalyse 201,00 € (241,20 € brutto)", "Stk", "2026", "net",
                "AT")],
    note_keys=["heizungswasser_norm"],
    guided_form=[
        _pick("hz_umfang", "Umfang",
              [("neu", "Prüfen und neu füllen"), ("pruefen", "Nur prüfen")], "neu",
              drops={"pruefen": ["fuellen"]}),
        _yes("hz_labor", "Probe im Labor untersuchen", "labor"),
        _yes("hz_abscheider", "Schlammabscheider einbauen", "abscheider"),
        _yes("hz_schutz", "Wasser mit Korrosionsschutz füllen", "schutz")],
    operations=[
        Op("pruefen", "Härte, pH-Wert und Leitfähigkeit messen", "Stk", (0.5, 0.8),
           material_per_unit=(5, 15)),
        Op("fuellen", "Ablassen und mit aufbereitetem Wasser füllen", "Stk", (1.5, 3.0),
           material_per_unit=(60, 150)),
        Op("labor", "Laboranalyse", "Stk", (0.2, 0.3), material_per_unit=(150, 200)),
        Op("abscheider", "Schlammabscheider einbauen", "Stk", (1.0, 1.5),
           material_per_unit=(150, 250)),
        Op("schutz", "Korrosionsschutz dosieren", "Stk", (0.2, 0.3),
           material_per_unit=(40, 90))])

PUMPE = _job(
    "heizung", "pumpe", "Heizungspumpe tauschen", "Stk", setup_hours=(0.5, 0.8),
    setup_label_de="Anfahrt", de=(252, 700), confidence="medium", emergency_capable=True,
    sources=[_s("https://42watt.de/magazin/umwaelzpumpe-heizung",
                "300–700 € inkl. Einbau, 1–2 Stunden", "Stk", "2026-12-23", "unknown", "DE")],
    note_keys=["pumpe_passend"],
    guided_form=[
        _pick("pu_art", "Welche Pumpe?",
              [("heizung", "Heizungspumpe"), ("zirkulation", "Zirkulationspumpe (Warmwasser)")],
              "heizung", material_uplift={"zirkulation": (-0.35, -0.15)},
              material_uplift_ops={"zirkulation": ["pumpe"]}),
        Q("pu_absperr", "Gibt es Absperrhähne vor und nach der Pumpe?", "bool",
          affects="variant", default=True, adds={"False": ["entleeren"]}),
        _yes("pu_elektrik", "Stromanschluss muss angepasst werden", "elektrik"),
        _zeit()],
    operations=[
        Op("pumpe", "Hocheffizienzpumpe einbauen", "Stk", (1.0, 1.5),
           material_per_unit=(200, 320)),
        Op("entleeren", "Anlage entleeren, wieder befüllen und entlüften", "Stk", (1.0, 1.5)),
        Op("elektrik", "Anschlusskabel und Stecker anpassen", "Stk", (0.3, 0.6),
           material_per_unit=(10, 30))])

# clean-invoice (gross): taking off 30-60, fitting 60-120, bleeding 20-40 =
# 110-220 per radiator; to another place +400-800, pipes in the wall +200-500.
HEIZKOERPER_UMBAU = _job(
    "heizung", "heizkoerper_umbau", "Heizkörper abnehmen, anbauen oder versetzen", "Stk",
    setup_hours=(0.7, 1.0), typical_size=(1, 5), de=(92, 185), band_basis="per_unit",
    sources=[_s(CI_HK, "Abbau 30–60 €, Montage 60–120 €, Entlüften 20–40 €; an neuer Stelle "
                "+400–800 €, Rohre unter Putz +200–500 €", "Stk", "2026-04", "gross", "DE")],
    note_keys=["hydraulischer_abgleich"],
    band_by_answer={"hu_umfang": {"versetzen": {"AT": None, "DE": (336, 857)}}},
    guided_form=[
        _menge("hu_anzahl", "Anzahl Heizkörper", "Stk", 3),
        _pick("hu_umfang", "Was ist zu tun?",
              [("malen", "Zum Malen abnehmen und wieder anbauen"),
               ("weg", "Nur abnehmen und verschließen"),
               ("versetzen", "An eine andere Stelle versetzen")], "malen",
              drops={"weg": ["an"]}, adds={"weg": ["kappe"], "versetzen": ["leitung"]},
              note_if={"malen": "heizkoerper_zweiter_termin", "versetzen": "versetzen_umfang"}),
        _pick("hu_rohre", "Neue Rohre",
              [("sichtbar", "Sichtbar an der Wand"), ("unterputz", "In der Wand")], "sichtbar",
              ignored_if={"hu_umfang": ["malen", "weg"]}, adds={"unterputz": ["schlitz"]}),
        Q("hu_absperr", "Lässt sich jeder Heizkörper einzeln absperren?", "bool",
          affects="variant", default=True, adds={"False": ["entleeren"]})],
    operations=[
        Op("ab", "Heizkörper absperren, entleeren und abnehmen", "Stk", (0.3, 0.5)),
        Op("an", "Heizkörper anbauen, füllen und entlüften", "Stk", (0.5, 0.9),
           material_per_unit=(3, 8)),
        Op("kappe", "Rohrenden dicht verschließen", "Stk", (0.2, 0.3),
           material_per_unit=(5, 12)),
        Op("leitung", "Leitungen zur neuen Stelle verlegen", "Stk", (2.5, 4.5),
           material_per_unit=(60, 150)),
        Op("schlitz", "Wand schlitzen und grob schließen", "Stk", (1.5, 3.5),
           material_per_unit=(20, 50)),
        Op("entleeren", "Anlage entleeren, wieder befüllen und entlüften", "Stk", (0.8, 1.2),
           qty_from="once")])

# co2online: actuator 10-20, radio room thermostat 50-80, control unit 40-400
# (device prices only).
EINZELRAUM = _job(
    "heizung", "einzelraum", "Raumregelung für Fußbodenheizung einbauen", "Stk",
    setup_hours=(0.5, 0.8), typical_size=(3, 9), band_basis="per_unit",
    sources=[_s("https://www.co2online.de/modernisieren-und-bauen/heizung/fussbodenheizung/"
                "fussbodenheizung-stellantrieb/", "Stellantrieb 10–20 €, Funk-Raumthermostat "
                "50–80 €, Steuereinheit 40–400 € (Gerätepreise)", "Stk", "2027-01", "unknown",
                "DE")],
    note_keys=["einzelraum_strom"],
    guided_form=[
        _menge("er_raeume", "Räume mit eigener Regelung", "Stk", 6),
        _num("er_kreise", "Anzahl Heizkreise", "Stk", 8,
             help_de="Am Verteiler abzählen. Meist ein Kreis je 12 bis 15 m²."),
        _pick("er_system", "System",
              [("funk", "Funk, ohne neue Kabel"), ("kabel", "Mit Kabel (Kabel liegen schon)")],
              "funk", material_uplift={"kabel": (-0.50, -0.30)},
              material_uplift_ops={"kabel": ["thermostat"]}),
        _yes("er_alt", "Alte Stellantriebe abbauen", "alt")],
    operations=[
        Op("thermostat", "Raumthermostat montieren und zuordnen", "Stk", (0.3, 0.5),
           material_per_unit=(50, 80)),
        Op("antrieb", "Stellantrieb am Verteiler aufsetzen", "Stk", (0.1, 0.2),
           material_per_unit=(10, 20), qty_from="er_kreise"),
        Op("zentrale", "Steuereinheit montieren und einrichten", "Stk", (1.0, 1.8),
           material_per_unit=(80, 300), qty_from="once"),
        Op("alt", "Alte Stellantriebe abbauen", "Stk", (0.05, 0.1), qty_from="er_kreise")])

# aroundhome 90-200 a year (DE). IKB's price list 2026 (AT, 566.00 net below
# 100 m²) is for building-size systems and no source for a house.
SOLARTHERMIE_WARTUNG = _job(
    "heizung", "solarthermie_wartung", "Solarthermie-Anlage warten", "Stk",
    setup_hours=(0.4, 0.6), setup_label_de="Anfahrt", de=(76, 200), confidence="medium",
    sources=[_s("https://www.aroundhome.de/heizung/wartung/", "Solarthermie 90–200 € je "
                "Wartung", "Stk", "2027-01", "unknown", "DE")],
    note_keys=["heizung_teile_nach_befund"],
    guided_form=[
        _pick("sw_zweck", "Anlage",
              [("warmwasser", "Nur Warmwasser"),
               ("heizung", "Warmwasser und Heizungsunterstützung")], "warmwasser",
              uplift={"heizung": (0.30, 0.60)}, uplift_ops={"heizung": ["pruefen"]}),
        _yes("sw_fluessigkeit", "Solarflüssigkeit tauschen", "fluessigkeit"),
        _yes("sw_anode", "Schutzanode im Speicher tauschen", "anode")],
    operations=[
        Op("pruefen", "Druck, Frostschutz, Pumpe, Regelung und Kollektoren prüfen", "Stk",
           (1.0, 1.4), material_per_unit=(3, 8)),
        Op("fluessigkeit", "Solarflüssigkeit ablassen, spülen und neu füllen", "Stk",
           (1.5, 2.5), material_per_unit=(40, 80)),
        Op("anode", "Schutzanode tauschen", "Stk", (0.3, 0.5), material_per_unit=(40, 90))])

HZ_ABGASMESSUNG = _twin(ABGASMESSUNG, "heizung", "abgasmessung", market_band_de=None,
                        band_by_answer={}, offer_without_band=["AT", "DE"])
HZ_OFEN = _twin(OFEN_REINIGEN, "heizung", "ofen_reinigen",
                offer_without_band=["AT", "DE"])
HZ_LUEFTUNG = _twin(LUEFTUNG_REINIGEN, "heizung", "lueftung_reinigen")
HZ_GAS = _twin(GASPRUEFUNG, "heizung", "gaspruefung")

# ══ Solar ═════════════════════════════════════════════════════════════════

SO_WR = _twin(_EL_WR, "solar", "wechselrichter", rate_trade="elektrik")
SO_NOTSTROM = _twin(
    _EL_NOTSTROM, "solar", "notstrom", rate_trade="elektrik",
    sources=[*_EL_NOTSTROM.sources,
             _s(PI + "aufpreis-notstrom-pv-anlage/", "Umschaltbox 500–1.500 €, Installation "
                "500–1.500 €", "Stk", "2026-05-29", "unknown", "DE")])
SO_CHECK = _twin(PV_CHECK, "solar", "anlagencheck", rate_trade="elektrik")

# photovoltaik.info (24.11.2025, VAT not stated): 150-250 per kWp for taking
# off and putting back, 8 kWp 1,200-2,000.
PV_UMBAU = _job(
    "solar", "pv_umbau", "PV-Anlage abbauen und wieder montieren", "kWp",
    setup_hours=(0.8, 1.2), typical_size=(4, 12), de=(126, 250), confidence="medium",
    sources=[_s(PI + "pv-anlage-dachreparatur-demontage-montage/", "150–250 € je kWp, 8 kWp "
                "1.200–2.000 €", "kWp", "2025-11-24", "unknown", "DE")],
    note_keys=["pv_umbau_zustand", "geruest_erforderlich"],
    guided_form=[
        _menge("pu_kwp", "Größe der Anlage", "kWp", 8),
        _pick("pu_umfang", "Umfang",
              [("beides", "Abbauen und wieder montieren"), ("ab", "Nur abbauen und lagern")],
              "beides", drops={"ab": ["auf", "start"]}),
        _yes("pu_entsorgen", "Alte Module entsorgen", "entsorgen"),
        _yes("pu_klemmen", "Neue Klemmen und Schrauben verwenden", "klemmen")],
    operations=[
        Op("trennen", "Anlage freischalten und trennen", "Stk", (0.8, 1.2), qty_from="once",
           rate_trade="elektrik"),
        Op("ab", "Module und Gestell abbauen", "kWp", (0.7, 1.0)),
        Op("auf", "Gestell und Module wieder montieren", "kWp", (1.1, 1.6),
           material_per_unit=(4, 10)),
        Op("start", "Messung und Wiederinbetriebnahme", "Stk", (1.2, 2.0), qty_from="once",
           rate_trade="elektrik"),
        Op("klemmen", "Neue Klemmen und Schrauben", "kWp", (0.0, 0.0), kind="material",
           material_per_unit=(15, 30)),
        Op("entsorgen", "Alte Module abtransportieren", "kWp", (0.1, 0.2),
           material_per_unit=(5, 20))])

PV_STOERUNG = _job(
    "solar", "pv_stoerung", "Störung an der PV-Anlage beheben", "Stk",
    setup_hours=(0.5, 0.8), setup_label_de="Anfahrt", emergency_capable=True,
    rate_trade="elektrik", note_keys=["pv_stoerung_teile"],
    guided_form=[
        _pick("ps_zeichen", "Was fällt auf?",
              [("fehler", "Wechselrichter zeigt einen Fehler"),
               ("wenig", "Die Anlage bringt weniger Ertrag"),
               ("aus", "Die Anlage ist ganz aus"), ("sturm", "Nach Sturm, Hagel oder Schnee")],
              "fehler", affects="note", note_if={"sturm": "pv_sturm"}),
        _num("ps_stecker", "Steckverbindungen erneuern", "Stk", 0),
        _num("ps_module", "Module tauschen", "Stk", 0),
        _yes("ps_daten", "Anlagenüberwachung neu einrichten", "daten"),
        _zeit()],
    operations=[
        Op("suche", "Fehler suchen, Strings und Isolation messen", "Stk", (1.0, 2.0)),
        Op("stecker", "Steckverbindung erneuern", "Stk", (0.3, 0.6), material_per_unit=(5, 15),
           qty_from="ps_stecker"),
        Op("module", "Modul tauschen", "Stk", (1.0, 1.8), material_per_unit=(70, 160),
           qty_from="ps_module"),
        Op("daten", "Anlagenüberwachung einrichten", "Stk", (0.5, 1.0))])

# The system is `solar.pv_dach`'s, line by line; only the frame is another.
# photovoltaik.info: frame 120-200 per kWp east-west, 150-250 south. Hours est.
import wide3 as _w3  # noqa: E402
_DACH = next(j for j in _w3.SOLAR if j.key == "solar.pv_dach")
PV_FLACHDACH = _job(
    "solar", "pv_flachdach", "PV-Anlage Flachdach", "kWp",
    setup_hours=_DACH.setup_hours, typical_size=_DACH.typical_size, vat_de="pv_zero",
    at=_DACH.market_band_at, de=_DACH.market_band_de,
    sources=[_s("https://42watt.de/magazin/photovoltaik-kosten", "4–6 kWp 2.090, 9–10 kWp "
                "1.410, 10–12 kWp 1.290 € je kWp (0 % USt)", "kWp", "2026-11-03", "net", "DE"),
             _s(PI + "kosten-aufstaenderung-pv-flachdach/", "Aufständerung Süd 150–250, "
                "Ost-West 120–200 € je kWp", "kWp", "2027-01", "unknown", "DE"),
             _s("https://www.infina.at/ratgeber/photovoltaik-kosten-foerderung/",
                "schlüsselfertig ohne Speicher 1.000–1.800 € je kWp", "kWp", "2026-02-19", "unknown",
                "AT")],
    note_keys=["netzanmeldung", "flachdach_statik", "flachdach_dichtung", "foerderung"],
    guided_form=[
        _pick("fp_richtung", "Ausrichtung",
              [("ost_west", "Ost-West, flach"), ("sued", "Süd, aufgeständert")], "ost_west",
              material_uplift={"sued": (0.20, 0.30)}, uplift={"sued": (0.10, 0.25)},
              material_uplift_ops={"sued": ["montage_system"]},
              uplift_ops={"sued": ["montage_system"]}),
        _pick("fp_belag", "Dachhaut",
              [("bitumen", "Bitumen"), ("folie", "Folie"), ("kies", "Kies oder Gründach")],
              "bitumen", uplift={"kies": (0.15, 0.35)}, uplift_ops={"kies": ["montage_system"]},
              adds={"folie": ["schutz"]}),
        *[replace(q) for q in _DACH.guided_form if q.key != "pv_dachart"]],
    operations=[
        Op("montage_system", "Gestell ohne Dachdurchdringung aufstellen", "kWp", (0.9, 1.4),
           material_per_unit=(120, 200)),
        Op("ballast", "Ballast verteilen", "kWp", (0.2, 0.4), material_per_unit=(10, 25)),
        Op("schutz", "Schutzlage unter dem Gestell verlegen", "kWp", (0.05, 0.1),
           material_per_unit=(8, 15)),
        *[replace(o) for o in _DACH.operations if o.key != "montage_system"]])

JOBS = [KEHRUNG_TARIF, ABNAHME, ABGASMESSUNG, AUSSCHLAGEN, KAMERA, KESSEL_REINIGEN,
        OFEN_REINIGEN, FEUERSTAETTENSCHAU, STILLLEGEN, LUEFTUNG_REINIGEN, STOERUNG,
        EDELSTAHLKAMIN, FERNWAERME, KESSEL_TAUSCH, FBH_SPUELEN, HEIZUNGSWASSER, PUMPE,
        HEIZKOERPER_UMBAU, EINZELRAUM, SOLARTHERMIE_WARTUNG, HZ_ABGASMESSUNG, HZ_OFEN,
        HZ_LUEFTUNG, HZ_GAS,
        SO_WR, PV_UMBAU, PV_STOERUNG, SO_NOTSTROM, PV_FLACHDACH, SO_CHECK]
# Shared tables must not be shared objects: the merge edits jobs in place.
for _j in JOBS:
    _j.operations = [replace(o) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

# (condition, access) per job. Nothing here had a hidden condition uplift.
# Stairs matter where heavy parts are carried, the roof where it is worked on.
AXES = {j.key: ("none", "none") for j in JOBS}
AXES.update({k: ("none", "gebaeude") for k in (
    "heizung.fernwaerme", "heizung.kessel_tausch", "heizung.heizkoerper_umbau")})
AXES.update({"solar.pv_umbau": ("none", "dach")})


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    shared = {q.key for j in (_EL_WR, _EL_NOTSTROM, PV_CHECK, GASPRUEFUNG, _DACH)
              for q in j.guided_form}
    clash = sorted(({q.key for j in JOBS for q in j.guided_form} - shared) & set(priced))
    assert not clash, f"audit_heizung question keys priced by pricing.PRICING: {clash}"

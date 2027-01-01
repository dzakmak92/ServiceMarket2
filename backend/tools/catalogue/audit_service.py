"""Cleaning, car, bicycle and building-survey audit: new jobs.

What the market study found missing in the four trades, checked against pages
opened on 1 January 2027 (the URLs stand in the sources below).

How the figures are read:
  * Bands are net. A page that prints gross prices is divided by 1.2 / 1.19,
    an Austrian bicycle repair by 1.1 (§ 10 Abs. 2 Z 10 UStG). Where a page
    does not say, the lower end is read as gross and the upper end stands.
  * A price on a page sets the band of that page's country only. The other
    country then shows no range; the calculation works all the same.
  * A page that only says "from" gives no range. It is a check on the price.
  * Hours without a page are estimates, and so is a material line that is
    what a page's total leaves after the labour. Those jobs stay "low".
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from audit_holz import _dearer, _mat, _mj, _more, _tl
from audit_sanitaer import _menge, _num, _pick, _yes
from gebaeude_forms import ANFAHRT_RAD, _hoehe
from sanitaer_gold_b import S as _s

TRADES = {
    "reinigung": ("Reinigung", "Reinigungsdienst", None),
    "kfz": ("Fahrzeuge", "KFZ-Werkstatt", "Fahrzeugannahme und Dokumentation"),
    "fahrrad": ("Fahrzeuge", "Fahrradwerkstatt", "Fahrradannahme und Probefahrt"),
    "gutachter": ("Gutachter & Sachverständige", "Bausachverständiger / Gutachter",
                  "Anfahrt und Vorbereitung"),
}


def _job(trade, key, label, unit="Stk", **kw):
    group, seg, setup = TRADES[trade]
    kw.setdefault("messy", False)
    kw.setdefault("setup_hours", {"kfz": (0.1, 0.2), "fahrrad": (0.05, 0.1),
                                  "gutachter": (0.7, 1.2)}.get(trade, (0.3, 0.6)))
    if setup:
        kw.setdefault("setup_label_de", setup)
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if kw["typical_size"] == (1, 1):
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    offer = kw.pop("offer", ("AT", "DE"))
    return J(key=f"{trade}.{key}", trade=trade, group=group, segment=seg, label_de=label,
             unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de))
                                 if b is None and c in offer], **kw)


def _swap(key, label, options, **kw):
    """A choice whose first answer is the job's own line and where every
    other answer puts its line in the first one's place. The option values
    are the keys of the operations."""
    first = options[0][0]
    others = [k for k, _ in options[1:]]
    return _pick(key, label, options, first, drops={k: [first] for k in others},
                 adds={k: [k] for k in others}, **kw)


def _desk(key, label, hours, unit="Stk", **kw):
    """Work at the desk."""
    return Op(key, label, unit, hours, uplift_exempt=True, answers_apply=True, **kw)


# ── Pages ────────────────────────────────────────────────────────────────
_AKW = "https://wien.arbeiterkammer.at/beratung/konsumentenschutz/auto/"
_FZG = "https://www.adac.de/rund-ums-fahrzeug/reparatur-pflege-wartung/"


def _fg(page, fig, as_of, vat="gross"):
    return _s(f"https://www.fairgarage.com/de-de/{page}", fig, "Stk", as_of, vat, "DE")


def _rep(page, fig, as_of):
    return _s(f"https://www.repareo.de/{page}/", fig, "Stk", as_of, "unknown", "DE")


_AK_PICKERL = _s(_AKW + "KFZ-Pickerlkosten-2026.pdf",
                 "Begutachtung § 57a inkl. Plakette ohne Service: Benzin 60,30–156,40, Ø 93,62 €",
                 "Stk", "2026-03", "gross", "AT")
_AK_MOPED = _s("https://ooe.arbeiterkammer.at/service/testsundpreisvergleiche/preisvergleiche/"
               "Grosse-Preisunterschiede-beim-Mopedpickerl.html",
               "Moped 25–74,30, Ø 48 €; Motorrad 28–74,30, Ø 53 €, inkl. Plakette", "Stk",
               "2026-06-10", "unknown", "AT")
_AK_WERK = _s(_AKW + "KFZ-Reparaturpreise-2026.pdf",
              "Stundensatz Service 144–333,94, Ø 187,74 €, Elektroauto Ø 220,47 €", "h",
              "2026-03", "gross", "AT")
_ADAC_HU = _s(_FZG + "hu-und-au/tuev-kosten/",
              "HU mit AU Pkw rund 160, Motorrad rund 90 €; über zwei Monate zu spät +20 %", "Stk",
              "2026-07-30", "unknown", "DE")
_ADAC_BREMS = _s(_FZG + "wartung-inspektion/bremsbelaege-bremsscheiben/",
                 "Beläge und Scheiben vorne, Kleinwagen, rund 450 €", "Stk", "2026-11-30",
                 "gross", "DE")
_ADAC_SMART = _s(_FZG + "reparatur-rueckruf/smart-repair/",
                 "Kratzer 25 mm 50–100, Delle 50–120, Steinschlag 100–200 €", "Stk",
                 "2026-09-23", "unknown", "DE")
_ADAC_PFLEGE = _s(_FZG + "pflege/autoaufbereitung/",
                  "Einfache Innenreinigung unter 50, komplette Aufbereitung rund 250 €", "Stk",
                  "2026-03-24", "unknown", "DE")
_AS24 = _s("https://www.autoscout24.at/informieren/ratgeber/autoverkauf-planen/"
           "auto-aufbereiten/",
           "Innen 100–165, außen 220–275, Politur 80–165, Leder 45–65, Geruch rund 65 €", "Stk",
           "2024-03-27", "unknown", "AT")
_MJ_KERAMIK = _s("https://meister-job.de/was-kosten-keramikversiegelung-auto/",
                 "300–1.500 €; Beispiel 590 €: Vorbereitung 100, Lackkorrektur 250, Material 90, "
                 "Arbeit 150", "Stk", "2026-10-18", "gross", "DE")
_DECA = _s("https://www.decathlon.at/lp/i/werkstatt",
           "Ohne Teile: Mantel oder Schlauch 16,99, Lastenrad hinten 39,99, Beläge 17,99, Bremse "
           "entlüften 34,99, Kette 19,99, Kassette 29,99, Schaltung einstellen 19,99, Züge 24,99, "
           "zentrieren 24,99, Speichen 34,99, Akkudiagnose 19,99, E-Bike-Inspektion 59,99 €",
           "Stk", "2027-01", "gross", "AT")
_UPWAY = _s("https://upway.de/blogs/news/reparaturkosten-fahrraeder-ebikes-werkstaetten-check",
            "Ohne Material: Schlauch vorne 23,70–39,89, Beläge 20–50, Kette 30–60, Schaltung "
            "50–100, E-Bike-Inspektion 80–120 €", "Stk", "2026-07-14", "unknown", "DE")
_TREK = _s("https://www.trekbikes.com/at/de_AT/retail/bruck_an_der_mur/",
           "Service 84,99 / 169,99 / 369,99 €, E-Bike +33 €", "Stk", "2027-01", "unknown", "AT")
_VPB = _s("https://www.vpb.de/fileadmin/user_upload/4_Regionalbueros/"
          "4.1_Sachverstaendige_finden/Augsburg/260101-Verrechnungssaetze_Augsburg.pdf",
          "Baukontrolle oder Beratung vor Ort mit Fahrt und Kurzbericht 475, Kaufpreis prüfen 675, "
          "Stunde 145 € inkl. 19 % USt; Hauskauf 1,5–2,5 h, Abnahme 3–4 h", "h", "2026-01",
          "gross", "DE")
_MJ_BAU = _mj("was-kosten-baugutachten/",
              "Kurzgutachten oder Hauskaufberatung 500–850 €; Verkehrswertgutachten 0,5–1,5 % des "
              "Werts; 70–200 €/h")
_MJ_SCHIMMEL = _mj("was-kosten-gutachter-schimmel/",
                   "Ortstermin 200–400, Kurzbericht 300–800, Gutachten 1.000–2.500; Materialprobe "
                   "30–100, Luftmessung 320–380 €", "Stk", "gross")
_TL_REIN = _tl("reinigungsfirma",
               "Praxisreinigung 35–65 €/h, Beispiel drei Stunden 150 € netto je Besuch; "
               "Gastronomie 50–85 €/h", "h")
_GANZ = _s("https://www.ganz-wien.at/immobilien-wohnen/reinigungsfirma-gebaeudereinigung.html",
           "Wintergarten und Glasdach 2–4 €/m²; Fensterfläche ab 50 m² 4,20 neu, 4,70 alt je m²; "
           "Ordination rund 33 €/h", "m²", "2026", "unknown", "AT")
_OENORM = _s("https://www.parlament.gv.at/dokument/XXVII/AB/1970/imfname_811518.pdf",
             "ÖNORM D 2050:2017: Büro 180, Behandlungsräume 130, Küchen 100 m²/h (Vollreinigung)",
             "h", "2017", "unknown", "AT")
_IKB = _s("https://www.ikb.at/fileadmin/user_upload/Dokumente/Abfall/"
          "Auftrag_zur_Behaelterreinigung.pdf",
          "Behälter 120/240 l: einmal 33,80, 14-täglich 13,90, wöchentlich 10,70; 660–1.100 l "
          "50–56,40 € inkl. 10 % USt", "Stk", "2025", "gross", "AT")


# ══ Reinigung ═════════════════════════════════════════════════════════════

GLAS = _job(
    "reinigung", "glasflaechen", "Wintergarten, Glasdach oder Schaufenster reinigen", "m2",
    setup_hours=(0.4, 0.8), typical_size=(15, 45), at=(1.67, 4), confidence="medium",
    sources=[_GANZ],
    band_by_answer={"gd_art": {"schaufenster": {"AT": (3.5, 4.7), "DE": None}}},
    guided_form=[
        _menge("gd_flaeche", "Glasfläche", "m2", 30),
        _pick("gd_art", "Was wird gereinigt?", [
            ("glasdach", "Wintergarten oder Glasdach"),
            ("schaufenster", "Schaufenster oder große Fensterfronten")], "glasdach",
            uplift={"schaufenster": (0.30, 0.60)}),
        _pick("gd_seiten", "Welche Seiten?", [
            ("beide", "Innen und außen"), ("eine", "Nur eine Seite")], "beide",
            uplift={"eine": (-0.45, -0.35)}),
        _hoehe("gd_zugang"),
    ],
    operations=[
        # 2-4 € per m² at the Austrian cleaning rate, less the setup.
        Op("glas", "Glasflächen reinigen", "m2", (0.045, 0.09), material_per_unit=(0.05, 0.15)),
    ],
)

# hausjournal prints 70-120 € a mattress. The labour is estimated; the
# second line is what the page's price leaves.
MATRATZE = _job(
    "reinigung", "matratze", "Matratzenreinigung (je Matratze)", "Stk", setup_hours=(0.8, 1.4),
    typical_size=(1, 3), de=(58.82, 120),
    sources=[_s("https://www.hausjournal.net/matratzenreinigung-kosten",
                "70–120 € je Matratze, ab 160 cm Breite 90–140 €", "Stk", "2023-03-14", "unknown",
                "DE")],
    guided_form=[
        _menge("mt_anzahl", "Anzahl Matratzen", "Stk", 2),
        _pick("mt_breite", "Breite", [("bis_140", "Bis 140 cm"), ("ab_160", "160 cm oder mehr")],
              "bis_140", uplift={"ab_160": (0.20, 0.40)},
              **_dearer({"ab_160": (0.10, 0.25)}, "geraet")),
        _yes("mt_flecken", "Starke Flecken oder Urin", "flecken"),
        _yes("mt_milben", "Gegen Milben behandeln", "milben"),
    ],
    operations=[
        Op("matratze", "Matratze sprühextrahieren", "Stk", (0.4, 0.7)),
        _mat("geraet", "Gerät und Reinigungsmittel, je Matratze", "Stk", (25, 50)),
        Op("flecken", "Flecken vorbehandeln", "Stk", (0.2, 0.4), material_per_unit=(1, 3)),
        Op("milben", "Behandlung gegen Milben", "Stk", (0.1, 0.2), material_per_unit=(3, 8)),
    ],
)

ORDINATION = _job(
    "reinigung", "ordination", "Ordinations- und Praxisreinigung (pro Einsatz)", "m2",
    setup_hours=(0.15, 0.3), typical_size=(60, 180), no_min_callout=True,
    sources=[_OENORM, _TL_REIN, _GANZ], note_keys=["praxis_hygieneplan", "unterhalt_monatlich"],
    guided_form=[
        _menge("op_flaeche", "Fläche der Praxis", "m2", 120),
        _num("op_raeume", "Behandlungsräume", "Stk", 3),
        _pick("op_frequenz", "Häufigkeit", [
            ("taeglich", "Täglich"), ("dreimal", "3x pro Woche"), ("woechentlich", "Wöchentlich")],
            "taeglich", uplift={"dreimal": (0.08, 0.15), "woechentlich": (0.30, 0.50)}),
        _yes("op_instrumente", "Müll und Wäsche der Praxis entsorgen", "muell",
             note_if={"True": "praxis_abfall"}),
    ],
    operations=[
        # 130-180 m²/h (ÖNORM), the treatment rooms' surfaces on top.
        Op("reinigung", "Böden, Sanitär und Wartebereich reinigen", "m2", (0.0055, 0.0075),
           material_per_unit=(0.02, 0.05)),
        Op("raeume", "Behandlungsraum reinigen und Flächen desinfizieren", "Stk", (0.15, 0.30),
           qty_from="op_raeume", material_per_unit=(1.5, 4)),
        Op("muell", "Müll und Wäsche zum Sammelplatz bringen", "psch", (0.1, 0.25),
           qty_from="once"),
    ],
)

FERIEN = _job(
    "reinigung", "ferienwohnung", "Ferienwohnung reinigen (je Gästewechsel)", "m2",
    setup_hours=(0.2, 0.4), typical_size=(30, 80),
    note_keys=["schluessel_uebergabe", "ferien_waesche"],
    guided_form=[
        _menge("fw_flaeche", "Wohnfläche", "m2", 55),
        _num("fw_betten", "Betten frisch beziehen", "Stk", 2),
        _yes("fw_waesche", "Bettwäsche und Handtücher waschen", "waesche"),
        _yes("fw_nachfuellen", "Verbrauchsartikel nachfüllen", "nachfuellen"),
        _yes("fw_fotos", "Schäden prüfen und Fotos schicken", "fotos"),
    ],
    operations=[
        Op("reinigung", "Wohnung für die nächsten Gäste reinigen", "m2", (0.020, 0.035),
           material_per_unit=(0.05, 0.12)),
        Op("betten", "Bett abziehen und frisch beziehen", "Stk", (0.10, 0.15),
           qty_from="fw_betten"),
        Op("waesche", "Wäsche waschen, trocknen und legen, je Bett", "Stk", (0.25, 0.45),
           qty_from="fw_betten", material_per_unit=(1, 3)),
        Op("nachfuellen", "Verbrauchsartikel nachfüllen", "psch", (0.1, 0.2), qty_from="once",
           material_per_unit=(3, 8)),
        Op("fotos", "Wohnung kontrollieren und Fotos schicken", "psch", (0.1, 0.2),
           qty_from="once"),
    ],
)

TONNEN = _job(
    "reinigung", "muelltonnen", "Mülltonnen reinigen", "Stk", setup_hours=(0.4, 0.7),
    typical_size=(2, 6), at=(9.73, 30.73), confidence="medium", sources=[_IKB],
    note_keys=["tonnen_leer"],
    guided_form=[
        _menge("mu_tonnen", "Tonnen mit 120 oder 240 Litern", "Stk", 4),
        _num("mu_container", "Container mit 660 bis 1.100 Litern", "Stk", 0),
        _pick("mu_rhythmus", "Wie oft?", [
            ("einmal", "Einmalig"), ("vierzehntaegig", "Alle zwei Wochen"),
            ("woechentlich", "Wöchentlich")], "einmal",
            uplift={"vierzehntaegig": (-0.35, -0.20), "woechentlich": (-0.45, -0.30)}),
    ],
    operations=[
        Op("tonnen", "Tonne mit Hochdruck reinigen und desinfizieren", "Stk", (0.10, 0.20),
           material_per_unit=(3, 7)),
        Op("container", "Container mit Hochdruck reinigen und desinfizieren", "Stk", (0.25, 0.40),
           qty_from="mu_container", material_per_unit=(6, 14)),
    ],
)

GASTRO = _job(
    "reinigung", "gastrokueche", "Gastroküche grundreinigen", "m2", setup_hours=(0.5, 1.0),
    typical_size=(15, 45), sources=[_OENORM, _TL_REIN],
    note_keys=["gastro_abluft", "gastro_betrieb"],
    guided_form=[
        _menge("gk_flaeche", "Küchenfläche", "m2", 30),
        _num("gk_geraete", "Große Geräte (Herd, Fritteuse, Kombidämpfer)", "Stk", 4),
        _num("gk_haube", "Länge der Abzugshaube", "lfm", 2),
        _pick("gk_fett", "Verschmutzung", [
            ("normal", "Normal, wird regelmäßig gereinigt"), ("stark", "Stark verfettet")],
            "normal", uplift={"stark": (0.30, 0.60)},
            **_dearer({"stark": (0.20, 0.50)}, "flaechen", "geraete", "haube")),
        _yes("gk_nacht", "Nachts nach Betriebsschluss", uplift={"True": (0.15, 0.35)}),
    ],
    operations=[
        Op("flaechen", "Böden, Wände und Arbeitsflächen entfetten", "m2", (0.08, 0.15),
           material_per_unit=(0.5, 1.2)),
        Op("geraete", "Gerät außen und dahinter reinigen", "Stk", (0.3, 0.6),
           qty_from="gk_geraete", material_per_unit=(1, 3)),
        Op("haube", "Abzugshaube und Filter entfetten", "lfm", (0.5, 1.0), qty_from="gk_haube",
           material_per_unit=(2, 5)),
    ],
)


# ══ KFZ ═══════════════════════════════════════════════════════════════════

# Ø 93.62 € = 78 net: about half an hour with the papers at the workshop rate.
PICKERL = _job(
    "kfz", "pickerl", "Pickerl-Überprüfung (§ 57a)", offer=("AT",), at=(50.25, 130.33),
    confidence="medium", sources=[_AK_PICKERL, _AK_MOPED],
    band_by_answer={"pk_fahrzeug": {"motorrad": {"AT": (23.33, 74.30), "DE": None},
                                    "moped": {"AT": (20.83, 74.30), "DE": None}}},
    note_keys=["pickerl_maengel", "pickerl_fristen"],
    guided_form=[
        _swap("pk_fahrzeug", "Fahrzeug", [
            ("pkw", "Auto"), ("motorrad", "Motorrad"), ("moped", "Moped")]),
        _yes("pk_vorab", "Vorher durchsehen und Mängel melden", "vorab"),
        _yes("pk_nachpruefung", "Nachprüfung nach einer Reparatur", "nachpruefung"),
    ],
    operations=[
        Op("pkw", "Begutachtung nach § 57a inkl. Plakette", "Stk", (0.35, 0.50)),
        Op("motorrad", "Begutachtung Motorrad nach § 57a inkl. Plakette", "Stk", (0.20, 0.30)),
        Op("moped", "Begutachtung Moped nach § 57a inkl. Plakette", "Stk", (0.15, 0.25)),
        Op("vorab", "Fahrzeug durchsehen und Mängelliste schreiben", "Stk", (0.25, 0.40)),
        Op("nachpruefung", "Nachprüfung der behobenen Mängel", "Stk", (0.15, 0.25)),
    ],
)

# The fee belongs to the inspection body and is passed on.
HU = _job(
    "kfz", "hu_au", "HU und AU vorbereiten und vorführen", offer=("DE",), sources=[_ADAC_HU],
    note_keys=["hu_maengel"],
    guided_form=[
        _pick("hu_fahrzeug", "Fahrzeug", [("pkw", "Auto"), ("motorrad", "Motorrad")], "pkw",
              drops={"motorrad": ["gebuehr"]}, adds={"motorrad": ["gebuehr_motorrad"]},
              **_more({"motorrad": (-0.40, -0.25)}, "vorab")),
        _yes("hu_frist", "Termin um mehr als zwei Monate überzogen", "zuschlag"),
        _yes("hu_nachpruefung", "Nachprüfung nach einer Reparatur", "nachpruefung",
             "nachpruefung_gebuehr"),
    ],
    operations=[
        Op("vorab", "Fahrzeug vorab durchsehen", "Stk", (0.30, 0.50)),
        Op("vorfuehren", "Fahrzeug bei der Prüfstelle vorführen", "Stk", (0.15, 0.30)),
        Op("gebuehr", "Gebühr der Prüfstelle für HU und AU", "psch", (0.0, 0.0), kind="other",
           fee_net={"DE": [134.45, 163]}, qty_from="once"),
        Op("gebuehr_motorrad", "Gebühr der Prüfstelle für das Motorrad", "psch", (0.0, 0.0),
           kind="other", fee_net={"DE": [75.63, 90]}, qty_from="once"),
        Op("zuschlag", "Zuschlag der Prüfstelle für die vertiefte Prüfung", "psch", (0.0, 0.0),
           kind="other", fee_net={"DE": [26.89, 32.60]}, qty_from="once"),
        Op("nachpruefung", "Nachprüfung vorführen", "psch", (0.15, 0.30), qty_from="once"),
        Op("nachpruefung_gebuehr", "Gebühr der Prüfstelle für die Nachprüfung", "psch",
           (0.0, 0.0), kind="other", fee_net={"DE": [25.21, 30]}, qty_from="once"),
    ],
)

BREMSEN = _job(
    "kfz", "bremsen", "Bremsen erneuern (je Achse)", band_basis="per_unit", setup_hours=(0.1, 0.2), de=(101.68, 236.97),
    confidence="medium",
    sources=[_fg("bremsbelaege-wechseln-kosten", "Beläge je Achse 121–282 € je nach Modell, davon "
                 "Teile 50–150 €; bis 90 Minuten", "2026-08-06"), _ADAC_BREMS],
    band_by_answer={"br_umfang": {"scheiben": {"AT": None, "DE": None}}},
    note_keys=["aw_modellabhaengig"],
    guided_form=[
        _menge("br_achsen", "Anzahl Achsen", "Stk", 1),
        _pick("br_umfang", "Was wird erneuert?", [
            ("belaege", "Nur Bremsbeläge"), ("scheiben", "Beläge und Bremsscheiben")], "belaege",
            adds={"scheiben": ["scheiben"]}),
        _pick("br_klasse", "Fahrzeugklasse", [
            ("mittel", "Kompakt- und Mittelklasse"), ("klein", "Kleinwagen"),
            ("gross", "SUV, Transporter oder Oberklasse")], "mittel",
            **_dearer({"klein": (-0.35, -0.20), "gross": (0.30, 0.80)}, "belaege", "scheiben")),
        _yes("br_parkbremse", "Elektrische Parkbremse", "parkbremse"),
        _yes("br_rost", "Schrauben stark verrostet", uplift={"True": (0.20, 0.45)}),
    ],
    operations=[
        Op("belaege", "Bremsbeläge tauschen und Probefahrt", "Stk", (0.6, 1.0),
           material_per_unit=(42, 126)),
        # ADAC: about 450 € with pads on a small car, front.
        Op("scheiben", "Bremsscheiben tauschen", "Stk", (0.4, 0.6), material_per_unit=(50, 150)),
        Op("parkbremse", "Parkbremse mit Diagnosegerät zurückstellen", "Stk", (0.1, 0.2)),
    ],
)

# fairgarage prints 116-472 € as prices "from", so there is no range.
JAHR = _job(
    "kfz", "jahresservice", "Jahresservice nach Herstellerplan", setup_hours=(0.2, 0.4),
    sources=[_AK_WERK, _fg("inspektion-kosten", "Ab-Preise 116–472 € je nach Modell; klein 1–2 h, "
                           "groß ab 4 h", "2026-11-24")],
    note_keys=["aw_modellabhaengig", "verschleissteile_auto"],
    guided_form=[
        _pick("js_umfang", "Umfang", [
            ("klein", "Kleiner Umfang nach Plan"),
            ("gross", "Großer Umfang mit Luftfilter und Zündkerzen")], "klein",
            adds={"gross": ["gross"]}),
        _pick("js_antrieb", "Antrieb", [
            ("verbrenner", "Benzin, Diesel oder Hybrid"), ("elektro", "Elektroauto")],
            "verbrenner", drops={"elektro": ["oel"]},
            # AK Wien: Ø 220.47 an hour on an electric car against 187.74.
            uplift={"elektro": (0.10, 0.25)}),
        _yes("js_eintrag", "Eintrag ins digitale Serviceheft", "eintrag"),
        _yes("js_bremsfluessigkeit", "Bremsflüssigkeit gleich wechseln", "bremsfluessigkeit"),
    ],
    operations=[
        Op("service", "Service nach Herstellerplan mit Sichtprüfung", "Stk", (1.0, 1.6)),
        _mat("oel", "Öl und Filter", "Stk", (55, 150)),
        Op("gross", "Luftfilter, Innenraumfilter und Zündkerzen tauschen", "Stk", (1.2, 2.2),
           material_per_unit=(60, 160)),
        Op("eintrag", "Digitales Serviceheft eintragen", "psch", (0.1, 0.2), qty_from="once"),
        Op("bremsfluessigkeit", "Bremsflüssigkeit wechseln", "psch", (0.15, 0.25),
           qty_from="once", material_per_unit=(8, 17)),
    ],
)

EINLAGERN = _job(
    "kfz", "raeder_einlagern", "Räder einlagern (je Satz und Saison)", band_basis="per_unit", setup_hours=(0.0, 0.0),
    de=(21.01, 45),
    sources=[_fg("reifen-einlagern-kosten", "Einlagern 25–45 € je Satz", "2026", "unknown")],
    note_keys=["einlagern_zustand"],
    guided_form=[
        _menge("re_saetze", "Anzahl Radsätze", "Stk", 1),
        _yes("re_waschen", "Räder waschen", "waschen"),
        _yes("re_wuchten", "Räder wuchten", "wuchten"),
    ],
    operations=[
        Op("einlagern", "Räder beschriften, prüfen und einlagern", "Stk", (0.10, 0.20)),
        _mat("platz", "Lagerplatz für eine Saison", "Stk", (8, 18)),
        Op("waschen", "Räder waschen und trocknen", "Stk", (0.15, 0.25)),
        Op("wuchten", "Vier Räder wuchten", "Stk", (0.25, 0.40), material_per_unit=(4, 10)),
    ],
)

KLIMA = _job(
    "kfz", "klimaservice", "Klimaservice (Anlage prüfen und befüllen)",
    sources=[_rep("magazin/klimaservice-kosten", "R134a 105–150, R1234yf rund 200 €; "
                  "Desinfektion 10–50, Filter 30–50 €", "2022"),
             _fg("klimaanlage-befuellen-kosten", "76–83 € ohne Kältemittel, R1234yf ab 160 €/kg; "
                 "30–60 Minuten", "2026-07-28")],
    band_by_answer={"ks_mittel": {"r134a": {"AT": None, "DE": (88.24, 150)}}},
    note_keys=["klima_undicht"],
    guided_form=[
        _pick("ks_mittel", "Kältemittel", [
            ("r1234yf", "R1234yf (neuere Autos)"), ("r134a", "R134a (ältere Autos)")], "r1234yf",
            drops={"r134a": ["mittel_neu"]}, adds={"r134a": ["mittel_alt"]},
            help_de="Steht auf dem Aufkleber im Motorraum."),
        _yes("ks_desinfektion", "Anlage desinfizieren", "desinfektion"),
        _yes("ks_filter", "Innenraumfilter tauschen", "filter"),
        _yes("ks_leck", "Undichte Stelle suchen", "leck"),
    ],
    operations=[
        Op("service", "Anlage absaugen, auf Dichtheit prüfen und befüllen", "Stk", (0.40, 0.70)),
        # 0.4-0.6 kg at 134 € net.
        _mat("mittel_neu", "Kältemittel R1234yf und Öl", "Stk", (54, 90)),
        _mat("mittel_alt", "Kältemittel R134a und Öl", "Stk", (10, 25)),
        Op("desinfektion", "Anlage desinfizieren", "Stk", (0.10, 0.20), material_per_unit=(6, 18)),
        Op("filter", "Innenraumfilter tauschen", "Stk", (0.10, 0.20), material_per_unit=(15, 30)),
        Op("leck", "Undichte Stelle suchen", "Stk", (0.50, 1.00), material_per_unit=(5, 12)),
    ],
)

# repareo prints totals. The glass is what they leave after the labour.
SCHEIBE = _job(
    "kfz", "scheibe", "Steinschlag reparieren oder Scheibe tauschen", de=(50.42, 130),
    sources=[_rep("steinschlag", "Steinschlag 60–130 € (rund 30 Minuten); Frontscheibe 300–1.900 "
                  "(1–3 h), Seite 100–350, Heck 250–600, Kamera kalibrieren 60–120 €", "2026"),
             _ADAC_SMART],
    band_by_answer={"sg_schaden": {
        "front": {"AT": None, "DE": (252.10, 1900)}, "seite": {"AT": None, "DE": (84.03, 350)},
        "heck": {"AT": None, "DE": (210.08, 600)}}},
    note_keys=["scheibe_versicherung"],
    guided_form=[
        _swap("sg_schaden", "Was ist beschädigt?", [
            ("steinschlag", "Kleiner Steinschlag"), ("front", "Frontscheibe gerissen"),
            ("seite", "Seitenscheibe"), ("heck", "Heckscheibe")],
            note_if={"steinschlag": "steinschlag_grenze"}),
        _num("sg_weitere", "Weitere Steinschläge", "Stk", 0,
             ignored_if={"sg_schaden": ["front", "seite", "heck"]}),
        _yes("sg_kamera", "Kamera hinter der Frontscheibe", "kamera",
             ignored_if={"sg_schaden": ["steinschlag", "seite", "heck"]}),
    ],
    operations=[
        Op("steinschlag", "Steinschlag mit Harz füllen", "Stk", (0.35, 0.60),
           material_per_unit=(8, 20)),
        Op("weitere", "Weiteren Steinschlag füllen", "Stk", (0.15, 0.25), qty_from="sg_weitere",
           material_per_unit=(3, 8)),
        Op("front", "Frontscheibe tauschen und einkleben", "Stk", (1.5, 3.0),
           material_per_unit=(250, 580)),
        Op("seite", "Seitenscheibe tauschen und Splitter entfernen", "Stk", (0.7, 1.2),
           material_per_unit=(40, 150)),
        Op("heck", "Heckscheibe tauschen", "Stk", (1.0, 2.0), material_per_unit=(100, 250)),
        Op("kamera", "Kamera kalibrieren", "psch", (0.3, 0.5), qty_from="once",
           material_per_unit=(10, 50)),
    ],
)

SMART = _job(
    "kfz", "smart_repair", "Dellen und Kratzer ausbessern (Smart Repair)", band_basis="per_unit", de=(58.82, 100.84),
    sources=[_fg("dellen-entfernen-kosten", "Delle im Stahlblech bis 50 mm 70–120, 100–200 mm "
                 "160–240 €; Aluminium +40 €", "2026-08-07"), _ADAC_SMART],
    band_by_answer={"sr_art": {
        "delle_gross": {"AT": None, "DE": (134.45, 201.68)},
        "kratzer": {"AT": None, "DE": (42.02, 100)},
        "kunststoff": {"AT": None, "DE": None}, "felge": {"AT": None, "DE": None}}},
    note_keys=["smart_grenze"],
    guided_form=[
        _menge("sr_anzahl", "Anzahl Schäden", "Stk", 1),
        _swap("sr_art", "Was wird ausgebessert?", [
            ("delle", "Delle bis 5 cm, Lack heil"), ("delle_gross", "Delle über 5 cm, Lack heil"),
            ("kratzer", "Kratzer im Lack"), ("kunststoff", "Riss oder Delle im Stoßfänger"),
            ("felge", "Kratzer an der Felge")]),
        _yes("sr_alu", "Blech aus Aluminium oder schwer zugänglich", "alu",
             ignored_if={"sr_art": ["kratzer", "kunststoff", "felge"]}),
    ],
    operations=[
        Op("delle", "Delle ausdrücken", "Stk", (0.35, 0.60)),
        Op("delle_gross", "Große Delle ausdrücken", "Stk", (0.8, 1.2)),
        Op("kratzer", "Kratzer schleifen, lackieren und polieren", "Stk", (0.3, 0.6),
           material_per_unit=(5, 15)),
        Op("kunststoff", "Kunststoffteil reparieren und lackieren", "Stk", (0.7, 1.2),
           material_per_unit=(10, 30)),
        Op("felge", "Felge schleifen und lackieren", "Stk", (0.7, 1.1), material_per_unit=(10, 25)),
        # fairgarage: +40 € gross.
        Op("alu", "Mehraufwand für Aluminium oder schlechten Zugang", "Stk", (0.2, 0.3)),
    ],
)

# The cleaner's rate: at the mechanic's, 2 to 3.5 hours inside the car would
# cost three times what autoscout24.at prints for it.
AUFBEREITUNG = _job(
    "kfz", "aufbereitung", "Auto aufbereiten", rate_trade="reinigung", at=(83.33, 165),
    confidence="medium", no_min_callout=True, sources=[_AS24, _ADAC_PFLEGE, _MJ_KERAMIK],
    band_by_answer={"au_umfang": {"aussen": {"AT": (183.33, 275), "DE": None},
                                  "komplett": {"AT": None, "DE": None}}},
    guided_form=[
        _pick("au_umfang", "Umfang", [
            ("innen", "Nur innen"), ("aussen", "Nur außen"), ("komplett", "Innen und außen")],
            "innen", drops={"aussen": ["innen"]},
            adds={"aussen": ["aussen"], "komplett": ["aussen"]}),
        _pick("au_zustand", "Zustand", [
            ("normal", "Normal verschmutzt"), ("stark", "Stark verschmutzt oder Tierhaare")],
            "normal", **_more({"stark": (0.50, 0.90)}, "innen", "aussen")),
        _yes("au_politur", "Lack polieren", "politur"),
        _yes("au_keramik", "Keramikversiegelung", "keramik", note_if={"True": "keramik_lack"}),
        _yes("au_leder", "Ledersitze pflegen", "leder"),
        _yes("au_geruch", "Geruch entfernen", "geruch"),
    ],
    operations=[
        Op("innen", "Innenraum reinigen, Sitze und Teppiche absaugen und shampoonieren", "Stk",
           (2.0, 3.5), material_per_unit=(15, 35)),
        Op("aussen", "Handwäsche, Flugrost entfernen und Lack versiegeln", "Stk", (3.5, 5.5),
           material_per_unit=(30, 60)),
        Op("politur", "Lack maschinell polieren", "Stk", (1.8, 3.2), material_per_unit=(15, 30)),
        Op("keramik", "Keramikversiegelung auftragen", "Stk", (3.0, 5.0),
           material_per_unit=(60, 100)),
        Op("leder", "Leder reinigen und pflegen", "Stk", (0.7, 1.2), material_per_unit=(10, 20)),
        Op("geruch", "Geruch mit Ozon entfernen", "Stk", (0.5, 1.0), material_per_unit=(15, 30)),
    ],
)

ACHSE = _job(
    "kfz", "achsvermessung", "Achsvermessung", de=(42.86, 79.83),
    sources=[_fg("fahrwerksvermessung", "51–95 € je nach Modell", "2026-08-06")],
    guided_form=[
        _yes("av_einstellen", "Spur und Sturz einstellen", "einstellen"),
        _yes("av_kamera", "Assistenzsysteme neu einstellen", "kamera"),
        _yes("av_rost", "Einstellschrauben verrostet", uplift={"True": (0.20, 0.50)}),
    ],
    operations=[
        Op("vermessen", "Achsen vermessen und Protokoll drucken", "Stk", (0.30, 0.45)),
        Op("einstellen", "Spur und Sturz einstellen", "Stk", (0.25, 0.50)),
        Op("kamera", "Kamera oder Radar kalibrieren", "Stk", (0.5, 1.0)),
    ],
)

BATTERIE = _job(
    "kfz", "autobatterie", "Autobatterie tauschen", setup_hours=(0.05, 0.15), de=(147.06, 282.35),
    confidence="medium",
    sources=[_fg("autobatterie-kosten", "175–336 € je nach Modell, Batterie ab rund 100, Arbeit ab "
                 "rund 30 €; 30–60 Minuten", "2026-08-06")],
    note_keys=["altbatterie"],
    guided_form=[
        _yes("ab_startstopp", "Start-Stopp-Automatik", "anlernen",
             **_dearer({"True": (0.30, 0.60)}, "batterie")),
        _yes("ab_versteckt", "Batterie im Kofferraum oder unter dem Sitz",
             uplift={"True": (0.20, 0.50)}),
        _yes("ab_lichtmaschine", "Lichtmaschine mitprüfen", "lichtmaschine"),
    ],
    operations=[
        Op("tausch", "Batterie tauschen und prüfen", "Stk", (0.3, 0.6)),
        _mat("batterie", "Neue Batterie", "Stk", (84, 200)),
        Op("anlernen", "Batterie am Steuergerät anlernen", "Stk", (0.10, 0.25)),
        Op("lichtmaschine", "Lichtmaschine und Ruhestrom messen", "Stk", (0.2, 0.4)),
    ],
)

# The hours are what the page's price leaves at the workshop rate; the car
# stands longer (30 to 45 minutes).
FLUESSIGKEIT = _job(
    "kfz", "bremsfluessigkeit", "Bremsflüssigkeit wechseln", setup_hours=(0.05, 0.10),
    de=(31.93, 47.06), confidence="medium",
    sources=[_fg("bremsfluessigkeit-wechseln-kosten", "38–56 € je nach Modell, rund 20 €/l; "
                 "30–45 Minuten; erstmals nach drei, dann alle zwei Jahre", "2026-12-01")],
    guided_form=[
        _yes("bf_kupplung", "Kupplung mit entlüften", "kupplung"),
        _yes("bf_pruefen", "Bremsen gleich mitprüfen", "pruefen"),
    ],
    operations=[
        Op("wechsel", "Bremsflüssigkeit wechseln und entlüften", "Stk", (0.10, 0.20),
           material_per_unit=(8, 17)),
        Op("kupplung", "Kupplung entlüften", "Stk", (0.15, 0.25)),
        Op("pruefen", "Beläge, Scheiben und Leitungen prüfen", "Stk", (0.15, 0.30)),
    ],
)

DIAGNOSE = _job(
    "kfz", "fehlersuche", "Fehlersuche und Fehlerspeicher auslesen", sources=[_AK_WERK],
    note_keys=["fehlersuche_aufwand"],
    guided_form=[
        _num("fd_stunden", "Weitere Fehlersuche", "h", 0,
             help_de="Nur wenn das Auslesen allein nicht reicht, zum Beispiel 1 Stunde."),
        _yes("fd_probefahrt", "Mit Probefahrt", "probefahrt"),
        _yes("fd_angebot", "Kostenvoranschlag für die Reparatur", "angebot"),
    ],
    operations=[
        Op("auslesen", "Fehlerspeicher auslesen und auswerten", "Stk", (0.3, 0.5)),
        Op("suche", "Fehler suchen und messen", "h", (1.0, 1.0), qty_from="fd_stunden"),
        Op("probefahrt", "Probefahrt", "psch", (0.2, 0.3), qty_from="once"),
        Op("angebot", "Kostenvoranschlag schreiben", "psch", (0.2, 0.4), qty_from="once"),
    ],
)

ZAHNRIEMEN = _job(
    "kfz", "zahnriemen", "Zahnriemen wechseln", setup_hours=(0.1, 0.2), de=(369.75, 756.30),
    confidence="medium",
    sources=[_fg("zahnriemenwechsel-kosten", "Ohne Wasserpumpe 305–600, mit 440–900 €; "
                 "Riemensatz 80–180, Pumpe 40–120, Dichtungen 20–60 €", "2026-12-08")],
    band_by_answer={"zr_pumpe": {"False": {"AT": None, "DE": (256.30, 504.20)}}},
    note_keys=["aw_modellabhaengig"],
    guided_form=[
        Q("zr_pumpe", "Wasserpumpe mit erneuern", "bool", affects="variant", default=True,
          drops={"False": ["pumpe"]}),
        _pick("zr_klasse", "Motor", [
            ("normal", "Vierzylinder, gut zugänglich"), ("gross", "Sechszylinder oder enger Einbau")],
            "normal", uplift={"gross": (0.40, 0.90)},
            **_dearer({"gross": (0.20, 0.60)}, "riemen", "pumpe")),
        _yes("zr_dichtung", "Dichtringe an den Wellen tauschen", "dichtung"),
    ],
    operations=[
        Op("riemen", "Zahnriemen und Spannrollen wechseln", "Stk", (2.0, 3.0),
           material_per_unit=(67, 151)),
        Op("pumpe", "Wasserpumpe und Kühlmittel erneuern", "Stk", (0.4, 0.8),
           material_per_unit=(42, 118)),
        Op("dichtung", "Dichtringe tauschen", "Stk", (0.3, 0.6), material_per_unit=(17, 50)),
    ],
)

GEBRAUCHT = _job(
    "kfz", "gebrauchtwagencheck", "Gebrauchtwagen vor dem Kauf prüfen", setup_hours=(0.1, 0.2),
    sources=[_AK_WERK], note_keys=["gebraucht_grenze"],
    guided_form=[
        _yes("gc_protokoll", "Schriftliches Protokoll mit Fotos", "protokoll"),
        _yes("gc_auslesen", "Fehlerspeicher auslesen", "auslesen"),
        _yes("gc_vor_ort", "Beim Verkäufer vor Ort", "anfahrt"),
    ],
    operations=[
        Op("check", "Technik, Karosserie und Unterboden prüfen", "Stk", (0.75, 1.25)),
        Op("probefahrt", "Probefahrt", "psch", (0.2, 0.3), qty_from="once"),
        Op("protokoll", "Protokoll mit Fotos schreiben", "psch", (0.2, 0.4), qty_from="once"),
        Op("auslesen", "Fehlerspeicher auslesen und auswerten", "Stk", (0.2, 0.4)),
        Op("anfahrt", "Anfahrt zum Verkäufer", "psch", (0.5, 1.0), kind="travel", qty_from="once",
           material_per_unit=(5, 15)),
    ],
)


# ══ Fahrrad ═══════════════════════════════════════════════════════════════
#
# The labour is fitted to Decathlon's Austrian list (gross, ÷ 1.1). Parts
# differ with the bicycle and are estimated.

def _rad(key, label, **kw):
    """A repair of a bicycle: 10 % VAT in Austria, and the drive on request."""
    q = _yes(f"{kw['guided_form'][0].key[:2]}_vor_ort", "Beim Kunden vor Ort", "anfahrt")
    kw["guided_form"] = [*kw["guided_form"], q]
    kw["operations"] = [*kw["operations"], ANFAHRT_RAD]
    kw.setdefault("sources", [_DECA])
    return _job("fahrrad", key, label, vat_at="bike_repair", **kw)


REIFEN = _rad(
    "platten", "Reifenpanne: Schlauch oder Mantel tauschen", band_basis="per_unit", sources=[_DECA, _UPWAY],
    de=(19.92, 39.89), confidence="medium",
    band_by_answer={"fp_teil": {"mantel": {"AT": None, "DE": None}},
                    "fp_rad": {"motor": {"AT": None, "DE": None},
                               "lastenrad": {"AT": None, "DE": None}}},
    guided_form=[
        _menge("fp_raeder", "Anzahl Räder", "Stk", 1),
        _pick("fp_teil", "Was wird getauscht?", [
            ("schlauch", "Nur der Schlauch"), ("mantel", "Mantel und Schlauch")], "schlauch",
            adds={"mantel": ["mantel"]}),
        _pick("fp_rad", "Welches Rad?", [
            ("einfach", "Vorne oder hinten ohne Motor"), ("motor", "Rad mit Motor oder Nabenschaltung"),
            ("lastenrad", "Lastenrad hinten")], "einfach",
            uplift={"motor": (0.50, 0.90), "lastenrad": (0.90, 1.50)}),
    ],
    operations=[
        Op("schlauch", "Rad ausbauen und Schlauch tauschen", "Stk", (0.20, 0.32),
           material_per_unit=(5, 10)),
        Op("mantel", "Neuen Mantel aufziehen", "Stk", (0.05, 0.10), material_per_unit=(18, 40)),
    ],
)

RADBREMSE = _rad(
    "bremsen", "Fahrradbremse einstellen oder reparieren", band_basis="per_unit", sources=[_DECA, _UPWAY],
    guided_form=[
        _menge("fb_anzahl", "Anzahl Bremsen", "Stk", 1),
        _swap("fb_arbeit", "Was ist zu tun?", [
            ("belaege", "Bremsbeläge tauschen"), ("einstellen", "Bremse einstellen"),
            ("entlueften", "Scheibenbremse entlüften"), ("zug", "Bremszug tauschen")]),
        _yes("fb_scheibe", "Bremsscheibe tauschen", "scheibe"),
    ],
    operations=[
        Op("belaege", "Bremsbeläge tauschen und einstellen", "Stk", (0.25, 0.40),
           material_per_unit=(8, 18)),
        Op("einstellen", "Bremse einstellen", "Stk", (0.20, 0.35)),
        Op("entlueften", "Bremse entlüften und Öl erneuern", "Stk", (0.50, 0.80),
           material_per_unit=(3, 6)),
        Op("zug", "Bremszug und Hülle tauschen", "Stk", (0.35, 0.55), material_per_unit=(4, 9)),
        Op("scheibe", "Bremsscheibe tauschen", "Stk", (0.15, 0.25), material_per_unit=(15, 35)),
    ],
)

ANTRIEB = _rad(
    "antrieb", "Fahrradkette, Kassette oder Kettenblatt tauschen", sources=[_DECA, _UPWAY],
    guided_form=[
        _yes("fa_kassette", "Kassette mit tauschen", "kassette"),
        _yes("fa_kettenblatt", "Kettenblatt mit tauschen", "kettenblatt"),
        _yes("fa_ebike", "Verstärkte Teile für E-Bike",
             **_dearer({"True": (0.20, 0.50)}, "kette", "kassette", "kettenblatt")),
    ],
    operations=[
        Op("kette", "Kette tauschen und Schaltung prüfen", "Stk", (0.30, 0.45),
           material_per_unit=(15, 40)),
        Op("kassette", "Kassette tauschen", "Stk", (0.20, 0.35), material_per_unit=(25, 60)),
        Op("kettenblatt", "Kettenblatt tauschen", "Stk", (0.25, 0.45), material_per_unit=(20, 50)),
    ],
)

SCHALTUNG = _rad(
    "schaltung", "Fahrradschaltung einstellen oder reparieren", sources=[_DECA, _UPWAY],
    guided_form=[
        _swap("fs_arbeit", "Was ist zu tun?", [
            ("einstellen", "Schaltung einstellen"), ("zug", "Schaltzug tauschen"),
            ("schaltwerk", "Schaltwerk tauschen")]),
        _pick("fs_art", "Art der Schaltung", [
            ("kette", "Kettenschaltung"), ("nabe", "Nabenschaltung"),
            ("elektronisch", "Elektronische Schaltung")], "kette",
            uplift={"nabe": (0.15, 0.35), "elektronisch": (0.20, 0.50)}),
    ],
    operations=[
        Op("einstellen", "Schaltung einstellen", "Stk", (0.25, 0.45)),
        Op("zug", "Schaltzug und Hülle tauschen und einstellen", "Stk", (0.40, 0.60),
           material_per_unit=(4, 9)),
        Op("schaltwerk", "Schaltwerk tauschen und einstellen", "Stk", (0.35, 0.60),
           material_per_unit=(25, 70)),
    ],
)

LAUFRAD = _rad(
    "laufrad", "Laufrad zentrieren, reparieren oder tauschen", band_basis="per_unit",
    guided_form=[
        _menge("fl_anzahl", "Anzahl Laufräder", "Stk", 1),
        _swap("fl_arbeit", "Was ist zu tun?", [
            ("zentrieren", "Laufrad zentrieren"), ("speichen", "Gebrochene Speichen tauschen"),
            ("tauschen", "Neues Laufrad einbauen")]),
    ],
    operations=[
        Op("zentrieren", "Laufrad zentrieren", "Stk", (0.35, 0.55)),
        Op("speichen", "Speichen tauschen und zentrieren", "Stk", (0.50, 0.75),
           material_per_unit=(2, 6)),
        Op("tauschen", "Laufrad tauschen, Reifen und Kassette umbauen", "Stk", (0.40, 0.60),
           material_per_unit=(40, 110)),
    ],
)

# Finding a fault is not a repair, so the standard rate stands here.
EBIKE = _job(
    "fahrrad", "ebike_diagnose", "E-Bike-Diagnose (Motor, Akku und Software)",
    sources=[_DECA, _UPWAY], note_keys=["ebike_reparatur_extra"],
    guided_form=[
        _yes("ed_akku", "Akku mit Kapazitätsmessung prüfen", "akku"),
        _yes("ed_update", "Software aktualisieren", "update"),
        _num("ed_stunden", "Weitere Fehlersuche", "h", 0,
             help_de="Nur wenn das Auslesen allein nicht reicht, zum Beispiel 1 Stunde."),
    ],
    operations=[
        Op("diagnose", "System auslesen, Motor und Stecker prüfen", "Stk", (0.35, 0.60)),
        Op("akku", "Kapazität des Akkus messen", "Stk", (0.20, 0.35)),
        Op("update", "Software aktualisieren", "Stk", (0.20, 0.35)),
        Op("suche", "Fehler suchen und messen", "h", (1.0, 1.0), qty_from="ed_stunden"),
    ],
)

KOMPLETT = _rad(
    "komplettueberholung", "Fahrrad komplett überholen", sources=[_TREK],
    note_keys=["verschleissteile_extra"],
    guided_form=[
        _yes("fk_ebike", "E-Bike mit Motor und Akku", "ebike"),
        _yes("fk_federung", "Federgabel warten", "federung"),
        _yes("fk_rahmen", "Rahmen polieren und versiegeln", "rahmen"),
    ],
    operations=[
        # Trek's largest service: 369.99 €.
        Op("zerlegen", "Rad zerlegen, alle Lager reinigen, fetten und neu einstellen", "Stk",
           (5.0, 7.0), material_per_unit=(25, 60)),
        Op("ebike", "Motor und Akku prüfen, Software aktualisieren", "Stk", (0.5, 1.0)),
        Op("federung", "Federgabel zerlegen und Öl erneuern", "Stk", (1.0, 1.6),
           material_per_unit=(15, 35)),
        Op("rahmen", "Rahmen polieren und versiegeln", "Stk", (0.5, 0.9), material_per_unit=(4, 10)),
    ],
)


# ══ Gutachter ═════════════════════════════════════════════════════════════

# The Austrian pages are far above the German one, so the hours (estimated)
# take a factor in Germany: about 370 EUR inside 300-500 gross.
# Austria issues the certificate from the calculation only (the page names one
# kind); the one by consumption is German.
AUSWEIS = _job(
    "gutachter", "energieausweis", "Energieausweis erstellen", setup_hours=(0.5, 0.8),
    at=(250, 1000), de=(252.10, 500), confidence="medium", hours_factor={"DE": 0.65},
    sources=[_s("https://www.finfo.at/finanzierung/energieausweis/",
                "Ein- und Zweifamilienhaus 300–600 €; höchstens zehn Jahre gültig", "Stk",
                "2026-08-22", "unknown", "AT"),
             _s("https://www.infina.at/ratgeber/energieausweis-in-oesterreich/",
                "Rund 500–1.000 €", "Stk", "2026-09-21", "unknown", "AT"),
             _s("https://www.adac.de/rund-ums-haus/energie/spartipps/energieausweis/",
                "Bedarfsausweis Einfamilienhaus 300–500, Mehrfamilienhaus 500–1.500; "
                "Verbrauchsausweis 50–120 bzw. 100–400 €; zehn Jahre gültig", "Stk", "2026-07-29",
                "unknown", "DE")],
    band_by_answer={"ea_gebaeude": {"mfh": {"AT": None, "DE": (420.17, 1500)}},
                    "ea_art": {"verbrauch": {"AT": None, "DE": (42.02, 120)}}},
    note_keys=["ausweis_gueltig"],
    guided_form=[
        _pick("ea_gebaeude", "Gebäude", [
            ("efh", "Ein- oder Zweifamilienhaus"), ("mfh", "Mehrfamilienhaus")], "efh",
            uplift={"mfh": (0.80, 1.80)}),
        _pick("ea_art", "Art des Ausweises", [
            ("bedarf", "Berechnet aus den Daten des Gebäudes"),
            ("verbrauch", "Nach dem Verbrauch der letzten drei Jahre (nur Deutschland)")],
            "bedarf", drops={"verbrauch": ["aufnahme", "berechnung"]},
            adds={"verbrauch": ["verbrauch"]}),
        _yes("ea_plaene", "Keine Baupläne vorhanden", "aufmass",
             ignored_if={"ea_art": ["verbrauch"]}),
    ],
    operations=[
        Op("aufnahme", "Gebäude aufnehmen", "Stk", (0.8, 1.5)),
        _desk("berechnung", "Energieausweis berechnen und registrieren", (1.5, 3.0)),
        _desk("verbrauch", "Energieausweis nach Verbrauch ausstellen", (0.3, 0.6)),
        Op("aufmass", "Gebäude ausmessen", "Stk", (1.0, 2.0)),
    ],
)

HAUSKAUF = _job(
    "gutachter", "hauskaufberatung", "Hauskauf-Beratung mit Besichtigung", de=(420.17, 850),
    confidence="medium", sources=[_MJ_BAU, _VPB], note_keys=["hauskauf_grenze"],
    guided_form=[
        _pick("hk_objekt", "Was wird gekauft?", [("haus", "Haus"), ("wohnung", "Wohnung")],
              "haus", **_more({"wohnung": (-0.45, -0.25)}, "besichtigung")),
        _yes("hk_unterlagen", "Kaufunterlagen und Pläne prüfen", "unterlagen"),
        _yes("hk_kosten", "Kosten der Sanierung schätzen", "kosten"),
        _yes("hk_wert", "Kaufpreis auf Plausibilität prüfen", "wert"),
    ],
    operations=[
        Op("besichtigung", "Gebäude mit dem Käufer besichtigen", "Stk", (1.5, 2.5)),
        _desk("protokoll", "Kurzbericht mit Mängeln schreiben", (1.0, 2.0)),
        _desk("unterlagen", "Unterlagen und Pläne prüfen", (0.5, 1.0)),
        _desk("kosten", "Sanierungskosten schätzen", (1.0, 2.0)),
        # VPB: 675 € gross at 145 an hour.
        _desk("wert", "Kaufpreis auf Plausibilität prüfen", (3.0, 4.5)),
    ],
)

ABNAHME = _job(
    "gutachter", "bauabnahme", "Bauabnahme oder Wohnungsübergabe begleiten", sources=[_VPB],
    note_keys=["abnahme_recht"],
    guided_form=[
        _pick("ba_objekt", "Was wird übernommen?", [("haus", "Haus"), ("wohnung", "Wohnung")],
              "haus", **_more({"wohnung": (-0.55, -0.40)}, "abnahme")),
        _yes("ba_vorbegehung", "Vorbegehung einige Tage vorher", "vorbegehung"),
        _yes("ba_nachtermin", "Kontrolle nach der Behebung der Mängel", "nachtermin"),
    ],
    operations=[
        Op("abnahme", "Abnahme begleiten und Mängel aufnehmen", "Stk", (3.0, 4.0)),
        _desk("liste", "Mängelliste mit Fotos schreiben", (1.0, 2.0)),
        Op("vorbegehung", "Vorbegehung mit Anfahrt", "Stk", (2.0, 3.0)),
        Op("nachtermin", "Nachkontrolle mit Anfahrt", "Stk", (1.5, 2.5)),
    ],
)

# VPB: 475 € gross a visit with the drive and a short report = 399 net.
KONTROLLE = _job(
    "gutachter", "baukontrolle", "Baubegleitende Kontrolle (je Termin)", setup_hours=(0.0, 0.0),
    typical_size=(2, 8), sources=[_VPB], note_keys=["kontrolle_grenze"],
    guided_form=[
        _menge("bk_termine", "Anzahl Termine", "Stk", 5),
        _pick("bk_umfang", "Gebäude", [
            ("efh", "Ein- oder Zweifamilienhaus"), ("gross", "Mehrfamilienhaus")], "efh",
            uplift={"gross": (0.40, 0.80)}),
        _yes("bk_plan", "Baupläne und Vertrag vorab prüfen", "plan"),
        _yes("bk_feuchte", "Feuchtigkeit messen", "feuchte"),
    ],
    operations=[
        Op("termin", "Arbeiten auf der Baustelle prüfen", "Stk", (1.0, 1.5)),
        Op("fahrt", "Anfahrt je Termin", "Stk", (0.6, 1.0), kind="travel"),
        _desk("bericht", "Kurzbericht mit Fotos je Termin", (0.5, 1.0)),
        _desk("plan", "Baupläne und Vertrag prüfen", (2.0, 4.0), "psch", qty_from="once"),
        Op("feuchte", "Feuchtigkeit im Estrich und Putz messen", "Stk", (0.3, 0.5),
           material_per_unit=(3, 8)),
    ],
)

SCHIMMEL = _job(
    "gutachter", "schimmel", "Schimmel oder Feuchtigkeit begutachten", setup_hours=(0.3, 0.7),
    de=(168.07, 336.13), confidence="medium", sources=[_MJ_SCHIMMEL],
    band_by_answer={"sf_umfang": {"kurzbericht": {"AT": None, "DE": (252.10, 672.27)},
                                  "gutachten": {"AT": None, "DE": (840.34, 2100.84)}}},
    note_keys=["schimmel_sanierung"],
    guided_form=[
        _pick("sf_umfang", "Umfang", [
            ("termin", "Ortstermin mit Beratung"), ("kurzbericht", "Ortstermin mit Kurzbericht"),
            ("gutachten", "Ausführliches Gutachten")], "termin",
            adds={"kurzbericht": ["kurzbericht"], "gutachten": ["gutachten"]}),
        _num("sf_proben", "Materialproben fürs Labor", "Stk", 0),
        _num("sf_luft", "Messungen der Raumluft", "Stk", 0),
    ],
    operations=[
        Op("termin", "Räume besichtigen, Feuchtigkeit messen und beraten", "Stk", (1.5, 2.0)),
        _desk("kurzbericht", "Kurzbericht schreiben", (1.0, 2.0)),
        _desk("gutachten", "Gutachten mit Ursache und Sanierung schreiben", (6.0, 10.0)),
        _mat("proben", "Materialprobe mit Laboranalyse", "Stk", (25, 84), qty_from="sf_proben"),
        _mat("luft", "Luftmessung mit Laboranalyse", "Stk", (269, 319), qty_from="sf_luft"),
    ],
)

BEWERTUNG = _job(
    "gutachter", "immobilienbewertung", "Immobilie bewerten", sources=[_MJ_BAU, _VPB],
    note_keys=["bewertung_zweck"],
    guided_form=[
        _swap("iw_umfang", "Umfang", [
            ("kurz", "Kurzbewertung für Kauf oder Verkauf"),
            ("gutachten", "Ausführliches Verkehrswertgutachten")]),
        _pick("iw_objekt", "Was wird bewertet?", [
            ("haus", "Einfamilienhaus"), ("wohnung", "Wohnung"),
            ("mfh", "Mehrfamilienhaus oder Gewerbe")], "haus",
            uplift={"wohnung": (-0.30, -0.15), "mfh": (0.40, 0.90)}),
        _yes("iw_unterlagen", "Unterlagen beim Amt besorgen", "unterlagen"),
    ],
    operations=[
        Op("besichtigung", "Immobilie besichtigen", "Stk", (1.5, 2.5)),
        _desk("kurz", "Wert berechnen und kurz begründen", (2.0, 3.5)),
        _desk("gutachten", "Verkehrswertgutachten schreiben", (8.0, 14.0)),
        _desk("unterlagen", "Grundbuch und Pläne besorgen", (0.5, 1.5)),
    ],
)

BLOWER = _job(
    "gutachter", "blower_door", "Blower-Door-Test (Luftdichtheit messen)",
    setup_label_de="Anfahrt und Aufbau", at=(333.33, 600), de=(252.10, 800), confidence="medium",
    sources=[_s("https://www.herold.at/blog/blower-door-test-infos-kosten-anbieter/",
                "400–600 € mit Anfahrt und Bericht; rund 90 Minuten, Mehrfamilienhaus bis 4 h",
                "Stk", "2022-08-17", "unknown", "AT"),
             _s("https://www.hausjournal.net/blower-door-test-kosten",
                "300–800 €; weitere Stunde 90–160, Thermografie 100–250, Nebel 100–150 €", "Stk",
                "2023-03-17", "unknown", "DE")],
    note_keys=["blower_vorbereitung"],
    guided_form=[
        _pick("bd_gebaeude", "Gebäude", [
            ("efh", "Ein- oder Zweifamilienhaus"), ("mfh", "Mehrfamilienhaus")], "efh",
            **_more({"mfh": (0.80, 1.50)}, "messung")),
        _yes("bd_leck", "Undichte Stellen suchen", "leck"),
        _yes("bd_thermo", "Mit Wärmebildkamera", "thermo"),
        _yes("bd_nebel", "Mit Nebel sichtbar machen", "nebel"),
    ],
    band_by_answer={"bd_gebaeude": {"mfh": {"AT": None, "DE": None}}},
    operations=[
        Op("messung", "Luftdichtheit messen", "Stk", (1.5, 2.0), material_per_unit=(25, 60)),
        _desk("protokoll", "Messprotokoll schreiben", (0.5, 1.0)),
        Op("leck", "Undichte Stellen suchen und markieren", "Stk", (0.6, 1.0)),
        Op("thermo", "Aufnahmen mit der Wärmebildkamera", "Stk", (0.6, 1.2),
           material_per_unit=(20, 60)),
        Op("nebel", "Undichte Stellen mit Nebel zeigen", "Stk", (0.4, 0.7),
           material_per_unit=(20, 50)),
    ],
)

# Not built, for want of a basis: replacing or painting a body part (the AK
# prints hourly rates, no page prints a price per part), an exhaust, a
# bicycle built from parts, blinds, and the car damage report, whose fee
# follows a table nobody publishes openly.
JOBS = [GLAS, MATRATZE, ORDINATION, FERIEN, TONNEN, GASTRO,
        PICKERL, HU, BREMSEN, JAHR, EINLAGERN, KLIMA, SCHEIBE, SMART, AUFBEREITUNG, ACHSE,
        BATTERIE, FLUESSIGKEIT, DIAGNOSE, ZAHNRIEMEN, GEBRAUCHT,
        REIFEN, RADBREMSE, ANTRIEB, SCHALTUNG, LAUFRAD, EBIKE, KOMPLETT,
        AUSWEIS, HAUSKAUF, ABNAHME, KONTROLLE, SCHIMMEL, BEWERTUNG, BLOWER]

# A line that an answer adds is off until it is asked for.
for _j in JOBS:
    _added = {k for q in _j.guided_form for v in q.adds.values() for k in v}
    _j.operations = [replace(o, optional=o.optional or o.key in _added) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

# How large the house is and what state it is in decide the report.
SITE_VISIT = {GASTRO.key, BEWERTUNG.key}

# (condition, access): each job asks what matters itself.
AXES = {j.key: ("none", "none") for j in JOBS}
AXES[FERIEN.key] = AXES[ORDINATION.key] = ("none", "gebaeude")


# Which line an answer's dearer material belongs to, now that these jobs have
# more than one line with material.
_MATERIAL = {
    "reinigung.grundreinigung": {k: "reinigung" for k in (
        "bad_kalk", "gr_desinfektion", "kueche_fett", "umfang")},
    "reinigung.schaedlinge": {"befall": "behandlung", "schaedling": "behandlung"},
    "reinigung.polstermoebel": {"flecken": "spruehex"},
    "reinigung.unterhalt_buero": {"sanitaer_umfang": "reinigung"},
    "kfz.service_klein": {"kfz_klasse": "material"},
}


def apply_after_pricing(jobs) -> None:
    """Scopes the answers' material (after `pricing.apply`)."""
    by_key = {j.key: j for j in jobs}
    for key, table in _MATERIAL.items():
        form = by_key[key].guided_form
        assert set(table) <= {q.key for q in form}, (key, table)
        for q in form:
            if q.key in table:
                q.material_uplift_ops = {a: [table[q.key]] for a in q.material_uplift}


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_service question keys priced by pricing.PRICING: {clash}"


# ══ Words and links ═══════════════════════════════════════════════════════
# The first block belongs to jobs that were there before the audit.

NOTES = {
  "nachkontrolle_enthalten": {"severity": "low", "de": "Ein zweiter Termin ist im Preis enthalten. Weitere Behandlungen werden nach Aufwand verrechnet."},
  "asbest_probe_boden": {"severity": "critical", "de": "Bei Häusern vor 1990 können Belag und Kleber Asbest enthalten. Bis das Ergebnis vorliegt, den Boden nicht schleifen, brechen oder herausreißen. Eine Sanierung ist nicht im Angebot enthalten.",
                         "de_country": {"DE": "Bei Häusern, die bis 31. Oktober 1993 gebaut wurden, können Belag und Kleber Asbest enthalten. Bis das Ergebnis vorliegt, den Boden nicht schleifen, brechen oder herausreißen. Eine Sanierung ist nicht im Angebot enthalten."}},
  "asbest_probe_bauteil": {"severity": "critical", "de": "Bei Häusern vor 1990 können Putz, Platten und Dämmungen Asbest enthalten. Bis das Ergebnis vorliegt, nicht bohren, schleifen oder abbrechen. Eine Sanierung ist nicht im Angebot enthalten.",
                           "de_country": {"DE": "Bei Häusern, die bis 31. Oktober 1993 gebaut wurden, können Putz, Platten und Dämmungen Asbest enthalten. Bis das Ergebnis vorliegt, nicht bohren, schleifen oder abbrechen. Eine Sanierung ist nicht im Angebot enthalten."}},
  "reifen_zubehoer": {"severity": "medium", "de": "Neue Reifen und die Entsorgung der alten Reifen sind nicht enthalten."},
  "fahrrad_ust": {"countries": ["AT"], "severity": "low", "de": "Für die Reparatur von Fahrrädern gilt der ermäßigte Steuersatz von 10 %."},
  "fahrrad_ust_pruefen": {"countries": ["AT"], "severity": "medium", "de": "Das Material macht mindestens die Hälfte des Preises aus. Deshalb ist mit dem Normalsteuersatz gerechnet."},
  # ── Reinigung ──
  "praxis_hygieneplan": {"severity": "medium", "de": "Gereinigt wird nach dem Hygieneplan der Praxis. Instrumente und medizinische Geräte reinigt das Praxisteam."},
  "praxis_abfall": {"severity": "medium", "de": "Spitze Gegenstände und infektiöser Abfall bleiben beim Praxisteam."},
  "ferien_waesche": {"severity": "low", "de": "Frische Bettwäsche und Handtücher liegen zum Termin bereit."},
  "tonnen_leer": {"severity": "low", "de": "Die Tonnen müssen zum Termin leer und frei zugänglich sein."},
  "gastro_abluft": {"severity": "medium", "de": "Gereinigt werden Haube und Filter. Die Abluftleitung dahinter ist nicht enthalten."},
  "gastro_betrieb": {"severity": "low", "de": "Die Küche steht während der Reinigung still. Herd und Fritteuse müssen kalt sein."},
  # ── KFZ ──
  "pickerl_maengel": {"countries": ["AT"], "severity": "medium", "de": "Gefundene Mängel und ihre Reparatur sind nicht enthalten."},
  "pickerl_fristen": {"countries": ["AT"], "severity": "low", "de": "Wann die nächste Überprüfung fällig ist, zeigt die Lochung der Plakette. Für Autos gelten ab 19. Mai 2027 längere Fristen."},
  "hu_maengel": {"countries": ["DE"], "severity": "medium", "de": "Reparaturen sind nicht enthalten. Die Gebühr legt die Prüfstelle fest; sie wird ohne Aufschlag weitergegeben."},
  "verschleissteile_auto": {"severity": "low", "de": "Bremsen, Reifen, Batterie und Wischer sind nicht enthalten. Ist etwas abgenutzt, gibt es vorher ein eigenes Angebot."},
  "einlagern_zustand": {"severity": "low", "de": "Profiltiefe und Alter der Reifen werden beim Einlagern notiert. Zu alte oder beschädigte Reifen melden wir."},
  "klima_undicht": {"severity": "medium", "de": "Ist die Anlage undicht, wird sie nicht befüllt. Die Reparatur ist nicht enthalten."},
  "steinschlag_grenze": {"severity": "medium", "de": "Ob der Steinschlag repariert werden kann, zeigt erst die Prüfung an der Scheibe. Sonst wird die Scheibe getauscht."},
  "scheibe_versicherung": {"severity": "low", "de": "Ob die Kaskoversicherung zahlt, bitte vor dem Termin bei der Versicherung klären."},
  "smart_grenze": {"severity": "medium", "de": "Ob sich der Schaden so ausbessern lässt, zeigt erst die Besichtigung. Eine Lackierung ganzer Teile ist nicht enthalten."},
  "keramik_lack": {"severity": "medium", "de": "Die Versiegelung hält nur auf glattem Lack. Kratzer müssen vorher poliert werden."},
  "altbatterie": {"severity": "low", "de": "Die alte Batterie wird zurückgenommen."},
  "fehlersuche_aufwand": {"severity": "medium", "de": "Findet sich der Fehler nicht beim Auslesen, wird die weitere Suche vorher abgesprochen. Die Reparatur ist nicht enthalten."},
  "gebraucht_grenze": {"severity": "medium", "de": "Geprüft wird, was ohne Zerlegen sichtbar und messbar ist. Verdeckte Schäden sind nicht auszuschließen."},
  # ── Fahrrad ──
  "ebike_reparatur_extra": {"severity": "low", "de": "Ersatzteile und Reparatur sind nicht enthalten und werden nach der Diagnose angeboten."},
  # ── Gutachter ──
  "ausweis_gueltig": {"severity": "low", "de": "Der Energieausweis gilt höchstens zehn Jahre."},
  "hauskauf_grenze": {"severity": "medium", "de": "Geprüft wird, was ohne Öffnen von Bauteilen sichtbar ist. Eine Rechtsberatung zum Kaufvertrag ist nicht enthalten."},
  "abnahme_recht": {"severity": "medium", "de": "Ob abgenommen wird, entscheidet der Auftraggeber. Eine Rechtsberatung ist nicht enthalten."},
  "kontrolle_grenze": {"severity": "medium", "de": "Jeder Termin ist eine Stichprobe. Die Bauleitung und ihre Verantwortung sind nicht enthalten."},
  "schimmel_sanierung": {"severity": "medium", "de": "Die Beseitigung des Schimmels ist nicht enthalten."},
  "bewertung_zweck": {"severity": "medium", "de": "Wofür die Bewertung gebraucht wird, bitte vorab nennen. Für Gericht oder Finanzamt reicht eine Kurzbewertung oft nicht."},
  "blower_vorbereitung": {"severity": "medium", "de": "Zum Termin müssen Fenster und Türen eingebaut und die luftdichte Ebene fertig sein."},
}


def claims(claim, n) -> dict:
    """`note_claims.NOTE_CLAIMS` for the notes above."""
    return {
        "nachkontrolle_enthalten": claim(needs=r"[Zz]weite Behandlung"),
        "asbest_probe_boden": claim(forbids=r"[Ss]anier"),
        "asbest_probe_bauteil": claim(forbids=r"[Ss]anier"),
        "reifen_zubehoer": claim(forbids=r"[Nn]eue Reifen|Entsorg"),
        "fahrrad_ust": n("the tax rate"),
        "fahrrad_ust_pruefen": n("the tax rate"),
        "praxis_hygieneplan": claim(forbids=r"Instrumente|[Mm]edizin"),
        "praxis_abfall": claim(forbids=r"[Ii]nfekti"),
        "ferien_waesche": n("what must be there"),
        "tonnen_leer": n("what must be ready"),
        "gastro_abluft": claim(needs=r"Abzugshaube", forbids=r"Abluftleitung"),
        "gastro_betrieb": n("what must be ready"),
        "pickerl_maengel": claim(forbids=r"[Rr]eparieren|erneuern"),
        "pickerl_fristen": n("when the next test is due"),
        "hu_maengel": claim(needs=r"Gebühr der Prüfstelle", forbids=r"[Rr]eparieren|erneuern"),
        "verschleissteile_auto": claim(forbids=r"Reifen|Batterie|Wischer|Bremsbel"),
        "einlagern_zustand": claim(needs=r"prüfen"),
        "klima_undicht": claim(forbids=r"[Rr]eparieren"),
        "steinschlag_grenze": n("what can be repaired"),
        "scheibe_versicherung": n("who pays"),
        "smart_grenze": n("what can be repaired"),
        "keramik_lack": n("what the coating needs"),
        "altbatterie": n("the old battery goes back"),
        "fehlersuche_aufwand": claim(forbids=r"[Rr]eparieren|tauschen"),
        "gebraucht_grenze": n("what a check can see"),
        "ebike_reparatur_extra": claim(forbids=r"[Rr]eparieren|tauschen"),
        "ausweis_gueltig": n("how long it is valid"),
        "hauskauf_grenze": claim(forbids=r"Rechtsberatung"),
        "abnahme_recht": claim(forbids=r"Rechtsberatung"),
        "kontrolle_grenze": claim(forbids=r"Bauleitung"),
        "schimmel_sanierung": claim(forbids=r"[Ee]ntfern|[Bb]eseitig"),
        "bewertung_zweck": n("what it is for"),
        "blower_vorbereitung": n("what must be ready"),
    }


BUYER_NOTES = {
    "nachkontrolle_enthalten": ("inkl", "Ein zweiter Termin ist im Preis."),
    "asbest_probe_boden": ("risiko", "Bitte den Boden nicht anbohren oder herausreißen, bis das Ergebnis da ist."),
    "asbest_probe_bauteil": ("risiko", "Bitte nicht bohren oder abbrechen, bis das Ergebnis da ist."),
    "reifen_zubehoer": ("exkl", "Neue Reifen und die Entsorgung der alten sind nicht im Preis."),
    "ferien_waesche": ("vorbereitung", "Bitte frische Bettwäsche und Handtücher bereitlegen."),
    "tonnen_leer": ("vorbereitung", "Die Tonnen müssen leer sein und frei stehen."),
    "gastro_abluft": ("exkl", "Die Abluftleitung hinter der Haube ist nicht im Preis."),
    "gastro_betrieb": ("vorbereitung", "Die Küche muss zum Termin geschlossen und kalt sein."),
    "pickerl_maengel": ("exkl", "Reparaturen sind nicht im Preis. Mängel besprechen wir vorher."),
    "hu_maengel": ("exkl", "Reparaturen sind nicht im Preis. Mängel besprechen wir vorher."),
    "verschleissteile_auto": ("exkl", "Abgenutzte Teile wie Bremsen oder Reifen kosten extra. Wir fragen vorher."),
    "klima_undicht": ("risiko", "Ist die Anlage undicht, kommt eine Reparatur dazu."),
    "steinschlag_grenze": ("risiko", "Lässt sich der Steinschlag nicht reparieren, muss die Scheibe getauscht werden."),
    "smart_grenze": ("risiko", "Ob es ohne Lackiererei geht, sehen wir erst am Auto."),
    "fehlersuche_aufwand": ("exkl", "Die Reparatur ist nicht im Preis. Wir sagen vorher, was sie kostet."),
    "ebike_reparatur_extra": ("exkl", "Ersatzteile und Reparatur sind nicht im Preis."),
    "hauskauf_grenze": ("risiko", "Schäden hinter Wänden und Böden sieht man bei der Besichtigung nicht."),
    "schimmel_sanierung": ("exkl", "Das Entfernen des Schimmels ist nicht im Preis."),
    "blower_vorbereitung": ("vorbereitung", "Fenster und Türen müssen vor der Messung eingebaut sein."),
}
NOTE_TARGETS = {"asbest_probe_boden": "asbest.sanierung_boden"}

# § 35a EStG. The cleaning of a home is work in the household; a car, a
# bicycle, a shop's kitchen, a surgery and a let flat are not. Reports: the
# BMF letter of 9.11.2016, Rdnr. 20, leaves out "Tätigkeiten, die der
# Wertermittlung dienen", "die Erstellung eines Energiepasses" and work for a
# grant; Anlage 1 has "Gutachtertätigkeiten: Abgrenzung im Einzelfall", so no
# credit is promised for them. The rug washed off site:
# BFH 13.5.2020, VI R 4/18, work done in the firm's own workshop.
TAX_35A = {
    **{j.key: "none" for j in JOBS},
    "reinigung.glasflaechen": "haushaltsnah", "reinigung.matratze": "haushaltsnah",
    "reinigung.muelltonnen": "haushaltsnah",
    "reinigung.teppichwaesche": "none",
    "gutachter.energieberatung_isfp": "none", "gutachter.bauschaden": "none",
}

CROSS_SELL = {
    "reinigung.glasflaechen": [("reinigung.fenster", "Die übrigen Fenster gleich mitputzen.")],
    "reinigung.matratze": [("reinigung.polstermoebel", "Sofa und Sessel im selben Termin reinigen.")],
    "reinigung.ferienwohnung": [("reinigung.matratze", "Die Matratzen einmal im Jahr reinigen.")],
    "reinigung.muelltonnen": [("reinigung.hausbetreuung", "Das Treppenhaus gleich mitreinigen lassen.")],
    "kfz.pickerl": [("kfz.jahresservice", "Das Jahresservice im selben Termin.")],
    "kfz.hu_au": [("kfz.jahresservice", "Die Inspektion im selben Termin.")],
    "kfz.bremsen": [("kfz.bremsfluessigkeit", "Die Bremsflüssigkeit gleich mit wechseln.")],
    "kfz.reifenwechsel": [
        ("kfz.raeder_einlagern", "Die abmontierten Räder bis zur nächsten Saison einlagern."),
        ("kfz.achsvermessung", "Bei ungleich abgefahrenen Reifen die Achsen vermessen.")],
    "kfz.raeder_einlagern": [("kfz.reifenwechsel", "Die Räder gleich wechseln lassen.")],
    "kfz.fehlersuche": [("kfz.autobatterie", "Ist die Batterie schwach, gleich tauschen.")],
    "fahrrad.service": [
        ("fahrrad.antrieb", "Eine abgenutzte Kette beim Service gleich tauschen."),
        ("fahrrad.platten", "Alte Reifen gleich mit erneuern.")],
    "fahrrad.antrieb": [("fahrrad.service", "Das ganze Rad prüfen und einstellen lassen.")],
    "fahrrad.ebike_diagnose": [("fahrrad.service", "Auch Bremsen und Schaltung prüfen lassen.")],
    "gutachter.hauskaufberatung": [
        ("gutachter.energieberatung_isfp", "Nach dem Kauf die Sanierung planen lassen.")],
    "gutachter.baukontrolle": [
        ("gutachter.bauabnahme", "Am Ende auch die Abnahme begleiten lassen."),
        ("gutachter.blower_door", "Die Luftdichtheit messen, bevor die Wände zu sind.")],
    "gutachter.energieausweis": [
        ("gutachter.energieberatung_isfp", "Wissen, welche Sanierung sich zuerst lohnt.")],
}


def _o(*keys):
    return [(k, None) for k in keys]


_WO = "Wo soll gearbeitet werden?"
_HEIM = "Soll jemand zu Ihnen kommen?"
_TUN = "Was ist zu tun?"
_ZUGANG = ("Wie kommt man an die Fläche?", _o("leiter", "buehne", "geruest"))
_TEIL = "Was soll alles gemacht werden?"
_ORT = _o("werkstatt", "vor_ort", "beengt")
BUYER_QUESTIONS = {
    # Jobs that were there and had no lead form.
    "reinigung.fenster": [
        ("anzahl", "Wie viele Fensterflügel sind es?", None),
        ("fe_glasdach_m2", "Gehört ein Wintergarten oder Glasdach dazu (m²)?", None),
        ("fe_zugang", *_ZUGANG)],
    "reinigung.bauendreinigung": [
        ("flaeche", "Wie groß ist die Fläche (m²)?", None),
        ("bauphase", "Wann soll gereinigt werden?", _o("grob", "endreinigung")),
        ("fenster_mit", "Sollen die Fenster mitgereinigt werden?", None)],
    "reinigung.hausbetreuung": [
        ("geschosse", "Wie viele Stockwerke hat das Haus?", _o("bis_3", "bis_6", "ueber_6")),
        ("hs_breite", "Wie viele Wohnungen liegen auf einem Stockwerk?", _o("bis_4", "ab_5"))],
    "reinigung.schaedlinge": [
        ("schaedling", "Welches Tier haben Sie gesehen?",
         _o("ameisen", "schaben", "nager", "bettwanzen", "marder")),
        ("befall", "Wo tritt es auf?", _o("ein_raum", "wohnung", "gebaeude"))],
    "reinigung.graffiti": [
        ("flaeche", "Wie groß ist die besprühte Fläche (m²)?", None),
        ("gf_zugang", *_ZUGANG)],
    "reinigung.polster": [
        ("flaeche", "Wie groß ist der Teppichboden (m²)?", None),
        ("condition", "Wie stark ist der Teppichboden verschmutzt?",
         _o("neubau", "renovierung_leer", "renovierung_bewohnt", "altbau_bewohnt"))],
    "reinigung.polstermoebel": [
        ("anzahl", "Wie viele Sitzplätze sollen gereinigt werden?", None),
        ("pm_matratzen", "Wie viele Matratzen sollen dazu?", None)],
    "reinigung.tiefgarage": [
        ("flaeche", "Wie groß ist die Garage (m²)?", None),
        ("verfahren", "Wie soll gereinigt werden?", _o("kehren", "nass", "hochdruck"))],
    "reinigung.unterhalt_buero": [
        ("flaeche", "Wie groß ist das Büro (m²)?", None),
        ("frequenz", "Wie oft soll gereinigt werden?", _o("woechentlich", "dreimal", "taeglich")),
        ("ub_teekueche", "Soll auch die Teeküche gereinigt werden?", None)],
    "kfz.service_klein": [
        ("kfz_klasse", "Wie groß ist das Auto?", _o("klein", "mittel", "gross")),
        ("kfz_ort", _WO, _ORT)],
    "kfz.reifenwechsel": [
        ("kfz_leistung", "Was soll gewechselt werden?", _o("raeder", "reifen")),
        ("kfz_ort", _WO, _ORT)],
    "fahrrad.service": [
        ("fr_umfang", "Was soll gemacht werden?", _o("standard", "gross")),
        ("fr_ort", _WO, _ORT)],
    "reinigung.hartboden_grund": [
        ("hb_flaeche", "Wie groß ist die Bodenfläche (m²)?", None),
        ("hb_belag", "Welcher Boden ist es?", _o("pvc", "linoleum", "stein", "fliesen", "parkett")),
        ("hb_raeumen", "Stehen noch Möbel im Raum?", _o("leer", "moebel"))],
    # New.
    "reinigung.glasflaechen": [
        ("gd_flaeche", "Wie groß ist die Glasfläche (m²)?", None),
        ("gd_art", "Was soll gereinigt werden?", _o("glasdach", "schaufenster")),
        ("gd_seiten", "Innen und außen?", _o("beide", "eine")),
        ("gd_zugang", *_ZUGANG)],
    "reinigung.matratze": [
        ("mt_anzahl", "Wie viele Matratzen sind es?", None),
        ("mt_breite", "Wie breit sind sie?", _o("bis_140", "ab_160")),
        ("mt_flecken", "Gibt es starke Flecken?", None)],
    "reinigung.ordination": [
        ("op_flaeche", "Wie groß ist die Praxis (m²)?", None),
        ("op_raeume", "Wie viele Behandlungsräume gibt es?", None),
        ("op_frequenz", "Wie oft soll gereinigt werden?", _o("taeglich", "dreimal", "woechentlich"))],
    "reinigung.ferienwohnung": [
        ("fw_flaeche", "Wie groß ist die Wohnung (m²)?", None),
        ("fw_betten", "Wie viele Betten sollen bezogen werden?", None),
        ("fw_waesche", "Sollen wir die Wäsche waschen?", None)],
    "reinigung.muelltonnen": [
        ("mu_tonnen", "Wie viele Tonnen (120 oder 240 Liter)?", None),
        ("mu_container", "Wie viele große Container?", None),
        ("mu_rhythmus", "Wie oft soll gereinigt werden?",
         _o("einmal", "vierzehntaegig", "woechentlich"))],
    "reinigung.gastrokueche": [
        ("gk_flaeche", "Wie groß ist die Küche (m²)?", None),
        ("gk_geraete", "Wie viele große Geräte stehen darin?", None),
        ("gk_fett", "Wie verschmutzt ist die Küche?", _o("normal", "stark")),
        ("gk_nacht", "Muss nachts gereinigt werden?", None)],
    "kfz.pickerl": [
        ("pk_fahrzeug", "Welches Fahrzeug ist es?", _o("pkw", "motorrad", "moped")),
        ("pk_vorab", "Sollen wir das Fahrzeug vorher durchsehen?", None)],
    "kfz.hu_au": [
        ("hu_fahrzeug", "Welches Fahrzeug ist es?", _o("pkw", "motorrad")),
        ("hu_frist", "Ist der Termin schon mehr als zwei Monate vorbei?", None)],
    "kfz.bremsen": [
        ("br_achsen", "Vorne und hinten? Dann 2 eintragen.", None),
        ("br_umfang", "Was soll erneuert werden?", _o("belaege", "scheiben")),
        ("br_klasse", "Wie groß ist das Auto?", _o("mittel", "klein", "gross"))],
    "kfz.jahresservice": [
        ("js_umfang", "Was soll gemacht werden?", _o("klein", "gross")),
        ("js_antrieb", "Was für ein Antrieb?", _o("verbrenner", "elektro"))],
    "kfz.raeder_einlagern": [
        ("re_saetze", "Wie viele Radsätze sind es?", None),
        ("re_waschen", "Sollen die Räder gewaschen werden?", None)],
    "kfz.klimaservice": [
        ("ks_mittel", "Welches Kältemittel steht auf dem Aufkleber im Motorraum?",
         _o("r1234yf", "r134a")),
        ("ks_desinfektion", "Riecht die Anlage und soll sie desinfiziert werden?", None)],
    "kfz.scheibe": [
        ("sg_schaden", "Was ist beschädigt?", _o("steinschlag", "front", "seite", "heck")),
        ("sg_kamera", "Sitzt hinter der Frontscheibe eine Kamera?", None)],
    "kfz.smart_repair": [
        ("sr_anzahl", "Wie viele Schäden sind es?", None),
        ("sr_art", "Was für ein Schaden ist es?",
         _o("delle", "delle_gross", "kratzer", "kunststoff", "felge"))],
    "kfz.aufbereitung": [
        ("au_umfang", _TEIL, _o("innen", "aussen", "komplett")),
        ("au_zustand", "Wie schmutzig ist das Auto?", _o("normal", "stark")),
        ("au_politur", "Soll der Lack poliert werden?", None)],
    "kfz.achsvermessung": [
        ("av_einstellen", "Soll die Spur auch eingestellt werden?", None),
        ("av_kamera", "Hat das Auto einen Spurassistenten?", None)],
    "kfz.autobatterie": [
        ("ab_startstopp", "Hat das Auto eine Start-Stopp-Automatik?", None),
        ("ab_versteckt", "Sitzt die Batterie im Kofferraum oder unter dem Sitz?", None)],
    "kfz.bremsfluessigkeit": [
        ("bf_pruefen", "Sollen wir die Bremsen gleich mitprüfen?", None),
        ("bf_kupplung", "Soll die Kupplung mit entlüftet werden?", None)],
    "kfz.fehlersuche": [
        ("fd_probefahrt", "Tritt der Fehler nur beim Fahren auf?", None),
        ("fd_angebot", "Möchten Sie gleich ein Angebot für die Reparatur?", None)],
    "kfz.zahnriemen": [
        ("zr_pumpe", "Soll die Wasserpumpe mit erneuert werden?", None),
        ("zr_klasse", "Welcher Motor ist es?", _o("normal", "gross"))],
    "kfz.gebrauchtwagencheck": [
        ("gc_vor_ort", "Sollen wir zum Verkäufer fahren?", None),
        ("gc_protokoll", "Brauchen Sie ein schriftliches Protokoll?", None)],
    "fahrrad.platten": [
        ("fp_raeder", "Wie viele Räder sind betroffen?", None),
        ("fp_teil", "Was soll getauscht werden?", _o("schlauch", "mantel")),
        ("fp_rad", "Welches Rad ist es?", _o("einfach", "motor", "lastenrad")),
        ("fp_vor_ort", _HEIM, None)],
    "fahrrad.bremsen": [
        ("fb_anzahl", "Wie viele Bremsen sind es?", None),
        ("fb_arbeit", _TUN, _o("belaege", "einstellen", "entlueften", "zug")),
        ("fb_vor_ort", _HEIM, None)],
    "fahrrad.antrieb": [
        ("fa_kassette", "Soll die Kassette mit getauscht werden?", None),
        ("fa_ebike", "Ist es ein E-Bike?", None),
        ("fa_vor_ort", _HEIM, None)],
    "fahrrad.schaltung": [
        ("fs_arbeit", _TUN, _o("einstellen", "zug", "schaltwerk")),
        ("fs_art", "Welche Schaltung hat das Rad?", _o("kette", "nabe", "elektronisch")),
        ("fs_vor_ort", _HEIM, None)],
    "fahrrad.laufrad": [
        ("fl_anzahl", "Wie viele Laufräder sind es?", None),
        ("fl_arbeit", _TUN, _o("zentrieren", "speichen", "tauschen"))],
    "fahrrad.ebike_diagnose": [
        ("ed_akku", "Soll der Akku gemessen werden?", None),
        ("ed_update", "Soll die Software aktualisiert werden?", None)],
    "fahrrad.komplettueberholung": [
        ("fk_ebike", "Ist es ein E-Bike?", None),
        ("fk_federung", "Hat das Rad eine Federgabel, die gewartet werden soll?", None)],
    "gutachter.energieausweis": [
        ("ea_gebaeude", "Welches Gebäude ist es?", _o("efh", "mfh")),
        ("ea_plaene", "Fehlen die Baupläne?", None)],
    "gutachter.hauskaufberatung": [
        ("hk_objekt", "Was möchten Sie kaufen?", _o("haus", "wohnung")),
        ("hk_kosten", "Sollen die Sanierungskosten geschätzt werden?", None),
        ("hk_wert", "Sollen wir den Kaufpreis prüfen?", None)],
    "gutachter.bauabnahme": [
        ("ba_objekt", "Was wird übergeben?", _o("haus", "wohnung")),
        ("ba_vorbegehung", "Wünschen Sie einen Termin vorab?", None)],
    "gutachter.baukontrolle": [
        ("bk_termine", "Wie viele Kontrollen möchten Sie?", None),
        ("bk_umfang", "Welches Gebäude wird gebaut?", _o("efh", "gross")),
        ("bk_plan", "Sollen wir auch Pläne und Vertrag prüfen?", None)],
    "gutachter.schimmel": [
        ("sf_umfang", "Was brauchen Sie?", _o("termin", "kurzbericht", "gutachten")),
        ("sf_proben", "Wie viele Stellen sollen ins Labor?", None)],
    "gutachter.immobilienbewertung": [
        ("iw_umfang", "Wofür brauchen Sie die Bewertung?", [
            ("kurz", "Kauf oder Verkauf"), ("gutachten", "Gericht, Erbe, Scheidung oder Finanzamt")]),
        ("iw_objekt", "Was soll bewertet werden?", _o("haus", "wohnung", "mfh"))],
    "gutachter.blower_door": [
        ("bd_gebaeude", "Welches Gebäude ist es?", _o("efh", "mfh")),
        ("bd_leck", "Sollen undichte Stellen gesucht werden?", None)],
}

_AUTO = "Das Auto von vorne und von der Seite"
_SCHADEN = "Den Schaden aus der Nähe"
_RAD = "Das ganze Fahrrad von der Seite"
_SCHEIN = "Den Zulassungsschein oder Fahrzeugschein"
_HAUS = "Das Haus von außen"
PHOTO_REQUESTS = {
    "reinigung.fenster": ["Ein typisches Fenster", "Das Haus von außen"],
    "reinigung.bauendreinigung": ["Jeder Raum, ein Foto"],
    "reinigung.hausbetreuung": ["Treppenhaus und Eingangsbereich"],
    "reinigung.schaedlinge": ["Das Tier oder seine Spuren", "Die Stelle, an der es auftritt"],
    "reinigung.graffiti": ["Die besprühte Fläche, ganz im Bild", "Den Untergrund aus der Nähe"],
    "reinigung.polster": ["Den Teppichboden, ganzer Raum", "Flecken aus der Nähe"],
    "reinigung.polstermoebel": ["Das Möbel von vorne", "Flecken aus der Nähe"],
    "reinigung.tiefgarage": ["Die Garage im Überblick", "Einen typischen Stellplatz"],
    "reinigung.unterhalt_buero": ["Das Büro im Überblick"],
    "kfz.service_klein": [_SCHEIN], "kfz.reifenwechsel": ["Ein Rad mit der Reifengröße"],
    "fahrrad.service": [_RAD],
    "reinigung.hartboden_grund": ["Den Boden, ganzer Raum"],
    "reinigung.glasflaechen": ["Die Glasfläche von außen, ganz im Bild"],
    "reinigung.matratze": ["Die Matratze von oben", "Flecken aus der Nähe"],
    "reinigung.ordination": ["Einen Behandlungsraum", "Den Wartebereich"],
    "reinigung.ferienwohnung": ["Jeder Raum, ein Foto"],
    "reinigung.muelltonnen": ["Den Platz mit den Tonnen"],
    "reinigung.gastrokueche": ["Die Küche im Überblick", "Die Abzugshaube von unten"],
    "kfz.pickerl": [_SCHEIN], "kfz.hu_au": [_SCHEIN],
    "kfz.bremsen": [_SCHEIN], "kfz.jahresservice": [_SCHEIN, "Die letzte Seite im Serviceheft"],
    "kfz.raeder_einlagern": ["Ein Rad mit der Reifengröße"],
    "kfz.klimaservice": ["Den Aufkleber der Klimaanlage im Motorraum"],
    "kfz.scheibe": [_SCHADEN, "Die ganze Scheibe", _SCHEIN],
    "kfz.smart_repair": [_SCHADEN, _AUTO],
    "kfz.aufbereitung": [_AUTO, "Den Innenraum"],
    "kfz.achsvermessung": ["Die Reifen, wenn sie ungleich abgefahren sind"],
    "kfz.autobatterie": [_SCHEIN, "Die Batterie mit dem Aufkleber"],
    "kfz.bremsfluessigkeit": [_SCHEIN],
    "kfz.fehlersuche": ["Die Warnleuchte im Cockpit", _SCHEIN],
    "kfz.zahnriemen": [_SCHEIN],
    "kfz.gebrauchtwagencheck": [_AUTO, _SCHEIN],
    "fahrrad.platten": ["Den Reifen mit der aufgedruckten Größe"],
    "fahrrad.bremsen": ["Die Bremse aus der Nähe"],
    "fahrrad.antrieb": ["Kette und Zahnräder aus der Nähe"],
    "fahrrad.schaltung": ["Die Schaltung am Hinterrad"],
    "fahrrad.laufrad": ["Das Laufrad von der Seite"],
    "fahrrad.ebike_diagnose": [_RAD, "Die Anzeige mit der Fehlermeldung"],
    "fahrrad.komplettueberholung": [_RAD],
    "gutachter.energieausweis": [_HAUS, "Die Heizung mit dem Typenschild"],
    "gutachter.hauskaufberatung": [_HAUS, "Stellen, die Ihnen Sorgen machen"],
    "gutachter.bauabnahme": [_HAUS, "Mängel, die Sie schon gesehen haben"],
    "gutachter.baukontrolle": ["Die Baustelle im Überblick"],
    "gutachter.schimmel": ["Die befallene Stelle aus der Nähe", "Den ganzen Raum mit der Stelle"],
    "gutachter.immobilienbewertung": [_HAUS, "Die wichtigsten Räume"],
    "gutachter.blower_door": [_HAUS],
}


def _w(both, at=(), de=()):
    return {"both": list(both), **({"AT": list(at)} if at else {}),
            **({"DE": list(de)} if de else {})}


ALIASES = {
    "reinigung.graffiti": _w(["Graffiti entfernen", "Schmierereien entfernen"]),
    "reinigung.tiefgarage": _w(["Garage reinigen", "Parkhaus reinigen", "Garagenreinigung"]),
    "reinigung.hartboden_grund": _w(["PVC-Boden reinigen", "Linoleum reinigen", "Steinboden reinigen",
                                     "Boden einpflegen"]),
    "kfz.service_klein": _w(["Ölwechsel"], ["Kleines Service"], ["Kleine Inspektion"]),
    "kfz.reifenwechsel": _w(["Räder wechseln", "Winterreifen", "Reifen umstecken"]),
    "fahrrad.service": _w(["Fahrrad reparieren", "Radservice", "E-Bike-Service"], (),
                          ["Fahrradinspektion"]),
    "reinigung.glasflaechen": _w(["Wintergarten reinigen", "Glasdach reinigen",
                                  "Schaufenster putzen", "Glasreinigung"]),
    "reinigung.matratze": _w(["Matratze reinigen", "Matratzenreinigung", "Milben entfernen"]),
    "reinigung.ordination": _w(["Praxisreinigung"], ["Ordination putzen"],
                               ["Arztpraxis reinigen"]),
    "reinigung.ferienwohnung": _w(["Airbnb Reinigung", "Apartment reinigen", "Gästewechsel"]),
    "reinigung.muelltonnen": _w(["Mülltonnenreinigung", "Biotonne reinigen", "Mistkübel reinigen"]),
    "reinigung.gastrokueche": _w(["Großküche reinigen", "Dunstabzug reinigen",
                                  "Restaurantküche reinigen"]),
    "kfz.pickerl": _w(["Pickerl", "§ 57a", "Autopickerl", "Mopedpickerl"]),
    "kfz.hu_au": _w(["TÜV", "Hauptuntersuchung", "Abgasuntersuchung"]),
    "kfz.bremsen": _w(["Bremsbeläge wechseln", "Bremsscheiben wechseln", "Bremsen quietschen"],
                      ["Bremsklötze"]),
    "kfz.jahresservice": _w(["Autoservice", "Service nach Herstellervorgabe"], ["Großes Service"],
                            ["Inspektion", "Große Inspektion"]),
    "kfz.raeder_einlagern": _w(["Reifen einlagern", "Reifendepot"], (), ["Reifenhotel"]),
    "kfz.klimaservice": _w(["Klimaanlage Auto befüllen", "Auto Klimaanlage kühlt nicht"]),
    "kfz.scheibe": _w(["Windschutzscheibe", "Autoglas", "Scheibentausch"]),
    "kfz.smart_repair": _w(["Dellen entfernen", "Kratzer entfernen", "Parkschaden",
                            "Felge reparieren"]),
    "kfz.aufbereitung": _w(["Autoreinigung", "Innenreinigung Auto", "Keramikversiegelung"], (),
                           ["Fahrzeugaufbereitung"]),
    "kfz.achsvermessung": _w(["Spur einstellen", "Auto zieht nach rechts", "Fahrwerk vermessen"]),
    "kfz.autobatterie": _w(["Batterie wechseln", "Auto springt nicht an", "Starterbatterie"]),
    "kfz.bremsfluessigkeit": _w(["Bremsflüssigkeit erneuern", "Bremse entlüften"]),
    "kfz.fehlersuche": _w(["Motorkontrollleuchte", "Auto Diagnose", "OBD auslesen"]),
    "kfz.zahnriemen": _w(["Zahnriemenwechsel", "Wasserpumpe wechseln"]),
    "kfz.gebrauchtwagencheck": _w(["Ankaufstest", "Auto vor Kauf prüfen", "Gebrauchtwagencheck"]),
    "fahrrad.platten": _w(["Platter Reifen", "Patschen", "Fahrradschlauch wechseln"], (),
                          ["Plattfuß"]),
    "fahrrad.bremsen": _w(["Fahrradbremse", "Bremsbeläge Fahrrad", "Scheibenbremse entlüften"]),
    "fahrrad.antrieb": _w(["Fahrradkette wechseln", "Ritzel tauschen", "Kette springt"]),
    "fahrrad.schaltung": _w(["Gangschaltung einstellen", "Schaltung springt"]),
    "fahrrad.laufrad": _w(["Achter", "Speiche gebrochen", "Felge zentrieren"]),
    "fahrrad.ebike_diagnose": _w(["E-Bike Fehler", "E-Bike Akku prüfen", "Pedelec Diagnose"]),
    "fahrrad.komplettueberholung": _w(["Fahrrad restaurieren", "Großes Radservice"], (),
                                      ["Generalüberholung Fahrrad"]),
    "gutachter.energieausweis": _w(["Bedarfsausweis", "Energiepass", "Energieausweis Haus"], (),
                                   ["Verbrauchsausweis"]),
    "gutachter.hauskaufberatung": _w(["Hauskauf Gutachter", "Hausbesichtigung mit Experte",
                                      "Haus vor Kauf prüfen"]),
    "gutachter.bauabnahme": _w(["Hausübergabe", "Wohnungsübernahme", "Abnahmeprotokoll"]),
    "gutachter.baukontrolle": _w(["Baubegleitung", "Qualitätskontrolle Bau"],
                                 ["Begleitende Kontrolle"], ["Baubegleitende Qualitätskontrolle"]),
    "gutachter.schimmel": _w(["Schimmelgutachter", "Schimmel prüfen", "Feuchtigkeit messen"]),
    "gutachter.immobilienbewertung": _w(["Verkehrswertgutachten", "Immobilienwert",
                                         "Wertermittlung"]),
    "gutachter.blower_door": _w(["Luftdichtheitstest", "Differenzdruckmessung", "Luftdichtheit"]),
}
LABELS = {
    ("reinigung.ordination", "job"): {"AT": "Ordinationsreinigung (pro Einsatz)",
                                      "DE": "Praxisreinigung (pro Einsatz)"},
    ("kfz.jahresservice", "job"): {"DE": "Inspektion nach Herstellerplan"},
}

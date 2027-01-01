"""Montage and Umzug audit: new jobs.

What the market study found missing in the two trades, checked against pages
opened on 1 January 2027 (the URLs stand in the sources below).

How the figures are read:
  * Bands are net. A page that prints gross prices is divided by 1.2 / 1.19.
    Where a page does not say, the lower end is read as gross and the upper
    end as it stands.
  * A price on a page sets the band of that page's country only. The other
    country then shows no range; the calculation works all the same.
  * A page that only says "from" gives no range. It is a check on the price.
  * Hours without a page are estimates. Those jobs stay "low".
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from audit_holz import (INNENTUER_RICHTEN, UEBERSIEDELN, _ci, _dearer, _mat, _mj, _more, _tl)
from audit_sanitaer import _menge, _num, _pick, _yes
from sanitaer_gold_b import S as _s

TRADES = {"montage": ("Montage & Allround", "Montageservice & Allroundhandwerker"),
          "umzug": ("Umzug & Transport", "Umzugsunternehmen")}


def _job(trade, key, label, unit, **kw):
    kw.setdefault("messy", False)
    kw.setdefault("setup_hours", (0.3, 0.6))
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if kw["typical_size"] == (1, 1):
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    offer = kw.pop("offer", ("AT", "DE"))
    group, seg = TRADES[trade]
    return J(key=f"{trade}.{key}", trade=trade, group=group, segment=seg, label_de=label,
             unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de))
                                 if b is None and c in offer], **kw)


# ── Pages ────────────────────────────────────────────────────────────────
_RS = _s("https://www.regionalsuche.at/wie-viel-kostet-eine-umzugsfirma-in-oesterreich/",
         "Team aus zwei Personen 80–120 €/h inkl. Transporter; Halteverbotszone 50–150 €",
         "h", "2025-07-22", "unknown", "AT")
_NOMADEN = _s("https://www.herold.at/gelbe-seiten/wien/lPcvn/nomaden-umzug-wien/",
              "Zwei Personen mit Lkw 60, drei 90, vier 120 €/h, mindestens zwei Stunden, Zeit ab "
              "Eintreffen; Halteverbotszone 140 € für eine, 270 € für zwei Adressen inkl. Schilder "
              "und Gebühr (inkl. MwSt.)", "h", "2026-10-06", "gross", "AT")
_HER_HV = _s("https://www.herold.at/blog/umzug-wien-gute-umzugsfirma/",
             "Gebühr der MA 46 für das Halteverbot 52,08 €; Monteur etwa 40 €/h", "Stk",
             "2025-10-20", "unknown", "AT")
_MJ_UMZUG = _mj("was-kostet-umzugsunternehmen/",
                "Drei Personen mit 7,5-t-Lkw 90–180 €/h, Helfer 25–45 €/h; Halteverbotszone "
                "60–120 € je Adresse; Kartons und Packmaterial rund 150 €", "h")
_TL_UMZUG = _tl("umzugsunternehmen", "Lkw mit Fahrer 80, Transporter mit Fahrer 75, Team aus drei "
                "Personen 105 €/h; Möbel ab- und aufbauen 50–150 €/Stk; 0,50–1,50 €/km", "h")
_CI_UMZUG = _ci("umzug-service/kosten-und-kalkulation-umzug-service",
                "Möbelpacker 30–50 €/h netto, Packer 25–40 €/h, Möbelmontage 30–50 €/h; "
                "Halteverbotszone 80–150 €", "h")
_MJ_SOFA = _mj("was-kostet-sofa-transportieren/",
               "Pauschale im Stadtgebiet 79–200 €, Ecksofa 120–249 €, je Etage oft 25 €")
_KAIZEN = _s("https://www.buero-kaizen.de/bueroumzug/",
             "Bis 15 Mitarbeitende 6 m³ und etwa 150 € je Person, darüber 8 m³ und etwa 200 €; "
             "25 €/m³ bis 100 km", "Stk", "2027-01", "unknown", "DE")
_MJ_LIFT = _mj("was-kostet-umzugslift-mieten/",
               "Mit Bedienung 1 h etwa 150, 2 h 170, 3 h 295 €, halber Tag 280–450, ganzer Tag "
               "430–750 €; bis zum 6. bis 8. Stock (inkl. MwSt.)", "h", "gross")
_TOOM = _s("https://toom.de/service/mobiler-montageprofi/",
           "Jalousie, Plissee oder Rollo 45 € je Element, Gartenmöbel 90, Grill 100, Pavillon ab "
           "340 €, zuzüglich Anfahrt und Material (Bruttopreise)", "Stk", "2027-01", "gross", "DE")


def _toom(page, fig):
    return _s(f"https://toom.de/service/handwerksservice/{page}/", fig, "Stk", "2027-01",
              "gross", "DE")


_IKEA_BAD = _s("https://www.ikea.com/at/de/customer-service/services/assembly/",
               "Badmontage 149 € je Badezimmer, alten Waschtisch abbauen +50 €; Elektrogerät ab "
               "49 €", "Stk", "2027-01", "gross", "AT")
_MJ_KUECHE = _mj("was-kosten-kueche-einbauen/",
                 "Demontage etwa 119 €/lfm inkl. Entsorgung oder 150–500 € pauschal", "lfm")
_CI_KUECHE = _ci("wissen/allgemein/kueche-montieren-kosten",
                 "Alte Küche abbauen und entsorgen 120–150 €/lfm", "lfm", "gross", "2026-02")


_KM = dict(material_per_unit=(0.42, 2.00), kind="material")


def _km(key):
    """The drive beyond the first 30 km, as on umzug.wohnung."""
    return (_num(key, "Fahrtstrecke über 30 km hinaus", "km", 0,
                 help_de="Die ersten 30 km sind im Preis. Bei 100 km zwischen den Wohnungen bitte "
                         "70 eintragen."),
            Op("fernfahrt", "Fahrtstrecke über die ersten 30 km hinaus", "km", (0.0, 0.0),
               qty_from=key, **_KM))


def _tag(key):
    # regionalsuche.at: Samstag +25-50 %, Sonntag bis +100 %, as on umzug.wohnung.
    return _pick(key, "Tag", [("werktag", "Montag bis Freitag"), ("samstag", "Samstag"),
                              ("sonntag", "Sonn- oder Feiertag")], "werktag",
                 uplift={"samstag": (0.25, 0.50), "sonntag": (0.50, 1.00)})


# ══ Umzug ═════════════════════════════════════════════════════════════════

# The way most small Austrian firms quote. Two people and a lorry: 78 + 25 =
# 103 € against 80-120; three in DE: 120 + 25 = 145 against 90-180. The
# lorry's share is trustlocal's 80 €/h with driver less the driver.
TEAM = _job(
    "umzug", "team_stunde", "Umzugsteam mit Lkw (Abrechnung nach Stunden)", "h",
    setup_hours=(0.0, 0.0), typical_size=(2, 8), at=(50, 120), de=None, confidence="medium",
    sources=[_RS, _NOMADEN, _MJ_UMZUG, _TL_UMZUG],
    band_by_answer={"ts_team": {"drei": {"AT": None, "DE": (75.63, 180)},
                                "vier": {"AT": None, "DE": None}}},
    note_keys=["regie_abrechnung", "team_mindestdauer"],
    guided_form=[
        _menge("ts_stunden", "Geschätzte Stunden", "h", 5),
        _pick("ts_team", "Größe des Teams", [
            ("zwei", "Zwei Personen"), ("drei", "Drei Personen"), ("vier", "Vier Personen")],
            "zwei", drops={"drei": ["team2"], "vier": ["team2"]},
            adds={"drei": ["team3"], "vier": ["team4"]}),
        # A van costs about half of what the lorry costs (estimated).
        _pick("ts_fahrzeug", "Fahrzeug", [
            ("lkw", "Umzugs-Lkw"), ("transporter", "Transporter"),
            ("ohne", "Kein Fahrzeug nötig")], "lkw", drops={"ohne": ["fahrzeug"]},
            **_dearer({"transporter": (-0.55, -0.35)}, "fahrzeug"),
            op_labels={"transporter": {"fahrzeug": "Transporter"}}),
        _tag("ts_tag"),
    ],
    operations=[
        Op("team2", "Umzugsteam, zwei Personen", "h", (2.0, 2.0)),
        Op("team3", "Umzugsteam, drei Personen", "h", (3.0, 3.0)),
        Op("team4", "Umzugsteam, vier Personen", "h", (4.0, 4.0)),
        _mat("fahrzeug", "Umzugs-Lkw", "h", (15, 35)),
    ],
)

_einzel_q, _einzel_op = _km("et_km")
EINZEL = _job(
    "umzug", "einzeltransport", "Einzelne Möbel transportieren", "Stk",
    setup_hours=(0.0, 0.0), de=(66.39, 200),
    sources=[_MJ_SOFA],
    guided_form=[
        _menge("et_stueck", "Anzahl der Stücke", "Stk", 1),
        _pick("et_art", "Was wird transportiert?", [
            ("normal", "Sofa, Waschmaschine oder Kommode"),
            ("gross", "Ecksofa oder großer Schrank")], "normal",
            **_more({"gross": (0.40, 0.90)}, "tragen")),
        _num("et_etagen", "Stockwerke ohne Lift (beide Adressen zusammen)", "Stk", 0),
        _einzel_q,
        _yes("et_zerlegen", "Zerlegen und wieder aufbauen", "zerlegen"),
        _num("et_alt", "Alte Möbel mitnehmen und entsorgen", "Stk", 0),
    ],
    operations=[
        # Two people and a van for about an hour.
        Op("fahrt", "Anfahrt und Transport mit zwei Personen", "psch", (1.0, 2.0), kind="travel",
           qty_from="once", material_per_unit=(8, 20)),
        Op("tragen", "Stück tragen, verladen und sichern", "Stk", (0.4, 0.8)),
        # meister-job: often 25 € a floor, 50-100 in narrow old buildings.
        Op("etage", "Tragen je Stockwerk ohne Lift", "Stk", (0.4, 0.9), qty_from="et_etagen"),
        _einzel_op,
        Op("zerlegen", "Möbel zerlegen und wieder aufbauen", "Stk", (0.7, 1.5)),
        Op("alt", "Altes Möbelstück mitnehmen", "Stk", (0.3, 0.5), qty_from="et_alt",
           debris_kg_per_unit=(30, 60), debris_type="sperrmuell"),
    ],
)

_buero_q, _buero_op = _km("bu_km")
# About 150 € a desk up to 15 people and 200 € above, where each has 8 m³.
BUERO = _job(
    "umzug", "buero", "Büroumzug (je Arbeitsplatz)", "Stk", setup_hours=(1.5, 3.0),
    typical_size=(5, 15), de=(126.05, 200), sources=[_KAIZEN, _CI_UMZUG],
    note_keys=["buero_it"],
    guided_form=[
        _menge("bu_plaetze", "Anzahl Arbeitsplätze", "Stk", 10),
        _pick("bu_umfang", "Umfang", [
            ("normal", "Schreibtisch, Stuhl und Schrank je Platz"),
            ("viel", "Dazu Archiv, Besprechungsraum oder Küche")], "normal",
            **_more({"viel": (0.28, 0.42)}, "tragen")),
        _pick("bu_stock", "Stockwerk ohne Lift", [
            ("eg_lift", "Erdgeschoss oder mit Lift"), ("1_2", "1. oder 2. Stock"),
            ("ab_3", "3. Stock oder höher")], "eg_lift",
            **_more({"1_2": (0.12, 0.24), "ab_3": (0.28, 0.55)}, "tragen"),
            note_if={"1_2": "kein_lift", "ab_3": "kein_lift"}),
        _num("bu_moebel", "Schreibtische oder Schränke zerlegen und aufbauen", "Stk", 0),
        _yes("bu_packen", "Ordner und Inhalt einpacken", "packen"),
        _tag("bu_tag"),
        _buero_q,
    ],
    operations=[
        Op("tragen", "Ausräumen, verladen und am neuen Platz aufstellen", "Stk", (2.3, 3.5)),
        Op("transport", "Transport", "Stk", (0.3, 0.6), kind="travel", material_per_unit=(8, 20)),
        Op("moebel", "Büromöbel zerlegen und wieder aufbauen", "Stk", (0.6, 1.2),
           qty_from="bu_moebel"),
        Op("packen", "Ordner und Inhalt in Kisten packen", "Stk", (0.8, 1.6),
           material_per_unit=(5, 12)),
        _buero_op,
    ],
)


def _copy(job, trade, key, label, **kw):
    """The same customer job as in another trade: its lines and questions, so
    the two trades do not describe it differently."""
    group, seg = TRADES[trade]
    return replace(job, key=f"{trade}.{key}", trade=trade, group=group, segment=seg,
                   label_de=label, operations=[replace(o) for o in job.operations],
                   guided_form=[replace(q) for q in job.guided_form],
                   note_keys=list(job.note_keys),
                   offer_without_band=list(job.offer_without_band), **kw)


KUECHE = _copy(UEBERSIEDELN, "umzug", "kueche", "Küche beim Umzug ab- und wieder aufbauen",
               rate_trade="kueche")

EINPACKEN = _job(
    "umzug", "einpackservice", "Einpackservice", "m3", setup_hours=(0.3, 0.6),
    typical_size=(10, 30), sources=[_CI_UMZUG, _MJ_UMZUG],
    note_keys=["packservice_umfang"],
    guided_form=[
        _menge("ep_volumen", "Umzugsgut", "m3", 20),
        _yes("ep_kartons", "Kartons sind schon vorhanden",
             drops={True: ["kartons"]}),
        _yes("ep_auspacken", "In der neuen Wohnung auspacken", "auspacken"),
        _num("ep_empfindlich", "Bilder, Lampen und Glas einzeln verpacken", "Stk", 0),
    ],
    operations=[
        # The hours and the material of `verpacken` on umzug.wohnung.
        Op("einpacken", "Hausrat einpacken und beschriften", "m3", (0.296, 0.593)),
        _mat("kartons", "Kartons und Packmaterial", "m3", (2.50, 6.25)),
        Op("auspacken", "Kartons auspacken und Material mitnehmen", "m3", (0.2, 0.4)),
        Op("empfindlich", "Einzelstück polstern und verpacken", "Stk", (0.2, 0.4),
           material_per_unit=(3, 8), qty_from="ep_empfindlich"),
    ],
)

# 1 h about 120 €, 3 h 236 (page 248 net), a day 524 (361-630 net). The band is
# the day's hour (430 gross over 8) to the single hour.
LIFT = _job(
    "umzug", "moebellift", "Möbellift mit Bedienung mieten", "h", setup_hours=(0.4, 0.8),
    typical_size=(1, 5), de=(45.17, 126.05), confidence="medium", sources=[_MJ_LIFT],
    note_keys=["moebellift_stellplatz"],
    guided_form=[
        _menge("ml_stunden", "Dauer", "h", 3),
        _pick("ml_stock", "Welches Stockwerk?", [
            ("bis_5", "Bis zum 5. Stock"), ("ab_6", "6. Stock oder höher")], "bis_5",
            affects="note", note_if={"ab_6": "moebellift_hoehe"}),
        _yes("ml_zweite", "Zweite Adresse am selben Tag", "umsetzen"),
    ],
    operations=[
        _mat("grund", "Möbellift anliefern und aufstellen", "psch", (30, 50), qty_from="once"),
        Op("bedienung", "Möbellift mit Bedienung", "h", (1.0, 1.0), material_per_unit=(10, 25)),
        Op("umsetzen", "Möbellift an die zweite Adresse umsetzen", "psch", (0.8, 1.4),
           material_per_unit=(5, 15), qty_from="once"),
    ],
)

# AT: 140 gross for one address and 270 for two, fee and signs included; the
# fee alone is 52.08 in Vienna. About 103 € here.
HALTEVERBOT = _job(
    "umzug", "halteverbot", "Halteverbotszone beantragen und aufstellen", "Stk",
    setup_hours=(0.0, 0.0), band_basis="per_unit", at=(41.67, 150), de=(50.42, 150),
    confidence="medium", sources=[_NOMADEN, _RS, _HER_HV, _MJ_UMZUG, _CI_UMZUG],
    note_keys=["halteverbot_frist"],
    guided_form=[
        _menge("hv_adressen", "Anzahl Adressen", "Stk", 1),
        Q("hv_kurzfristig", "Termin in weniger als zwei Wochen", "bool", affects="note",
          default=False, note_if={True: "halteverbot_kurz"}),
    ],
    operations=[
        Op("zone", "Zone beantragen, Schilder aufstellen und abholen", "Stk", (1.2, 1.9)),
        _mat("gebuehr", "Gebühr der Behörde und Schilder", "Stk", (30, 55)),
    ],
)

# trustlocal: 50-150 € a piece for taking down and putting up, 2.45 h at 40 €.
MOEBEL_AB_AUF = _job(
    "umzug", "moebel_ab_aufbau", "Möbel beim Umzug ab- und aufbauen", "Stk",
    typical_size=(1, 3), de=(42.02, 150), sources=[_TL_UMZUG, _CI_UMZUG, _HER_HV],
    note_keys=["bausatz_zustand"],
    guided_form=[
        _menge("mu_anzahl", "Anzahl Möbelstücke", "Stk", 2),
        _pick("mu_groesse", "Größe", [
            ("klein", "Regal oder Kommode"), ("mittel", "Bett oder Kleiderschrank"),
            ("gross", "Schrankwand oder Schiebetürenschrank")], "mittel",
            **_more({"klein": (-0.55, -0.40), "gross": (0.50, 0.90)}, "abbau", "aufbau")),
        _pick("mu_umfang", "Was ist zu tun?", [
            ("beides", "Abbauen und aufbauen"), ("ab", "Nur abbauen"),
            ("auf", "Nur aufbauen")], "beides", drops={"ab": ["aufbau"], "auf": ["abbau"]}),
        _yes("mu_wand", "An der Wand sichern", "sichern"),
    ],
    operations=[
        Op("abbau", "Möbelstück abbauen und verpacken", "Stk", (0.4, 1.2)),
        Op("aufbau", "Möbelstück aufbauen und ausrichten", "Stk", (0.8, 2.5)),
        Op("sichern", "Möbelstück an der Wand sichern", "Stk", (0.15, 0.3),
           material_per_unit=(2, 6)),
    ],
)


# ══ Montage ═══════════════════════════════════════════════════════════════

PLISSEE = _job(
    "montage", "plissee_rollo", "Plissee, Rollo oder Jalousie montieren", "Stk",
    typical_size=(1, 5),
    sources=[_TOOM, _tl("raumausstatter", "Plissee ab 100, Rollo ab 85, Jalousie ab 81 €")],
    guided_form=[
        _menge("pl_anzahl", "Anzahl Fenster", "Stk", 3),
        _pick("pl_befestigung", "Befestigung", [
            ("bohren", "Geschraubt"), ("klemmen", "Ohne Bohren, geklemmt")], "bohren",
            **_more({"klemmen": (-0.35, -0.20)}, "montage")),
        _yes("pl_gross", "Dachfenster oder Balkontür", **_more({"True": (0.15, 0.35)}, "montage")),
        _yes("pl_mitliefern", "Sonnenschutz soll mitgebracht werden", "produkt",
             note_if={False: "element_bauseits", True: "aufmass_vor_fertigung"}),
    ],
    operations=[
        _mat("produkt", "Sonnenschutz nach Maß", "Stk", (84, 210)),
        Op("montage", "Anzeichnen, montieren und einstellen", "Stk", (0.5, 0.9),
           material_per_unit=(2, 5)),
    ],
)

# The tear-out of montage.kueche: about 106 € a metre against 100-126 net.
KUECHE_ABBAU = _job(
    "montage", "kueche_abbau", "Alte Küche abbauen und entsorgen", "lfm",
    setup_hours=(0.5, 1.0), typical_size=(2, 6), de=(100, 150), sources=[_CI_KUECHE, _MJ_KUECHE],
    note_keys=["kueche_abklemmen"],
    guided_form=[
        _menge("ka_laenge", "Länge der Küche", "lfm", 4),
        _pick("ka_ziel", "Was passiert mit der Küche?", [
            ("entsorgen", "Wird entsorgt"),
            ("bleibt", "Bleibt zerlegt in der Wohnung"),
            ("weiter", "Soll woanders wieder aufgebaut werden")], "entsorgen",
            drops_disposal={"bleibt": ["abbau"], "weiter": ["abbau"]},
            **_more({"weiter": (0.20, 0.45)}, "abbau"), note_if={"weiter": "kueche_weiter"}),
        _num("ka_geraete", "Alte Elektrogeräte mitnehmen", "Stk", 0),
        _yes("ka_stein", "Arbeitsplatte aus Stein", "stein"),
    ],
    operations=[
        Op("abbau", "Alte Küche abbauen", "lfm", (1.3, 2.0),
           debris_kg_per_unit=(55, 110), debris_type="sperrmuell"),
        Op("geraete", "Altes Elektrogerät ausbauen und abgeben", "Stk", (0.4, 0.7),
           qty_from="ka_geraete", material_per_unit=(0, 15)),
        # 30 mm stone, 0.6 m deep: about 50 kg a metre.
        Op("stein", "Steinplatte zu zweit abnehmen", "lfm", (0.3, 0.6),
           debris_kg_per_unit=(40, 60)),
    ],
)

BILDER = _job(
    "montage", "bilder_spiegel", "Bilder oder Spiegel aufhängen", "Stk", typical_size=(1, 7),
    setup_hours=(0.3, 0.5),
    sources=[_toom("baeder/spiegelschrank-montieren", "Spiegelschrank montieren ab 129 €, ohne "
                   "Anfahrt (inkl. MwSt.)")],
    note_keys=["leitungsortung"],
    guided_form=[
        _menge("bs_anzahl", "Anzahl", "Stk", 4),
        _pick("bs_art", "Was wird aufgehängt?", [
            ("bild", "Bild oder leichter Spiegel"), ("schwer", "Großer oder schwerer Spiegel"),
            ("spiegelschrank", "Spiegelschrank")], "bild",
            drops={"schwer": ["bild"], "spiegelschrank": ["bild"]},
            adds={"schwer": ["schwer"], "spiegelschrank": ["spiegelschrank"]},
            note_if={"schwer": "bild_gewicht", "spiegelschrank": "spiegel_strom"}),
        _pick("bs_wand", "Wand", [
            ("massiv", "Ziegel oder Beton"), ("hohlwand", "Gipskarton"),
            ("fliesen", "Geflieste Wand")], "massiv",
            uplift={"hohlwand": (0.10, 0.25), "fliesen": (0.15, 0.35)}),
        _yes("bs_gruppe", "Als Gruppe nach Plan ausrichten",
             uplift={"True": (0.20, 0.45)}),
    ],
    operations=[
        Op("bild", "Bild ausrichten, bohren und aufhängen", "Stk", (0.15, 0.30),
           material_per_unit=(1, 3)),
        Op("schwer", "Schweren Spiegel zu zweit befestigen", "Stk", (0.5, 1.0),
           material_per_unit=(4, 12)),
        Op("spiegelschrank", "Spiegelschrank aufhängen und ausrichten", "Stk", (1.3, 2.1),
           material_per_unit=(5, 15)),
    ],
)

# toom, without the drive, net: pavilion 286-335, greenhouse 529, shed 587 €.
# regionalsuche (AT): a shed 300-600 simple, 600-1,200 elaborate.
BAUSATZ = _job(
    "montage", "gartenbausatz", "Gartenhaus oder Pavillon aus Bausatz aufbauen", "Stk",
    setup_hours=(0.5, 1.0),
    sources=[_toom("garten-und-aussenbereich/gartenpavillon-montieren", "Gartenpavillon aufbauen ab "
                   "399 €, ohne Anfahrt (inkl. MwSt.)"),
             _toom("garten-und-aussenbereich/gewaechshaus-montieren", "Gewächshaus bis 5 m² aufbauen "
                   "ab 629 €, ohne Anfahrt (inkl. MwSt.)"),
             _toom("garten-und-aussenbereich/holz-und-gartenhaeuser-montieren", "Gartenhaus "
                   "aufbauen ab 699 €, ohne Anfahrt (inkl. MwSt.)"),
             _mj("was-kosten-gartenhaus-bauen/", "Montage durch einen Fachbetrieb 500–2.000 €, "
                 "Beispiel mit 5 m² 800 €"),
             _s("https://www.regionalsuche.at/wie-viel-kostet-es-ein-gartenhaus-zu-bauen-anbieter-firmen/",
                "Einfacher Aufbau 300–600, aufwendiger 600–1.200 €", "Stk", "2025-04-01",
                "unknown", "AT")],
    band_by_answer={"gb_art": {"gartenhaus": {"AT": (250, 1200), "DE": (420.17, 2000)},
                               "gewaechshaus": {"AT": None, "DE": None}}},
    note_keys=["element_bauseits", "fundament_bauseits", "bausatz_anleitung"],
    guided_form=[
        _pick("gb_art", "Was wird aufgebaut?", [
            ("pavillon", "Pavillon"), ("gewaechshaus", "Gewächshaus bis etwa 5 m²"),
            ("gartenhaus", "Gartenhaus bis etwa 6 m²")], "pavillon",
            drops={"gewaechshaus": ["pavillon"], "gartenhaus": ["pavillon"]},
            adds={"gewaechshaus": ["gewaechshaus"], "gartenhaus": ["gartenhaus"]},
            note_if={"gartenhaus": "bausatz_behoerde"}),
        _yes("gb_gross", "Größer als 6 m²",
             **_more({"True": (0.50, 1.00)}, "pavillon", "gewaechshaus", "gartenhaus")),
        _yes("gb_anker", "Im Boden verankern", "anker"),
        _yes("gb_dach", "Dachpappe oder Schindeln verlegen", "dach"),
    ],
    operations=[
        Op("pavillon", "Pavillon aufbauen und ausrichten", "Stk", (5.0, 8.0),
           material_per_unit=(5, 15)),
        Op("gewaechshaus", "Gewächshaus aufbauen und verglasen", "Stk", (9.0, 13.0),
           material_per_unit=(5, 15)),
        Op("gartenhaus", "Gartenhaus aufbauen, Tür und Fenster einsetzen", "Stk", (10.0, 15.0),
           material_per_unit=(10, 30)),
        Op("anker", "Verankerung setzen", "Stk", (0.6, 1.2), material_per_unit=(15, 40)),
        Op("dach", "Dachpappe oder Schindeln verlegen", "Stk", (1.5, 2.5),
           material_per_unit=(40, 90)),
    ],
)

# toom 349 gross without the drive, IKEA AT 149 gross a bathroom: 293 and
# 124 net. This lands between them.
BADMOEBEL = _job(
    "montage", "badmoebel", "Badmöbel montieren", "Stk", setup_hours=(0.5, 0.8),
    sources=[_IKEA_BAD, _toom("baeder/badmoebel-montieren", "Badmöbel montieren ab 349 €, "
                              "vormontiert, ohne Anfahrt (inkl. MwSt.)")],
    note_keys=["element_bauseits", "kueche_anschluss", "leitungsortung"],
    guided_form=[
        _menge("bm_anzahl", "Anzahl Waschplätze", "Stk", 1),
        _pick("bm_zustand", "Möbel kommen", [
            ("montiert", "Fertig montiert"), ("bausatz", "Als Bausatz")], "montiert",
            adds={"bausatz": ["bausatz"]}),
        _num("bm_schraenke", "Weitere Schränke (Hochschrank, Hängeschrank)", "Stk", 0),
        _yes("bm_spiegel", "Spiegelschrank montieren", "spiegel", note_if={True: "spiegel_strom"}),
        _yes("bm_alt", "Alten Waschtisch ausbauen und entsorgen", "alt"),
    ],
    operations=[
        Op("alt", "Alten Waschtisch mit Möbel ausbauen", "Stk", (0.7, 1.2),
           debris_kg_per_unit=(25, 50), debris_type="sperrmuell"),
        Op("bausatz", "Möbel aus dem Bausatz aufbauen", "Stk", (0.8, 1.5)),
        Op("waschplatz", "Unterschrank und Waschbecken montieren und anschließen", "Stk",
           (2.4, 4.2), material_per_unit=(10, 30)),
        Op("schrank", "Schrank aufhängen und ausrichten", "Stk", (0.6, 1.1),
           qty_from="bm_schraenke", material_per_unit=(3, 8)),
        Op("spiegel", "Spiegelschrank aufhängen und ausrichten", "Stk", (1.3, 2.1),
           material_per_unit=(5, 15)),
    ],
)

HAUSGERAET = _job(
    "montage", "hausgeraet", "Hausgerät aufstellen und anschließen", "Stk",
    setup_hours=(0.4, 0.7), sources=[_IKEA_BAD],
    note_keys=["geraet_kunde"],
    guided_form=[
        _menge("hg_anzahl", "Anzahl Geräte", "Stk", 1),
        _pick("hg_geraet", "Welches Gerät?", [
            ("waschmaschine", "Waschmaschine"), ("trockner", "Wäschetrockner"),
            ("geschirrspueler", "Geschirrspüler, freistehend"),
            ("kuehlschrank", "Kühl- oder Gefrierschrank, freistehend")], "waschmaschine",
            **_more({"trockner": (-0.35, -0.15), "kuehlschrank": (-0.45, -0.25),
                     "geschirrspueler": (0.10, 0.30)}, "anschluss")),
        _yes("hg_saeule", "Trockner auf die Waschmaschine setzen", "saeule"),
        _yes("hg_altgeraet", "Altgerät mitnehmen und entsorgen", "altgeraet"),
    ],
    operations=[
        Op("anschluss", "Gerät aufstellen, anschließen und Probelauf", "Stk", (0.7, 1.2),
           material_per_unit=(2, 8)),
        Op("saeule", "Geräte mit Zwischenrahmen stapeln", "psch", (0.4, 0.7),
           material_per_unit=(20, 50), qty_from="once"),
        Op("altgeraet", "Altgerät abtransportieren", "Stk", (0.3, 0.5), kind="labor",
           material_per_unit=(0, 15)),
    ],
)

TUER = _copy(INNENTUER_RICHTEN, "montage", "tuer_reparatur",
             "Tür einstellen, kürzen oder reparieren")

GARTEN = _job(
    "montage", "garten_klein", "Gartenmöbel, Grill oder Spielgerät aufbauen", "Stk",
    setup_hours=(0.4, 0.7), sources=[_TOOM],
    note_keys=["element_bauseits", "bausatz_anleitung"],
    guided_form=[
        _menge("gk_anzahl", "Anzahl", "Stk", 1),
        _pick("gk_art", "Was wird aufgebaut?", [
            ("moebel", "Gartenmöbel"), ("grill", "Grill"),
            ("trampolin", "Trampolin"), ("spielturm", "Schaukel oder Spielturm")], "moebel",
            drops={k: ["moebel"] for k in ("grill", "trampolin", "spielturm")},
            adds={"grill": ["grill"], "trampolin": ["trampolin"], "spielturm": ["spielturm"]}),
        _yes("gk_anker", "Im Boden verankern", "anker"),
    ],
    operations=[
        # toom, without the drive: 75.63 and 84.03 € net.
        Op("moebel", "Gartenmöbel aufbauen", "Stk", (1.2, 2.0)),
        Op("grill", "Grill aufbauen und prüfen", "Stk", (1.4, 2.2)),
        Op("trampolin", "Trampolin mit Netz aufbauen", "Stk", (1.5, 3.0)),
        Op("spielturm", "Spielgerät aufbauen und ausrichten", "Stk", (4.0, 7.0),
           material_per_unit=(5, 15)),
        Op("anker", "Verankerung setzen", "Stk", (0.6, 1.2), material_per_unit=(15, 40)),
    ],
)

# Germany only: WKO (6.11.2025) calls plug-in solar units "jedenfalls nicht
# zulässig" on a normal socket in Austria.
BALKONKRAFTWERK = _job(
    "montage", "balkonkraftwerk", "Balkonkraftwerk montieren", "Stk", offer=("DE",),
    # § 12 Abs. 3 Nr. 4 UStG: fitting a system at a dwelling is taxed at 0 %
    # (wording read in solar_gold.py). The page prints gross prices and no
    # rate, so only the lower ends of the ranges are divided by 1.19.
    vat_de="pv_zero",
    setup_hours=(0.4, 0.7), de=(126.05, 350), confidence="medium",
    sources=[_mj("was-kosten-balkonkraftwerk-installieren-lassen/",
                 "Montage einfach 150–350, aufwendig 300–1.000 €, Fassade ab 200, Ziegeldach ab "
                 "250 €; Halterung 60–150, für Ziegeldach etwa 195 €; Elektro-Check 120–250 €",
                 "Stk", "gross")],
    band_by_answer={"bk_ort": {"fassade": {"DE": (168.07, 1000)},
                               "ziegeldach": {"DE": (210.08, 1000)}}},
    note_keys=["element_bauseits", "bkw_voraussetzung", "bkw_register"],
    guided_form=[
        _pick("bk_ort", "Wo kommt die Anlage hin?", [
            ("balkon", "Balkongeländer"), ("flach", "Terrasse, Garten oder Flachdach"),
            ("fassade", "Hauswand"), ("ziegeldach", "Ziegeldach")], "balkon",
            **_more({"flach": (-0.30, -0.15), "fassade": (0.25, 0.60),
                     "ziegeldach": (0.70, 1.80)}, "montage"),
            **_dearer({"ziegeldach": (0.60, 0.90)}, "halterung")),
        _yes("bk_halterung", "Halterung soll mitgebracht werden", "halterung"),
        _yes("bk_check", "Elektro-Check durch eine Elektrofachkraft", "check"),
        _pick("bk_miete", "Wem gehört die Wohnung?", [
            ("eigen", "Eigenes Haus"), ("miete", "Miete oder Eigentumswohnung")], "eigen",
            affects="note", note_if={"miete": "bkw_zustimmung"}),
    ],
    operations=[
        _mat("halterung", "Geprüfte Halterung", "Stk", (50, 150)),
        Op("montage", "Module befestigen, verkabeln und einstecken", "Stk", (2.6, 4.4),
           material_per_unit=(3, 10)),
        Op("check", "Elektro-Check durch eine Elektrofachkraft", "psch", (0.0, 0.0), kind="other",
           fee_net={"DE": [101, 250]}, qty_from="once"),
    ],
)

# Not built: fitting a lamp. `elektrik.leuchte_montieren` has it; in both
# countries it is the electrician's work.
JOBS = [TEAM, EINZEL, BUERO, KUECHE, EINPACKEN, LIFT, HALTEVERBOT, MOEBEL_AB_AUF,
        PLISSEE, KUECHE_ABBAU, BILDER, BAUSATZ, BADMOEBEL, HAUSGERAET, TUER, GARTEN,
        BALKONKRAFTWERK]

# A line that an answer adds is off until it is asked for.
for _j in JOBS:
    _added = {k for q in _j.guided_form for v in q.adds.values() for k in v}
    _j.operations = [replace(o, optional=o.optional or o.key in _added) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

SITE_VISIT = {BUERO.key, KUECHE.key}

# (condition, access) per job; none of them had a hidden condition uplift.
# The removal jobs ask for the floor themselves.
AXES = {j.key: ("none", "none" if j.trade == "umzug" else "gebaeude") for j in JOBS}
AXES.update({j.key: ("none", "grundstueck") for j in (BAUSATZ, GARTEN)})
AXES[BALKONKRAFTWERK.key] = ("none", "none")
AXES[KUECHE.key] = ("none", "gebaeude")   # as kueche.uebersiedeln


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_montage question keys priced by pricing.PRICING: {clash}"

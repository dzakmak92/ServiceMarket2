"""Holz audit: new jobs for Fenster (with Glaser), Tischler, Küche, Polster.

What the market study found missing in the four trades, checked against
pages opened on 1 January 2027 (the URLs stand in the sources below).

How the figures are read:
  * Bands are net. A page that prints gross prices is divided by 1.2 / 1.19.
    Where a page does not say, the lower end is read as gross and the upper
    end as it stands.
  * A price on a German page sets the German band only. Austria then shows no
    range; the calculation works all the same.
  * Hours without a page are estimates. Those jobs stay "low" and, where no
    page prices the whole job, they show no range.
  * Work done in the workshop carries `offsite`: § 35a EStG does not cover it
    (BFH 13.05.2020, VI R 4/18). `answers_apply` lets what is built move those
    hours; stairs and an occupied flat do not.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op
from sanitaer_gold_b import S as _s
from audit_sanitaer import _menge, _num, _pick, _yes
from boden_gold import CI_TREPPE, MJ_TREPPE
from montage_gold import LEO_FRONTEN

TRADES = {"fenster": ("Fenster & Türen", "Türen- & Fensterbau"),
          "glaser": ("Fenster & Türen", "Glaser"),
          "tischler": ("Möbel & Einrichtung", "Tischler & Schreiner"),
          "kueche": ("Küche", "Küchenbau"),
          "polster": ("Polsterarbeiten", "Polsterei")}

TO_MONTAGE = {f"kueche.{k}" for k in (
    "geraet_tauschen", "uebersiedeln", "rueckwand", "spuele_tauschen", "reparatur",
    "arbeitsplatte_stein", "planung")}


def _job(family, key, label, unit, **kw):
    kw.setdefault("messy", False)
    kw.setdefault("setup_hours", (0.5, 1.0))
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if kw["typical_size"] == (1, 1):
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    group, seg = TRADES[family]
    trade = "fenster" if family == "glaser" else family
    # The Küche trade is not offered and each trade sees only its own jobs, so
    # the owner moved its jobs to Montage, which fits kitchens. The keys stay:
    # an estimate that cites one still finds it. `kueche.auffrischen` is the
    # exception: Montage sells its two halves as jobs of their own.
    if f"{family}.{key}" in TO_MONTAGE:
        trade, group = "montage", "Montage & Allround"
    return J(key=f"{family}.{key}", trade=trade,
             group=group, segment=kw.pop("segment", seg),
             label_de=label, unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de)) if b is None], **kw)


def _mat(key, label, unit, rng, **kw):
    return Op(key, label, unit, (0.0, 0.0), kind="material", material_per_unit=rng, **kw)


def _shop(key, label, unit, hours, **kw):
    """Labour in the workshop."""
    return Op(key, label, unit, hours, uplift_exempt=True, offsite=True, answers_apply=True, **kw)


def _more(table, *ops):
    """An answer's range on the named lines: `uplift`, `uplift_ops`."""
    return {"uplift": table, "uplift_ops": {a: list(ops) for a in table}}


def _dearer(table, *ops):
    return {"material_uplift": table, "material_uplift_ops": {a: list(ops) for a in table}}


# ── Pages ────────────────────────────────────────────────────────────────
_CI = "https://www.clean-invoice.com/"
_MJ = "https://meister-job.de/"
_AH = "https://www.aroundhome.de/"


def _ci(page, fig, unit="Stk", vat="unknown", as_of="2026-02-11"):
    return _s(_CI + page, fig, unit, as_of, vat, "DE")


def _ci_tischler(fig, unit="Stk"):
    return _ci("tischler/kosten-und-kalkulation-tischler", fig, unit)


def _mj(page, fig, unit="Stk", vat="unknown"):
    return _s(_MJ + page, fig, unit, "2026-09-02", vat, "DE")


def _tl(page, fig, unit="Stk", vat="unknown", as_of="2026-12-31"):
    return _s(f"https://trustlocal.de/kosten/{page}-kosten/", fig, unit, as_of, vat, "DE")


def _leo(fig, unit="Stk", vat="net"):
    return _s("https://leospardo.de/ratgeber/kueche-montage-kosten/", fig, unit, "2026-12-10",
              vat, "DE")


def _ah(page, fig, unit, as_of):
    return _s(_AH + page, fig, unit, as_of, "unknown", "DE")


_TOOM = _s("https://toom.de/service/mobiler-montageprofi/",
           "Einbauspüle wechseln inkl. Siphon und Armatur 190, Spülarmatur 50, Jalousie, Plissee "
           "oder Rollo montieren 45 € je Element, zuzüglich Anfahrt und Material (Bruttopreise)",
           "Stk", "2027-01", "gross", "DE")
_KMONT = _ci("gewerke/kuechenmontage", "Montage 100–200 €/lfm, Ausschnitt 50–150 €/Stk, "
             "Elektrogerät anschließen 50–100, Altküche demontieren und entsorgen 200–500 €")
_MJ_KUECHE = _mj("was-kosten-kueche-einbauen/", "Montage durch Monteure 150–300 €/lfm, "
                 "Demontage ca. 119 €/lfm oder 150–500 € pauschal", "lfm")
_HER_POLST = _s("https://www.herold.at/blog/moebel-tapezieren/",
                "Arbeitszeit: Stuhlsitz 0,7–1,5 h, fester Sitz 1–2, Sitz und Rücken 2–3, Sessel "
                "fest 6–10, lose Polster 10–12, Ohrensessel 15–20 h; 50–70 € je Stunde",
                "h", "2022-06-17", "unknown", "AT")
_TL_POLST = _tl("raumausstatter", "Stuhlsitz 35–105, Sessel 300–700 €; Polsterarbeiten "
                "40–70 € je Stunde")
_CI_POLST = _ci("polsterer/kosten-und-kalkulation-polsterer",
                "Sessel neu beziehen 400–1.200 €, Polster aufarbeiten 150–400 € je Sitzelement; "
                "Möbelstoff 40–80, Leder 80–200 €/m; 45–70 € netto je Stunde")
_MJ_MOEBEL = _mj("was-kosten-moebel-reparieren/", "Scharnier oder Schublade reparieren 80–200, "
                 "einfaches Verleimen 30–80 €; Tischler 55–95 € netto je Stunde")
_MJ_SCHIEBE = _mj("was-kosten-schiebetuer-einbauen/",
                  "Innentür vor der Wand 530–1.500, in der Wand 1.500–3.000 €; Türblatt 250–600, "
                  "Schiene 30–150, Einbaukasten 700–1.400, alte Tür entsorgen ca. 40 €; "
                  "Beispiel brutto 750 €, Montage 3–4 Stunden", "Stk", "gross")
_CI_TUER = _ci("wissen/allgemein/tuer-einbauen-kosten",
               "Türblatt 70–150, Drücker 20–80, Bänder 15–40, Tür komplett 350–760 €; die alte "
               "Zarge zu behalten spart 80–200 € (inkl. MwSt.)", "Stk", "gross", "2026-02")


# ══ Tischler ══════════════════════════════════════════════════════════════

# 0.75 h set-up and 0.4 h a hinge: about 85 € for the first one.
MOEBEL_REPARATUR = _job(
    "tischler", "moebel_reparatur", "Möbel reparieren", "Stk",
    de=(67.23, 200),
    sources=[_MJ_MOEBEL, _ci_tischler("Reparatur oder Restaurierung 55–85 € je Stunde", "h")],
    band_by_answer={"mr_art": {"verleimen": {"DE": None}, "laufwerk": {"DE": None}}},
    note_keys=["moebel_ersatzteile"],
    guided_form=[
        _menge("mr_anzahl", "Anzahl der Schäden", "Stk", 1),
        _pick("mr_art", "Was ist kaputt?", [
            ("scharnier", "Scharnier oder Türe"), ("lade", "Schublade oder Auszug"),
            ("laufwerk", "Laufwerk der Schiebetür"), ("verleimen", "Lockere Verbindung, neu verleimen")],
            "scharnier",
            drops={k: ["scharnier"] for k in ("lade", "laufwerk", "verleimen")},
            adds={"lade": ["lade"], "laufwerk": ["laufwerk"], "verleimen": ["verleimen"]}),
        _num("mr_macken", "Kratzer und Macken ausbessern", "Stk", 0),
    ],
    operations=[
        Op("scharnier", "Scharnier tauschen, Türe einstellen", "Stk", (0.3, 0.5),
           material_per_unit=(5, 20)),
        Op("lade", "Schublade richten, Auszug tauschen", "Stk", (0.5, 0.9),
           material_per_unit=(20, 60)),
        Op("laufwerk", "Laufwerk tauschen, Schiebetür einstellen", "Stk", (0.7, 1.2),
           material_per_unit=(30, 90)),
        Op("verleimen", "Verbindung lösen, leimen und pressen", "Stk", (0.6, 1.0),
           material_per_unit=(3, 8)),
        Op("macken", "Kratzer oder Macke ausbessern", "Stk", (0.2, 0.4),
           material_per_unit=(3, 8), qty_from="mr_macken"),
    ],
)

# No page opened prices a repair of an inner door.
INNENTUER_RICHTEN = _job(
    "tischler", "innentuer_richten", "Innentür einstellen, kürzen oder reparieren", "Stk",
    typical_size=(1, 5),
    sources=[_ci_tischler("Tischler 55–85 € netto je Stunde", "h")],
    guided_form=[
        _menge("ir_anzahl", "Anzahl Türen", "Stk", 1),
        _pick("ir_art", "Was ist zu tun?", [
            ("einstellen", "Tür schleift oder schließt nicht"),
            ("kuerzen", "Türblatt kürzen, z. B. wegen neuem Boden"),
            ("schloss", "Schloss oder Türdrücker tauschen"),
            ("ausbessern", "Türblatt oder Zarge ausbessern")], "einstellen",
            drops={k: ["einstellen"] for k in ("kuerzen", "schloss", "ausbessern")},
            adds={"kuerzen": ["kuerzen"], "schloss": ["schloss"], "ausbessern": ["ausbessern"]},
            note_if={"kuerzen": "tuer_sondertuer"}),
        _yes("ir_dichtung", "Neue Türdichtung", "dichtung"),
    ],
    operations=[
        Op("einstellen", "Bänder und Schließblech einstellen", "Stk", (0.3, 0.6),
           material_per_unit=(0, 5)),
        Op("kuerzen", "Türblatt aushängen, kürzen und wieder einhängen", "Stk", (0.5, 0.9),
           material_per_unit=(2, 6)),
        Op("schloss", "Schloss und Drückergarnitur tauschen", "Stk", (0.4, 0.7),
           material_per_unit=(25, 75)),
        Op("ausbessern", "Schadstelle spachteln, schleifen und lackieren", "Stk", (0.8, 1.5),
           material_per_unit=(10, 25)),
        Op("dichtung", "Türdichtung einziehen", "Stk", (0.2, 0.3), material_per_unit=(8, 20)),
    ],
)

# The page's whole door, 350-760 €, less the 80-200 € the old frame saves:
# 270-560 gross. 48 + 157 + 75 + 15 = about 295 €.
TUERBLATT = _job(
    "tischler", "tuerblatt_tauschen", "Türblatt tauschen, Zarge bleibt", "Stk",
    typical_size=(1, 5), de=(226.89, 470.59), sources=[_CI_TUER],
    note_keys=["zarge_bleibt", "aufmass_vor_fertigung"],
    guided_form=[
        _menge("tb_anzahl", "Anzahl Türen", "Stk", 1),
        # The page's material rows: CPL 120-250, furniert 250-500, Massiv
        # 350-800, Glas 300-700 gross. Difference of the mids, net, over 157 €.
        _pick("tb_ausfuehrung", "Ausführung", [
            ("cpl", "CPL oder Dekor"), ("lack", "Weißlack"), ("furniert", "Echtholz furniert"),
            ("massiv", "Massivholz"), ("glas", "Ganzglas (ESG)")], "cpl",
            **_dearer({"lack": (0.30, 0.60), "furniert": (0.90, 1.15), "massiv": (1.90, 2.30),
                       "glas": (1.50, 1.90)}, "blatt")),
        _yes("tb_sondermass", "Sondermaß, z. B. im Altbau",
             **_dearer({"True": (0.20, 0.45)}, "blatt")),
        _pick("tb_alt", "Altes Türblatt", [
            ("entsorgen", "Mitnehmen und entsorgen"), ("bleibt", "Bleibt beim Kunden")],
            "entsorgen", drops={"bleibt": ["entsorgung"]}),
    ],
    operations=[
        _mat("blatt", "Türblatt mit Bändern und Drückergarnitur", "Stk", (88, 227)),
        Op("montage", "Altes Blatt aushängen, neues einpassen, einhängen, einstellen", "Stk",
           (0.9, 1.6)),
        _mat("entsorgung", "Entsorgung Türblatt", "Stk", (10, 20)),
    ],
)
TUERBLATT.operations[-1] = replace(TUERBLATT.operations[-1], kind="disposal")

# 45 + 357 + 75 + 210 = about 690 € before the wall; in the wall the box
# (700-1,400 € gross) and its fitting come on top.
SCHIEBETUER = _job(
    "tischler", "schiebetuer_innen", "Schiebetür innen einbauen", "Stk", typical_size=(1, 2),
    de=(445.38, 1260.50), sources=[_MJ_SCHIEBE],
    band_by_answer={"si_art": {"in_wand": {"DE": (1260.50, 2521.01)}}},
    note_keys=["aufmass_vor_fertigung", "element_enthalten"],
    guided_form=[
        _menge("si_anzahl", "Anzahl Türen", "Stk", 1),
        _pick("si_art", "Wo läuft die Tür?", [
            ("vor_wand", "Vor der Wand"), ("in_wand", "In der Wand (Einbaukasten)")], "vor_wand",
            drops={"in_wand": ["schiene"]}, adds={"in_wand": ["kasten"]},
            note_if={"in_wand": "schiebetuer_wand"}),
        _pick("si_fluegel", "Breite der Öffnung", [
            ("eine", "Ein Türblatt"), ("zwei", "Zwei Türblätter, bis etwa 2 m")], "eine",
            **_dearer({"zwei": (0.90, 1.00)}, "blatt", "schiene", "kasten"),
            **_more({"zwei": (0.50, 0.80)}, "montage", "kasten")),
        _yes("si_daempfung", "Gedämpfter Einzug (Softclose)", "daempfung"),
        _yes("si_alttuer", "Alte Tür und Zarge ausbauen und entsorgen", "demontage",
             "entsorgung"),
    ],
    operations=[
        Op("demontage", "Alte Tür und Zarge ausbauen", "Stk", (0.4, 0.8)),
        Op("entsorgung", "Entsorgung alte Tür", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(28, 40)),
        Op("kasten", "Einbaukasten setzen und ausrichten", "Stk", (3.0, 5.0),
           material_per_unit=(588, 1176)),
        _mat("blatt", "Schiebetürblatt aus Holz oder Glas mit Griff", "Stk", (210, 504)),
        _mat("schiene", "Laufschiene mit Beschlag und Bodenführung", "Stk", (25, 126)),
        Op("montage", "Schiene montieren, Tür einhängen und einstellen", "Stk", (3.0, 4.0)),
        Op("daempfung", "Softclose einbauen", "Stk", (0.2, 0.4), material_per_unit=(30, 80)),
    ],
)

# clean-invoice: "Möbel nach Maß (einfach) 800–3.000 €" a piece, work
# included. The hours are estimates: 180 + 330 + 900 + 135 = about 1,550 €.
MOEBEL = _job(
    "tischler", "moebel_nach_mass", "Möbel nach Maß", "Stk", setup_hours=(2.0, 4.0),
    typical_size=(1, 2), de=(672.27, 3000),
    sources=[_ci_tischler("Möbel nach Maß (einfach) 800–3.000 € pro Stück; Aufschlag Eiche "
                          "40–60 %, Nuss oder Kirsche 80–120 %; Montage 20–30 % der Kosten")],
    band_by_answer={"mm_art": {"eckbank": {"DE": None}, "waschtisch": {"DE": None}}},
    note_keys=["aufmass_vor_fertigung", "moebel_zeichnung"],
    guided_form=[
        _menge("mm_anzahl", "Anzahl", "Stk", 1),
        _pick("mm_art", "Welches Möbel?", [
            ("kommode", "Kommode oder Sideboard"), ("regal", "Regal"),
            ("tisch", "Esstisch"), ("bett", "Bett"), ("garderobe", "Garderobe"),
            ("eckbank", "Eckbank"), ("waschtisch", "Waschtischunterschrank")], "kommode",
            note_if={"waschtisch": "waschtisch_umfang"},
            **_more({"regal": (-0.40, -0.25), "tisch": (-0.25, -0.10), "bett": (-0.05, 0.15),
                     "garderobe": (-0.15, 0.05), "eckbank": (0.20, 0.50),
                     "waschtisch": (-0.30, -0.15)}, "fertigung"),
            **_dearer({"regal": (-0.35, -0.20), "tisch": (0.30, 0.60), "bett": (0.20, 0.40),
                       "garderobe": (-0.10, 0.10), "eckbank": (0.30, 0.60),
                       "waschtisch": (-0.25, -0.10)}, "holz")),
        _pick("mm_holz", "Material", [
            ("platte", "Dekorplatte oder Furnier"), ("eiche", "Massivholz Eiche"),
            ("nuss", "Massivholz Nuss oder Kirsche")], "platte",
            **_dearer({"eiche": (0.40, 0.60), "nuss": (0.80, 1.20)}, "holz"),
            **_more({"eiche": (0.10, 0.25), "nuss": (0.15, 0.30)}, "fertigung")),
        _pick("mm_lieferung", "Lieferung", [
            ("montage", "Liefern und aufstellen"), ("abholung", "Kunde holt ab")], "montage",
            drops={"abholung": ["montage"]}),
    ],
    operations=[
        _mat("holz", "Holz, Platten und Beschläge", "Stk", (150, 450), waste_factor=0.1),
        _shop("fertigung", "Fertigung in der Werkstatt", "Stk", (8.0, 16.0)),
        _shop("oberflaeche", "Oberfläche ölen oder lackieren", "Stk", (2.0, 4.0),
              material_per_unit=(20, 50)),
        Op("montage", "Liefern und aufstellen", "Stk", (1.5, 3.0)),
    ],
)

# clean-invoice: "Einbauküche nach Maß 8.000–25.000 € komplett". Nine hours of
# planning, 11 h in the workshop and 3.3 h on site per metre are estimates;
# 4.5 m come to about 9,300 €.
KUECHE_MASS = _job(
    "tischler", "kueche_nach_mass", "Küche nach Maß fertigen und montieren", "Stk",
    setup_hours=(6.0, 12.0), de=(6722.69, 25000),
    sources=[_ci_tischler("Einbauküche nach Maß 8.000–25.000 € komplett", "Stk"),
             _leo("Arbeitsplatte je lfm: Schichtstoff 50–150, Holz 80–250, Quarzkomposit 200–500, "
                  "Ausschnitt Kochfeld 50–100, Spüle 50–150 €", "lfm", "unknown")],
    note_keys=["aufmass_vor_fertigung", "moebel_zeichnung", "kueche_mass_umfang"],
    guided_form=[
        _num("kn_laenge", "Länge der Küche", "lfm", 4.5,
             help_de="An der Wand gemessen, alle Seiten zusammen."),
        _pick("kn_ausfuehrung", "Ausführung", [
            ("standard", "Dekor- oder Lackfronten"), ("massiv", "Massivholz oder Furnier")],
            "standard", **_dearer({"massiv": (0.50, 0.90)}, "korpus"),
            **_more({"massiv": (0.15, 0.35)}, "fertigung")),
        _pick("kn_schraenke", "Schränke", [
            ("beide", "Unter- und Oberschränke"), ("unten", "Nur Unterschränke"),
            ("hoch", "Mit Hochschränken bis zur Decke")], "beide",
            **_dearer({"unten": (-0.35, -0.25), "hoch": (0.20, 0.40)}, "korpus"),
            **_more({"unten": (-0.35, -0.25), "hoch": (0.20, 0.40)}, "fertigung", "montage")),
        # leospardo: wood 80-250, quartz 200-500 (+300-600 a kitchen) against
        # laminate 50-150 €/lfm.
        _pick("kn_platte", "Arbeitsplatte", [
            ("schichtstoff", "Schichtstoff"), ("holz", "Massivholz"),
            ("quarz", "Quarzkomposit")], "schichtstoff",
            **_dearer({"holz": (0.60, 0.70), "quarz": (3.00, 3.90)}, "platte"),
            note_if={"quarz": "stein_schablone"}),
        _num("kn_geraete", "Elektrogeräte einbauen", "Stk", 4),
        _yes("kn_altkueche", "Alte Küche abbauen und entsorgen", "abbau"),
    ],
    operations=[
        Op("abbau", "Alte Küche abbauen", "lfm", (0.6, 1.1), debris_kg_per_unit=(55, 110),
           debris_type="sperrmuell", qty_from="kn_laenge"),
        _mat("korpus", "Korpusse, Fronten und Beschläge", "lfm", (500, 1100), waste_factor=0.06,
             qty_from="kn_laenge"),
        _shop("fertigung", "Fertigung in der Werkstatt", "lfm", (8.0, 14.0),
              qty_from="kn_laenge"),
        Op("montage", "Schränke montieren und ausrichten", "lfm", (2.5, 4.0),
           qty_from="kn_laenge"),
        Op("platte", "Arbeitsplatte zuschneiden und montieren", "lfm", (0.5, 0.9),
           material_per_unit=(50, 150), qty_from="kn_laenge"),
        Op("geraete", "Elektrogerät einbauen", "Stk", (0.7, 1.2), material_per_unit=(3, 8),
           qty_from="kn_geraete"),
    ],
)

# The page's 15-35 €/m² is the extra for a finish on new work, not the
# sanding of an old top; no page prices that.
AUFARBEITEN = _job(
    "tischler", "massivholz_aufarbeiten", "Tisch oder Massivholz abschleifen und ölen", "m2",
    typical_size=(1, 4),
    sources=[_ci_tischler("Oberfläche lackieren, ölen oder beizen 15–35 €/m² Aufpreis", "m²")],
    note_keys=["oberflaeche_probe"],
    guided_form=[
        _menge("ma_flaeche", "Fläche", "m2", 2),
        _pick("ma_finish", "Neue Oberfläche", [
            ("oel", "Öl oder Hartwachsöl"), ("lack", "Lack")], "oel",
            drops={"lack": ["oelen"]}, adds={"lack": ["lackieren"]}),
        _yes("ma_lack", "Alter Lack oder dicke Wachsschicht",
             **_more({"True": (0.30, 0.60)}, "schleifen")),
        _yes("ma_beizen", "Farbe ändern (beizen)", "beizen"),
        _num("ma_schaeden", "Tiefe Kratzer, Risse oder Brandflecken", "Stk", 0),
        _pick("ma_ort", "Wo wird gearbeitet?", [
            ("vor_ort", "Beim Kunden vor Ort"), ("werkstatt", "In der Werkstatt, mit Abholung")],
            "vor_ort", adds={"werkstatt": ["transport"]},
            note_if={"werkstatt": "transport_werkstatt"}),
    ],
    operations=[
        Op("transport", "Abholung und Rücklieferung (Werkstatt)", "psch", (1.5, 2.5),
           kind="travel", qty_from="once"),
        Op("schleifen", "In mehreren Gängen abschleifen", "m2", (0.5, 0.9),
           material_per_unit=(2, 5)),
        Op("schaeden", "Schadstelle auskitten und schleifen", "Stk", (0.2, 0.4),
           material_per_unit=(2, 5), qty_from="ma_schaeden"),
        Op("beizen", "Beizen", "m2", (0.25, 0.4), material_per_unit=(3, 6)),
        Op("oelen", "Zweimal ölen und polieren", "m2", (0.3, 0.5), material_per_unit=(4, 9)),
        Op("lackieren", "Grundieren und zweimal lackieren", "m2", (0.5, 0.8),
           material_per_unit=(6, 12)),
    ],
)

# clean-invoice: "Treppe (Holz, gerade) 3.500–8.000 € komplett". 14 steps:
# 270 + 1,540 + 1,340 + 670 = about 3,850 €. Hours per step are estimates.
HOLZTREPPE = _job(
    "tischler", "holztreppe_neu", "Holztreppe neu bauen", "Stk", setup_hours=(3.0, 6.0),
    de=(2941.18, 8000),
    sources=[_ci_tischler("Treppe (Holz, gerade) 3.500–8.000 € komplett; Aufschlag Eiche "
                          "40–60 %")],
    band_by_answer={"hn_form": {"viertel": {"DE": None}, "halb": {"DE": None}}},
    note_keys=["aufmass_vor_fertigung", "treppe_holz_bauordnung"],
    guided_form=[
        _num("hn_stufen", "Anzahl Stufen", "Stufe", 14),
        _pick("hn_form", "Form der Treppe", [
            ("gerade", "Gerade"), ("viertel", "Viertelgewendelt"), ("halb", "Halbgewendelt")],
            "gerade",
            **_dearer({"viertel": (0.15, 0.30), "halb": (0.25, 0.45)}, "stufen"),
            **_more({"viertel": (0.20, 0.40), "halb": (0.35, 0.60)}, "fertigung", "montage")),
        _pick("hn_holz", "Holzart", [
            ("buche", "Buche oder Fichte"), ("eiche", "Eiche")], "buche",
            **_dearer({"eiche": (0.40, 0.60)}, "stufen", "gelaender")),
        _yes("hn_setzstufen", "Geschlossene Treppe mit Setzstufen", "setzstufen"),
        _num("hn_gelaender", "Geländer aus Holz", "lfm", 0),
        _yes("hn_alttreppe", "Alte Holztreppe abbauen und entsorgen", "abbau"),
    ],
    operations=[
        Op("abbau", "Alte Treppe abbauen", "psch", (4.0, 8.0), debris_kg_per_unit=(150, 300),
           debris_type="baumischabfall", qty_from="once"),
        _mat("stufen", "Wangen und Trittstufen aus Massivholz", "Stufe", (65, 145),
             waste_factor=0.08, qty_from="hn_stufen"),
        _shop("fertigung", "Zuschnitt, Fertigung und Oberfläche in der Werkstatt", "Stufe",
              (1.2, 2.0), qty_from="hn_stufen"),
        Op("montage", "Treppe montieren und befestigen", "Stufe", (0.6, 1.0),
           qty_from="hn_stufen"),
        Op("setzstufen", "Setzstufe einbauen", "Stufe", (0.2, 0.35), material_per_unit=(12, 28),
           qty_from="hn_stufen"),
        Op("gelaender", "Holzgeländer mit Handlauf montieren", "lfm", (1.5, 2.5),
           material_per_unit=(90, 200), qty_from="hn_gelaender"),
    ],
)

# The same work as boden.treppe_renovieren's Massivholz answer: the hours and
# the band stand there, from the same two pages.
STUFEN = _job(
    "tischler", "stufen_belegen", "Treppenstufen mit Holz belegen", "Stufe",
    setup_hours=(1.0, 1.5), typical_size=(10, 18), de=(170, 400),
    sources=[MJ_TREPPE, CI_TREPPE],
    band_by_answer={"sb_art": {"laminat": {"DE": (80, 180)}}},
    note_keys=["treppe_aufmass"],
    guided_form=[
        _menge("sb_stufen", "Anzahl Stufen", "Stufe", 14),
        _pick("sb_art", "Neuer Belag", [
            ("massivholz", "Massivholz"), ("laminat", "Renovierungsstufen (Laminat oder Vinyl)")],
            "massivholz", drops={"laminat": ["massiv"]}, adds={"laminat": ["aufsatz"]}),
        _pick("sb_form", "Form der Treppe", [
            ("gerade", "Gerade"), ("gewendelt", "Gewendelt")], "gerade",
            **_more({"gewendelt": (0.20, 0.40)}, "massiv", "aufsatz")),
        _yes("sb_altbelag", "Alten Belag (Teppich, PVC) entfernen", "altbelag"),
        _yes("sb_kantenprofil", "Kantenprofile setzen", "kantenprofil"),
    ],
    operations=[
        Op("altbelag", "Alten Belag von den Stufen entfernen", "psch", (4.0, 9.0),
           qty_from="once"),
        Op("massiv", "Massivholzstufe zuschneiden und aufsetzen", "Stufe", (1.3, 1.9),
           material_per_unit=(110, 160)),
        Op("aufsatz", "Renovierungsstufe zuschneiden und aufsetzen", "Stufe", (1.0, 1.5),
           material_per_unit=(80, 100)),
        Op("kantenprofil", "Kantenprofil setzen", "Stufe", (0.1, 0.2),
           material_per_unit=(9, 18)),
    ],
)

FENSTERBANK = _job(
    "tischler", "fensterbank_holz", "Fensterbank aus Holz innen", "lfm", typical_size=(1, 6),
    de=(67.23, 200), sources=[_ci_tischler("Fensterbank Holz 80–200 €/lfm", "lfm")],
    note_keys=["aufmass_vor_fertigung"],
    guided_form=[
        _menge("fb_laenge", "Länge aller Fensterbänke", "lfm", 3.5),
        _pick("fb_holz", "Material", [
            ("leimholz", "Leimholz Buche oder Fichte"), ("eiche", "Eiche massiv")], "leimholz",
            **_dearer({"eiche": (0.40, 0.60)}, "platte")),
        _yes("fb_alt", "Alte Fensterbank ausbauen und entsorgen", "ausbau"),
    ],
    operations=[
        Op("ausbau", "Alte Fensterbank ausbauen und entsorgen", "lfm", (0.3, 0.6),
           debris_kg_per_unit=(10, 30)),
        _mat("platte", "Fensterbank geölt oder lackiert", "lfm", (30, 75), waste_factor=0.1),
        Op("montage", "Zuschneiden, einpassen, befestigen, Fugen schließen", "lfm", (0.5, 0.9),
           material_per_unit=(3, 7)),
    ],
)

# ══ Küche ════════════════════════════════════════════════════════════════

# leospardo (net): Geschirrspüler 80-150, Dunstabzug 80-200 €. At Montage's
# rate 31 + 64 + 10 = about 105 €.
GERAET = _job(
    "kueche", "geraet_tauschen", "Einbaugerät in der Küche tauschen", "Stk",
    setup_hours=(0.5, 0.8), typical_size=(1, 3), de=(80, 150),
    sources=[_leo("Geschirrspüler anschließen 80–150, Dunstabzugshaube 80–200 €"), _KMONT],
    band_by_answer={"kg_art": {"backofen": {"DE": None}, "kochfeld": {"DE": None},
                               "kuehlschrank": {"DE": None},
                               "dunstabzug": {"DE": (80, 200)}}},
    note_keys=["geraet_kunde"],
    guided_form=[
        _menge("kg_anzahl", "Anzahl Geräte", "Stk", 1),
        _pick("kg_art", "Welches Gerät?", [
            ("geschirrspueler", "Geschirrspüler"), ("backofen", "Backofen oder Mikrowelle"),
            ("kochfeld", "Kochfeld oder Herd"), ("kuehlschrank", "Kühlschrank"),
            ("dunstabzug", "Dunstabzug")], "geschirrspueler",
            **_more({"backofen": (-0.35, -0.20), "kochfeld": (-0.20, 0.10),
                     "kuehlschrank": (0.15, 0.40), "dunstabzug": (0.15, 0.50)}, "einbau"),
            note_if={"kochfeld": "herd_elektrofachkraft"}),
        # clean-invoice 50-150, leospardo Kochfeld 50-100 € a cut-out.
        _yes("kg_ausschnitt", "Ausschnitt in der Arbeitsplatte anpassen", "ausschnitt"),
        _yes("kg_front", "Möbelfront am Gerät umbauen", "front"),
        _yes("kg_altgeraet", "Altgerät mitnehmen und entsorgen", "altgeraet"),
    ],
    operations=[
        Op("ausbau", "Altes Gerät abschließen und ausbauen", "Stk", (0.2, 0.4)),
        Op("einbau", "Neues Gerät einbauen, anschließen und prüfen", "Stk", (0.8, 1.3),
           material_per_unit=(5, 15)),
        Op("ausschnitt", "Ausschnitt vergrößern und Kante versiegeln", "Stk", (0.8, 1.4),
           material_per_unit=(5, 12)),
        Op("front", "Möbelfront umbauen und ausrichten", "Stk", (0.3, 0.6),
           material_per_unit=(2, 8)),
        Op("altgeraet", "Altgerät abtransportieren", "Stk", (0.3, 0.5), kind="labor",
           material_per_unit=(0, 15)),
    ],
)

# The parts have pages (fitting 150-300, taking down about 119 €/lfm); the
# move as a whole has none, so no range.
UEBERSIEDELN = _job(
    "kueche", "uebersiedeln", "Küche abbauen, übersiedeln und wieder aufbauen", "lfm",
    setup_hours=(1.5, 3.0), typical_size=(2, 6), sources=[_MJ_KUECHE, _KMONT],
    note_keys=["kueche_umzug_masse", "kueche_anschluss"],
    guided_form=[
        _menge("ku_laenge", "Länge der Küche", "lfm", 4),
        _pick("ku_transport", "Transport in die neue Wohnung", [
            ("betrieb", "Übernimmt der Betrieb"), ("kunde", "Übernimmt der Kunde")], "betrieb",
            drops={"kunde": ["transport"]}),
        _num("ku_platte", "Neue Arbeitsplatte (Schichtstoff)", "lfm", 0),
        _num("ku_geraete", "Elektrogeräte ab- und anschließen", "Stk", 3),
    ],
    operations=[
        Op("abbau", "Küche abbauen und verpacken", "lfm", (0.8, 1.3), material_per_unit=(2, 5)),
        Op("transport", "Transport mit zwei Personen", "psch", (4.0, 8.0), kind="travel",
           qty_from="once"),
        Op("aufbau", "Schränke aufbauen, ausrichten und befestigen", "lfm", (1.6, 2.6),
           material_per_unit=(5, 12)),
        Op("platte_alt", "Arbeitsplatte anpassen und montieren", "lfm", (0.4, 0.8),
           material_per_unit=(5, 12)),
        _mat("platte_neu", "Arbeitsplatte Schichtstoff", "lfm", (42, 150), qty_from="ku_platte"),
        Op("geraete", "Gerät anschließen und prüfen", "Stk", (0.6, 1.0),
           material_per_unit=(5, 12), qty_from="ku_geraete"),
    ],
)

# aroundhome prices the panel a square metre; whether fitting is in it is not
# said, so it is read as the material and the job shows no range.
RUECKWAND = _job(
    "kueche", "rueckwand", "Küchenrückwand nach Maß montieren", "m2", setup_hours=(1.5, 2.5),
    typical_size=(2, 5),
    sources=[_ah("kueche/rueckwand/", "Küchenrückwand je m²: Glas 150–500, Acryl- oder Plexiglas "
                 "90–500, Edelstahl 50–200, Holz 50–250 €", "m²", "2024-09-03"), _KMONT],
    note_keys=["rueckwand_aufmass"],
    guided_form=[
        _menge("kr_flaeche", "Fläche der Rückwand", "m2", 3),
        _pick("kr_material", "Material", [
            ("glas", "Sicherheitsglas (ESG)"), ("acryl", "Acryl- oder Plexiglas"),
            ("edelstahl", "Edelstahl"), ("holz", "Holz oder Schichtstoff")], "glas",
            **_dearer({"acryl": (-0.25, -0.05), "edelstahl": (-0.65, -0.55),
                       "holz": (-0.60, -0.45)}, "platte")),
        _num("kr_steckdosen", "Ausschnitte für Steckdosen", "Stk", 2),
        _yes("kr_altbelag", "Alte Fliesen entfernen", "fliesen"),
    ],
    operations=[
        Op("fliesen", "Alte Fliesen entfernen und entsorgen", "m2", (0.5, 0.9),
           debris_kg_per_unit=(30, 50)),
        _mat("platte", "Rückwand nach Maß", "m2", (126, 420)),
        _mat("ausschnitt", "Ausschnitt für eine Steckdose", "Stk", (20, 40),
             qty_from="kr_steckdosen"),
        Op("montage", "Rückwand montieren und Fugen schließen", "m2", (1.0, 1.6),
           material_per_unit=(8, 16)),
    ],
)

# leospardo: Spülenanschluss 150-300 € net, material included; toom: 190 €
# gross for the swap. At Montage's rate 31 + 100 + 25 = about 156 €.
SPUELE = _job(
    "kueche", "spuele_tauschen", "Spüle und Küchenarmatur tauschen", "Stk",
    setup_hours=(0.5, 0.8), de=(150, 300),
    sources=[_leo("Spülenanschluss (Wasser und Abwasser) 150–300 € inkl. Material; Ausschnitt "
                  "Spüle 50–150 €"), _TOOM],
    band_by_answer={"ks_umfang": {"armatur": {"DE": None}},
                    "ks_produkt": {"armatur": {"DE": None}, "beides": {"DE": None}}},
    note_keys=["kueche_anschluss"],
    guided_form=[
        _pick("ks_umfang", "Was wird getauscht?", [
            ("beides", "Spüle und Armatur"), ("armatur", "Nur die Armatur")], "beides",
            drops={"armatur": ["ausbau", "einbau"]}, adds={"armatur": ["nur_armatur"]}),
        _pick("ks_produkt", "Was liefert der Betrieb?", [
            ("kunde", "Nichts, der Kunde stellt alles bei"), ("armatur", "Die Armatur"),
            ("beides", "Spüle und Armatur")], "kunde",
            adds={"armatur": ["armatur"], "beides": ["spuele", "armatur"]},
            note_if={"kunde": "spuele_kunde"}),
        _yes("ks_ausschnitt", "Ausschnitt in der Arbeitsplatte anpassen", "ausschnitt",
             ignored_if={"ks_umfang": ["armatur"]}),
    ],
    operations=[
        Op("ausbau", "Alte Spüle und Armatur ausbauen", "Stk", (0.3, 0.5)),
        Op("einbau", "Spüle einsetzen, Armatur und Siphon anschließen, prüfen", "Stk",
           (1.4, 2.0), material_per_unit=(15, 35)),
        Op("nur_armatur", "Armatur tauschen und prüfen", "Stk", (0.5, 0.8),
           material_per_unit=(3, 8)),
        _mat("spuele", "Einbauspüle mit Ablauf", "Stk", (90, 250)),
        _mat("armatur", "Küchenarmatur", "Stk", (60, 180)),
        Op("ausschnitt", "Ausschnitt vergrößern und Kante versiegeln", "Stk", (0.8, 1.5),
           material_per_unit=(5, 12)),
    ],
)

# No page prices a kitchen repair.
KUECHE_REPARATUR = _job(
    "kueche", "reparatur", "Küche reparieren und einstellen", "Stk", setup_hours=(0.5, 0.8),
    sources=[_leo("Küchenmonteur 40–80 € netto je Stunde", "h")],
    note_keys=["moebel_ersatzteile"],
    guided_form=[
        _num("kp_einstellen", "Türen und Schubladen einstellen", "Stk", 8),
        _num("kp_scharniere", "Scharniere tauschen", "Stk", 0),
        _num("kp_auszuege", "Auszüge von Schubladen tauschen", "Stk", 0),
        _num("kp_klappen", "Klappenbeschläge am Oberschrank tauschen", "Stk", 0),
        _num("kp_sockel", "Sockelleiste erneuern", "lfm", 0),
        _num("kp_silikon", "Silikonfuge an der Arbeitsplatte erneuern", "lfm", 0),
    ],
    operations=[
        Op("einstellen", "Türe oder Schublade einstellen", "Stk", (0.08, 0.15),
           qty_from="kp_einstellen"),
        Op("scharniere", "Scharnier tauschen", "Stk", (0.2, 0.35), material_per_unit=(4, 12),
           qty_from="kp_scharniere"),
        Op("auszuege", "Auszug tauschen", "Stk", (0.4, 0.7), material_per_unit=(25, 60),
           qty_from="kp_auszuege"),
        Op("klappen", "Klappenbeschlag tauschen", "Stk", (0.3, 0.5), material_per_unit=(25, 70),
           qty_from="kp_klappen"),
        Op("sockel", "Sockelleiste zuschneiden und montieren", "lfm", (0.15, 0.25),
           material_per_unit=(8, 18), qty_from="kp_sockel"),
        Op("silikon", "Alte Fuge entfernen, neu verfugen", "lfm", (0.1, 0.2),
           material_per_unit=(1, 2), qty_from="kp_silikon"),
    ],
)

# The lines are those of montage.kuechenfronten_tauschen and
# montage.arbeitsplatte_tauschen. 16 fronts x 50-90 € and 300-800 € of
# fitting are 1,100-2,240 €; the VAT is not stated.
AUFFRISCHEN = _job(
    "kueche", "auffrischen", "Küche auffrischen (Fronten, Griffe, Arbeitsplatte)", "Stk",
    setup_hours=(1.0, 2.0), de=(924.37, 2240),
    sources=[LEO_FRONTEN,
             _leo("Arbeitsplatte Schichtstoff 50–150, Massivholz 80–250 €/lfm", "lfm", "unknown")],
    note_keys=["aufmass_vor_fertigung"],
    guided_form=[
        _num("ka_fronten", "Neue Fronten (Türen und Schubladen)", "Stk", 16),
        _pick("ka_material", "Ausführung der Fronten", [
            ("melamin", "Melamin"), ("folie", "Hochglanzfolie"), ("lack", "Lack matt"),
            ("furnier", "Echtholzfurnier")], "melamin",
            **_dearer({"folie": (0.40, 0.60), "lack": (1.15, 1.45), "furnier": (1.65, 1.95)},
                      "front")),
        _num("ka_griffe", "Neue Griffe", "Stk", 0),
        _num("ka_platte", "Neue Arbeitsplatte", "lfm", 0),
        _pick("ka_plattenart", "Material der neuen Arbeitsplatte", [
            ("schichtstoff", "Schichtstoff"), ("holz", "Massivholz")], "schichtstoff",
            **_dearer({"holz": (0.60, 0.70)}, "platte")),
        _num("ka_ausschnitte", "Ausschnitte für Spüle und Kochfeld", "Stk", 0),
    ],
    operations=[
        _mat("front", "Front nach Maß", "Stk", (50, 90), qty_from="ka_fronten"),
        Op("fronten", "Alte Front abnehmen, neue montieren und einstellen", "Stk", (0.4, 0.6),
           material_per_unit=(1, 3), qty_from="ka_fronten"),
        Op("griffe", "Griff montieren", "Stk", (0.1, 0.15), material_per_unit=(3, 15),
           qty_from="ka_griffe"),
        _mat("platte", "Arbeitsplatte", "lfm", (42, 150), qty_from="ka_platte"),
        Op("plattentausch", "Alte Platte ausbauen, neue zuschneiden und montieren", "lfm",
           (2.0, 3.3), material_per_unit=(5, 15), debris_kg_per_unit=(15, 30),
           debris_type="sperrmuell", qty_from="ka_platte"),
        Op("ausschnitte", "Ausschnitt herstellen, Gerät wieder einsetzen", "Stk", (1.0, 1.5),
           material_per_unit=(5, 12), qty_from="ka_ausschnitte"),
    ],
)

# leospardo per metre and, once per kitchen, for cutting and fitting: quartz
# 200-500 and 300-600, granite 250-600 and 400-800, ceramic 300-700 and
# 500-1,000 €. Three metres of quartz: (600+300)/3 to (1,500+600)/3.
STEINPLATTE = _job(
    "kueche", "arbeitsplatte_stein", "Arbeitsplatte aus Stein oder Keramik", "lfm",
    setup_hours=(1.5, 2.5), typical_size=(2, 4), de=(252.10, 700),
    sources=[_leo("Quarzkomposit 200–500 €/lfm und 300–600 € Zuschnitt und Montage; Granit "
                  "250–600 und 400–800; Keramik 300–700 und 500–1.000 €; Ausschnitt Kochfeld "
                  "50–100, Spüle 50–150 €", "lfm", "unknown"),
             _s("https://www.ikea.com/at/de/customer-service/services/kitchen-installation/",
                "Servicepaket Arbeitsplatte Steinkomposit 299 €/lfm", "lfm", "2027-01", "gross",
                "AT")],
    band_by_answer={"kt_stein": {"granit": {"DE": (322.13, 866.67)},
                                 "keramik": {"DE": (392.16, 1033.33)}}},
    note_keys=["stein_schablone", "kueche_anschluss"],
    guided_form=[
        _menge("kt_laenge", "Länge der Arbeitsplatte", "lfm", 3),
        _pick("kt_stein", "Material", [
            ("quarz", "Quarzkomposit"), ("granit", "Naturstein (Granit)"),
            ("keramik", "Keramik")], "quarz",
            **_dearer({"granit": (0.20, 0.25), "keramik": (0.40, 0.50)}, "platte"),
            **_more({"granit": (0.33, 0.35), "keramik": (0.65, 0.68)}, "montage")),
        _num("kt_ausschnitte", "Ausschnitte für Spüle und Kochfeld", "Stk", 2),
        _yes("kt_altplatte", "Alte Arbeitsplatte ausbauen und entsorgen", "ausbau"),
    ],
    operations=[
        Op("ausbau", "Alte Platte ausbauen", "lfm", (0.5, 0.8), debris_kg_per_unit=(15, 30),
           debris_type="sperrmuell"),
        _mat("platte", "Arbeitsplatte nach Schablone", "lfm", (168, 500)),
        _mat("ausschnitte", "Ausschnitt mit bearbeiteter Kante", "Stk", (42, 125),
             qty_from="kt_ausschnitte"),
        Op("montage", "Platte mit zwei Personen einbauen und verfugen", "psch", (5.0, 9.0),
           material_per_unit=(15, 35), qty_from="once"),
    ],
)

PLANUNG = _job(
    "kueche", "planung", "Küche aufmessen und planen", "psch", setup_hours=(0.3, 0.5),
    de=(42.02, 100), sources=[_tl("raumausstatter", "Aufmaß und Beratung 50–100 €")],
    band_by_answer={"kl_umfang": {"planung": {"AT": None, "DE": None}}},
    note_keys=["kuechenplanung_umfang"],
    guided_form=[
        _pick("kl_umfang", "Umfang", [
            ("aufmass", "Nur Aufmaß"), ("planung", "Aufmaß und Planung mit Zeichnung")],
            "aufmass", adds={"planung": ["planung"]}),
        _pick("kl_form", "Form der Küche", [
            ("zeile", "Zeile"), ("l_form", "L-Form oder zwei Zeilen"),
            ("u_form", "U-Form oder Insel")], "zeile",
            **_more({"l_form": (0.15, 0.30), "u_form": (0.30, 0.60)}, "aufmass", "planung")),
    ],
    operations=[
        Op("aufmass", "Raum, Anschlüsse und Fenster aufmessen", "psch", (1.0, 1.5)),
        _shop("planung", "Küche planen und Zeichnung erstellen", "psch", (3.0, 6.0)),
    ],
)

# ══ Fenster ═══════════════════════════════════════════════════════════════

# The pages behind montage.fliegengitter could not be opened again. The page
# below prices the frame without fitting, so there is no range for the job;
# the fitting time is an estimate.
INSEKTENSCHUTZ = _job(
    "fenster", "insektenschutz", "Insektenschutz nach Maß montieren", "Stk",
    typical_size=(1, 6), segment="Sonnenschutz & Markisen",
    sources=[_s("https://greenox-group.de/fliegengitter-fenster/",
                "Spannrahmen 80–150 €, Rollosystem nach Maß 150–300 €, ohne Montage",
                "Stk", "2026-12-29", "unknown", "DE")],
    note_keys=["aufmass_vor_fertigung", "element_enthalten"],
    guided_form=[
        _menge("is_anzahl", "Anzahl", "Stk", 3),
        _pick("is_art", "Ausführung", [
            ("spannrahmen", "Spannrahmen für Fenster"), ("drehrahmen", "Drehrahmen für Türen"),
            ("rollo", "Rollo oder Plissee"), ("schiebe", "Schieberahmen für Terrassentüren"),
            ("lichtschacht", "Abdeckung für Lichtschacht")], "spannrahmen",
            **_dearer({"drehrahmen": (0.80, 1.30), "rollo": (0.60, 1.10), "schiebe": (1.50, 2.20),
                       "lichtschacht": (0.20, 0.60)}, "gitter"),
            **_more({"drehrahmen": (0.60, 1.00), "rollo": (0.30, 0.60), "schiebe": (0.80, 1.20),
                     "lichtschacht": (0.10, 0.40)}, "montage")),
        _pick("is_gewebe", "Gewebe", [
            ("standard", "Fiberglas"), ("pollen", "Pollenschutz"),
            ("tier", "Verstärkt, für Katzen")], "standard",
            **_dearer({"pollen": (0.20, 0.40), "tier": (0.15, 0.30)}, "gitter")),
    ],
    operations=[
        _mat("gitter", "Rahmen nach Maß mit Gewebe", "Stk", (70, 150)),
        Op("montage", "Aufmessen, einsetzen und einstellen", "Stk", (0.4, 0.7),
           material_per_unit=(2, 5)),
    ],
)

INNENSONNENSCHUTZ = _job(
    "fenster", "innensonnenschutz", "Plissee, Rollo oder Jalousie innen montieren", "Stk",
    typical_size=(1, 8), segment="Sonnenschutz & Markisen",
    sources=[_tl("raumausstatter", "Plissee ab 100, Rollo ab 85, Jalousie ab 81 €"), _TOOM],
    note_keys=["aufmass_vor_fertigung"],
    guided_form=[
        _menge("ij_anzahl", "Anzahl Fenster", "Stk", 3),
        _pick("ij_art", "Produkt", [
            ("plissee", "Plissee"), ("rollo", "Rollo"), ("jalousie", "Jalousie"),
            ("lamellen", "Lamellenvorhang")], "plissee",
            **_dearer({"rollo": (-0.20, -0.10), "jalousie": (-0.25, -0.15),
                       "lamellen": (0.30, 0.70)}, "produkt")),
        _pick("ij_groesse", "Fenstergröße", [
            ("standard", "Bis etwa 120 × 140 cm"), ("gross", "Größer oder Balkontür")],
            "standard", **_dearer({"gross": (0.35, 0.70)}, "produkt"),
            **_more({"gross": (0.15, 0.35)}, "montage")),
        _pick("ij_befestigung", "Befestigung", [
            ("klemmen", "Ohne Bohren, geklemmt"), ("bohren", "Geschraubt")], "bohren",
            **_more({"klemmen": (-0.30, -0.15)}, "montage")),
        _yes("ij_motor", "Mit Akku-Motor", "motor"),
        _pick("ij_bauseits", "Wer besorgt die Produkte?", [
            ("betrieb", "Liefert der Betrieb"), ("kunde", "Stellt der Kunde bei")], "betrieb",
            drops={"kunde": ["produkt"]}, note_if={"kunde": "produkt_bauseits"}),
    ],
    operations=[
        _mat("produkt", "Sonnenschutz nach Maß", "Stk", (84, 210)),
        Op("montage", "Aufmessen, montieren und einstellen", "Stk", (0.5, 0.8),
           material_per_unit=(2, 5)),
        Op("motor", "Akku-Motor einbauen und einlernen", "Stk", (0.2, 0.4),
           material_per_unit=(80, 180)),
    ],
)

# meister-job (gross): the parts 100-250 €, 1.5 h at 60 and the drive 30 €,
# so 220-370 gross. Its example is 270 €.
FENSTER_REPARATUR = _job(
    "fenster", "reparatur", "Fenster oder Balkontür reparieren", "Stk", typical_size=(1, 4),
    de=(184.87, 310.92),
    sources=[_mj("was-kosten-fenster-reparieren/",
                 "Getriebe- oder Beschlagteile 100–250 € Material, Dichtungen tauschen 50–120 € "
                 "je Fenster; Beispiel Getriebe: 150 Material, 1,5 Stunden zu 60, 30 Anfahrt = "
                 "270 € brutto", "Stk", "gross"),
             _ci("fensterbau/kosten-und-kalkulation-fensterbau", "Fenster einstellen 30–60, "
                 "Beschlag austauschen 50–120 € je Element", "Stk", "net", "2026-07-14")],
    band_by_answer={"fr_art": {k: {"DE": None} for k in (
        "einstellen", "griff", "dichtung", "holz")}},
    note_keys=["fenster_ersatzteile"],
    guided_form=[
        _menge("fr_anzahl", "Anzahl Fenster oder Türen", "Stk", 1),
        _pick("fr_art", "Was ist kaputt?", [
            ("getriebe", "Lässt sich nicht öffnen oder schließen (Getriebe)"),
            ("einstellen", "Hängt oder schleift"), ("griff", "Griff locker oder defekt"),
            ("dichtung", "Es zieht, Dichtung spröde"), ("holz", "Holz morsch")], "getriebe",
            drops={k: ["getriebe"] for k in ("einstellen", "griff", "dichtung", "holz")},
            adds={"einstellen": ["einstellen"], "griff": ["griff"], "dichtung": ["dichtung"],
                  "holz": ["holz"]}),
        _pick("fr_material", "Rahmen", [
            ("kunststoff", "Kunststoff"), ("holz", "Holz"), ("alu", "Aluminium")], "kunststoff",
            **_more({"holz": (0.10, 0.25), "alu": (0.15, 0.35)}, "getriebe", "einstellen",
                    "dichtung")),
        _yes("fr_gross", "Balkon- oder Terrassentür",
             **_more({"True": (0.20, 0.40)}, "getriebe", "einstellen", "dichtung")),
    ],
    operations=[
        Op("getriebe", "Flügel aushängen, Getriebe tauschen und einstellen", "Stk", (1.2, 1.8),
           material_per_unit=(84, 210)),
        Op("einstellen", "Flügel einstellen und Beschlag schmieren", "Stk", (0.4, 0.6),
           material_per_unit=(2, 5)),
        Op("griff", "Fenstergriff tauschen", "Stk", (0.2, 0.3), material_per_unit=(15, 40)),
        Op("dichtung", "Dichtungen tauschen", "Stk", (0.8, 1.5), material_per_unit=(15, 50)),
        Op("holz", "Morsches Holz ausfräsen und ergänzen", "Stk", (1.5, 3.0),
           material_per_unit=(20, 45)),
    ],
)

# clean-invoice (net): Balkontür komplett eingebaut 900-1,500 €. PSK:
# meister-job 1,500-3,500 € fitted. aroundhome's doors: Kunststoff 1,200, PSK
# 2,700, Holz 1,800, Aluminium 2,300 €. The differences stand on the element.
BALKONTUER = _job(
    "fenster", "balkontuer_tauschen", "Balkon- oder Terrassentür tauschen", "Stk",
    messy=True, setup_hours=(1.0, 2.0), typical_size=(1, 3), de=(900, 1500),
    sources=[_ci("fensterbau/kosten-und-kalkulation-fensterbau",
                 "Balkontür komplett eingebaut 900–1.500 € netto", "Stk", "net", "2026-07-14"),
             _ah("fenster/balkontueren/", "Dreh-Kipp-Balkontür Kunststoff ca. 1.200, Holz 1.800, "
                 "Aluminium 2.300, Parallel-Schiebe-Kipp 2.700 €; Montage 250–350 €", "Stk",
                 "2025-06-17"),
             _mj("was-kosten-terrassentuer-einbauen/", "Montage 250–350, alte Tür 40–80 €; "
                 "Beispiel brutto 1.235 €", "Stk", "gross")],
    band_by_answer={"bt_art": {"psk": {"DE": (1260.50, 3500)}, "zweifluegelig": {"DE": None}}},
    note_keys=["aufmass_vor_fertigung", "element_enthalten"],
    guided_form=[
        _menge("bt_anzahl", "Anzahl Türen", "Stk", 1),
        _pick("bt_art", "Bauart", [
            ("drehkipp", "Dreh-Kipp-Tür, einflügelig"),
            ("zweifluegelig", "Dreh-Kipp-Tür, zweiflügelig"),
            ("psk", "Parallel-Schiebe-Kipp-Tür (PSK)")], "drehkipp",
            **_dearer({"zweifluegelig": (0.60, 1.00), "psk": (1.50, 2.10)}, "element"),
            **_more({"zweifluegelig": (0.25, 0.45), "psk": (0.35, 0.60)}, "ausbau", "einbau")),
        _pick("bt_rahmen", "Rahmen", [
            ("kunststoff", "Kunststoff"), ("holz", "Holz"), ("alu", "Aluminium")], "kunststoff",
            **_dearer({"holz": (0.70, 0.85), "alu": (1.30, 1.55)}, "element")),
        _yes("bt_schwelle", "Flache, barrierearme Schwelle", "schwelle"),
        _pick("bt_alttuer", "Alte Tür", [
            ("ausbauen", "Ausbauen und entsorgen"), ("keine", "Ist schon ausgebaut")],
            "ausbauen", drops={"keine": ["ausbau", "entsorgung"]},
            note_if={"ausbauen": "altbauteil_entsorgung"}),
    ],
    operations=[
        Op("ausbau", "Alte Tür samt Rahmen ausbauen", "Stk", (0.7, 1.3)),
        Op("entsorgung", "Entsorgung alte Tür", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(20, 50)),
        _mat("element", "Balkontür mit 3-fach-Verglasung", "Stk", (480, 820)),
        Op("einbau", "Tür setzen, befestigen, abdichten (RAL), einstellen", "Stk", (2.4, 3.8),
           material_per_unit=(30, 60)),
        Op("laibung", "Laibungen nacharbeiten", "Stk", (0.6, 1.3), material_per_unit=(10, 30),
           tier_min="standard", note_keys=["laibung_nacharbeit"]),
        Op("schwelle", "Barrierearme Schwelle einbauen und abdichten", "Stk", (0.5, 1.0),
           material_per_unit=(80, 200)),
    ],
)

# aroundhome only says "ab 200 €"; the hours are estimates.
KASTENFENSTER = _job(
    "fenster", "kastenfenster_sanieren", "Kastenfenster sanieren", "Stk",
    setup_hours=(0.8, 1.5), typical_size=(1, 8),
    sources=[_ah("fenster/kastenfenster/", "Sanierung des Kastenfensters, z. B. durch Tausch der "
                 "Dichtungen und der Verglasung, ab 200 €", "Stk", "2025-03-26")],
    note_keys=["kastenfenster_denkmal", "fenster_ersatzteile"],
    guided_form=[
        _menge("kf_anzahl", "Anzahl Kastenfenster", "Stk", 2),
        _yes("kf_glas", "Innere Flügel mit Isolierglas verglasen", "isolierglas"),
        _yes("kf_kitt", "Alten Kitt erneuern", "kitt"),
        _yes("kf_holz", "Morsche Holzteile ergänzen", "holz"),
        _pick("kf_anstrich", "Anstrich", [
            ("ohne", "Nicht nötig"), ("neu", "Abschleifen und neu lackieren")], "ohne",
            adds={"neu": ["anstrich"]}),
    ],
    operations=[
        Op("gangbar", "Flügel gangbar machen, Beschläge einstellen", "Stk", (1.0, 1.8),
           material_per_unit=(5, 15)),
        Op("dichtung", "Dichtung einfräsen", "Stk", (1.5, 2.5), material_per_unit=(20, 45)),
        Op("isolierglas", "Isolierglas in die inneren Flügel einsetzen", "Stk", (2.0, 3.5),
           material_per_unit=(130, 240)),
        Op("kitt", "Kitt entfernen und neu verkitten", "Stk", (1.5, 2.5),
           material_per_unit=(8, 18)),
        Op("holz", "Morsche Stellen ausfräsen und ergänzen", "Stk", (1.5, 3.0),
           material_per_unit=(20, 50)),
        Op("anstrich", "Abschleifen, grundieren und zweimal lackieren", "Stk", (4.0, 6.5),
           material_per_unit=(20, 40)),
    ],
)

# Only the motor has a page: Rohrmotor nachrüsten 200-500 € gross.
SONNENSCHUTZ_REPARATUR = _job(
    "fenster", "sonnenschutz_reparatur", "Rollladen, Raffstore oder Jalousie reparieren", "Stk",
    typical_size=(1, 4), segment="Rolladenbau", setup_hours=(0.5, 0.8),
    sources=[_ci("wissen/allgemein/rolllaeden-nachruesten-kosten",
                 "Rohrmotor nachrüsten 200–500 € inkl. MwSt.", "Stk", "gross", "2026-02")],
    band_by_answer={"rr_schaden": {"motor": {"DE": (168, 420)}}},
    note_keys=["fenster_ersatzteile", "hoehe_hilfsmittel"],
    guided_form=[
        _menge("rr_anzahl", "Anzahl", "Stk", 1),
        _pick("rr_schaden", "Was ist kaputt?", [
            ("gurt", "Gurt gerissen"), ("motor", "Motor defekt"),
            ("lamellen", "Lamellen verbogen oder gebrochen"),
            ("schnur", "Aufzugsband an Raffstore oder Jalousie gerissen"),
            ("kurbel", "Kurbel oder Getriebe defekt")], "gurt",
            drops={k: ["gurt"] for k in ("motor", "lamellen", "schnur", "kurbel")},
            adds={"motor": ["motor"], "lamellen": ["lamellen"], "schnur": ["schnur"],
                  "kurbel": ["kurbel"]},
            note_if={"motor": "elektro_festanschluss"}),
        _pick("rr_kasten", "Zugang zum Kasten", [
            ("innen", "Deckel innen gut erreichbar"), ("schwer", "Verbaut oder nur von außen")],
            "innen", **_more({"schwer": (0.25, 0.60)}, "gurt", "motor", "lamellen", "schnur",
                             "kurbel")),
    ],
    operations=[
        Op("gurt", "Rollladengurt tauschen", "Stk", (0.7, 1.1), material_per_unit=(10, 25)),
        Op("motor", "Motor tauschen, Endlagen einstellen", "Stk", (1.5, 2.5),
           material_per_unit=(125, 235)),
        Op("lamellen", "Lamellen tauschen", "Stk", (0.9, 1.6), material_per_unit=(30, 90)),
        Op("schnur", "Aufzugsbänder tauschen und einstellen", "Stk", (1.2, 2.0),
           material_per_unit=(25, 60)),
        Op("kurbel", "Kurbelgetriebe tauschen", "Stk", (0.5, 0.9), material_per_unit=(25, 60)),
    ],
)

# ── Glaser ──

_AK = _s("https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
         "preiseundprodukte/Handwerkerkosten_2026.pdf",
         "Glaser: Facharbeiter Ø 106,09 € je Stunde werktags, 166,24 abends, 188,00 am Sonntag; "
         "Wegzeit Ø 56,21 € (inkl. USt)", "h", "2026", "gross", "AT")

NOTVERGLASUNG = _job(
    "glaser", "notverglasung", "Notverglasung nach Glasbruch", "Stk", setup_hours=(0.5, 0.8),
    typical_size=(1, 2), rate_trade="glaser", emergency_capable=True,
    sources=[_AK, _tl("glaser", "Im Notdienst zuerst eine provisorische Notverglasung; "
                      "doppelter Stundensatz zuzüglich Anfahrt", "h", "net", "2026-09-02")],
    note_keys=["notverglasung_vorlaeufig"],
    guided_form=[
        _menge("nv_anzahl", "Anzahl Scheiben", "Stk", 1),
        _pick("nv_groesse", "Größe der Scheibe", [
            ("mittel", "Fenster, bis etwa 1,5 m²"),
            ("gross", "Balkontür oder Auslage, bis etwa 4 m²")], "mittel",
            **_dearer({"gross": (1.00, 1.60)}, "sichern"),
            **_more({"gross": (0.60, 1.00)}, "sichern", "scherben")),
        _pick("zeit", "Einsatzzeit", [
            ("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend oder Samstag"),
            ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")], "regulaer"),
    ],
    operations=[
        Op("scherben", "Glasreste entfernen und mitnehmen", "Stk", (0.3, 0.5)),
        Op("sichern", "Öffnung mit Platte schließen und abdichten", "Stk", (0.5, 1.0),
           material_per_unit=(15, 45)),
    ],
)

# trustlocal (net, with fitting): 400-1,200 €, with special sizes and hinges
# 1,000-1,800 €.
DUSCHWAND = _job(
    "glaser", "duschwand", "Duschwand aus Glas nach Maß", "Stk", setup_hours=(1.0, 1.6),
    rate_trade="glaser", de=(400, 1200),
    sources=[_tl("glaser", "Duschkabinen aus ESG 400–1.200, mit Sondermaßen und Beschlägen "
                 "1.000–1.800 € inklusive Montage", "Stk", "net", "2026-09-02"),
             _ci("glaser/kosten-und-kalkulation-glaser", "Walk-in-Dusche aus ESG 400–1.200, mit "
                 "Beschlägen und Sondermaßen 1.000–1.800 € inkl. Montage; Beschichtung 15–40 €/m²")],
    band_by_answer={"gd_art": {"tuer": {"DE": (1000, 1800)}, "ecke": {"DE": (1000, 1800)}}},
    note_keys=["aufmass_vor_fertigung", "duschwand_umfang"],
    guided_form=[
        _pick("gd_art", "Ausführung", [
            ("walk_in", "Feste Glaswand (Walk-in)"), ("tuer", "Nische mit Drehtür"),
            ("ecke", "Eckdusche mit Tür")], "walk_in",
            **_dearer({"tuer": (0.60, 0.90), "ecke": (0.90, 1.20)}, "glas"),
            **_more({"tuer": (0.30, 0.50), "ecke": (0.50, 0.80)}, "montage")),
        # 15-40 €/m² on about 2.5 m² of glass.
        _yes("gd_beschichtung", "Glas mit Schutz gegen Kalk", "beschichtung"),
        _yes("gd_alt", "Alte Duschwand abbauen und entsorgen", "abbau"),
    ],
    operations=[
        Op("abbau", "Alte Duschwand abbauen und entsorgen", "Stk", (0.8, 1.4),
           debris_kg_per_unit=(30, 60)),
        _mat("glas", "ESG nach Maß mit Profilen und Beschlägen", "Stk", (280, 620)),
        _mat("beschichtung", "Beschichtung gegen Kalk", "Stk", (35, 100)),
        Op("montage", "Glas montieren, ausrichten und abdichten", "Stk", (2.5, 4.0),
           material_per_unit=(15, 30)),
    ],
)

SPIEGEL = _job(
    "glaser", "spiegel_nach_mass", "Spiegel oder Glasplatte nach Maß", "m2",
    setup_hours=(0.8, 1.4), typical_size=(1, 4), rate_trade="glaser",
    sources=[_ci("glaser/kosten-und-kalkulation-glaser", "Spiegel nach Maß 60–200 €/m²; ESG und "
                 "VSG kosten das Zwei- bis Dreifache von Floatglas", "m²")],
    note_keys=["aufmass_vor_fertigung"],
    guided_form=[
        _menge("gs_flaeche", "Fläche", "m2", 2),
        _pick("gs_art", "Was wird gebraucht?", [
            ("spiegel", "Spiegel"), ("esg", "Glasplatte aus Sicherheitsglas (ESG)"),
            ("ablage", "Ablage oder Tischplatte aus Glas")], "spiegel",
            **_dearer({"esg": (0.20, 0.60), "ablage": (0.30, 0.80)}, "glas")),
        _num("gs_bohrungen", "Bohrungen oder Ausschnitte", "Stk", 0),
        _pick("gs_montage", "Montage", [
            ("montieren", "Liefern und montieren"), ("abholung", "Kunde holt ab")], "montieren",
            drops={"abholung": ["montage"]}),
    ],
    operations=[
        _mat("glas", "Zuschnitt nach Maß mit geschliffener Kante", "m2", (50, 200)),
        _mat("bohrung", "Bohrung oder Ausschnitt", "Stk", (8, 20), qty_from="gs_bohrungen"),
        Op("montage", "Kleben oder mit Haltern befestigen", "m2", (0.5, 0.9),
           material_per_unit=(6, 15)),
    ],
)

# ══ Polster ═══════════════════════════════════════════════════════════════


def _ort(key, default="werkstatt"):
    """Where the work is done. Only work in the home counts for § 35a."""
    opts = [("werkstatt", "In der Werkstatt, mit Abholung"),
            ("bringt", "In der Werkstatt, Kunde bringt und holt"),
            ("vor_ort", "Beim Kunden vor Ort")]
    if default == "vor_ort":
        return _pick(key, "Wo wird gearbeitet?", opts, default,
                     adds={"werkstatt": ["transport"]},
                     note_if={"werkstatt": "transport_werkstatt"})
    return _pick(key, "Wo wird gearbeitet?", opts, default,
                 drops={"bringt": ["transport"], "vor_ort": ["transport"]},
                 note_if={"werkstatt": "transport_werkstatt"})


def _transport(h=(1.0, 2.0)):
    return Op("transport", "Abholung und Rücklieferung (Werkstatt)", "psch", h, kind="travel",
              qty_from="once")


def _bezug(key, *ops):
    # clean-invoice: Möbelstoff 40-80, Leder 80-200 € a metre.
    return _pick(key, "Bezug", [
        ("stoff", "Möbelstoff"), ("kunstleder", "Kunstleder"), ("leder", "Leder"),
        ("kunde", "Stoff stellt der Kunde bei")], "stoff",
        drops={"kunde": ["stoff"]}, note_if={"kunde": "stoff_bauseits"},
        **_dearer({"kunstleder": (-0.10, 0.20), "leder": (1.00, 1.50)}, "stoff"),
        **_more({"kunstleder": (0.05, 0.15), "leder": (0.10, 0.25)}, *ops))


# herold.at: hours per chair. Six seats: 1.1 h x 51 + 21 and the trip shared.
STUHL = _job(
    "polster", "stuhl", "Stühle neu beziehen", "Stk", typical_size=(4, 8), de=(29.41, 200),
    sources=[_HER_POLST, _TL_POLST,
             _mj("was-kosten-sitzmoebel-polstern/", "Stuhl, nur Sitzfläche 50–200 €")],
    band_by_answer={"sz_art": {"ruecken": {"DE": None}}},
    note_keys=["polster_muster"],
    guided_form=[
        _menge("sz_anzahl", "Anzahl Stühle", "Stk", 6),
        _pick("sz_art", "Was wird bezogen?", [
            ("sitz", "Herausnehmbare Sitzfläche"), ("fest", "Fest gepolsterter Sitz"),
            ("ruecken", "Sitz und Rückenlehne")], "sitz",
            **_more({"fest": (0.30, 0.45), "ruecken": (1.00, 1.85)}, "beziehen"),
            **_dearer({"ruecken": (0.80, 1.20)}, "stoff")),
        _bezug("sz_bezug", "beziehen"),
        _yes("sz_schaum", "Neuer Schaumstoff", "schaum"),
        _ort("sz_ort"),
    ],
    operations=[
        _transport(),
        Op("beziehen", "Alten Bezug abnehmen, neu beziehen", "Stk", (0.7, 1.5),
           material_per_unit=(2, 4)),
        _mat("stoff", "Bezugsstoff", "Stk", (11, 30), waste_factor=0.12),
        Op("schaum", "Schaumstoff und Vlies erneuern", "Stk", (0.1, 0.2),
           material_per_unit=(8, 16)),
    ],
)

# herold.at: 6-10 h fixed, 10-12 h with loose cushions, 15-20 h Ohrensessel.
SESSEL = _job(
    "polster", "sessel", "Sessel neu beziehen", "Stk", setup_hours=(0.6, 1.2),
    typical_size=(1, 2), de=(336.13, 1200),
    sources=[_HER_POLST, _CI_POLST, _TL_POLST,
             _mj("was-kosten-moebel-reparieren/", "Sessel neu beziehen 670–1.000 €; Beispiel "
                 "Ohrensessel 1.100,75 € brutto")],
    band_by_answer={"ss_art": {"ohren": {"DE": None}}},
    note_keys=["polster_gestell", "polster_muster"],
    guided_form=[
        _menge("ss_anzahl", "Anzahl Sessel", "Stk", 1),
        _pick("ss_art", "Bauart", [
            ("fest", "Fest gepolstert"), ("lose", "Mit losen Kissen"),
            ("ohren", "Großer Ohrensessel")], "fest",
            **_more({"lose": (0.20, 0.65), "ohren": (1.00, 1.40)}, "beziehen"),
            **_dearer({"lose": (0.20, 0.40), "ohren": (0.40, 0.70)}, "stoff")),
        _bezug("ss_bezug", "beziehen"),
        _yes("ss_fuellung", "Polsterung durchgesessen: Schaumstoff und Vlies erneuern", "fuellung"),
        _yes("ss_federn", "Federn oder Gurte erneuern", "federn"),
        _ort("ss_ort"),
    ],
    operations=[
        _transport(),
        Op("beziehen", "Alten Bezug abnehmen, zuschneiden, nähen und neu beziehen", "Stk",
           (6.0, 10.0), material_per_unit=(10, 25)),
        _mat("stoff", "Bezugsstoff", "Stk", (110, 290), waste_factor=0.12),
        Op("fuellung", "Schaumstoff und Vlies erneuern", "Stk", (1.0, 2.0),
           material_per_unit=(40, 90)),
        Op("federn", "Federn oder Gurte erneuern", "Stk", (1.5, 3.0), material_per_unit=(20, 50)),
    ],
)

# No page opened prices a cushion made to measure.
KISSEN = _job(
    "polster", "kissen", "Sitzkissen und Bankpolster nach Maß", "Stk", typical_size=(2, 8),
    sources=[_CI_POLST], note_keys=["polster_muster"],
    guided_form=[
        _menge("sk_anzahl", "Anzahl Kissen", "Stk", 4),
        _pick("sk_art", "Größe", [
            ("sitz", "Sitzkissen, etwa 50 × 50 cm"), ("bank", "Bankauflage, bis etwa 150 cm"),
            ("palette", "Paletten- oder Loungepolster")], "sitz",
            **_dearer({"bank": (0.80, 1.30), "palette": (1.20, 1.80)}, "schaum", "stoff"),
            **_more({"bank": (0.40, 0.70), "palette": (0.50, 0.80)}, "naehen")),
        _bezug("sk_bezug", "naehen"),
        _yes("sk_aussen", "Wetterfest, für draußen",
             **_dearer({"True": (0.20, 0.45)}, "schaum", "stoff")),
        _yes("sk_reissverschluss", "Abnehmbarer Bezug mit Reißverschluss", "reissverschluss"),
    ],
    operations=[
        _mat("schaum", "Schaumstoff nach Maß", "Stk", (12, 28)),
        _mat("stoff", "Bezugsstoff", "Stk", (18, 45), waste_factor=0.12),
        _shop("naehen", "Zuschneiden, nähen und beziehen", "Stk", (0.7, 1.3)),
        _shop("reissverschluss", "Reißverschluss einnähen", "Stk", (0.15, 0.3),
              material_per_unit=(2, 5)),
    ],
)

AUFPOLSTERN = _job(
    "polster", "auffrischen", "Polsterung auffrischen", "Stk", typical_size=(1, 4),
    de=(126.05, 400), sources=[_CI_POLST], note_keys=["polster_gestell"],
    guided_form=[
        _menge("pa_sitze", "Anzahl Sitze", "Stk", 2),
        _pick("pa_art", "Bauart", [
            ("lose", "Lose Kissen"), ("fest", "Fest gepolstert")], "lose",
            **_more({"fest": (0.30, 0.60)}, "aufpolstern")),
        _yes("pa_federn", "Federn oder Gurte erneuern", "federn"),
        _yes("pa_reinigung", "Bezug reinigen", "reinigen"),
        _ort("pa_ort"),
    ],
    operations=[
        _transport(),
        Op("aufpolstern", "Öffnen, Füllung erneuern und schließen", "Stk", (1.5, 2.8),
           material_per_unit=(40, 90)),
        Op("federn", "Federn oder Gurte erneuern", "Stk", (1.0, 2.0), material_per_unit=(15, 40)),
        Op("reinigen", "Bezug reinigen", "Stk", (0.3, 0.5), material_per_unit=(2, 4)),
    ],
)

POLSTER_REPARATUR = _job(
    "polster", "reparatur", "Polstermöbel reparieren", "Stk", typical_size=(1, 3),
    sources=[_ci("polsterer/kosten-und-kalkulation-polsterer", "Polsterer 45–70 € netto je "
                 "Stunde", "h", "net")],
    note_keys=["polster_gestell"],
    guided_form=[
        _menge("pr_anzahl", "Anzahl der Schäden", "Stk", 1),
        _pick("pr_art", "Was ist kaputt?", [
            ("naht", "Naht offen"), ("loch", "Loch oder Riss im Bezug"),
            ("federn", "Feder oder Gurt gerissen"), ("gestell", "Gestell locker oder gebrochen")],
            "naht", drops={k: ["naht"] for k in ("loch", "federn", "gestell")},
            adds={"loch": ["loch"], "federn": ["federn"], "gestell": ["gestell"]}),
        _pick("pr_bezug", "Bezug", [("stoff", "Möbelstoff"), ("leder", "Leder")], "stoff",
              **_more({"leder": (0.20, 0.50)}, "naht", "loch")),
        _ort("pr_ort", "vor_ort"),
    ],
    operations=[
        _transport(),
        Op("naht", "Naht schließen", "Stk", (0.5, 1.0), material_per_unit=(1, 4)),
        Op("loch", "Stück einsetzen oder hinterkleben", "Stk", (1.0, 2.0),
           material_per_unit=(10, 30)),
        Op("federn", "Feder oder Gurt erneuern", "Stk", (1.0, 2.0), material_per_unit=(10, 30)),
        Op("gestell", "Gestell leimen und verstärken", "Stk", (1.0, 2.0),
           material_per_unit=(5, 15)),
    ],
)

# trustlocal prices the parts (fabric 30-50 or 80-200 € a metre, sewing and
# hanging 80-120 a metre, fitting 100-200 a window), not the window.
VORHAENGE = _job(
    "polster", "vorhaenge", "Vorhänge nach Maß nähen und montieren", "Stk", typical_size=(1, 4),
    setup_hours=(0.8, 1.4),
    sources=[_tl("raumausstatter", "Stoff einfach 30–50, hochwertig 80–200 €/m; Näharbeiten und "
                 "Anbringung 80–120 €/m; Aufmaß 50–100; Montage 100–200 € je Fenster", "m")],
    note_keys=["polster_muster"],
    guided_form=[
        _menge("vh_fenster", "Anzahl Fenster", "Stk", 2),
        _num("vh_stoff", "Stoff je Fenster", "lfm", 5,
             help_de="Für schöne Falten etwa die doppelte Fensterbreite, dazu Saum und Musterzugabe."),
        _pick("vh_art", "Stoff", [
            ("einfach", "Einfacher Stoff oder Gardine"), ("edel", "Samt, Leinen oder Seide"),
            ("verdunkelung", "Verdunkelung"), ("kunde", "Stellt der Kunde bei")], "einfach",
            drops={"kunde": ["stoff"]}, note_if={"kunde": "stoff_bauseits"},
            **_dearer({"edel": (2.20, 2.80), "verdunkelung": (0.30, 0.70)}, "stoff"),
            **_more({"edel": (0.10, 0.25), "verdunkelung": (0.10, 0.20)}, "naehen")),
        _pick("vh_schiene", "Schiene oder Stange", [
            ("neu", "Neu montieren"), ("vorhanden", "Ist vorhanden")], "neu",
            drops={"vorhanden": ["schiene"]}),
    ],
    operations=[
        _mat("stoff", "Vorhangstoff", "lfm", (25, 50), waste_factor=0.05, qty_from="each:vh_stoff"),
        _shop("naehen", "Zuschneiden und nähen", "lfm", (0.5, 0.9), material_per_unit=(2, 5),
              qty_from="each:vh_stoff"),
        Op("schiene", "Schiene oder Stange montieren", "Stk", (0.6, 1.0),
           material_per_unit=(20, 50)),
        Op("aufhaengen", "Vorhang aufhängen und ausrichten", "Stk", (0.3, 0.5)),
    ],
)

JOBS = [MOEBEL_REPARATUR, INNENTUER_RICHTEN, TUERBLATT, SCHIEBETUER, MOEBEL, KUECHE_MASS,
        AUFARBEITEN, HOLZTREPPE, STUFEN, FENSTERBANK,
        GERAET, UEBERSIEDELN, RUECKWAND, SPUELE, KUECHE_REPARATUR, AUFFRISCHEN, STEINPLATTE,
        PLANUNG,
        INSEKTENSCHUTZ, INNENSONNENSCHUTZ, FENSTER_REPARATUR, BALKONTUER, KASTENFENSTER,
        SONNENSCHUTZ_REPARATUR, NOTVERGLASUNG, DUSCHWAND, SPIEGEL,
        STUHL, SESSEL, KISSEN, AUFPOLSTERN, POLSTER_REPARATUR, VORHAENGE]

# A line that an answer adds is off until it is asked for.
for _j in JOBS:
    _added = {k for q in _j.guided_form for v in q.adds.values() for k in v}
    _j.operations = [replace(o, optional=o.optional or o.key in _added) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

# Made to measure or hard to judge from a photo: a visit first.
SITE_VISIT = {j.key for j in (TUERBLATT, SCHIEBETUER, MOEBEL, KUECHE_MASS, HOLZTREPPE, STUFEN,
                              FENSTERBANK, RUECKWAND, STEINPLATTE, BALKONTUER, KASTENFENSTER,
                              DUSCHWAND, VORHAENGE)}

# (condition, access) per job; none of them had a hidden condition uplift.
AXES = {j.key: ("none", "gebaeude") for j in JOBS}
AXES[BALKONTUER.key] = ("gebaeude", "gebaeude")
# Seats go to the workshop; a cushion is handed over.
AXES.update({j.key: ("none", "none") for j in (STUHL, SESSEL, KISSEN, AUFPOLSTERN,
                                               POLSTER_REPARATUR, VORHAENGE, PLANUNG)})


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_holz question keys priced by pricing.PRICING: {clash}"

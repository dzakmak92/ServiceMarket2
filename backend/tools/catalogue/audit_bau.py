"""Trockenbau, Maurer and Abriss audit (1 January 2027): jobs the three
trades were missing.

**Pages.** Every page named here was opened on 1 January 2027. daibau.at
states no VAT on any of its pages. A page without VAT gives the lower end of a
band divided by 1.19 (DE) or 1.2 (AT) and the upper end as it stands; a gross
page is divided by the same factor at both ends.

**No band.** Where no page prices the job in a country the band is None and
the country is in `offer_without_band`: the card shows no market range.

**Hours.** No page states a working time except gima's ARH table for masonry
(0.68-0.85 h/m² for 24 cm). Every other hour range is an estimate of this
audit, fitted to the band where there is one, and so is material without a
page. The jobs are "low" for that reason. A business corrects them through its
own accepted quotes.

**Rates.** Mid rates EUR/h: Trockenbau 50, Maurer 53.5-54, Abriss 45-46.5.

**Keys.** Question keys are prefixed per job and priced inline.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op
from sanitaer_gold_b import S as _s
from audit_sanitaer import _menge, _num, _pick, _yes
from bau_gold import STATIKER
from dach_gold import ASBEST_OPS

TRADES = {"trockenbau": ("Trockenbau & Verputzen", "Trockenbauer"),
          "maurer": ("Bauen & Renovieren", "Maurer & Betonbau"),
          "abriss": ("Abriss & Entsorgung", "Abrissunternehmen")}


def _job(trade, key, label, unit, **kw):
    kw.setdefault("messy", False)
    kw.setdefault("setup_hours", (1.0, 2.0))
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if unit in ("Stk", "psch"):
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    group, seg = TRADES[trade]
    return J(key=f"{trade}.{key}", trade=trade, group=group, segment=seg,
             label_de=label, unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de)) if b is None], **kw)


# ── Pages ────────────────────────────────────────────────────────────────
_CI = "https://www.clean-invoice.com/"
_MJ = "https://meister-job.de/"
_DB = "https://www.daibau.at/baukostenrechner/"


def _ci(page, fig, unit, as_of, vat):
    return _s(_CI + page, fig, unit, as_of, vat, "DE")


def _ci_qm(fig):
    return _ci("wissen/allgemein/trockenbau-kosten-pro-qm", fig, "m²", "2026-03-22", "gross")


def _ci_maurer(fig, unit="m²", vat="unknown"):
    return _ci("maurer/kosten-und-kalkulation-maurer", fig, unit, "2026-12-30", vat)


def _mj(page, fig, unit, vat):
    return _s(_MJ + page, fig, unit, "2026-09-02", vat, "DE")


def _db(page, fig, unit="m²", as_of="2027-01"):
    return _s(_DB + page, fig, unit, as_of, "unknown", "AT")


_GIMA = _s("https://www.gima-ziegel.de/wp-content/uploads/Auszug_Handbuch_Richtzeit-Tabellen.pdf", "ARH: Mauerwerk 24 cm 0,68–0,85 h/m²", "m²", "2010", "net", "DE")


# ══ Trockenbau ════════════════════════════════════════════════════════════

# clean-invoice 30-65 € gross, daibau 40-60 € all in. 0.32 h x 50 + 20 +
# set-up 75 / 27.5 = about 40 €/m².
TROCKENESTRICH = _job(
    "trockenbau", "trockenestrich", "Trockenestrich verlegen", "m2", typical_size=(15, 40),
    at=(33.33, 60), de=(25.21, 54.62),
    sources=[_ci_qm("Trockenestrich 40–60 €/m², Spanne 30–65"),
             _db("trockenestrich", "Trockenestrich fertig 40–60 €/m², nur verlegen 20–40, "
                 "Platten 25 mm liefern und verlegen 17–30")],
    note_keys=["trockenestrich_untergrund"],
    guided_form=[
        _menge("te_flaeche", "Bodenfläche", "m2", 27.5),
        _pick("te_aufbau", "Elemente", [
            ("einfach", "Trockenestrich-Elemente"),
            ("daemmung", "Elemente mit Dämmung (Trittschall)")], "einfach",
            material_uplift={"daemmung": (0.35, 0.60)},
            material_uplift_ops={"daemmung": ["platten"]}),
        _pick("te_schuettung", "Ausgleichsschüttung", [
            ("keine", "Nicht nötig, der Boden ist eben"), ("bis3", "Bis 3 cm"),
            ("bis6", "3 bis 6 cm"), ("ueber6", "6 bis 10 cm")], "keine",
            adds={k: ["schuettung"] for k in ("bis3", "bis6", "ueber6")},
            uplift={"bis6": (0.40, 0.70), "ueber6": (0.90, 1.30)},
            uplift_ops={k: ["schuettung"] for k in ("bis6", "ueber6")},
            material_uplift={"bis6": (0.90, 1.10), "ueber6": (1.90, 2.20)},
            material_uplift_ops={k: ["schuettung"] for k in ("bis6", "ueber6")}),
        _pick("te_untergrund", "Untergrund", [
            ("beton", "Betondecke"), ("holz", "Holzbalkendecke")], "beton",
            adds={"holz": ["rieselschutz"]}),
        _yes("te_fbh", "Fußbodenheizung geplant", note_if={"True": "trockenestrich_fbh"}),
        _yes("te_altbelag", "Alten Bodenbelag entfernen", "altbelag",
             note_if={"True": "asbest_altbau"}),
    ],
    operations=[
        Op("altbelag", "Alten Bodenbelag entfernen und entsorgen", "m2", (0.08, 0.15),
           debris_kg_per_unit=(4, 9), debris_type="baumischabfall"),
        Op("rieselschutz", "Rieselschutz verlegen", "m2", (0.02, 0.04),
           material_per_unit=(0.8, 1.8)),
        Op("schuettung", "Ausgleichsschüttung einbringen und abziehen", "m2", (0.08, 0.15),
           material_per_unit=(4, 7)),
        Op("randstreifen", "Randdämmstreifen setzen", "m2", (0.03, 0.05),
           material_per_unit=(0.4, 1.0)),
        Op("platten", "Trockenestrich-Elemente verlegen, verkleben, verschrauben", "m2",
           (0.18, 0.30), material_per_unit=(14, 22), waste_factor=0.07),
        Op("fugen", "Fugen und Schraubenköpfe spachteln", "m2", (0.03, 0.05),
           material_per_unit=(0.4, 0.8)),
    ],
)

# The default boxing-in has no page. Bad-Vorwand: clean-invoice 400-800 €
# gross for 4-8 m²; 6 m² here: 4.9 h x 50 + 150 + set-up 75 = about 470 €.
_RK_LEISTE = ["rk_rahmen", "rk_platten", "rk_spachteln"]
_RK_WAND = ["vw_rahmen", "vw_platten", "vw_spachteln"]
ROHRKASTEN = _job(
    "trockenbau", "rohrverkleidung", "Rohre, Schacht oder Vorwand verkleiden", "Stk",
    band_by_answer={"rk_art": {"bad_vorwand": {"AT": None, "DE": (336.13, 672.27)}}},
    sources=[_ci_qm("Badezimmer-Vorwand 4–8 m² 400–800 €, Revisionsklappe 30–80 €"),
             _ci("lexikon/installationswand", "Vorwand ohne WC-Element 60–100 €/m², "
                 "Revisionsöffnung 30–60 €", "m²", "2026-02-11", "unknown")],
    note_keys=["anstrich_extra"],
    guided_form=[
        _pick("rk_art", "Was wird verkleidet?", [
            ("rohrkasten", "Rohre in der Ecke (Rohrkasten)"),
            ("schacht", "Installationsschacht, raumhoch"),
            ("wc_vorwand", "WC-Vorwand, halbhoch"),
            ("bad_vorwand", "Vorwand im Bad, ganze Wand")], "rohrkasten",
            uplift={"schacht": (0.35, 0.60)}, uplift_ops={"schacht": _RK_LEISTE},
            material_uplift={"schacht": (0.60, 1.00)},
            material_uplift_ops={"schacht": _RK_LEISTE},
            drops={"wc_vorwand": _RK_LEISTE, "bad_vorwand": _RK_LEISTE},
            adds={"wc_vorwand": ["wc_kasten"], "bad_vorwand": _RK_WAND},
            note_if={"wc_vorwand": "wc_element_extra"}),
        _num("rk_laenge", "Länge der Verkleidung", "lfm", 2.5,
             ignored_if={"rk_art": ["wc_vorwand", "bad_vorwand"]}),
        _num("rk_flaeche", "Fläche der Vorwand", "m2", 6,
             ignored_if={"rk_art": ["rohrkasten", "schacht", "wc_vorwand"]}),
        _pick("rk_seiten", "Sichtbare Seiten", [
            ("zwei", "Zwei, in der Ecke"), ("eine", "Eine, in einer Nische"),
            ("drei", "Drei, frei an der Wand")], "zwei",
            ignored_if={"rk_art": ["wc_vorwand", "bad_vorwand"]},
            uplift={"eine": (-0.35, -0.20), "drei": (0.20, 0.35)},
            uplift_ops={k: _RK_LEISTE for k in ("eine", "drei")},
            material_uplift={"eine": (-0.40, -0.25), "drei": (0.25, 0.40)},
            material_uplift_ops={k: _RK_LEISTE for k in ("eine", "drei")}),
        _pick("rk_platte", "Plattenart", [
            ("gk", "Gipskarton"), ("feuchtraum", "Gipskarton imprägniert (Feuchtraum)")],
            "gk", material_uplift={"feuchtraum": (0.40, 0.70)},
            material_uplift_ops={"feuchtraum": ["rk_platten", "vw_platten", "wc_kasten"]}),
        _num("rk_revision", "Revisionsklappen", "Stk", 0),
        _yes("rk_brandschutz", "Brandschutz gefordert", "rk_brand",
             ignored_if={"rk_art": ["wc_vorwand", "bad_vorwand"]},
             note_if={"True": "brandschutz_nachweis"}),
        _yes("rk_daemmung", "Rohre gegen Geräusche dämmen", "rk_daemmen",
             ignored_if={"rk_art": ["wc_vorwand", "bad_vorwand"]}),
    ],
    operations=[
        Op("rk_rahmen", "Unterkonstruktion aus Metallprofilen", "lfm", (0.20, 0.35),
           material_per_unit=(4, 8), qty_from="rk_laenge"),
        Op("rk_daemmen", "Mineralwolle um die Rohre legen", "lfm", (0.06, 0.12),
           material_per_unit=(4, 9), qty_from="rk_laenge"),
        Op("rk_platten", "Gipskartonplatten zuschneiden und beplanken", "lfm", (0.25, 0.45),
           material_per_unit=(4, 8), qty_from="rk_laenge"),
        Op("rk_brand", "Zweite Lage aus Feuerschutzplatten", "lfm", (0.20, 0.35),
           material_per_unit=(7, 13), qty_from="rk_laenge"),
        Op("rk_spachteln", "Kanten schützen, Fugen spachteln, schleifen", "lfm", (0.15, 0.25),
           material_per_unit=(1.5, 3), qty_from="rk_laenge"),
        Op("wc_kasten", "WC-Vorwand mit Ablage bauen, beplanken, spachteln", "Stk", (3.0, 5.0),
           material_per_unit=(60, 110)),
        Op("vw_rahmen", "Unterkonstruktion der Vorwand", "m2", (0.25, 0.40),
           material_per_unit=(6, 11), qty_from="rk_flaeche"),
        Op("vw_platten", "Vorwand doppelt beplanken", "m2", (0.25, 0.40),
           material_per_unit=(9, 15), qty_from="rk_flaeche"),
        Op("vw_spachteln", "Fugen spachteln und schleifen", "m2", (0.12, 0.20),
           material_per_unit=(1, 2), qty_from="rk_flaeche"),
        Op("revision", "Revisionsklappe einbauen", "Stk", (0.40, 0.70),
           material_per_unit=(15, 35), qty_from="rk_revision"),
    ],
)

# No page prices small drywall repairs; every figure is an estimate.
REPARATUR = _job(
    "trockenbau", "reparatur", "Gipskarton reparieren", "Stk", setup_hours=(0.5, 1.0),
    note_keys=["anstrich_extra"],
    sources=[_ci_qm("Gipskartonplatten 3–5, Feuchtraum 6–9 €/m² Material")],
    guided_form=[
        _pick("gr_art", "Schaden", [
            ("klein", "Kleines Loch, bis etwa 10 cm"),
            ("gross", "Größeres Loch, Platte wird ausgeschnitten"),
            ("wasser", "Platten nach Wasserschaden tauschen")], "klein",
            drops={"gross": ["loch_klein"], "wasser": ["loch_klein"]},
            adds={"gross": ["loch_gross"], "wasser": ["nass_ab", "platte_neu", "nass_spachteln"]},
            note_if={"wasser": "trocknung_vorher"}),
        _num("gr_anzahl", "Anzahl der Stellen", "Stk", 1, ignored_if={"gr_art": ["wasser"]}),
        _num("gr_flaeche", "Nasse Fläche", "m2", 4, ignored_if={"gr_art": ["klein", "gross"]}),
        _pick("gr_bauteil", "Wo?", [("wand", "Wand"), ("decke", "Decke oder Dachschräge")],
              "wand", uplift={"decke": (0.20, 0.35)},
              uplift_ops={"decke": ["loch_klein", "loch_gross", "nass_ab", "platte_neu",
                                    "nass_spachteln"]}),
        _yes("gr_daemmung_nass", "Nasse Dämmung dahinter tauschen", "daemmung_neu",
             ignored_if={"gr_art": ["klein", "gross"]}),
    ],
    operations=[
        Op("loch_klein", "Loch schließen und spachteln", "Stk", (0.30, 0.60),
           material_per_unit=(2, 5), qty_from="gr_anzahl"),
        Op("loch_gross", "Platte ausschneiden, Flicken einsetzen und spachteln", "Stk",
           (0.80, 1.40), material_per_unit=(8, 18), qty_from="gr_anzahl"),
        Op("nass_ab", "Nasse Platten entfernen und entsorgen", "m2", (0.15, 0.25),
           debris_kg_per_unit=(12, 22), debris_type="baumischabfall", qty_from="gr_flaeche"),
        Op("daemmung_neu", "Nasse Dämmung tauschen", "m2", (0.08, 0.14),
           material_per_unit=(5, 12), debris_kg_per_unit=(3, 8), debris_type="baumischabfall",
           qty_from="gr_flaeche"),
        Op("platte_neu", "Neue Platten einpassen und verschrauben", "m2", (0.30, 0.50),
           material_per_unit=(5, 9), qty_from="gr_flaeche"),
        Op("nass_spachteln", "Fugen spachteln", "m2", (0.15, 0.25),
           material_per_unit=(1, 2), qty_from="gr_flaeche"),
        Op("zweiter_termin", "Zweiter Termin: nachspachteln und schleifen", "psch", (0.7, 1.2),
           qty_from="once"),
    ],
)

# meister-job 75-130 € net. 1.13 h x 50 + 49 = about 106 €/m².
_BW = ["beplankung"]
BRANDSCHUTZWAND = _job(
    "trockenbau", "brandschutzwand", "Brandschutzwand aus Gipskarton", "m2",
    typical_size=(10, 30), de=(75, 130),
    band_by_answer={"bw_klasse": {"f30": {"AT": None, "DE": None}}},
    sources=[_mj("was-kosten-staenderwand-errichten/", "Brandschutzwand 75–130 €/m²", "m²", "net"),
             _ci("trockenbau/kosten-und-kalkulation-trockenbau", "Brandschutzwand F90 90–160 €/m²",
                 "m²", "2026-02-11", "unknown"),
             _ci_qm("Feuerschutzplatte 7–12 €/m² Material")],
    note_keys=["brandschutz_nachweis", "anstrich_extra"],
    guided_form=[
        _menge("bw_flaeche", "Wandfläche", "m2", 20),
        _pick("bw_klasse", "Feuerwiderstand", [("f90", "EI 90 / F 90"), ("f30", "EI 30 / F 30")],
              "f90", uplift={"f30": (-0.45, -0.35)}, uplift_ops={"f30": _BW},
              material_uplift={"f30": (-0.55, -0.45)}, material_uplift_ops={"f30": _BW}),
        _pick("bw_hoehe", "Raumhöhe", [("bis3", "Bis 3 m"), ("bis4", "3 bis 4 m")], "bis3",
              uplift={"bis4": (0.15, 0.30)},
              uplift_ops={"bis4": ["staenderwerk", "beplankung", "spachteln"]}),
        _num("bw_tueren", "Öffnungen für Brandschutztüren", "Stk", 0),
        _num("bw_durchfuehrung", "Durchführungen von Kabeln oder Rohren", "Stk", 0),
    ],
    operations=[
        Op("staenderwerk", "Ständerwerk aus Metallprofilen", "m2", (0.20, 0.30),
           material_per_unit=(6, 9)),
        Op("daemmung", "Mineralwolle für Brandschutz einlegen", "m2", (0.06, 0.10),
           material_per_unit=(5, 12)),
        Op("beplankung", "Feuerschutzplatten beidseitig in zwei Lagen montieren", "m2",
           (0.50, 0.70), material_per_unit=(24, 38), waste_factor=0.05),
        Op("spachteln", "Fugen und Anschlüsse spachteln", "m2", (0.16, 0.24),
           material_per_unit=(2, 3)),
        Op("tueroeffnung", "Verstärkte Türöffnung ausbilden", "Stk", (0.8, 1.4),
           material_per_unit=(20, 40), qty_from="bw_tueren"),
        Op("schott", "Durchführung brandschutzgerecht verschließen", "Stk", (0.3, 0.6),
           material_per_unit=(10, 25), qty_from="bw_durchfuehrung"),
    ],
)

# daibau: Mineralfaserdecke 40-70, Akustikdecke 70-110 €/m².
RASTERDECKE = _job(
    "trockenbau", "rasterdecke", "Rasterdecke oder Akustikdecke montieren", "m2",
    typical_size=(15, 60), at=(33.33, 70),
    band_by_answer={"rd_art": {"akustik": {"AT": (58.33, 110), "DE": None}}},
    sources=[_db("trockenbau", "Mineralfaserdecke 40–70, Akustikdecke 70–110 €/m²",
                 as_of="2026-06-18")],
    note_keys=["decke_ueber_raster"],
    guided_form=[
        _menge("rd_flaeche", "Deckenfläche", "m2", 37.5),
        _pick("rd_art", "Decke", [("mineral", "Rasterdecke mit Mineralfaserplatten"),
                                  ("akustik", "Akustikdecke aus gelochtem Gipskarton")],
              "mineral", drops={"akustik": ["einlegen"]}, adds={"akustik": ["lochplatten"]}),
        _pick("rd_hoehe", "Raumhöhe", [("bis3", "Bis 3 m"), ("bis4", "3 bis 4 m"),
                                       ("ueber4", "4 bis 5 m")], "bis3",
              uplift={"bis4": (0.15, 0.30), "ueber4": (0.35, 0.60)},
              uplift_ops={k: ["raster", "einlegen", "lochplatten"] for k in ("bis4", "ueber4")}),
        _num("rd_leuchten", "Ausschnitte für Leuchten oder Lüftung", "Stk", 0),
        _yes("rd_daemmung", "Dämmung auf die Decke legen", "auflage"),
    ],
    operations=[
        Op("raster", "Abhänger und Tragprofile montieren", "m2", (0.22, 0.35),
           material_per_unit=(8, 13)),
        Op("rand", "Randwinkel setzen", "m2", (0.04, 0.07), material_per_unit=(0.8, 1.6)),
        Op("auflage", "Mineralwolle auflegen", "m2", (0.05, 0.09), material_per_unit=(5, 10)),
        Op("einlegen", "Mineralfaserplatten einlegen", "m2", (0.10, 0.18),
           material_per_unit=(9, 17), waste_factor=0.05),
        Op("lochplatten", "Gelochte Gipskartonplatten montieren und spachteln", "m2",
           (0.35, 0.55), material_per_unit=(16, 28), waste_factor=0.05),
        Op("ausschnitt", "Ausschnitt für Leuchte oder Lüftung", "Stk", (0.20, 0.35),
           qty_from="rd_leuchten"),
    ],
)


def _regie(trade, label, pfx, material, **kw):
    return _job(
        trade, "regie", label, "h", setup_hours=(0.3, 0.6), typical_size=(2, 8),
        guided_form=[
            _menge(pfx + "_stunden", "Geschätzte Arbeitszeit", "h", 5),
            _pick(pfx + "_personen", "Wer arbeitet?", [
                ("einer", "Ein Facharbeiter"), ("mit_helfer", "Facharbeiter mit Helfer")],
                "einer", adds={"mit_helfer": ["helfer"]}),
            _pick(pfx + "_material", "Material", [
                ("betrieb", "Bringt der Betrieb mit, nach Verbrauch"),
                ("kunde", "Stellt der Auftraggeber")], "betrieb", affects="note",
                note_if={"betrieb": "regie_material_bau", "kunde": "material_beigestellt_bau"}),
        ],
        operations=[Op("arbeit", "Facharbeiter, Arbeitszeit", "h", (1.0, 1.0)),
                    # As on maler.regie.
                    Op("helfer", "Helfer, Arbeitszeit", "h", (0.83, 0.83))],
        note_keys=["regie_abrechnung"] + material, **kw)


TB_REGIE = _regie(
    "trockenbau", "Trockenbauarbeiten nach Stunden (Regie)", "tr", [], at=(37.5, 85), de=(40, 60),
    sources=[_db("trockenbau", "Stundensatz Trockenbau 45–85 €/h", "h", "2026-06-18"),
             _ci("trockenbau/kosten-und-kalkulation-trockenbau", "Stundensatz 40–60 € netto", "h",
                 "2026-02-11", "net")])

# ══ Maurer ════════════════════════════════════════════════════════════════

MA_REGIE = _regie(
    "maurer", "Maurerarbeiten nach Stunden (Regie)", "mr", ["bauschutt_regie"], de=(42, 91),
    sources=[_ci_maurer("Verrechnungssatz 69–91 €/h netto", "h", "net"),
             _mj("was-kosten-wanddurchbruch/", "Maurer 42–65 €/h, Rechenbeispiel 55 € netto", "h",
                 "net")])

# meister-job 600-1,500 € gross, the example 650 (450-1,000) with about 5 h.
ZUMAUERN = _job(
    "maurer", "oeffnung_zumauern", "Tür oder Fenster zumauern", "Stk", setup_hours=(0.8, 1.4),
    de=(378.15, 1260.50),
    band_by_answer={"oz_art": {"breit": {"AT": None, "DE": None}}},
    sources=[_mj("was-kosten-tuer-zumauern/", "gesamt 600–1.500 €, Beispiel 650 € (450–1.000) "
                 "bei etwa 5 h; Zarge und Schutt 70–180 €", "Stk", "gross")],
    note_keys=["putz_trocknet", "anstrich_extra"],
    guided_form=[
        _pick("oz_art", "Öffnung", [
            ("tuer", "Tür, etwa 1 x 2,2 m"), ("fenster", "Fenster, etwa 1,2 x 1,3 m"),
            ("breit", "Breiter Durchgang, etwa 2 x 2,2 m")], "tuer",
            uplift={"fenster": (-0.25, -0.10), "breit": (0.60, 0.90)},
            uplift_ops={k: ["mauern", "putz", "putz_eine"] for k in ("fenster", "breit")},
            material_uplift={"fenster": (-0.35, -0.20), "breit": (0.85, 1.05)},
            material_uplift_ops={k: ["mauern", "putz", "putz_eine"]
                                 for k in ("fenster", "breit")}),
        _pick("oz_dicke", "Wandstärke", [
            ("d12", "Bis 12 cm"), ("d25", "15 bis 25 cm"), ("d40", "30 bis 40 cm")], "d12",
            uplift={"d25": (0.25, 0.45), "d40": (0.60, 0.90)},
            uplift_ops={k: ["anschluss", "mauern"] for k in ("d25", "d40")},
            material_uplift={"d25": (0.70, 1.10), "d40": (1.80, 2.40)},
            material_uplift_ops={k: ["mauern"] for k in ("d25", "d40")}),
        _pick("oz_lage", "Lage der Wand", [
            ("innen", "Innenwand"), ("aussen", "Außenwand")], "innen", affects="note",
            note_if={"aussen": "aussenwand_daemmung"}),
        _yes("oz_zarge", "Alte Zarge oder altes Fenster ausbauen und entsorgen", "zarge"),
        _pick("oz_putz", "Verputzen", [
            ("beide", "Beide Seiten"), ("eine", "Eine Seite"), ("keine", "Gar nicht")], "beide",
            drops={"eine": ["putz"], "keine": ["putz", "zweiter_termin"]},
            adds={"eine": ["putz_eine"]}),
    ],
    operations=[
        Op("zarge", "Zarge oder Fenster ausbauen und entsorgen", "Stk", (0.8, 1.4),
           material_per_unit=(20, 50)),
        Op("anschluss", "Anschluss vorbereiten, Maueranker setzen", "Stk", (0.7, 1.2),
           material_per_unit=(8, 15)),
        Op("mauern", "Öffnung ausmauern", "Stk", (1.5, 2.5), material_per_unit=(45, 80)),
        Op("putz", "Beide Seiten verputzen und glätten", "Stk", (1.5, 2.5),
           material_per_unit=(18, 34)),
        Op("putz_eine", "Eine Seite verputzen und glätten", "Stk", (0.8, 1.3),
           material_per_unit=(9, 17)),
        Op("zweiter_termin", "Zweiter Termin: nacharbeiten und reinigen", "psch", (0.6, 1.0),
           qty_from="once"),
    ],
)

# daibau's Handputz 30-65 and Sanierputz 40-140 €/m² are for whole walls; a
# repair of a few square metres has no page, so no band.
PUTZ_AUSBESSERN = _job(
    "maurer", "putz_ausbessern", "Putz ausbessern, Schlitze schließen", "m2",
    typical_size=(3, 12),
    sources=[_db("putz", "Handputz 30–65, Sanierputz 40–140 €/m² (ganze Wände)",
                 as_of="2026-08-06")],
    note_keys=["putz_trocknet", "anstrich_extra"],
    guided_form=[
        _menge("pa_flaeche", "Fläche zum Ausbessern", "m2", 6),
        _pick("pa_altputz", "Alter Putz", [
            ("lose", "Lose oder hohl, muss runter"), ("weg", "Ist schon ab")], "lose",
            drops={"weg": ["abschlagen"]}),
        _pick("pa_ort", "Wo?", [("innen", "Innen"), ("aussen", "Außen, vom Boden erreichbar")],
              "innen", uplift={"aussen": (0.10, 0.20)}, uplift_ops={"aussen": ["putz"]},
              material_uplift={"aussen": (0.10, 0.25)}, material_uplift_ops={"aussen": ["putz"]}),
        _yes("pa_feucht", "Wand ist feucht oder hat Salzausblühungen", "sanierputz",
             note_if={"True": "feuchte_ursache"}),
        _pick("pa_oberflaeche", "Oberfläche", [
            ("glatt", "Glatt, streichfertig"), ("rau", "Gerieben oder strukturiert")], "glatt",
            uplift={"rau": (-0.20, -0.10)}, uplift_ops={"rau": ["oberflaeche"]}),
        _num("pa_schlitz_lfm", "Schlitze von Leitungen schließen", "lfm", 0),
    ],
    operations=[
        Op("abschlagen", "Losen Putz abschlagen und entsorgen", "m2", (0.15, 0.30),
           debris_kg_per_unit=(30, 36)),
        Op("grundierung", "Untergrund reinigen und grundieren", "m2", (0.05, 0.08),
           material_per_unit=(0.8, 1.5)),
        Op("putz", "Putz von Hand auftragen", "m2", (0.35, 0.60), material_per_unit=(4, 8),
           waste_factor=0.08),
        Op("sanierputz", "Zulage für Sanierputz", "m2", (0.08, 0.15),
           material_per_unit=(8, 16)),
        Op("oberflaeche", "Oberfläche fertigstellen", "m2", (0.12, 0.22),
           material_per_unit=(0.5, 1.2)),
        Op("schlitze", "Schlitz ausfüllen und verputzen", "lfm", (0.10, 0.20),
           material_per_unit=(1.5, 3), qty_from="pa_schlitz_lfm"),
    ],
)

# clean-invoice: Streifenfundament armiert 60-120 €/lfm (80 cm tief). 30 cm
# wide: 0.24 m³ of concrete. daibau asks 180-280 €/lfm in AT, far above
# these lines, so AT shows no range.
_FU = ["aushub", "schalung", "beton"]
STREIFENFUNDAMENT = _job(
    "maurer", "streifenfundament", "Streifenfundament betonieren", "lfm",
    setup_hours=(2.0, 4.0), typical_size=(8, 25), de=(50.42, 120),
    sources=[_ci("wissen/gewerke/gartenmauer-bauen-kosten", "Streifenfundament 80 cm tief 40–80 €/lfm, "
                 "armiert 60–120", "lfm", "2026-12-24", "unknown"),
             _db("fundamente_und_bodenplatten", "Streifenfundament 180–280 €/lfm", "lfm",
                 "2026-07-24")],
    note_keys=["leitungen_erdreich", "bodenplatte_baugrund"],
    guided_form=[
        _menge("fu_laenge", "Länge", "lfm", 16.5),
        _pick("fu_tiefe", "Tiefe", [
            ("t80", "80 cm"), ("t120", "120 cm"), ("plan", "Laut Plan oder Statik")], "t80",
            uplift={"t120": (0.35, 0.50)}, uplift_ops={"t120": _FU},
            material_uplift={"t120": (0.45, 0.50)},
            material_uplift_ops={"t120": ["beton", "schalung"]},
            note_if={"plan": "statik_pflicht"}),
        _pick("fu_breite", "Breite", [("b30", "30 cm"), ("b40", "40 cm"), ("b60", "60 cm")],
              "b30", uplift={"b40": (0.10, 0.20), "b60": (0.30, 0.50)},
              uplift_ops={k: ["aushub", "beton"] for k in ("b40", "b60")},
              material_uplift={"b40": (0.33, 0.33), "b60": (1.0, 1.0)},
              material_uplift_ops={k: ["beton"] for k in ("b40", "b60")}),
        _pick("fu_zugang", "Aushub", [
            ("bagger", "Mit dem Bagger"), ("hand", "Von Hand, kein Platz für den Bagger")],
            "bagger", drops={"hand": ["aushub"]}, adds={"hand": ["aushub_hand"]}),
        _pick("fu_bewehrung", "Bewehrung", [
            ("ja", "Mit Bewehrung"), ("nein", "Ohne Bewehrung")], "ja",
            drops={"nein": ["bewehrung"]}),
    ],
    operations=[
        Op("aushub", "Graben mit Minibagger ausheben, Erde entsorgen", "lfm", (0.20, 0.35),
           material_per_unit=(3, 6), debris_kg_per_unit=(380, 450), debris_type="aushub"),
        Op("aushub_hand", "Graben von Hand ausheben, Erde entsorgen", "lfm", (1.2, 2.0),
           debris_kg_per_unit=(380, 450), debris_type="aushub"),
        Op("schalung", "Ränder schalen", "lfm", (0.08, 0.16), material_per_unit=(1, 3)),
        Op("bewehrung", "Bewehrung einlegen", "lfm", (0.06, 0.12), material_per_unit=(4, 8)),
        Op("beton", "Beton einbringen, verdichten, abziehen", "lfm", (0.15, 0.25),
           material_per_unit=(31, 45)),
    ],
)

# No German page; daibau's 400-600 € is for a 60 x 20 x 20 cm block and
# does not fit these lines, so neither country shows a range.
PUNKTFUNDAMENT = _job(
    "maurer", "punktfundament", "Punktfundamente setzen", "Stk", setup_hours=(1.5, 2.5),
    typical_size=(3, 8), band_basis="per_unit",
    sources=[_db("fundamente_und_bodenplatten", "Punktfundament 60 x 20 x 20 cm 400–600 €", "Stk",
                 "2026-07-24")],
    note_keys=["leitungen_erdreich", "bodenplatte_baugrund"],
    guided_form=[
        _menge("pf_anzahl", "Anzahl der Fundamente", "Stk", 4),
        _pick("pf_groesse", "Größe", [
            ("g40", "40 x 40 cm, 80 cm tief"), ("g60", "60 x 60 cm, 80 cm tief"),
            ("plan", "Laut Plan oder Statik")], "g40",
            uplift={"g60": (0.50, 0.80)}, uplift_ops={"g60": ["aushub", "beton"]},
            material_uplift={"g60": (1.10, 1.30)}, material_uplift_ops={"g60": ["beton"]},
            debris_uplift={"g60": (1.10, 1.30)}, note_if={"plan": "statik_pflicht"}),
        _pick("pf_zugang", "Aushub", [
            ("hand", "Von Hand"), ("bohrer", "Mit Erdbohrer oder Minibagger")], "hand",
            uplift={"bohrer": (-0.50, -0.35)}, uplift_ops={"bohrer": ["aushub"]}),
        _yes("pf_anker", "Pfostenträger einbetonieren", "anker"),
    ],
    operations=[
        Op("aushub", "Loch ausheben, Erde entsorgen", "Stk", (0.6, 1.1),
           debris_kg_per_unit=(200, 240), debris_type="aushub"),
        Op("beton", "Schalen, betonieren und abziehen", "Stk", (0.4, 0.7),
           material_per_unit=(18, 30)),
        Op("anker", "Pfostenträger ausrichten und einbetonieren", "Stk", (0.2, 0.35),
           material_per_unit=(12, 30)),
    ],
)

# clean-invoice: Poroton 70-120, KS 60-100, Porenbeton 55-90 €/m² with
# material and labour. ARH 24 cm 0.68-0.85 h/m². daibau's 150-220 €/m² in AT
# is far above these lines: no range there.
AUSSENWAND = _job(
    "maurer", "aussenwand_mauern", "Tragende Wand oder Außenwand mauern", "m2",
    setup_hours=(2.0, 4.0), typical_size=(20, 60), de=(58.82, 120),
    band_by_answer={"aw_stein": {"ks": {"AT": None, "DE": (50.42, 100)},
                                 "porenbeton": {"AT": None, "DE": (46.22, 90)}}},
    sources=[_ci_maurer("Poroton 70–120, Kalksandstein 60–100, Porenbeton 55–90 €/m²; Sturz und "
                        "Ringbalken +30–60 €/lfm; Material 24 cm Kalksandstein 22–34, Ytong 28–42, "
                        "Poroton 36,5 cm 38–58 €/m²"), _GIMA,
             _db("maurerarbeit", "Mauern mit Ziegeln 150–220 €/m²")],
    note_keys=["statik_pflicht", "aussenwand_umfang"],
    guided_form=[
        _menge("aw_flaeche", "Wandfläche", "m2", 40),
        _pick("aw_stein", "Stein", [("ziegel", "Hochlochziegel"), ("ks", "Kalksandstein"),
                                    ("porenbeton", "Porenbeton")], "ziegel",
              uplift={"porenbeton": (-0.25, -0.15)}, uplift_ops={"porenbeton": ["mauern"]},
              material_uplift={"ks": (-0.25, -0.15), "porenbeton": (-0.10, 0.0)},
              material_uplift_ops={k: ["mauern"] for k in ("ks", "porenbeton")}),
        _pick("aw_dicke", "Wandstärke", [("d24", "24 oder 25 cm"), ("d30", "30 cm"),
                                         ("d36", "36,5 oder 38 cm")], "d24",
              uplift={"d30": (0.05, 0.15), "d36": (0.15, 0.30)},
              uplift_ops={k: ["mauern"] for k in ("d30", "d36")},
              material_uplift={"d30": (0.15, 0.25), "d36": (0.30, 0.45)},
              material_uplift_ops={k: ["mauern"] for k in ("d30", "d36")}),
        _num("aw_sturz", "Stürze über Fenstern und Türen", "lfm", 0),
        _num("aw_ringanker", "Ringanker oder Ringbalken", "lfm", 0),
        _pick("aw_hoehe", "Höhe", [("eg", "Bis 3 m"), ("og", "Obergeschoss")], "eg",
              uplift={"og": (0.10, 0.20)}, uplift_ops={"og": ["mauern"]},
              note_if={"og": "geruest_falls_noetig"}),
    ],
    operations=[
        Op("erste_schicht", "Sperrbahn und erste Schicht im Mörtelbett ausrichten", "m2",
           (0.05, 0.10), material_per_unit=(1, 2)),
        Op("mauern", "Mauerwerk herstellen", "m2", (0.68, 0.85), material_per_unit=(30, 46),
           waste_factor=0.05),
        Op("sturz", "Sturz einbauen", "lfm", (0.35, 0.60), material_per_unit=(14, 30),
           qty_from="aw_sturz"),
        Op("ringanker", "Ringanker schalen, bewehren, betonieren", "lfm", (0.35, 0.60),
           material_per_unit=(12, 26), qty_from="aw_ringanker"),
    ],
)

# clean-invoice per lfm at 1 m height, VAT mostly not stated: Schalsteine
# 100-200 with foundation, Naturstein 200-450.
_GM = ["schalstein", "naturstein"]
GARTENMAUER = _job(
    "maurer", "gartenmauer", "Gartenmauer mauern", "lfm", setup_hours=(2.0, 4.0),
    typical_size=(8, 20), de=(84.03, 200),
    band_by_answer={"gm_hoehe": {"h150": {"AT": None, "DE": None},
                                 "h200": {"AT": None, "DE": None}},
                    "gm_stein": {"naturstein": {"AT": None, "DE": (168.07, 450)}}},
    sources=[_ci("wissen/gewerke/gartenmauer-bauen-kosten", "je lfm bei 1 m Höhe: Schalsteine 100–200 € "
                 "mit Fundament, Naturstein 200–450; Schalstein 27–34 €/m² brutto", "lfm",
                 "2026-12-24", "unknown")],
    note_keys=["leitungen_erdreich", "gartenmauer_bewilligung"],
    guided_form=[
        _menge("gm_laenge", "Länge der Mauer", "lfm", 14),
        _pick("gm_hoehe", "Höhe", [("h100", "Bis 1 m"), ("h150", "1 bis 1,5 m"),
                                   ("h200", "1,5 bis 2 m")], "h100",
              uplift={"h150": (0.45, 0.60), "h200": (0.95, 1.20)},
              uplift_ops={k: _GM for k in ("h150", "h200")},
              material_uplift={"h150": (0.50, 0.50), "h200": (1.0, 1.0)},
              material_uplift_ops={k: _GM for k in ("h150", "h200")},
              note_if={"h200": "statik_pflicht"}),
        _pick("gm_stein", "Material", [("schalstein", "Schalsteine, mit Beton gefüllt"),
                                       ("naturstein", "Naturstein")], "schalstein",
              drops={"naturstein": ["schalstein"]}, adds={"naturstein": ["naturstein"]}),
        _pick("gm_fundament", "Fundament", [("neu", "Neu herstellen"),
                                            ("vorhanden", "Ist vorhanden und tragfähig")], "neu",
              drops={"vorhanden": ["fundament"]}),
        _yes("gm_abdeckung", "Abdeckplatten versetzen", "abdeckung"),
        _num("gm_putz", "Mauer verputzen (Fläche, alle Seiten)", "m2", 0),
    ],
    operations=[
        Op("fundament", "Streifenfundament ausheben und betonieren", "lfm", (0.50, 0.75),
           material_per_unit=(38, 58), debris_kg_per_unit=(380, 450), debris_type="aushub"),
        Op("schalstein", "Schalsteine setzen, bewehren und mit Beton füllen", "lfm",
           (0.50, 0.80), material_per_unit=(44, 62)),
        Op("naturstein", "Natursteinmauer setzen", "lfm", (1.6, 2.8),
           material_per_unit=(75, 145)),
        Op("abdeckung", "Abdeckplatten versetzen", "lfm", (0.12, 0.22),
           material_per_unit=(10, 24)),
        Op("putz", "Mauer verputzen", "m2", (0.35, 0.55), material_per_unit=(4, 8),
           qty_from="gm_putz"),
    ],
)

# meister-job: 150-300 €/lfm; 3 m crack 700 € gross (500-910).
_RS = ["fuge", "anker", "injektion", "schliessen"]
RISS = _job(
    "maurer", "riss_sanieren", "Mauerriss sanieren", "lfm", setup_hours=(1.0, 2.0),
    typical_size=(2, 6), de=(126.05, 252.10),
    band_by_answer={"rs_verfahren": {"schliessen": {"AT": None, "DE": None}}},
    sources=[_mj("was-kosten-mauerrisse-reparieren/", "Spiralanker oder Rissverpressung 150–300 "
                 "€/lfm; 3 m Riss 700 € (500–910)", "lfm", "gross")],
    note_keys=["riss_ursache", "anstrich_extra"],
    guided_form=[
        _menge("rs_laenge", "Länge des Risses", "lfm", 4),
        _pick("rs_verfahren", "Verfahren", [
            ("spiralanker", "Mit Spiralankern und Injektion"),
            ("injektion", "Nur Injektion (Rissverpressung)"),
            ("schliessen", "Nur aufweiten und schließen")], "spiralanker",
            drops={"injektion": ["anker"], "schliessen": ["anker", "injektion"]}),
        _pick("rs_lage", "Wo?", [("innen", "Innen"), ("aussen", "Außen")], "innen",
              uplift={"aussen": (0.10, 0.20)}, uplift_ops={"aussen": _RS}),
        _pick("rs_hoehe", "Arbeitshöhe", [("bis3", "Bis 3 m"), ("ueber3", "Über 3 m")], "bis3",
              affects="note", note_if={"ueber3": "geruest_falls_noetig"}),
    ],
    operations=[
        Op("fuge", "Riss aufweiten und reinigen", "lfm", (0.25, 0.45)),
        Op("anker", "Spiralanker einschlitzen und vermörteln", "lfm", (0.45, 0.75),
           material_per_unit=(22, 42)),
        Op("injektion", "Riss verpressen", "lfm", (0.35, 0.60), material_per_unit=(15, 28)),
        Op("schliessen", "Riss schließen und beiputzen", "lfm", (0.35, 0.55),
           material_per_unit=(4, 8)),
    ],
)

# meister-job: 25-80 €/m², the example 60 € net.
VERFUGEN = _job(
    "maurer", "fassade_verfugen", "Klinker oder Naturstein neu verfugen", "m2",
    setup_hours=(2.0, 3.0), typical_size=(15, 50), de=(21.01, 80),
    sources=[_mj("was-kosten-mauerwerk-sanieren/", "neu verfugen 25–80 €/m², Rechenbeispiel 60 € "
                 "netto", "m²", "unknown")],
    note_keys=["geruest_falls_noetig"],
    guided_form=[
        _menge("vf_flaeche", "Wandfläche", "m2", 32.5),
        _pick("vf_stein", "Mauerwerk", [("klinker", "Klinker oder Ziegel"),
                                        ("naturstein", "Naturstein, unregelmäßige Fugen")],
              "klinker", uplift={"naturstein": (0.20, 0.40)},
              uplift_ops={"naturstein": ["auskratzen", "verfugen"]},
              material_uplift={"naturstein": (0.40, 0.80)},
              material_uplift_ops={"naturstein": ["verfugen"]}),
        _pick("vf_umfang", "Alte Fugen", [
            ("alle", "Alle Fugen auskratzen"), ("lose", "Nur lose Stellen, etwa ein Drittel")],
            "alle", uplift={"lose": (-0.70, -0.60)},
            uplift_ops={"lose": ["auskratzen", "verfugen"]},
            material_uplift={"lose": (-0.70, -0.60)}, material_uplift_ops={"lose": ["verfugen"]}),
    ],
    operations=[
        Op("auskratzen", "Alte Fugen auskratzen, Reste entsorgen", "m2", (0.35, 0.55),
           debris_kg_per_unit=(4, 7)),
        Op("reinigen", "Fugen reinigen und vornässen", "m2", (0.05, 0.10)),
        Op("verfugen", "Neu verfugen", "m2", (0.35, 0.50), material_per_unit=(2, 4)),
    ],
)

# daibau: Betonschneiden 200-500 €/m²; a door of 2 m² is 400-1,000 €.
BETON_SAEGEN = _job(
    "maurer", "beton_saegen", "Öffnung in Beton sägen", "Stk", setup_hours=(1.5, 2.5),
    at=(333.33, 1000),
    band_by_answer={"bs_groesse": {"fenster": {"AT": (166.67, 500), "DE": None},
                                   "breit": {"AT": (833.33, 2500), "DE": None}}},
    sources=[_db("bohren_und_betonschneiden", "Betonschneiden 200–500 €/m²; 10 cm tief 35–45, "
                 "40 cm 120–180 €/lm")],
    note_keys=["beton_saegen_wasser", "abtransport"],
    guided_form=[
        _pick("bs_groesse", "Öffnung", [
            ("tuer", "Tür, etwa 1 x 2 m"), ("fenster", "Fenster, etwa 1 x 1 m"),
            ("breit", "Breit, etwa 2,5 x 2 m")], "tuer",
            uplift={"fenster": (-0.45, -0.35), "breit": (0.60, 0.90)},
            uplift_ops={k: ["saegen", "ausbauen"] for k in ("fenster", "breit")},
            material_uplift={"fenster": (-0.55, -0.45), "breit": (0.70, 1.20)},
            material_uplift_ops={k: ["saegen", "entsorgen"] for k in ("fenster", "breit")}),
        _pick("bs_dicke", "Betonstärke", [
            ("bis20", "Bis 20 cm"), ("bis30", "20 bis 30 cm"), ("bis40", "30 bis 40 cm")],
            "bis20", uplift={"bis30": (0.25, 0.45), "bis40": (0.60, 0.90)},
            uplift_ops={k: ["saegen", "ausbauen"] for k in ("bis30", "bis40")},
            material_uplift={"bis30": (0.40, 0.60), "bis40": (0.90, 1.10)},
            material_uplift_ops={k: ["saegen", "entsorgen"] for k in ("bis30", "bis40")}),
        _pick("bs_tragend", "Ist das Bauteil tragend?", [
            ("nein", "Nein, von einem Statiker bestätigt"), ("ja", "Ja"),
            ("weiss_nicht", "Weiß ich nicht")], "nein",
            adds={"ja": ["abstuetzung", "statiker"]},
            note_if={"nein": "statik_nicht_tragend", "ja": "statik_enthalten",
                     "weiss_nicht": "statik_pflicht"}),
        _yes("bs_laibung", "Kanten glätten und verputzen", "laibung"),
    ],
    operations=[
        replace(STATIKER),
        Op("abstuetzung", "Abstützung stellen", "Stk", (1.5, 3.0)),
        Op("saegen", "Beton mit Wand- oder Fugensäge schneiden", "Stk", (3.0, 5.0),
           material_per_unit=(50, 95)),
        Op("ausbauen", "Betonstücke zerlegen und hinaustragen", "Stk", (2.0, 3.5)),
        # About 1 t at the bauschutt tip, as on maurer.durchbruch.
        Op("entsorgen", "Betonschutt abtransportieren und entsorgen", "Stk", (0.0, 0.0),
           kind="disposal", material_per_unit=(100, 170)),
        Op("laibung", "Kanten glätten und verputzen", "Stk", (1.5, 2.5),
           material_per_unit=(15, 30)),
    ],
)

# ══ Abriss ════════════════════════════════════════════════════════════════

# Per m² Wohnfläche. AT daibau 170-230, DE meister-job's example house of
# 150 m² 20,000-28,000 € (133-187 €/m²); the same page also says 50-100 €/m².
# Rubble: 0.9-1.8 t/m² at the page's 53.55 € gross per tonne of clean rubble
# = 45 € net, so 40-80 €; the catalogue's small-load rate would double it.
HAUS = _job(
    "abriss", "haus", "Einfamilienhaus abbrechen", "m2", setup_hours=(8.0, 16.0),
    typical_size=(100, 180), at=(141.67, 230), de=(112.04, 186.67),
    band_by_answer={
        "ha_keller": {"verfuellen": {"AT": None, "DE": None},
                      "ausbaggern": {"AT": None, "DE": None}},
        "ha_bauart": {"holz": {"AT": None, "DE": None}}},
    sources=[_db("abriss_grosserer", "Haus maschinell abbrechen mit Entsorgung 170–230 €/m²; "
                 "Baustelleneinrichtung 1.000–1.500 €"),
             _mj("was-kostet-abbrucharbeiten/", "Haus mit 150 m² 20.000–28.000 €; sauberer "
                 "Bauschutt 53,55 €/t brutto; Asbestzuschlag 30–50 €/m²", "m²", "unknown"),
             _s("https://www.usp.gv.at/themen/betrieb-und-umwelt/abfallrecht/weitere-informationen-"
               "abfallrecht/abfallverwertung-und-abfallende/pflichten-bei-bau-und-"
               "abbruchtaetigkeiten.html", "über 750 t Abfall: Schad- und Störstofferkundung durch "
                "rückbaukundige Person, ÖNORM B 3151", "t", "2026-11-19", "net", "AT")],
    note_keys=["abbruch_anzeige", "asbest_altbau", "haus_leitungen", "rueckbau_750t",
               "haus_richtwert"],
    guided_form=[
        _menge("ha_flaeche", "Wohnfläche", "m2", 140),
        _pick("ha_bauart", "Bauart", [("massiv", "Gemauert oder Beton"),
                                      ("holz", "Holz- oder Fertighaus")], "massiv",
              uplift={"holz": (-0.25, -0.10)}, uplift_ops={"holz": ["abbruch"]},
              material_uplift={"holz": (-0.40, -0.20)},
              material_uplift_ops={"holz": ["entsorgen"]}),
        _pick("ha_keller", "Keller", [
            ("kein", "Kein Keller"), ("verfuellen", "Bleibt im Boden, wird verfüllt"),
            ("ausbaggern", "Wird mit ausgebaggert")], "kein",
            drops={"verfuellen": ["fundament"], "ausbaggern": ["fundament"]},
            adds={"verfuellen": ["keller_fuellen"], "ausbaggern": ["keller_weg"]}),
        _pick("ha_zufahrt", "Zufahrt", [
            ("bagger", "Platz für großen Bagger und Lkw"), ("eng", "Eng, nur kleine Geräte")],
            "bagger", uplift={"eng": (0.40, 0.80)}, uplift_ops={"eng": ["abbruch", "fundament"]},
            material_uplift={"eng": (0.20, 0.40)}, material_uplift_ops={"eng": ["abbruch"]}),
        _pick("ha_nachbar", "Nachbargebäude", [
            ("frei", "Haus steht frei"), ("angebaut", "An ein anderes Haus angebaut")], "frei",
            uplift={"angebaut": (0.25, 0.50)}, uplift_ops={"angebaut": ["abbruch"]},
            note_if={"angebaut": "nachbar_beweis"}),
        _yes("ha_raeumen", "Haus ist noch eingerichtet, bitte räumen", "raeumen"),
        _pick("ha_dach", "Alte Faserzementplatten", [
            ("keine", "Keine am Haus"), ("asbest", "Vorhanden, Asbest möglich")], "keine",
            adds={"asbest": ["asbest_zuschlag"]}, note_if={"asbest": "asbest_nach_begehung"}),
        _num("ha_asbest", "Fläche der Faserzementplatten", "m2", 120,
             ignored_if={"ha_dach": ["keine"]}),
    ],
    operations=[
        Op("einrichtung", "Baustelle einrichten, absperren, Geräte antransportieren", "psch",
           (0.0, 0.0), kind="material", material_per_unit=(840, 1260), qty_from="once"),
        Op("raeumen", "Einrichtung ausräumen und entsorgen", "m2", (0.25, 0.45),
           material_per_unit=(8, 15)),
        Op("entkernung", "Haus entkernen, Stoffe trennen", "m2", (0.40, 0.70)),
        Op("asbest_zuschlag", "Faserzementplatten emissionsarm abnehmen und verpacken", "m2",
           (0.55, 0.90), debris_kg_per_unit=(15, 15), debris_type="asbestzement",
           qty_from="ha_asbest"),
        Op("abbruch", "Haus mit dem Bagger abbrechen und verladen", "m2", (0.25, 0.45),
           material_per_unit=(14, 26)),
        Op("entsorgen", "Bauschutt abtransportieren und entsorgen", "m2", (0.0, 0.0),
           kind="disposal", material_per_unit=(40, 80)),
        Op("fundament", "Bodenplatte und Fundamente abbrechen", "m2", (0.12, 0.22),
           material_per_unit=(5, 9)),
        Op("keller_fuellen", "Kellerdecke abbrechen, Keller verfüllen und verdichten", "m2",
           (0.20, 0.35), material_per_unit=(18, 32)),
        Op("keller_weg", "Keller ausbaggern, Schutt entsorgen, Grube verfüllen", "m2",
           (0.35, 0.60), material_per_unit=(50, 90)),
        Op("planieren", "Grundstück grob planieren", "m2", (0.04, 0.08),
           material_per_unit=(1, 3)),
    ],
)

# daibau: Demontage abgehängte Decke 17-33 €/m².
DECKE_AB = _job(
    "abriss", "decke", "Decken- oder Wandverkleidung abbrechen", "m2", typical_size=(10, 40),
    at=(14.17, 33),
    band_by_answer={"da_art": {k: {"AT": None, "DE": None} for k in ("holz", "schilf")}},
    sources=[_db("trockenbau", "Demontage abgehängte Decke 17–33 €/m²", as_of="2026-06-18")],
    note_keys=["asbest_altbau", "staub"],
    guided_form=[
        _menge("da_flaeche", "Fläche", "m2", 25),
        _pick("da_art", "Verkleidung", [
            ("gk", "Gipskarton"), ("holz", "Holz oder Paneele"),
            ("schilf", "Schilf mit Putz")], "gk",
            drops={"holz": ["ab_gk"], "schilf": ["ab_gk"]},
            adds={"holz": ["ab_holz"], "schilf": ["ab_schilf"]},
            note_if={"gk": "recyclinggips"}),
        _yes("da_daemmung", "Dämmung dahinter mit entfernen", "ab_daemmung",
             note_if={"True": "alte_mineralwolle"}),
        _pick("da_hoehe", "Raumhöhe", [("bis3", "Bis 3 m"), ("ueber3", "3 bis 5 m")], "bis3",
              uplift={"ueber3": (0.20, 0.40)},
              uplift_ops={"ueber3": ["ab_gk", "ab_holz", "ab_schilf", "ab_daemmung"]}),
    ],
    operations=[
        Op("ab_gk", "Gipskarton samt Unterkonstruktion abbrechen und entsorgen", "m2",
           (0.18, 0.30), debris_kg_per_unit=(12, 22), debris_type="baumischabfall"),
        Op("ab_holz", "Holzverkleidung abbrechen und entsorgen", "m2", (0.15, 0.30),
           debris_kg_per_unit=(8, 15), debris_type="altholz"),
        Op("ab_schilf", "Schilf und Putz abbrechen und entsorgen", "m2", (0.35, 0.60),
           debris_kg_per_unit=(30, 50), debris_type="baumischabfall"),
        Op("ab_daemmung", "Alte Dämmung entfernen und entsorgen", "m2", (0.06, 0.12),
           debris_kg_per_unit=(2, 5), debris_type="baumischabfall"),
    ],
)

# daibau 20-35 €/m²; clean-invoice, Altputz im Keller 10-20 €/m².
PUTZ_AB = _job(
    "abriss", "putz", "Alten Putz abschlagen", "m2", typical_size=(15, 50),
    at=(16.67, 35), de=(8.40, 20),
    band_by_answer={"pu_dicke": {"bis5": {"AT": None, "DE": None}}},
    sources=[_db("abriss_klein", "Putz abschlagen 20–35 €/m²"),
             _ci("wissen/allgemein/keller-abdichten-kosten", "Altputz abschlagen 10–20 €/m²", "m²", "2026-12-31",
                 "unknown")],
    note_keys=["asbest_altbau", "staub"],
    guided_form=[
        _menge("pu_flaeche", "Wandfläche", "m2", 32.5),
        _pick("pu_art", "Putz", [("kalk", "Kalk- oder Gipsputz, löst sich gut"),
                                 ("zement", "Zementputz, sitzt fest")], "kalk",
              uplift={"zement": (0.40, 0.80)}, uplift_ops={"zement": ["abschlagen"]}),
        _pick("pu_dicke", "Putzdicke", [("bis2", "Bis 2 cm"), ("bis5", "2 bis 5 cm")], "bis2",
              uplift={"bis5": (0.20, 0.40)}, uplift_ops={"bis5": ["abschlagen"]},
              debris_uplift={"bis5": (0.70, 1.00)}),
        _pick("pu_ort", "Wo?", [("innen", "Innen"), ("aussen", "Außen")], "innen",
              affects="note", note_if={"aussen": "geruest_falls_noetig"}),
        _yes("pu_fugen", "Fugen auskratzen", "fugen"),
    ],
    operations=[
        Op("abschlagen", "Putz abschlagen und verladen", "m2", (0.20, 0.34),
           debris_kg_per_unit=(30, 36)),
        Op("fugen", "Mauerfugen auskratzen, Wand abbürsten", "m2", (0.10, 0.20)),
    ],
)

# No page prices a whole bathroom strip-out. Tile hours and weights are those
# of fliesen.entfernen_duennbett and _dickbett; the rest is an estimate.
BAD = _job(
    "abriss", "bad", "Bad komplett rückbauen", "Stk", setup_hours=(1.5, 2.5),
    sources=[_db("abriss_grosserer", "Entkernung 40–90 €/m² (ganze Wohnung)")],
    note_keys=["bad_wasser_ab", "asbest_altbau", "staub", "abtransport"],
    guided_form=[
        _num("br_flaeche", "Bodenfläche des Bads", "m2", 6),
        _num("br_wand", "Verflieste Wandfläche", "m2", 20),
        _pick("br_bett", "Fliesen verlegt", [
            ("kleber", "Im Kleber"), ("moertel", "Im dicken Mörtelbett (älteres Haus)")],
            "kleber", adds={"moertel": ["bett_boden", "bett_wand"]}),
        _num("br_objekte", "WC, Waschtisch, Wanne, Dusche", "Stk", 4),
        _num("br_estrich", "Estrich mit entfernen", "m2", 0),
        _yes("br_decke", "Abgehängte Decke mit abbrechen", "decke",
             note_if={"True": "recyclinggips"}),
        _pick("br_tragen", "Weg zum Container", [
            ("kurz", "Erdgeschoss oder Lift"), ("lang", "Obergeschoss ohne Lift")], "kurz",
            uplift={"lang": (0.15, 0.30)},
            uplift_ops={"lang": ["objekte", "boden", "wand", "bett_boden", "bett_wand",
                                 "estrich", "decke"]}),
    ],
    operations=[
        Op("absperren", "Wasser absperren, Anschlüsse verschließen", "psch", (0.6, 1.2),
           material_per_unit=(8, 20), qty_from="once"),
        Op("objekte", "Sanitärobjekt ausbauen und entsorgen", "Stk", (0.50, 0.90),
           debris_kg_per_unit=(20, 40), debris_type="baumischabfall", qty_from="br_objekte"),
        Op("wand", "Wandfliesen abschlagen", "m2", (0.16, 0.27), debris_kg_per_unit=(20, 26),
           qty_from="br_wand"),
        Op("bett_wand", "Mörtelbett an der Wand abstemmen", "m2", (0.18, 0.31),
           debris_kg_per_unit=(25, 49), qty_from="br_wand"),
        Op("boden", "Bodenfliesen abschlagen", "m2", (0.16, 0.27), debris_kg_per_unit=(20, 26),
           qty_from="br_flaeche"),
        Op("bett_boden", "Mörtelbett am Boden abstemmen", "m2", (0.18, 0.31),
           debris_kg_per_unit=(25, 49), qty_from="br_flaeche"),
        Op("estrich", "Estrich stemmen und abtragen", "m2", (0.30, 0.50),
           debris_kg_per_unit=(100, 145), qty_from="br_estrich"),
        Op("decke", "Abgehängte Decke abbrechen", "m2", (0.18, 0.30),
           debris_kg_per_unit=(12, 22), debris_type="baumischabfall", qty_from="br_flaeche"),
        Op("besenrein", "Besenrein übergeben", "psch", (0.5, 1.0), qty_from="once"),
    ],
)

# daibau: Fundament Beton 60-100, Stahlbeton 80-120; meister-job 70-120 €/m².
_BP = ["abbruch", "abbruch_hand"]
BETONPLATTE = _job(
    "abriss", "betonplatte", "Betonplatte, Fundament oder Terrasse abbrechen", "m2",
    setup_hours=(2.0, 4.0), typical_size=(15, 40), at=(50, 100), de=(58.82, 120),
    band_by_answer={
        "fb_bewehrt": {"ja": {"AT": (66.67, 120), "DE": (58.82, 120)}},
        "fb_dicke": {"bis30": {"AT": None, "DE": None}},
        "fb_zugang": {"hand": {"AT": None, "DE": None}}},
    sources=[_db("abriss_grosserer", "Fundament Beton 60–100, Stahlbeton 80–120 €/m²"),
             _mj("was-kostet-abbrucharbeiten/", "Fundament entfernen 70–120 €/m²", "m²",
                 "unknown")],
    note_keys=["leitungen_erdreich", "abtransport"],
    guided_form=[
        _menge("fb_flaeche", "Fläche", "m2", 27.5),
        _pick("fb_dicke", "Dicke", [("bis15", "Bis 15 cm"), ("bis20", "15 bis 20 cm"),
                                    ("bis30", "20 bis 30 cm")], "bis15",
              uplift={"bis20": (0.15, 0.30), "bis30": (0.50, 0.80)},
              uplift_ops={k: _BP for k in ("bis20", "bis30")},
              debris_uplift={"bis20": (0.33, 0.33), "bis30": (0.80, 1.00)}),
        _pick("fb_bewehrt", "Bewehrung", [("nein", "Ohne Stahl"),
                                          ("ja", "Mit Stahl (Stahlbeton)")], "nein",
              uplift={"ja": (0.30, 0.50)}, uplift_ops={"ja": _BP}),
        _pick("fb_zugang", "Zugang", [("bagger", "Mit dem Bagger erreichbar"),
                                      ("hand", "Nur von Hand")], "bagger",
              drops={"hand": ["abbruch"]}, adds={"hand": ["abbruch_hand"]}),
        _yes("fb_verfuellen", "Fläche auffüllen und planieren", "verfuellen"),
    ],
    operations=[
        # 15 cm x 2.4 t/m³ = 360 kg/m².
        Op("abbruch", "Beton mit dem Bagger abbrechen und verladen", "m2", (0.30, 0.60),
           material_per_unit=(9, 17), debris_kg_per_unit=(330, 380)),
        Op("abbruch_hand", "Beton von Hand abbrechen und hinaustragen", "m2", (1.0, 1.5),
           material_per_unit=(2, 5), debris_kg_per_unit=(330, 380)),
        Op("verfuellen", "Fläche auffüllen, verdichten, planieren", "m2", (0.10, 0.18),
           material_per_unit=(6, 12)),
    ],
)

# daibau: Gartenmauer abbrechen 25-50 €/m².
GARTENMAUER_AB = _job(
    "abriss", "gartenmauer", "Gartenmauer abbrechen", "m2", setup_hours=(1.5, 2.5),
    typical_size=(8, 30), at=(20.83, 50),
    band_by_answer={"gw_dicke": {"bis40": {"AT": None, "DE": None}},
                    "gw_zugang": {"hand": {"AT": None, "DE": None}}},
    sources=[_db("abriss_grosserer", "Gartenmauer abbrechen 25–50 €/m²")],
    note_keys=["leitungen_erdreich", "abtransport"],
    guided_form=[
        _menge("gw_flaeche", "Fläche der Mauer (Länge x Höhe)", "m2", 19),
        _pick("gw_dicke", "Mauerstärke", [("bis20", "Bis 20 cm"), ("bis40", "20 bis 40 cm")],
              "bis20", uplift={"bis40": (0.40, 0.70)},
              uplift_ops={"bis40": ["abbruch", "abbruch_hand"]},
              debris_uplift={"bis40": (0.70, 1.00)}),
        _pick("gw_zugang", "Zugang", [("bagger", "Mit dem Bagger erreichbar"),
                                      ("hand", "Nur von Hand")], "bagger",
              drops={"hand": ["abbruch"]}, adds={"hand": ["abbruch_hand"]}),
        _num("gw_fundament", "Fundament mit entfernen", "lfm", 0),
    ],
    operations=[
        Op("abbruch", "Mauer mit dem Bagger abbrechen und verladen", "m2", (0.15, 0.28),
           material_per_unit=(3, 6), debris_kg_per_unit=(220, 320)),
        Op("abbruch_hand", "Mauer von Hand abbrechen und hinaustragen", "m2", (0.55, 0.95),
           debris_kg_per_unit=(220, 320)),
        Op("fundament", "Fundament ausgraben, abbrechen und entsorgen", "lfm", (0.45, 0.75),
           material_per_unit=(4, 8), debris_kg_per_unit=(400, 550), qty_from="gw_fundament"),
    ],
)

# The lines and sources of the roofers' Altdeckung (dach_gold.ASBEST_OPS).
# meister-job's +30-50 €/m² is a surcharge on a demolition, not this job.
FASERZEMENT = _job(
    "abriss", "faserzement", "Faserzementplatten (Asbest) abbauen", "m2",
    setup_hours=(2.0, 3.0), typical_size=(20, 80),
    sources=[_mj("was-kostet-abbrucharbeiten/", "Asbestzuschlag 30–50 €/m²", "m²", "unknown")],
    note_keys=["asbest_nach_begehung", "geruest_falls_noetig"],
    guided_form=[
        _menge("fz_flaeche", "Fläche der Platten", "m2", 50),
        _pick("fz_ort", "Wo sind die Platten?", [
            ("dach", "Auf dem Dach"), ("fassade", "An der Fassade")], "dach",
            uplift={"fassade": (0.15, 0.35)}, uplift_ops={"fassade": ["asbest_rueckbau"]}),
        _pick("fz_zustand", "Zustand", [
            ("fest", "Fest und trocken"), ("bruechig", "Gebrochen oder stark verwittert")],
            "fest", uplift={"bruechig": (0.25, 0.50)},
            uplift_ops={"bruechig": ["asbest_rueckbau"]}),
        _yes("fz_plane", "Dach danach mit Plane sichern", "plane",
             ignored_if={"fz_ort": ["fassade"]}),
    ],
    operations=[
        *[replace(o, optional=False,
                  label_de=o.label_de.replace("Asbestzement-Altdeckung", "Faserzementplatten"))
          for o in ASBEST_OPS],
        Op("plane", "Dachfläche mit Plane sichern", "m2", (0.06, 0.12),
           material_per_unit=(1.5, 3)),
    ],
)

JOBS = [TROCKENESTRICH, ROHRKASTEN, REPARATUR, BRANDSCHUTZWAND, RASTERDECKE, TB_REGIE,
        MA_REGIE, ZUMAUERN, PUTZ_AUSBESSERN, STREIFENFUNDAMENT, PUNKTFUNDAMENT, AUSSENWAND,
        GARTENMAUER, RISS, VERFUGEN, BETON_SAEGEN,
        HAUS, DECKE_AB, PUTZ_AB, BAD, BETONPLATTE, GARTENMAUER_AB, FASERZEMENT]

# A line that an answer adds is off until it is asked for.
for _j in JOBS:
    _added = {k for q in _j.guided_form for v in q.adds.values() for k in v}
    _j.operations = [replace(o, optional=o.optional or o.key in _added) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

SITE_VISIT = {"abriss.haus", "abriss.faserzement", "maurer.riss_sanieren", "maurer.beton_saegen",
              "maurer.aussenwand_mauern"}

# (condition, access) per job. None of them had a hidden condition uplift.
AXES = {j.key: ("none", "gebaeude") for j in JOBS}
AXES.update({k: ("none", "grundstueck") for k in (
    "maurer.streifenfundament", "maurer.punktfundament", "maurer.aussenwand_mauern",
    "maurer.gartenmauer")})
# The form asks about the way in, or there is none.
AXES.update({k: ("none", "none") for k in (
    "abriss.haus", "abriss.bad", "abriss.betonplatte", "abriss.gartenmauer",
    "abriss.faserzement", "maurer.fassade_verfugen")})


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_bau question keys priced by pricing.PRICING: {clash}"

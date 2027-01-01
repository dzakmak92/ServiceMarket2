"""Sanitär audit (1 January 2027): seventeen jobs the trade was missing.

The plumber's hour, pressure reducer and house water station, the frost-proof
outside tap, the gas check with its report, cleaning a drain below the house,
a surface-mounted cistern, connecting a washing machine; then the first fix
of a room, moving a connection, a soil stack, technical drying, the gas water
heater, the gas cooker, a water meter, the shower toilet, wall panels and the
filter service. What was wrong in the jobs that existed is fixed where it
stood (trades.py, sanitaer_deep.py, sanitaer_gold_a.py, sanitaer_gold_b.py,
extra_forms.py, economics.py, export.py).

**Bands.** Only where a page prices the job in that country. Every page was
opened on 1 January 2027; the figure is what the page states, gross figures
of Austrian firms are divided by 1.2. Where a country has no page the band
stays None, the confidence is "low" and the country is in
`offer_without_band`: the card then shows no market range.

**Hours.** No page states working times. Every hour range is an estimate of
this audit, fitted to the band where there is one. Material without a page is
marked "est.". Both are corrected by the business's own accepted quotes.

**Keys.** Question keys are prefixed per job and priced inline; alljobs.py
asserts that no key here is priced in `pricing.PRICING`.
"""
from schema import JobType as J, Operation as Op, Question as Q
from sanitaer_gold_b import S as _s

G, SEG = "Sanitär", "Sanitär- / Klempner"

_DB = "https://www.daibau.at/baukostenrechner/"
_CI = "https://www.clean-invoice.com/wissen/"
AK = _s("https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
        "preiseundprodukte/Handwerkerkosten_2026.pdf",
        "Installateur Monteur 93,60–173,69 €/h (Ø 123,56), Monteur mit Helfer 150–219 €/h "
        "(Ø 181,15), 20 Firmen in Wien", "h", "2026-08", "gross", "AT")
WKO = _s("https://www.wko.at/wirinstallateure/stundensaetze-regieleistungen",
         "Regiesätze ab 1.1.2026: Monteur 70,66, Hilfsmonteur 60,96, Spezialmonteur 91,28 €/h",
         "h", "2026-01-29", "net", "AT")
LISTANDO = "https://www.listando.com/de-de/klempner/wasseranschluss-kosten"


def _li(figure, unit):
    return _s(LISTANDO, figure, unit, "2026-08-11", "unknown", "DE")


def _kl(figure, unit="Stk"):
    return _s(_DB + "klempner", figure, unit, "2026-03-26", "unknown", "AT")


ONSE = "https://onse-installateur.at/preise"
SA = "https://www.sa-stadtinstallation.at/leistungen/verstopfung-wien"


def _onse(figure):
    return _s(ONSE, figure, "Stk", "2027-01", "gross", "AT")


def _pick(key, label, options, default, **kw):
    return Q(key, label, "choice", options=options, default=default,
             affects=kw.pop("affects", "variant"), **kw)


def _yes(key, label, *ops, **kw):
    """A yes/no that is off by default and adds its lines."""
    return Q(key, label, "bool", affects="variant", default=False,
             adds={"True": list(ops)}, **kw)


def _num(key, label, unit, default, **kw):
    return Q(key, label, "number", unit=unit, affects="variant", default=default, **kw)


def _menge(key, label, unit, default):
    return Q(key, label, "number", unit=unit, affects="qty", default=default)


def _liefert(key, label, *ops):
    return _pick(key, label, [("installateur", "Installateur liefert"),
                              ("kunde", "Kunde stellt bei")], "installateur",
                 drops={"kunde": list(ops)}, note_if={"kunde": "produkt_bauseits"})


def _zeit():
    # The Notdienst factor reads this key; it carries no uplift of its own.
    return _pick("zeit", "Einsatzzeit",
                 [("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend oder Samstag"),
                  ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")], "regulaer")


def _mat(key, label, unit, rng, **kw):
    return Op(key, label, unit, (0.0, 0.0), kind=kw.pop("kind", "material"),
              material_per_unit=rng, **kw)


def _job(key, label, unit, **kw):
    kw.setdefault("messy", False)
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if unit == "Stk":
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    offer = kw.pop("offer", ("AT", "DE"))
    return J(key=f"sanitaer.{key}", trade="sanitaer", group=G, segment=SEG, label_de=label,
             unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de))
                                 if b is None and c in offer], **kw)


# ── The plumber's hour ───────────────────────────────────────────────────
# One hour ordered is one hour billed. AT net: AK Wien's Monteur 93.60-173.69
# gross / 1.2 = 78-145, with helper 150-219 / 1.2 = 125-183. The helper: WKO
# 60.96, AK's average pair less its average Monteur (181.15 - 123.56) / 1.2 =
# 48; that is 0.47-0.60 h of the Monteur's own rate. Spezialmonteur: WKO 91.28 against 70.66 (+29 %), two Viennese firms +9
# and +20 %. DE 70-130: listando (VAT not stated).
REGIE = _job(
    "regie", "Installateur nach Stunden (Regie)", "h",
    setup_hours=(0.3, 0.5), typical_size=(1, 3), at=(78, 145), de=(70, 130),
    confidence="medium", emergency_capable=True,
    sources=[AK, WKO, _li("SHK-Betrieb 70–130 €/h", "h")],
    note_keys=["regie_abrechnung"],
    band_by_answer={"rg_wer": {"partie": {"AT": (125, 183), "DE": None}}},
    guided_form=[
        _menge("rg_stunden", "Geschätzte Arbeitszeit", "h", 2),
        _pick("rg_wer", "Wer arbeitet?",
              [("monteur", "Ein Monteur"), ("partie", "Monteur mit Helfer"),
               ("spezial", "Spezialmonteur (Gas, Heizung, Störung)")], "monteur",
              adds={"partie": ["helfer"]},
              uplift={"spezial": (0.09, 0.29)}, uplift_ops={"spezial": ["arbeit"]},
              op_labels={"spezial": {"arbeit": "Spezialmonteur, Arbeitszeit"}}),
        _pick("rg_arbeit", "Art der Arbeit",
              [("reparatur", "Reparatur"), ("umbau", "Umbau oder Erweiterung"),
               ("stoerung", "Störung suchen"), ("sonstiges", "Sonstiges")], "reparatur",
              affects="note", note_if={"stoerung": "regie_stoerung"}),
        _pick("rg_material", "Material",
              [("betrieb", "Bringt der Betrieb mit, nach Verbrauch"),
               ("kunde", "Stellt der Auftraggeber")], "betrieb", affects="note",
              note_if={"betrieb": "regie_material_sanitaer", "kunde": "regie_material_kunde"}),
        _zeit()],
    operations=[
        Op("arbeit", "Installateur, Arbeitszeit", "h", (1.0, 1.0)),
        Op("helfer", "Helfer, Arbeitszeit", "h", (0.47, 0.60))])

# ── Druckminderer, Hauswasserstation ─────────────────────────────────────
# One Viennese firm fits a Druckminderer for 249 gross; daibau's 800-2,200 is
# a distributor with double filter and garden branch. Neither is a range for
# this job: no band. Parts est.
DRUCKMINDERER = _job(
    "druckminderer", "Druckminderer oder Hauswasserstation tauschen", "Stk",
    setup_hours=(0.3, 0.5),
    sources=[_onse("Druckminderer einbauen 249 €"),
             _kl("Hauswasserverteiler mit Doppelfilter und Gartenanschluss 800–2.200 €")],
    note_keys=["druckminderer_wartung", "hws_platz"],
    guided_form=[
        _pick("dm_geraet", "Was wird eingebaut?",
              [("druckminderer", "Nur der Druckminderer"),
               ("station", "Hauswasserstation mit Filter und Druckminderer"),
               ("filter", "Nur ein Hauswasserfilter")], "druckminderer",
              drops={"station": ["druckminderer"], "filter": ["druckminderer"]},
              adds={"station": ["station"], "filter": ["filter"]}),
        Q("dm_alt", "Altes Gerät ausbauen", "bool", affects="variant", default=True,
          drops={"False": ["ausbau"]}),
        _yes("dm_anpassen", "Leitung muss angepasst werden", "anpassen"),
        Q("dm_absperr", "Funktioniert das Absperrventil nach dem Wasserzähler?", "bool",
          affects="variant", default=True, adds={"False": ["ventil"]})],
    operations=[
        Op("ausbau", "Wasser absperren, altes Gerät ausbauen", "Stk", (0.3, 0.5)),
        Op("druckminderer", "Druckminderer liefern, einbauen und einstellen", "Stk", (0.5, 0.9),
           material_per_unit=(50, 90)),
        Op("station", "Hauswasserstation liefern, einbauen und einstellen", "Stk", (1.7, 2.7),
           material_per_unit=(180, 300)),
        Op("filter", "Hauswasserfilter liefern und einbauen", "Stk", (0.7, 1.2),
           material_per_unit=(80, 180)),
        Op("anpassen", "Leitung anpassen, Übergangsstücke", "Stk", (0.5, 1.5),
           material_per_unit=(20, 50)),
        Op("ventil", "Absperrventil erneuern", "Stk", (0.5, 0.9), material_per_unit=(20, 45))])

# ── Außenwasserhahn ──────────────────────────────────────────────────────
# DE 300-900: listando, new (tap 80-250, wall and fitting 200-700). AT: one
# firm swaps one for 245 (undated), no range. A swap is not that job: no band.
AUSSENHAHN = _job(
    "aussenhahn", "Frostsicheren Außenwasserhahn einbauen oder tauschen", "Stk",
    setup_hours=(0.3, 0.5), de=(300, 900), confidence="medium",
    sources=[_li("Außenwasserhahn 300–900 € (Armatur 80–250, Wanddurchführung und Montage "
                 "200–700 €)", "Stk")],
    note_keys=["aussenhahn_winter"],
    band_by_answer={"ah_art": {"tausch": {"AT": None, "DE": None}}},
    guided_form=[
        _menge("ah_anzahl", "Anzahl Wasserhähne", "Stk", 1),
        _pick("ah_art", "Neu oder Tausch?",
              [("neu", "Neu, Bohrung durch die Außenwand"),
               ("tausch", "Alter Hahn wird getauscht")], "neu",
              drops={"tausch": ["bohrung"]}, adds={"tausch": ["ausbau"]},
              note_if={"neu": "aussenhahn_fassade"}),
        _num("ah_leitung", "Neue Leitung im Haus bis zum Hahn", "lfm", 2),
        _pick("ah_wand", "Außenwand",
              [("ziegel", "Ziegel"), ("beton", "Beton"), ("daemmung", "Mit Wärmedämmung")],
              "ziegel", uplift={"beton": (0.30, 0.60), "daemmung": (0.15, 0.35)},
              uplift_ops={"beton": ["bohrung"], "daemmung": ["bohrung"]},
              ignored_if={"ah_art": ["tausch"]}),
        Q("ah_absperr", "Absperrventil innen gleich mit einbauen", "bool", affects="variant",
          default=True, drops={"False": ["ventil"]})],
    operations=[
        Op("ausbau", "Alten Wasserhahn ausbauen", "Stk", (0.2, 0.4)),
        Op("bohrung", "Außenwand durchbohren und abdichten", "Stk", (0.8, 1.5),
           material_per_unit=(10, 25), debris_kg_per_unit=(2, 5)),
        Op("hahn", "Frostsichere Außenarmatur liefern und montieren", "Stk", (0.6, 1.0),
           material_per_unit=(80, 180)),
        Op("ventil", "Absperrventil mit Entleerung innen einbauen", "Stk", (0.3, 0.5),
           material_per_unit=(15, 35)),
        # As the riser on the surface (sanitaer.steigleitung, verlegen).
        Op("leitung", "Zuleitung auf Putz verlegen", "lfm", (0.25, 0.45),
           material_per_unit=(14, 30), qty_from="each:ah_leitung")])

# ── Gasanlage prüfen ─────────────────────────────────────────────────────
# AT 135-450: daibau's checks in Lower Austria 135-225 and 144-240, a
# Viennese firm's whole check 250-450 (VAT not stated), a second one's test
# with report 396 gross. DE 100-300: meister-job.de.
GASPRUEFUNG = _job(
    "gaspruefung", "Gasanlage überprüfen mit Befund", "Stk",
    setup_hours=(0.3, 0.5), at=(135, 450), de=(100, 300), confidence="medium",
    sources=[_s("https://pur-gmbh.at/gasinstallateur/g10-ueberpruefung/",
                "G10-Überprüfung einer Wohnung 250–450 €, Dauer 2–4 Stunden", "Stk", "2027-01",
                "unknown", "AT"),
             _s(_DB + "gasanlagen", "Prüfbefund Rabensburg 144–240 €; Überprüfung nach § 12 NÖ "
                "Gassicherheitsgesetz Gänserndorf 135–225 €", "Stk", "2027", "unknown", "AT"),
             _s("https://www.heiztechnik-simon.at/preise/", "Dichtheitsprüfung Gasleitung inkl. "
                "Anfahrt und Befund 396 €", "Stk", "2027-01", "gross", "AT"),
             _s("https://meister-job.de/was-kosten-gasleitung-verlegen/",
                "Gasdruckprüfung und Abnahme 100–300 €", "Stk", "2026-09-02", "unknown", "DE")],
    note_keys=["gas_reparatur", "gas_intervall"],
    guided_form=[
        _pick("gp_anlass", "Anlass",
              [("routine", "Regelmäßige Überprüfung"), ("wohnungswechsel", "Mieterwechsel"),
               ("neuanmeldung", "Gas wird wieder aufgedreht"), ("geruch", "Es riecht nach Gas")],
              "routine", affects="note", note_if={"geruch": "gasgeruch"}),
        _num("gp_geraete", "Anzahl Gasgeräte", "Stk", 1),
        _pick("gp_umfang", "Umfang der Leitung",
              [("wohnung", "Wohnung"), ("haus", "Ganzes Haus")], "wohnung",
              uplift={"haus": (0.50, 1.00)}, uplift_ops={"haus": ["sicht", "dichtheit"]}),
        _yes("gp_abgas", "Abgasmessung an den Geräten", "abgas")],
    operations=[
        Op("sicht", "Leitung, Absperrhähne und Zuluft ansehen", "Stk", (0.3, 0.5)),
        Op("dichtheit", "Dichtheit der Gasleitung messen", "Stk", (0.8, 1.2),
           material_per_unit=(10, 20)),
        Op("geraete", "Gasgerät prüfen", "Stk", (0.4, 0.8), qty_from="gp_geraete"),
        # est.; on the Thermenwartung it is 0.16-0.29 h with the cover off.
        Op("abgas", "Abgasmessung mit Protokoll", "Stk", (0.3, 0.5), qty_from="gp_geraete"),
        Op("befund", "Befund schreiben", "Stk", (0.25, 0.5), uplift_exempt=True)])

# ── Kanal reinigen ───────────────────────────────────────────────────────
# AT: a Viennese firm, Grundleitung up to 20 m 320-520 and Fallstrang 290-480
# gross. DE: clean-invoice (gross) Grundleitung 300-600, Fallleitung 200-400.
KANALREINIGUNG = _job(
    "kanalreinigung", "Kanal oder Grundleitung reinigen", "Stk",
    setup_hours=(0.5, 0.8), at=(267, 433), de=(252, 504), confidence="medium",
    emergency_capable=True,
    sources=[_s(SA, "Grundleitung bis 20 m 320–520 €, Fallstrang 290–480 €, Kamera 180–320 €",
                "Stk", "2027-01", "gross", "AT"),
             _s(_CI + "allgemein/rohrreinigung-kosten", "Grundleitung 300–600 €, Fallleitung "
                "200–400 €, Kamera 100–300 €, Fräsroboter 300–800 €", "Stk", "2026", "gross",
                "DE")],
    note_keys=["kanal_grenze", "kanal_zugang"],
    band_by_answer={"kr_leitung": {"fallstrang": {"AT": (242, 400), "DE": (168, 336)}}},
    guided_form=[
        _pick("kr_leitung", "Welche Leitung?",
              [("grundleitung", "Grundleitung oder Hauskanal"), ("fallstrang", "Fallstrang")],
              "grundleitung", drops={"fallstrang": ["grundleitung"]},
              adds={"fallstrang": ["fallstrang"]}),
        _num("kr_mehr", "Länge über 20 m hinaus", "lfm", 0,
             ignored_if={"kr_leitung": ["fallstrang"]}),
        _pick("kr_anlass", "Anlass",
              [("verstopft", "Leitung ist verstopft"), ("vorbeugend", "Vorbeugende Reinigung")],
              "verstopft", uplift={"vorbeugend": (-0.25, -0.15)},
              uplift_ops={"vorbeugend": ["grundleitung", "fallstrang"]}),
        _yes("kr_wurzeln", "Wurzeln oder harte Ablagerungen fräsen", "fraesen"),
        _yes("kr_kamera", "Danach mit der Kamera prüfen", "kamera"),
        _zeit()],
    operations=[
        Op("grundleitung", "Grundleitung mit Hochdruck reinigen (bis 20 m)", "Stk", (1.8, 3.4),
           material_per_unit=(25, 60)),
        Op("fallstrang", "Fallstrang mit Spirale oder Hochdruck reinigen", "Stk", (1.0, 2.0),
           material_per_unit=(20, 50)),
        Op("mehr", "Weitere Meter reinigen", "lfm", (0.03, 0.05), qty_from="kr_mehr"),
        Op("fraesen", "Wurzeln und Ablagerungen fräsen", "Stk", (2.0, 4.0),
           material_per_unit=(100, 250)),
        Op("kamera", "Kamerakontrolle mit Aufzeichnung", "Stk", (0.8, 1.5),
           material_per_unit=(30, 60))])

# ── Aufputz-Spülkasten ───────────────────────────────────────────────────
AP_KASTEN = _job(
    "aufputz_spuelkasten", "Aufputz-Spülkasten tauschen", "Stk",
    setup_hours=(0.3, 0.5), at=(90, 520), confidence="medium",
    sources=[_kl("Aufputzspülkasten 90–520 € (Montage 60–150, Lieferung 30–370 €)"),
             _onse("WC-Spülkasten-Tausch ab 169 €")],
    note_keys=["altgeraet_entsorgung"],
    guided_form=[
        _menge("as_anzahl", "Anzahl Spülkästen", "Stk", 1),
        _pick("as_hoehe", "Wo hängt der Kasten?",
              [("tief", "Direkt über dem WC"), ("hoch", "Hoch an der Wand, mit Zugkette")],
              "tief", adds={"hoch": ["rohr"]}),
        _liefert("as_liefert", "Wer liefert den Spülkasten?", "kasten"),
        _yes("as_ventil", "Eckventil mit erneuern", "ventil")],
    operations=[
        Op("ausbau", "Alten Spülkasten abbauen und entsorgen", "Stk", (0.2, 0.4)),
        _mat("kasten", "Aufputz-Spülkasten", "Stk", (60, 140)),
        Op("montage", "Spülkasten montieren, anschließen und einstellen", "Stk", (0.8, 1.2),
           material_per_unit=(8, 20)),
        Op("rohr", "Spülrohr anpassen, alte Löcher verschließen", "Stk", (0.4, 0.8),
           material_per_unit=(10, 30)),
        # As sanitaer.eckventil without its own trip.
        Op("ventil", "Eckventil erneuern", "Stk", (0.4, 0.7), material_per_unit=(15, 40))])

# ── Gerät anschließen ────────────────────────────────────────────────────
# AT 55-85: daibau "Waschmaschine Anschluss". DE 60-150: listando.
GERAET = _job(
    "geraet_anschliessen", "Waschmaschine oder Geschirrspüler anschließen", "Stk",
    setup_hours=(0.2, 0.3), at=(55, 85), de=(60, 150), confidence="medium",
    sources=[_s(_DB + "badsanierung", "Waschmaschine anschließen 55–85 €", "Stk", "2025-11-28",
                "unknown", "AT"),
             _li("Gerät an vorhandenen Anschluss 60–150 €; Ventil und Siphonanschluss "
                 "nachrüsten 100–250 €", "Stk")],
    note_keys=["geraet_bestand"],
    guided_form=[
        _menge("ga_anzahl", "Anzahl Geräte", "Stk", 1),
        _pick("ga_geraet", "Welches Gerät?",
              [("waschmaschine", "Waschmaschine"),
               ("geschirrspueler", "Geschirrspüler, freistehend"),
               ("einbau", "Geschirrspüler zum Einbauen")], "waschmaschine",
              adds={"einbau": ["einbau"]}),
        _yes("ga_ventil", "Geräteventil oder Abfluss-Anschluss fehlt", "ventil"),
        _yes("ga_alt", "Altes Gerät abschließen", "alt"),
        _yes("ga_schlauch", "Längere Schläuche nötig", "schlauch")],
    operations=[
        Op("alt", "Altes Gerät abschließen und zur Seite stellen", "Stk", (0.1, 0.25)),
        Op("anschluss", "Gerät aufstellen, anschließen, Probelauf", "Stk", (0.35, 0.55)),
        Op("einbau", "Gerät in die Küchenzeile einbauen, Front montieren", "Stk", (0.7, 1.2),
           material_per_unit=(5, 15)),
        Op("ventil", "Geräteventil und Siphonanschluss nachrüsten", "Stk", (0.4, 0.8),
           material_per_unit=(30, 60)),
        _mat("schlauch", "Verlängerte Zu- und Ablaufschläuche", "Stk", (15, 35))])

# ── Rohinstallation ──────────────────────────────────────────────────────
# AT: daibau, water installation of a bathroom up to 5 m² 4,500-7,500 and
# 5-10 m² 6,500-11,000, chasing and strip-out included. DE: clean-invoice,
# standard bathroom 2,500-5,000, large 5,000-8,000, Gäste-WC 1,500-3,000,
# kitchen 400-800, chasing extra (20-50 €/m). Material est.
ROHINSTALLATION = _job(
    "rohinstallation", "Rohinstallation für Bad, WC oder Küche", "Stk", messy=True,
    setup_hours=(1.0, 2.0), at=(4500, 7500), de=(2500, 5000), confidence="medium",
    sources=[_kl("Wasserinstallation im Bad sanieren: bis 5 m² 4.500–7.500, 5–10 m² "
                 "6.500–11.000 €; Kücheninstallation 1.800–6.000 €"),
             _s(_CI + "allgemein/wasserleitung-verlegen-kosten",
                "Standard-Bad 2.500–5.000, Komfort-Bad 5.000–8.000, Gäste-WC 1.500–3.000, "
                "Küche 400–800 €; Stemmen 20–50 €/m", "Stk", "2026-02", "unknown", "DE")],
    note_keys=["rohinst_umfang", "staub"],
    band_by_answer={"ri_raum": {
        "bad_gross": {"AT": (6500, 11000), "DE": (5000, 8000)},
        "gaeste_wc": {"AT": None, "DE": (1500, 3000)},
        "kueche": {"AT": None, "DE": (400, 800)}}},
    guided_form=[
        _pick("ri_raum", "Welcher Raum?",
              [("bad", "Bad mit WC, Waschtisch und Dusche oder Wanne"),
               ("bad_gross", "Großes Bad mit Dusche und Wanne"),
               ("gaeste_wc", "Gäste-WC"), ("kueche", "Küche")], "bad",
              uplift={"bad_gross": (0.35, 0.60), "gaeste_wc": (-0.68, -0.60),
                      "kueche": (-0.91, -0.87)},
              uplift_ops={k: ["leitungen", "stemmen"] for k in
                          ("bad_gross", "gaeste_wc", "kueche")},
              material_uplift={"bad_gross": (0.35, 0.60), "gaeste_wc": (-0.72, -0.66),
                               "kueche": (-0.94, -0.91)},
              material_uplift_ops={k: ["leitungen"] for k in
                                   ("bad_gross", "gaeste_wc", "kueche")},
              debris_uplift={"bad_gross": (0.30, 0.50), "gaeste_wc": (-0.70, -0.60),
                             "kueche": (-0.85, -0.80)}),
        _pick("ri_verlegung", "Wo liegen die Leitungen?",
              [("unterputz", "In der Wand, Schlitze stemmen"), ("vorwand", "In der Vorwand")],
              "unterputz", drops={"vorwand": ["stemmen"]},
              note_if={"unterputz": "oeffnung_wand"}),
        _num("ri_vorwand", "Vorwandelemente setzen", "Stk", 0)],
    operations=[
        Op("stemmen", "Schlitze stemmen und verschließen", "psch", (7.0, 12.0),
           debris_kg_per_unit=(150, 300), material_per_unit=(40, 90)),
        Op("leitungen", "Wasser- und Abwasserleitungen verlegen und anschließen", "psch",
           (17.0, 27.0), material_per_unit=(1200, 1800)),
        # As the Vorwand of sanitaer.wc_tauschen, flush plate not included.
        Op("vorwand", "Vorwandelement setzen", "Stk", (1.5, 2.5), material_per_unit=(150, 330),
           qty_from="ri_vorwand"),
        Op("probe", "Druck- und Dichtheitsprobe mit Protokoll", "psch", (1.0, 2.0))])

# ── Anschluss versetzen ──────────────────────────────────────────────────
VERSETZEN = _job(
    "anschluss_versetzen", "Wasser- oder Abwasseranschluss versetzen", "Stk", messy=True,
    setup_hours=(0.5, 0.9), at=(600, 1200), de=(500, 1000), confidence="medium",
    sources=[_kl("Wasserleitung oder Abfluss bis 2 m versetzen inkl. Stemmen und Schutt "
                 "600–1.200 €"),
             _li("Küchenanschluss 1–2 m versetzen 500–1.000, 3–5 m 800–1.500 €", "Stk")],
    note_keys=["versetzen_umfang"],
    guided_form=[
        _menge("av_anzahl", "Anzahl Anschlussstellen", "Stk", 1),
        _pick("av_art", "Was wird versetzt?",
              [("beides", "Wasser und Abwasser"), ("wasser", "Nur Wasser"),
               ("abwasser", "Nur Abwasser")], "beides",
              uplift={"wasser": (-0.35, -0.20), "abwasser": (-0.30, -0.15)},
              uplift_ops={"wasser": ["leitung"], "abwasser": ["leitung"]}),
        _num("av_mehr", "Strecke über 2 m hinaus", "lfm", 0),
        _pick("av_verlegung", "Verlegung",
              [("unterputz", "In der Wand"), ("aufputz", "Auf der Wand oder im Möbel")],
              "unterputz", drops={"aufputz": ["stemmen"]},
              note_if={"unterputz": "oeffnung_wand"})],
    operations=[
        Op("stemmen", "Wand öffnen und schließen", "Stk", (1.4, 2.6), debris_kg_per_unit=(20, 50),
           material_per_unit=(10, 25)),
        Op("leitung", "Leitungen bis 2 m versetzen und anschließen", "Stk", (2.6, 4.6),
           material_per_unit=(30, 70)),
        Op("mehr", "Weitere Meter verlegen", "lfm", (0.6, 1.0), material_per_unit=(15, 35),
           qty_from="each:av_mehr"),
        Op("probe", "Dichtheit prüfen", "Stk", (0.3, 0.5))])

# ── Fallstrang ───────────────────────────────────────────────────────────
# DE: clean-invoice's "Abwasserleitung 35-100 €/m" is the plain new pipe;
# branches, fire sleeves and taking the old one out are not in it: no band.
FALLSTRANG = _job(
    "fallstrang", "Abwasserleitung oder Fallstrang erneuern", "lfm", messy=True,
    setup_hours=(1.0, 2.0), typical_size=(3, 12),
    sources=[_s(_CI + "allgemein/wasserleitung-verlegen-kosten", "Abwasserleitung 35–100 €/m",
                "lfm", "2026-02", "unknown", "DE")],
    note_keys=["fallstrang_bewohner"],
    guided_form=[
        _menge("fs_laenge", "Länge der Leitung", "lfm", 6),
        _pick("fs_art", "Tausch oder neu?",
              [("tausch", "Alte Leitung wird getauscht"), ("neu", "Neue Leitung, sichtbar")],
              "tausch", drops={"neu": ["ausbau"]}),
        _pick("fs_alt", "Altes Rohr",
              [("kunststoff", "Kunststoff"), ("guss", "Gusseisen"),
               ("faserzement", "Faserzement"), ("unbekannt", "Unbekannt")], "unbekannt",
              uplift={"guss": (0.20, 0.45)}, uplift_ops={"guss": ["ausbau"]},
              note_if={"faserzement": "fallstrang_faserzement",
                       "unbekannt": "fallstrang_faserzement"},
              ignored_if={"fs_art": ["neu"]}),
        _num("fs_abzweige", "Abzweige (WC, Bad, Küche)", "Stk", 2),
        _num("fs_decken", "Deckendurchführungen", "Stk", 1),
        _yes("fs_schacht", "Schacht oder Verkleidung öffnen", "schacht",
             note_if={"True": "oeffnung_ohne_schliessen"}),
        _pick("fs_schall", "Rohr",
              [("standard", "Standardrohr"), ("schallschutz", "Schallgedämmtes Rohr")],
              "standard", material_uplift={"schallschutz": (0.60, 1.20)},
              material_uplift_ops={"schallschutz": ["rohr"]},
              op_labels={"schallschutz": {"rohr": "Schallgedämmtes Abwasserrohr verlegen"}})],
    operations=[
        Op("schacht", "Schacht oder Verkleidung öffnen", "lfm", (0.3, 0.6),
           debris_kg_per_unit=(10, 25)),
        Op("ausbau", "Alte Leitung ausbauen", "lfm", (0.3, 0.6), debris_kg_per_unit=(5, 15)),
        Op("rohr", "Abwasserrohr DN 100 verlegen und befestigen", "lfm", (0.2, 0.3),
           material_per_unit=(15, 30)),
        Op("abzweig", "Abzweig einbauen und anschließen", "Stk", (0.5, 0.8),
           material_per_unit=(15, 35), qty_from="fs_abzweige"),
        # As sanitaer.steigleitung.
        Op("abschottung", "Brandschutz-Abschottung Deckendurchführung", "Stk", (0.5, 1.0),
           material_per_unit=(40, 120), qty_from="fs_decken"),
        Op("probe", "Dichtheit prüfen", "psch", (0.5, 1.0), qty_from="once")])

# ── Technische Trocknung ─────────────────────────────────────────────────
# AT net: skylinebau.com — one room 600-1,400 (7-14 days), insulation layer
# 1,200-4,500 (14-25 days); Kondenstrockner 18-32, Seitenkanalverdichter
# 26-42, Wasserabscheider 12-22 per day; Kernbohrung 45-90; setting up
# 280-550; check 90-180; final measurement 180-380. DE: ADAC only gives
# 1,500-5,000 for a whole damage: no band.
TROCKNUNG = _job(
    "trocknung", "Wasserschaden trocknen (technische Trocknung)", "Stk",
    setup_hours=(0.5, 0.8), at=(600, 1400), confidence="medium",
    sources=[_s("https://www.skylinebau.com/bautrocknung-wien/",
                "Ein Raum 600–1.400 €, Dämmschicht 1.200–4.500 €; Kondenstrockner 18–32, "
                "Seitenkanalverdichter 26–42, Wasserabscheider 12–22 €/Tag; Kernbohrung 45–90 €; "
                "Kontrollmessung 90–180, Freimessung 180–380 €", "Stk", "2026", "net", "AT"),
             _s("https://www.adac.de/der-adac/ueber-uns-se/zuhause/wasserschaden-trocknung/",
                "Trocknung durch Fachbetrieb mit Geräten und Messungen 1.500–5.000 €", "Stk",
                "2026", "unknown", "DE")],
    note_keys=["trocknung_ursache", "trocknung_strom", "trocknung_dauer"],
    band_by_answer={"tt_art": {"daemmschicht": {"AT": (1200, 4500), "DE": None}}},
    guided_form=[
        _menge("tt_raeume", "Anzahl Räume", "Stk", 1),
        _pick("tt_art", "Was ist nass?",
              [("raum", "Wände und Luft im Raum"), ("daemmschicht", "Dämmung unter dem Estrich")],
              "raum", adds={"daemmschicht": ["bohrung", "verdichter", "abscheider"]}),
        _num("tt_tage", "Trocknung in Tagen", "Tage", 10),
        _num("tt_bohrungen", "Bohrungen im Boden je Raum", "Stk", 4,
             ignored_if={"tt_art": ["raum"]}),
        _pick("tt_groesse", "Raumgröße",
              [("klein", "Bis 25 m²"), ("gross", "Über 25 m²")], "klein",
              material_uplift={"gross": (1.00, 1.00)},
              material_uplift_ops={"gross": ["trockner"]}),
        _num("tt_kontrollen", "Kontrollmessungen", "Stk", 1),
        _yes("tt_bericht", "Bericht für die Versicherung", "bericht")],
    operations=[
        Op("aufbau", "Geräte liefern, aufstellen und abbauen", "Stk", (1.8, 3.0)),
        _mat("trockner", "Kondenstrockner, je Tag", "Tag", (18, 32), kind="other",
             qty_from="each:tt_tage"),
        Op("bohrung", "Kernbohrung im Estrich", "Stk", (0.3, 0.6), material_per_unit=(10, 25),
           qty_from="each:tt_bohrungen"),
        _mat("verdichter", "Seitenkanalverdichter, je Tag", "Tag", (26, 42), kind="other",
             qty_from="each:tt_tage"),
        _mat("abscheider", "Wasserabscheider und Filter, je Tag", "Tag", (12, 22), kind="other",
             qty_from="each:tt_tage"),
        Op("kontrolle", "Kontrollmessung mit Anfahrt", "Stk", (0.9, 1.7), qty_from="tt_kontrollen"),
        Op("freimessung", "Freimessung mit Messprotokoll", "psch", (1.2, 2.2), qty_from="once"),
        Op("bericht", "Schadensbericht mit Fotos und Messwerten", "psch", (0.8, 1.5),
           qty_from="once", uplift_exempt=True)])

# ── Gas-Durchlauferhitzer ────────────────────────────────────────────────
# AT only: one Viennese firm 1,690-2,590 gross with fitting, a second from
# 1,000 net. The device is what these totals leave (est.).
GAS_DLE = _job(
    "gas_durchlauferhitzer", "Gas-Durchlauferhitzer tauschen", "Stk", offer=("AT",),
    setup_hours=(0.5, 0.9), at=(1000, 2158), confidence="medium",
    sources=[_onse("Gas-Durchlauferhitzer 1.690 / 1.790 / 2.290 / 2.590 €"),
             _s("https://www.semitec.at/leistungen/gas.html", "Durchlauferhitzer ab 1.000 € inkl. "
                "Standard-Installation", "Stk", "2027-01", "net", "AT")],
    note_keys=["gasgeraet_befund", "altgeraet_entsorgung"],
    guided_form=[
        _pick("gd_geraet", "Gerät",
              [("bad", "Für Bad und Küche"), ("klein", "Kleines Gerät, nur Waschbecken")], "bad",
              material_uplift={"klein": (-0.45, -0.35)}, material_uplift_ops={"klein": ["geraet"]},
              op_labels={"klein": {"geraet": "Kleiner Gas-Durchlauferhitzer"}}),
        _pick("gd_abgas", "Abgasweg",
              [("kamin", "Passt, wird wieder verwendet"), ("anpassen", "Rohr muss angepasst werden")],
              "kamin", adds={"anpassen": ["abgasrohr"]}),
        _liefert("gd_liefert", "Wer liefert das Gerät?", "geraet")],
    operations=[
        Op("ausbau", "Altes Gerät abschließen und ausbauen", "Stk", (0.6, 1.0),
           debris_kg_per_unit=(10, 20), debris_type="metall"),
        _mat("geraet", "Gas-Durchlauferhitzer", "Stk", (700, 1250)),
        Op("montage", "Gerät montieren, Gas und Wasser anschließen", "Stk", (2.0, 3.2),
           material_per_unit=(30, 70)),
        Op("abgasrohr", "Abgasrohr anpassen", "Stk", (0.7, 1.3), material_per_unit=(40, 110)),
        Op("probe", "Dichtheit prüfen, Gerät einstellen und einschalten", "Stk", (0.6, 1.0))])

# ── Gasherd ──────────────────────────────────────────────────────────────
# AT: one firm connects one for 229 gross with a tightness test: a single
# price. DE 400-1,500: meister-job.de, the kitchen's pipe included.
GASHERD = _job(
    "gasherd", "Gasherd anschließen", "Stk", setup_hours=(0.3, 0.5),
    sources=[_onse("Gasherd anschließen inkl. Dichtheitstest 229 €"),
             _s("https://meister-job.de/was-kosten-gasleitung-verlegen/",
                "Küchenanschluss Gasherd 400–1.500 €", "Stk", "2026-09-02", "unknown", "DE"),
             _s(_DB + "gasanlagen", "Gasleitung im Keller, etwa 2 m erneuern 315–525 €", "Stk",
                "2027", "unknown", "AT")],
    band_by_answer={"gh_leitung": {"neu": {"AT": None, "DE": (400, 1500)}}},
    note_keys=["gasherd_duesen"],
    guided_form=[
        _pick("gh_leitung", "Gasleitung in der Küche",
              [("vorhanden", "Ist da, Hahn passt"), ("neu", "Muss verlegt werden")], "vorhanden",
              adds={"neu": ["leitung"]}),
        _num("gh_meter", "Länge der neuen Leitung", "lfm", 4,
             ignored_if={"gh_leitung": ["vorhanden"]}),
        _yes("gh_hahn", "Gashahn mit erneuern", "hahn"),
        _yes("gh_alt", "Alten Herd abschließen", "alt")],
    operations=[
        Op("alt", "Alten Herd abschließen", "Stk", (0.2, 0.4)),
        # meister-job's example: 10 m material 150-200, work 800.
        Op("leitung", "Gasleitung verlegen", "lfm", (0.7, 1.1), material_per_unit=(15, 20),
           qty_from="gh_meter"),
        Op("hahn", "Gashahn mit Sicherung erneuern", "Stk", (0.4, 0.7), material_per_unit=(25, 55)),
        Op("anschluss", "Gasherd anschließen, Funktion prüfen", "Stk", (0.6, 1.0),
           material_per_unit=(15, 35)),
        Op("probe", "Dichtheit prüfen mit Protokoll", "Stk", (0.4, 0.7))])

# ── Wasserzähler ─────────────────────────────────────────────────────────
# DE 100-150 for a garden meter (listando, Munich). AT: one utility's tariff
# (Bregenz 2024, 10 % VAT included): no band. Meter 82.70 there, 25-60 est.
# for a flat or garden meter.
WASSERZAEHLER = _job(
    "wasserzaehler", "Wasserzähler tauschen oder einbauen", "Stk", setup_hours=(0.3, 0.5),
    sources=[_s("https://www.stadtwerke-bregenz.at/fileadmin/user_upload/user_upload/Dokumente/Wasser/"
                "Preisliste_Sub_Wasserz%C3%A4hler_2024.pdf",
                "Abnahme und Zählermontage 69,00 €, neuer Wasserzähler 75,18 € (die Seite nennt "
                "75,90 und 82,70 € inkl. 10 % USt)", "Stk", "2024-01", "net", "AT"),
             _li("Gartenwasserzähler München 100–150 €", "Stk")],
    band_by_answer={"wz_art": {"garten": {"AT": None, "DE": (100, 150)}}},
    note_keys=["wasserzaehler_eichung", "wasserzaehler_versorger"],
    guided_form=[
        _menge("wz_anzahl", "Anzahl Zähler", "Stk", 1),
        _pick("wz_art", "Welche Arbeit?",
              [("tausch", "Wohnungszähler tauschen"), ("garten", "Gartenwasserzähler einbauen"),
               ("neu", "Zähler neu in die Leitung einbauen")], "tausch",
              drops={"garten": ["tausch"], "neu": ["tausch"]},
              adds={"garten": ["garten"], "neu": ["neu"]}),
        _liefert("wz_liefert", "Wer liefert den Zähler?", "zaehler"),
        _yes("wz_ventil", "Absperrventil erneuern", "ventil")],
    operations=[
        _mat("zaehler", "Wasserzähler, geeicht", "Stk", (25, 60)),
        Op("tausch", "Zähler tauschen und plombieren", "Stk", (0.3, 0.5), material_per_unit=(2, 6)),
        Op("garten", "Gartenwasserzähler an der Außenleitung einbauen", "Stk", (0.3, 0.6),
           material_per_unit=(5, 15)),
        Op("neu", "Leitung trennen, Zähler mit Ventilen einbauen", "Stk", (1.0, 1.8),
           material_per_unit=(30, 70)),
        Op("ventil", "Absperrventil erneuern", "Stk", (0.5, 0.9), material_per_unit=(20, 45))])

# ── Dusch-WC ─────────────────────────────────────────────────────────────
# AT: pappel-installationen.at, seat 300-600 plus fitting 200-300 = 500-900;
# a complete unit 800-3,500 plus fitting, no total: no band for it.
DUSCH_WC = _job(
    "dusch_wc", "Dusch-WC montieren", "Stk", setup_hours=(0.4, 0.7), at=(500, 900),
    confidence="medium",
    sources=[_s("https://www.pappel-installationen.at/dusch-wc/",
                "Aufsatz 300–600 € plus Montage 200–300 €; Komplettanlage 800–3.500 € plus "
                "Montage", "Stk", "2027-01", "unknown", "AT")],
    note_keys=["duschwc_strom"],
    band_by_answer={"dc_art": {"komplett": {"AT": None, "DE": None},
                               "komplett_kunde": {"AT": None, "DE": None},
                               # The fitting alone: 200-300 on the same page.
                               "aufsatz_kunde": {"AT": (200, 300), "DE": None}}},
    guided_form=[
        _pick("dc_art", "Welche Lösung?",
              [("aufsatz", "Aufsatz auf das vorhandene WC"),
               ("aufsatz_kunde", "Aufsatz, schon gekauft"),
               ("komplett", "Komplettes Dusch-WC"),
               ("komplett_kunde", "Komplettes Dusch-WC, schon gekauft")], "aufsatz",
              drops={"aufsatz_kunde": ["aufsatz"],
                     "komplett": ["aufsatz", "aufsatz_montage"],
                     "komplett_kunde": ["aufsatz", "aufsatz_montage"]},
              adds={"komplett": ["ausbau", "anlage", "anlage_montage"],
                    "komplett_kunde": ["ausbau", "anlage_montage"]},
              note_if={"aufsatz_kunde": "produkt_bauseits",
                       "komplett_kunde": "produkt_bauseits"}),
        _yes("dc_ventil", "Eckventil mit T-Stück nötig", "ventil")],
    operations=[
        _mat("aufsatz", "Dusch-WC-Aufsatz", "Stk", (300, 600)),
        Op("aufsatz_montage", "Aufsatz montieren, anschließen und erklären", "Stk", (1.5, 2.3)),
        Op("ausbau", "Altes WC ausbauen und entsorgen", "Stk", (0.4, 0.7),
           debris_kg_per_unit=(20, 35)),
        _mat("anlage", "Dusch-WC als Komplettanlage", "Stk", (800, 3500)),
        Op("anlage_montage", "Komplettanlage montieren, anschließen und erklären", "Stk",
           (2.5, 4.0), material_per_unit=(30, 70)),
        Op("ventil", "Eckventil mit T-Stück einbauen", "Stk", (0.4, 0.7),
           material_per_unit=(20, 45))])

# ── Wandpaneele ──────────────────────────────────────────────────────────
# Material: hochstern.at, PVC/SPC 25-65, aluminium 100-130 €/m², fitting
# extra and not priced: no band.
PANEELE = _job(
    "wandpaneele", "Wandpaneele in Dusche oder Bad montieren", "m2", setup_hours=(0.8, 1.4),
    typical_size=(4, 12),
    sources=[_s("https://hochstern.at/sanierung/badezimmer-renovieren-ohne-fliesen-abschlagen-wien/", "Paneele PVC/SPC 25–65 €/m², "
                "Aluverbund 100–130 €/m², jeweils plus Montage", "m²", "2027-01", "unknown",
                "AT")],
    note_keys=["paneele_untergrund", "silikonfuge_pflege"],
    guided_form=[
        _menge("wp_flaeche", "Wandfläche", "m2", 8),
        _pick("wp_material", "Material",
              [("kunststoff", "Kunststoff (PVC oder SPC)"), ("alu", "Aluverbund")], "kunststoff",
              material_uplift={"alu": (1.00, 3.00)}, material_uplift_ops={"alu": ["paneel"]},
              op_labels={"alu": {"paneel": "Wandpaneele aus Aluverbund"}}),
        _pick("wp_untergrund", "Was ist jetzt an der Wand?",
              [("fliesen", "Feste Fliesen"), ("putz", "Putz oder Gipskarton")], "fliesen",
              adds={"putz": ["grundierung"]}),
        _num("wp_ausschnitte", "Ausschnitte für Armaturen und Steckdosen", "Stk", 3),
        _yes("wp_armatur", "Armaturen abbauen und wieder montieren", "armatur")],
    operations=[
        _mat("paneel", "Wandpaneele aus Kunststoff", "m2", (25, 65), waste_factor=0.10),
        Op("montage", "Paneele zuschneiden und kleben", "m2", (0.6, 1.0),
           material_per_unit=(6, 14)),
        Op("grundierung", "Wand grundieren und abdichten", "m2", (0.10, 0.20),
           material_per_unit=(3, 8)),
        Op("ausschnitt", "Ausschnitt herstellen", "Stk", (0.15, 0.30), qty_from="wp_ausschnitte"),
        Op("fugen", "Ränder abdichten", "psch", (0.5, 1.0), material_per_unit=(15, 35),
           qty_from="once"),
        Op("armatur", "Armaturen ab- und wieder anbauen", "psch", (0.8, 1.5), qty_from="once",
           material_per_unit=(5, 15))])

# ── Hauswasserfilter warten ──────────────────────────────────────────────
# hausjournal gives the intervals, no page the price: no band. Cartridge est.
FILTER = _job(
    "wasserfilter_wartung", "Hauswasserfilter warten", "Stk", setup_hours=(0.3, 0.5),
    sources=[_s("https://www.hausjournal.net/wasserfilter-hausanschluss-wechseln",
                "Nicht rückspülbare Filter alle 6 Monate tauschen, rückspülbare alle 2 Monate "
                "spülen (keine Preise)", "Monate", "2027-01", "unknown", "DE")],
    note_keys=["filter_hygiene"],
    guided_form=[
        _menge("wf_anzahl", "Anzahl Filter", "Stk", 1),
        _pick("wf_art", "Art des Filters",
              [("patrone", "Mit Filterpatrone"), ("rueckspuel", "Rückspülbar")], "patrone",
              drops={"rueckspuel": ["patrone"]}),
        _yes("wf_druck", "Druckminderer mitprüfen und einstellen", "druck"),
        _yes("wf_dichtung", "Dichtungen und Filterglas erneuern", "dichtung")],
    operations=[
        _mat("patrone", "Filterpatrone", "Stk", (12, 30)),
        Op("wartung", "Filter reinigen, spülen, Dichtheit prüfen", "Stk", (0.3, 0.6),
           material_per_unit=(2, 6)),
        Op("druck", "Druckminderer prüfen und einstellen", "Stk", (0.2, 0.4)),
        Op("dichtung", "Dichtungen und Filterglas erneuern", "Stk", (0.2, 0.4),
           material_per_unit=(15, 40))])

JOBS = [REGIE, DRUCKMINDERER, AUSSENHAHN, GASPRUEFUNG, KANALREINIGUNG, AP_KASTEN, GERAET,
        ROHINSTALLATION, VERSETZEN, FALLSTRANG, TROCKNUNG, GAS_DLE, GASHERD, WASSERZAEHLER,
        DUSCH_WC, PANEELE, FILTER]

# No hidden condition uplift was ever in these hours; stairs do matter, except
# where a fitter carries a tool case only.
ACCESS = {j.key: "gebaeude" for j in JOBS}
ACCESS.update({k: "none" for k in (
    "sanitaer.regie", "sanitaer.gaspruefung", "sanitaer.wasserfilter_wartung",
    "sanitaer.wasserzaehler", "sanitaer.aussenhahn")})


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_sanitaer question keys priced by pricing.PRICING: {clash}"

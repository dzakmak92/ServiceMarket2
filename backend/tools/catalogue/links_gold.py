"""Wave E P04: the links between jobs, and what a buyer reads.

Five small tables, each a fact about a job or a note rather than a price.
Nothing here changes an hour, a rate or a band: the before/after band check
over every job in AT and DE is unchanged by this module.

**§ 35a class per job (buyer_vu-04).** BMF-Schreiben vom 9. November 2016
(IV C 8 - S 2296-b/07/10003 :008, BStBl I 2016, 1213), Anlage 1 "Beispielhafte
Aufzählung begünstigter und nicht begünstigter haushaltsnaher
Dienstleistungen und Handwerkerleistungen", read 24.12.2026 from the letter's
PDF (steuerschroeder.de mirror of the BMF document; the BMF server answered
503). The columns name the class:
  · haushaltsnahe Dienstleistung (§ 35a Abs. 2, at most 4,000 EUR):
    "Gartenpflegearbeiten (z. B. Rasen mähen, Hecken schneiden)",
    "Laubentfernung", "Winterdienst", "Hausarbeiten, wie Reinigen, Fenster
    putzen", "Hausreinigung", "Hausmeister, Hauswart", "Pflege" of
    Bodenbeläge (z. B. Teppichboden) and of Gegenstände im Haushalt.
  · Handwerkerleistung (Abs. 3, at most 1,200 EUR): Gartengestaltung,
    Pflasterarbeiten, Außenanlagen (Wege, Zäune), Graffitibeseitigung,
    Schornsteinfeger, Dachrinnenreinigung, Modernisierung — each "Kosten der
    erstmaligen Anlage im Rahmen einer Neubaumaßnahme" and material excluded.
  · nicht begünstigt: "Kfz. – s. Reparatur" (repairs outside the
    household), "Haushaltsauflösung", work outside a Haushalt (Rdnr. 1).
Only jobs that are one of those named examples get a class; everything else
stays "handwerker", the lower cap, which can only understate. Umzug,
Schädlingsbekämpfung and Entsorgung are "Abgrenzung im Einzelfall" in the
letter, so they stay at the lower cap too. Material never counts (the
quote counts only labour and travel lines, tax_rules.KINDS_35A). The letter
was amended on 1.9.2021 (BStBl I 2021, 1494) for Straßenreinigung and
Winterdienst on public ground; that change was not re-read here, and the
Winterdienst row above is the one inside the household.

**Cross-sell (market_at-11).** "Passt dazu" pairs between jobs that both
exist, with the reason a pro would give. No prices, no answers that move a
price: `answers_preset` only pre-fills a size the two jobs share.

**Note targets (market_at-11).** A note that says "wird gesondert angeboten"
or "nicht enthalten" now names the job that offers it, where that job
exists. The export fails on a target that is not a job; notes whose job
does not exist yet stay untargeted until a data package adds it.

**Buyer wording (buyer_vu-15).** The notes a lead form's customer is held to,
in plain words: `buyer_de` and what kind of statement it is (`buyer_kind`:
inkl / exkl / vorbereitung / risiko).

**Version axis (bundles_upsell-08).** Gut / Besser / Best from one real
answer whose price spread the catalogue already carries, instead of the
tier switch that 603 of 605 operations ignore.
"""

# ── § 35a class per job ─────────────────────────────────────────────────
TAX_35A_CLASS = {
    # Gartenpflegearbeiten, Laubentfernung, Winterdienst
    "garten.rasenmaehen": "haushaltsnah",
    "garten.hecke_schnitt": "haushaltsnah",
    "garten.laub": "haushaltsnah",
    "garten.winterdienst": "haushaltsnah",
    # Hausarbeiten (Reinigen, Fenster putzen), Hausreinigung, Hausmeister
    "reinigung.grundreinigung": "haushaltsnah",
    "reinigung.fenster": "haushaltsnah",
    "reinigung.hausbetreuung": "haushaltsnah",
    # Pflege von Bodenbelägen (Teppichboden) and Gegenständen im Haushalt
    "reinigung.polster": "haushaltsnah",
    "reinigung.polstermoebel": "haushaltsnah",
    # Kfz: Reparatur außerhalb des Haushalts, nicht begünstigt; an office is
    # not a Haushalt (Rdnr. 1).
    "kfz.service_klein": "none",
    "kfz.reifenwechsel": "none",
    "fahrrad.service": "none",
    "reinigung.unterhalt_buero": "none",
}
TAX_35A_CLASSES = {"haushaltsnah", "handwerker", "none"}

# ── Cross-sell: "Passt dazu" ────────────────────────────────────────────
def _x(job_key, reason_de, **preset):
    return {"job_key": job_key, "reason_de": reason_de, "answers_preset": preset}


CROSS_SELL = {
    "fenster.tausch": [
        _x("fenster.rolladen", "Beim Fenstertausch lässt sich ein Rollladen gleich mit einbauen."),
        _x("fenster.insektenschutz", "Insektenschutz passend zu den neuen Fenstern.")],
    "umzug.wohnung": [
        _x("umzug.entruempelung", "Was nicht mit umzieht, vorher entrümpeln."),
        _x("reinigung.grundreinigung", "Endreinigung der alten Wohnung zur Übergabe."),
        _x("montage.kueche", "Küche in der neuen Wohnung montieren.")],
    "maler.wohnung_komplett": [
        _x("reinigung.grundreinigung", "Grundreinigung nach dem Ausmalen.")],
    "sanitaer.therme_tausch": [
        _x("heizung.thermostatventile", "Alte Thermostatventile gleich mit erneuern."),
        _x("sanitaer.therme_wartung", "Jährliche Wartung der neuen Therme.")],
    "klima.split_montage": [
        _x("klima.wartung", "Jährliche Wartung der neuen Klimaanlage.")],
    "heizung.waermepumpe": [
        _x("heizung.hydraulischer_abgleich", "Hydraulischer Abgleich für einen effizienten Betrieb."),
        _x("heizung.heizkoerper", "Zu kleine Heizkörper gegen größere tauschen.")],
    "elektrik.wallbox": [
        _x("elektrik.zaehlerschrank", "Wenn der Zählerschrank für die Wallbox nicht ausreicht.")],
    "garten.rasen_neu": [
        _x("garten.rasenmaehen", "Den neuen Rasen regelmäßig mähen lassen.")],
    "garten.rollrasen": [
        _x("garten.rasenmaehen", "Den neuen Rasen regelmäßig mähen lassen.")],
    "garten.hecke_pflanzen": [
        _x("garten.hecke_schnitt", "Die neue Hecke regelmäßig schneiden lassen.")],
    "fliesen.entfernen_duennbett": [
        _x("fliesen.verlegen_boden", "Nach dem Entfernen neue Fliesen verlegen.")],
    "fliesen.entfernen_dickbett": [
        _x("fliesen.verlegen_boden", "Nach dem Entfernen neue Fliesen verlegen.")],
    "boden.belag_entfernen": [
        _x("boden.vinyl", "Nach dem Entfernen einen neuen Belag verlegen."),
        _x("boden.laminat", "Nach dem Entfernen einen neuen Belag verlegen.")],
    # Wave E P09b
    "solar.pv_dach": [
        _x("elektrik.pv_check", "Regelmäßiger Anlagencheck der neuen PV-Anlage."),
        _x("solar.pv_reinigung", "Die Module später reinigen lassen.")],
    "solar.speicher_nachruesten": [
        _x("elektrik.zaehlerschrank", "Wenn der Zählerschrank für den Speicher nicht ausreicht."),
        _x("elektrik.pv_check", "Anlagencheck der PV-Anlage samt Speicher.", pc_speicher=True)],
    "solar.pv_reinigung": [
        _x("elektrik.pv_check", "Beim Reinigungstermin gleich die Anlage prüfen lassen.")],
}
# Wave E P06-data-maler-geruest (garten-14): a wooden terrace is oiled again
# every one to two years (clean-invoice.com, Öl außen "alle 1–2 Jahre"); the
# Holzschutz job prices it with its "Terrassendielen" answer.
CROSS_SELL["garten.terrasse_holz"] = [
    _x("maler.holzschutz", "Die Holzterrasse regelmäßig schleifen und ölen lassen.")]

# ── Wave E P14-data-service ─────────────────────────────────────────────
# § 35a: "Hausmeister, Hauswart" and "Hausarbeiten, wie Reinigen" are named
# in the BMF letter's Anlage 1 (read by Wave E P04, above). The rug washed off
# site, the storage, the piano and the wasp nest stay at the default: work
# outside the household, or "Abgrenzung im Einzelfall".
TAX_35A_CLASS.update({
    "hausmeister.pauschale_we": "haushaltsnah",
    "reinigung.haushalt_regelmaessig": "haushaltsnah",
})
CROSS_SELL.update({
    # The modules of a Hausmeister contract that are their own jobs.
    "hausmeister.pauschale_we": [
        _x("reinigung.hausbetreuung", "Die Treppenhausreinigung im selben Vertrag."),
        _x("garten.winterdienst", "Winterdienst für Gehwege und Zufahrt."),
        _x("garten.rasenmaehen", "Rasenpflege der Außenanlagen.")],
    "reinigung.hausbetreuung": [
        _x("hausmeister.pauschale_we", "Kontrollgänge und Betreuung als Monatspauschale.")],
    "umzug.entruempelung": [
        _x("reinigung.grundreinigung", "Nach dem Räumen die Wohnung reinigen lassen.")],
    "umzug.klavier": [
        _x("umzug.wohnung", "Das Klavier zieht mit dem übrigen Hausrat um.")],
    "reinigung.grundreinigung": [
        _x("reinigung.teppichwaesche", "Teppiche gleich mitwaschen lassen.")],
})
CROSS_SELL["umzug.wohnung"] = CROSS_SELL["umzug.wohnung"] + [
    _x("umzug.einlagerung", "Möbel, die nicht gleich mit einziehen, einlagern."),
    _x("umzug.klavier", "Ein Klavier transportiert ein Fachbetrieb.")]
# ── end Wave E P14-data-service ──

# ── Note targets ────────────────────────────────────────────────────────
NOTE_TARGETS = {
    "hydraulischer_abgleich": "heizung.hydraulischer_abgleich",
    "e_befund": "elektrik.e_befund",
    "geruest_nicht_enthalten": "geruest.standard",
    "geruest_erforderlich": "geruest.standard",
    "arbeitsbuehne": "geruest.standard",
    "nachspachteln_nicht_enthalten": "maler.spachteln_q3",
    "anstrich_nach_rissen": "maler.innenanstrich",
    "anstrich_nach_spachteln": "maler.innenanstrich",
    "leiter_grenze": "geruest.standard",
    "schimmel_vorher": "maler.schimmelsanierung",
    "abdichtung_nicht_enthalten": "fliesen.abdichtung",
    "fallstrang_verdacht": "sanitaer.kamerabefahrung",
    "kamera_empfohlen": "sanitaer.kamerabefahrung",
    "staub": "reinigung.bauendreinigung",
    "herd_elektrofachkraft": "elektrik.herdanschluss",
    "fliesen_folgt": "fliesen.verlegen_wand",
    "untergrund_eben": "boden.ausgleich",
    "ausgleich_teilweise": "boden.ausgleich",
}

# Wave E P08-data-sanitaer: an installation offers its Wartung, a found leak
# its repair; the Wartung notes on the installations link to the Wartung job.
_P08_CROSS_SELL = {
    "sanitaer.hebeanlage": [
        _x("sanitaer.hebeanlage_wartung", "Regelmäßige Wartung der neuen Hebeanlage.")],
    "sanitaer.rueckstausicherung": [
        _x("sanitaer.rueckstau_wartung", "Wartung der Rückstausicherung zweimal im Jahr.")],
    "sanitaer.enthaertung": [
        _x("sanitaer.enthaertung_wartung", "Regelmäßige Wartung der neuen Anlage.")],
    "sanitaer.leckortung": [
        _x("sanitaer.rohrbruch", "Nach der Ortung: Leitung öffnen und reparieren.")],
}
assert not set(_P08_CROSS_SELL) & set(CROSS_SELL)
CROSS_SELL.update(_P08_CROSS_SELL)
_P08_NOTE_TARGETS = {
    "hebeanlage_wartung": "sanitaer.hebeanlage_wartung",
    "rueckstau_wartung": "sanitaer.rueckstau_wartung",
}
assert not set(_P08_NOTE_TARGETS) & set(NOTE_TARGETS)
NOTE_TARGETS.update(_P08_NOTE_TARGETS)

# Wave E P09a (heizung_gold.py, heizung-05): the jobs a new heating system
# leads to, and the tank the heat pump and pellet notes point at.
CROSS_SELL["heizung.waermepumpe"] = CROSS_SELL["heizung.waermepumpe"] + [
    _x("heizung.oeltank_entsorgen", "Den alten Öltank gleich mit entsorgen lassen."),
    _x("heizung.wartung", "Jährliche Wartung der neuen Wärmepumpe.")]
CROSS_SELL.update({
    "heizung.pelletheizung": [
        _x("heizung.oeltank_entsorgen", "Den alten Öltank gleich mit entsorgen lassen."),
        _x("heizung.wartung", "Jährliche Wartung des neuen Pelletkessels.", hw_typ="pellet"),
        _x("heizung.hydraulischer_abgleich", "Hydraulischer Abgleich für einen effizienten Betrieb.")],
    "heizung.fbh_fraesen": [
        _x("heizung.hydraulischer_abgleich", "Hydraulischer Abgleich für einen effizienten Betrieb.")],
})
NOTE_TARGETS["oeltank_nicht_enthalten"] = "heizung.oeltank_entsorgen"

# Wave E P12-data-dach-bau: the asbestos notes point at the sampling job
# (critic: a note needs a job the buyer can book), the new installations at
# their follow-up work.
NOTE_TARGETS.update({
    "asbest_vor_1990": "asbest.probe_analyse",
    "asbest_bauteile_vor_1990": "asbest.probe_analyse",
})
for _k, _rows in {
    "dach.rinne": [_x("dach.rinne_reinigen", "Die neue Rinne jedes Jahr nach dem Laubfall reinigen lassen.")],
    "maurer.kellerabdichtung_innen": [
        _x("maurer.horizontalsperre", "Steigt die Feuchte aus dem Fundament auf, hilft zusätzlich eine Horizontalsperre.")],
    "abriss.entkernung": [_x("putz.innenputz", "Nach dem Entkernen die Wände neu verputzen.")],
    "daemmung.zwischensparren": [
        _x("daemmung.oberste_geschossdecke", "Liegt über der Dachschräge ein Spitzboden, dessen Decke gleich mit dämmen.")],
    "asbest.probe_analyse": [
        _x("asbest.sanierung_boden", "Ist der Befund positiv, den Belag fachgerecht entfernen lassen.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
# end Wave E P12-data-dach-bau

# ── Buyer wording ───────────────────────────────────────────────────────
BUYER_KINDS = {"inkl", "exkl", "vorbereitung", "risiko"}
BUYER_NOTES = {
    "abtransport": ("inkl", "Abtransport und Deponiegebühren sind im Preis. Für eine Mulde "
                            "brauchen Sie einen Stellplatz vor dem Haus."),
    "aufbauhoehe": ("vorbereitung", "Der neue Boden wird höher. Türen müssen eventuell gekürzt "
                                    "werden; das ist nicht im Preis."),
    "bad_nicht_nutzbar": ("vorbereitung", "Während der Arbeiten ist das Bad nicht benutzbar. "
                                          "Ohne zweites WC brauchen Sie eine Ersatzlösung."),
    "geruest_nicht_enthalten": ("exkl", "Ein Gerüst ist nicht im Preis; es wird extra beauftragt."),
    "geruest_erforderlich": ("exkl", "Für diese Arbeit ist ein Gerüst nötig; es ist nicht im Preis."),
    "kein_absperrventil": ("vorbereitung", "Ohne funktionierendes Absperrventil muss das Wasser "
                                           "im ganzen Strang abgedreht werden. Bitte stimmen Sie "
                                           "das mit der Hausverwaltung ab."),
    "moebel_bauseits": ("vorbereitung", "Bitte räumen Sie die Möbel vorher aus oder stellen Sie "
                                        "sie in die Raummitte."),
    "moebel_verruecken": ("inkl", "Möbel verrücken und abdecken ist im Preis. Kleinteile und "
                                  "Wertsachen räumen Sie bitte vorher weg."),
    "anstrich_nach_spachteln": ("exkl", "Das Streichen nach dem Spachteln ist nicht im Preis."),
    "raumklima": ("vorbereitung", "Die Räume müssen 18–24 °C warm sein, bei 45–65 % "
                                  "Luftfeuchte."),
    "wallbox_bauseits": ("exkl", "Die Wallbox selbst ist nicht im Preis. Sie kaufen sie selbst "
                                 "oder lassen sie extra anbieten."),
    "stromanschluss_bauseits": ("vorbereitung", "Ein Stromanschluss in der Nähe muss vorhanden sein."),
    "produkt_bauseits": ("exkl", "Sie kaufen das Produkt selbst; der Preis umfasst Montage und "
                                 "Anschlussmaterial. Bei einem Mangel am Produkt selbst "
                                 "wenden Sie sich an den Verkäufer."),
    "belag_nicht_enthalten": ("exkl", "Fliesen bzw. Bodenbelag sind nicht im Preis, nur das "
                                      "Verlegen und das Verlegematerial."),
    "fliesen_folgt": ("exkl", "Fliesen- und Malerarbeiten danach sind nicht im Preis."),
    "folgeschaeden": ("exkl", "Trocknung und Folgeschäden an Wand oder Boden sind nicht im Preis."),
    "e_befund": ("exkl", "Eine Prüfung der ganzen Elektroanlage ist nicht im Preis."),
    "foerderung": ("exkl", "Die Abwicklung einer Förderung ist nicht im Preis."),
    "oeltank_nicht_enthalten": ("exkl", "Das Entleeren und Entsorgen des alten Öltanks ist nicht "
                                        "im Preis."),
    "laibung_nacharbeit": ("exkl", "Die Laibungen werden nachgearbeitet, das Ausmalen ist nicht im Preis."),
    "altbauteil_entsorgung": ("inkl", "Ausbau und Entsorgung der alten Teile sind im Preis."),
    "altgeraet_entsorgung": ("inkl", "Die Entsorgung des alten Geräts ist im Preis."),
    "asbest_vor_1990": ("risiko", "In Böden und Klebern vor 1990 kann Asbest sein. Dann ist "
                                  "vorher eine Probe nötig; eine Sanierung ist nicht im Preis."),
    "dickbett_mehraufwand": ("risiko", "Was unter dem alten Belag liegt, sieht man erst beim "
                                       "Abbruch. Mehraufwand wird nach Aufwand verrechnet."),
    "altbau_leitungen": ("risiko", "In Altbauten liegen Leitungen oft nicht nach Norm. Nötige "
                                   "Anpassungen werden nach Aufwand verrechnet."),
}

# Wave E P07-data-boden-fliesen: the screed the FBH and the screed removal
# point to, the refresh after sanding, buyer words for the new notes.
for _k, _rows in {
    "abriss.estrich": [_x("estrich.verlegen", "Nach dem Abbruch neuen Estrich einbringen.")],
    "boden.parkett_schleifen": [
        _x("boden.parkett_auffrischen", "Den geschliffenen Boden später ohne Schleifen auffrischen.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
assert "estrich_folgt" not in NOTE_TARGETS
NOTE_TARGETS["estrich_folgt"] = "estrich.verlegen"
BUYER_NOTES.update({  # Bau audit
    "asbest_altbau": ("risiko", "In älteren Häusern kann Asbest verbaut sein. Nennen Sie uns bitte "
                                "das Baujahr. Eine Probe und eine Sanierung sind nicht im Preis."),
    "anstrich_extra": ("exkl", "Das Streichen danach ist nicht im Preis."),
    "wc_element_extra": ("exkl", "Das WC-Element und der Installateur sind nicht im Preis."),
    "trocknung_vorher": ("vorbereitung", "Das Leck muss behoben und die Wand trocken sein. Die "
                                         "Trocknung ist nicht im Preis."),
    "haus_leitungen": ("vorbereitung", "Strom, Gas und Wasser müssen vor Beginn abgemeldet sein."),
    "haus_richtwert": ("risiko", "Der Preis ist ein Richtwert. Verbindlich wird er nach einer "
                                 "Besichtigung."),
    "bad_wasser_ab": ("vorbereitung", "Danach ist das Bad nicht benutzbar. Ohne zweites WC "
                                      "brauchen Sie eine Ersatzlösung."),
    "aussenwand_umfang": ("exkl", "Fundament, Putz, Dämmung, Fenster und Türen sind nicht im "
                                  "Preis."),
    "riss_ursache": ("risiko", "Bewegt sich der Riss noch, kommt er wieder. Ein Gutachter ist "
                               "nicht im Preis."),
    "kellergraben_umfang": ("exkl", "Überschüssige Erde und eine Sicherung der Grube sind nicht "
                                    "im Preis."),
})
for _k, _row in {
    "belag_enthalten": ("inkl", "Der Bodenbelag ist im Preis, samt Verlegen und Verlegematerial."),
    "moebel_boden": ("vorbereitung", "Bitte räumen Sie den Raum vorher leer; Möbelrücken ist "
                                     "nicht im Preis."),
}.items():
    assert _k not in BUYER_NOTES, _k
    BUYER_NOTES[_k] = _row

# ── Version axis: Gut / Besser / Best ───────────────────────────────────
def _v(value, name_de, spec_de):
    return {"value": value, "name_de": name_de, "spec_de": spec_de}


VERSION_AXIS = {
    "fenster.tausch": {"question": "rahmen", "versions": [
        _v("kunststoff", "Gut", "Kunststoffrahmen"),
        _v("holz", "Besser", "Holzrahmen"),
        _v("holz_alu", "Best", "Holz-Alu-Rahmen")]},
    "dach.rinne": {"question": "ri_material", "versions": [
        _v("kunststoff", "Gut", "Kunststoffrinne"),
        _v("zink", "Besser", "Titanzinkrinne"),
        _v("kupfer", "Best", "Kupferrinne")]},
    "maler.wdvs": {"question": "daemmstoff", "versions": [
        _v("eps", "Gut", "EPS-Dämmung"),
        _v("mineralwolle", "Besser", "Mineralwolle-Dämmung"),
        _v("holzfaser", "Best", "Holzfaser-Dämmung")]},
}


# Wave E P10-data-elektrik ────────────────────────────────────────────────
# elektrik-02: the notes that push the electrical connection out of a
# Klima, Wärmepumpe, Markise, Tor or Boiler quote name the job that prices
# it; elektrik-07: the critical Nullung note names the room rewiring;
# elektrik-04/-13/-17: the Zählerschrank and Stromkreis notes their jobs.
_P10_NOTE_TARGETS = {
    "klima_elektro_bauseits": "elektrik.geraete_zuleitung",
    "stromanschluss_bauseits": "elektrik.geraete_zuleitung",
    "elektro_festanschluss": "elektrik.geraete_zuleitung",
    "elektro_anschluss": "elektrik.geraete_zuleitung",
    "klassische_nullung": "elektrik.raum_neu_verkabeln",
    "zaehlerschrank_alt": "elektrik.zaehlerschrank",
    "nb_zaehlerschrank": "elektrik.zaehlerschrank",
    "ir_stromkreis": "elektrik.verteiler_klein",
}
assert not set(_P10_NOTE_TARGETS) & set(NOTE_TARGETS)
NOTE_TARGETS.update(_P10_NOTE_TARGETS)
_P10_CROSS_SELL = {
    "elektrik.infrarotheizung": [
        _x("elektrik.verteiler_klein", "Ein eigener Stromkreis für die Heizpaneele.")],
    "elektrik.nachtspeicher_demontage": [
        _x("elektrik.infrarotheizung", "Statt der Nachtspeicher: Infrarot-Heizpaneele."),
        _x("heizung.waermepumpe", "Statt der Nachtspeicher: eine Wärmepumpe.")],
    "elektrik.neubau_haus": [
        _x("elektrik.zaehlerschrank", "Zählerschrank für den Neubau."),
        _x("elektrik.datendose", "Netzwerkdosen in den Wohnräumen."),
        _x("elektrik.rauchmelder", "Rauchwarnmelder für Schlafräume und Flure.")],
    "elektrik.blitzschutz": [
        _x("elektrik.blitzschutz_pruefung", "Wiederkehrende Prüfung der neuen Anlage.")],
    "solar.pv_dach": [
        _x("elektrik.blitzschutz", "Blitz- und Überspannungsschutz für Haus und PV-Anlage.")],
    "elektrik.alarmanlage": [
        _x("elektrik.videoueberwachung", "Kameras zur Alarmanlage.")],
    "elektrik.videoueberwachung": [
        _x("elektrik.alarmanlage", "Eine Alarmanlage zu den Kameras.")],
}
# Merge of Wave E P09b and P10: both cross-sell from the PV roof, so P10's
# follow-up joins P09b's list instead of replacing it.
_P10_PV = _P10_CROSS_SELL.pop("solar.pv_dach")
assert not set(_P10_CROSS_SELL) & set(CROSS_SELL)
CROSS_SELL.update(_P10_CROSS_SELL)
CROSS_SELL["solar.pv_dach"] = [*CROSS_SELL["solar.pv_dach"], *_P10_PV]
# ── end Wave E P10-data-elektrik ──

# Elektrik audit (1 January 2027). § 35a EStG, BMF-Schreiben 9.11.2016: Rdnr.
# 21 "Handwerkliche Tätigkeiten im Rahmen einer Neubaumaßnahme sind nicht
# begünstigt"; the work must be for a household, so the checks of a business
# do not count either. Where an answer decides it, the class hangs on the
# answer (`TAX_35A_BY_ANSWER`, read with the estimate's own answers).
for _k in ("elektrik.neubau_haus", "elektrik.geraetepruefung", "elektrik.baustrom",
           "elektrik.notlicht_pruefung"):
    assert _k not in TAX_35A_CLASS, _k
    TAX_35A_CLASS[_k] = "none"
TAX_35A_BY_ANSWER = {
    "elektrik.blitzschutz": {"bs_anlass": {"neubau": "none"}},
    "elektrik.e_befund": {"objekt": {"gewerbe": "none"}},
}
_AUDIT_ELEKTRIK_CROSS_SELL = {
    "elektrik.e_befund": [
        _x("elektrik.regie", "Gefundene Mängel nach Stunden beheben lassen.",
           el_arbeit="maengel"),
        _x("elektrik.erdung", "Fehlt die Erdung, einen Tiefenerder nachrüsten.",
           er_anlass="befund")],
    "elektrik.gartenbeleuchtung": [
        _x("elektrik.erdkabel", "Ein Erdkabel zum Gartenhaus im selben Zug verlegen.")],
    "elektrik.erdkabel": [
        _x("elektrik.gartenbeleuchtung", "Gleich Leuchten am Weg mit anschließen.")],
    "elektrik.pv_anschluss": [
        _x("elektrik.pv_check", "Die Anlage später regelmäßig prüfen lassen."),
        _x("elektrik.notstrom", "Strom auch bei einem Netzausfall.")],
    "elektrik.wechselrichter": [
        _x("elektrik.pv_check", "Die Anlage später regelmäßig prüfen lassen.")],
    "elektrik.treppenhauslicht": [
        _x("elektrik.notlicht_pruefung", "Notleuchten im Haus gleich mitprüfen.")],
}
assert not set(_AUDIT_ELEKTRIK_CROSS_SELL) & set(CROSS_SELL)
CROSS_SELL.update(_AUDIT_ELEKTRIK_CROSS_SELL)
CROSS_SELL["elektrik.wallbox"] = [
    *CROSS_SELL["elektrik.wallbox"],
    _x("elektrik.erdkabel", "Der Graben samt Erdkabel bis zum Stellplatz.", ek_kabel="5x6")]
_AUDIT_ELEKTRIK_TARGETS = {
    "erdarbeiten_extra": "elektrik.erdkabel", "graben_nicht_enthalten": "elektrik.erdkabel",
    "notstrom_erdung": "elektrik.erdung", "notlicht_getrennt": "elektrik.notlicht_pruefung",
    "uess_de": "elektrik.ueberspannungsschutz",
}
assert not set(_AUDIT_ELEKTRIK_TARGETS) & set(NOTE_TARGETS)
NOTE_TARGETS.update(_AUDIT_ELEKTRIK_TARGETS)
# ── end Elektrik audit ──


# Wave E P13-data-garten. § 35a: bed care and shrub cutting are
# Gartenpflegearbeiten like mowing and hedge cutting (the BMF letter's
# list above); the new building work in the garden stays "handwerker".
# Cross-sell: the job a pro offers next, where both exist (follow-ups).
for _k in ("garten.beetpflege", "garten.strauchschnitt"):
    assert _k not in TAX_35A_CLASS, _k
    TAX_35A_CLASS[_k] = "haushaltsnah"
_P13_CROSS_SELL = {
    "garten.baumfaellung": [
        _x("garten.stubbenfraesen", "Den Baumstumpf gleich mit ausfräsen lassen."),
        _x("garten.baum_pflanzen", "An der Stelle einen neuen Baum pflanzen lassen.")],
    "garten.pflaster": [
        _x("garten.pflaster_reinigung", "Die Fläche später regelmäßig reinigen lassen.")],
    # garten.terrasse_holz → maler.holzschutz: P06 sets the same follow-up
    # (its block above), so it is not repeated here (merge of P06 and P13).
    "garten.bewaesserung": [
        _x("garten.zisterne", "Das Regenwasser aus einer Zisterne zum Gießen nutzen.")],
    "garten.garten_roden": [
        _x("garten.gruenschnitt_abholung", "Den Grünschnitt abholen und entsorgen lassen."),
        _x("garten.rollrasen", "Auf der geräumten Fläche Rollrasen verlegen lassen.")],
    "garten.hecke_roden": [
        _x("garten.sichtschutz", "Statt der Hecke einen Sichtschutz setzen lassen.")],
    "garten.maehroboter_installation": [
        _x("garten.vertikutieren", "Den Rasen vor dem Start vertikutieren lassen.")],
    "garten.beetpflege": [
        _x("garten.hecke_schnitt", "Die Hecke im selben Pflegetermin schneiden lassen.")],
}
for _k, _rows in _P13_CROSS_SELL.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows

# Garten audit. BMF 9.11.2016, Anlage 1: Gartenpflegearbeiten (Rasenmähen,
# Heckenschneiden) are haushaltsnah, Gartengestaltung is a Handwerkerleistung,
# Entsorgung as the main service is not favoured at all. A grave is not in
# the household, and a plan is no work in it.
for _k, _v in {
        "garten.vertikutieren": "haushaltsnah", "garten.baumschnitt": "haushaltsnah",
        "garten.stunde": "haushaltsnah", "garten.rasen_duengen": "haushaltsnah",
        "garten.winterfest": "haushaltsnah", "garten.wiese_maehen": "haushaltsnah",
        "garten.grabpflege": "none", "garten.gartenplanung": "none",
        "garten.gruenschnitt_abholung": "none"}.items():
    assert _k not in TAX_35A_CLASS, _k
    TAX_35A_CLASS[_k] = _v
TAX_35A_BY_ANSWER["garten.stunde"] = {"gs_arbeit": {"bau": "handwerker"}}
_AUDIT_GARTEN_CROSS_SELL = {
    "garten.vertikutieren": [
        _x("garten.rasen_duengen", "Den Rasen danach düngen und nachsäen lassen.")],
    "garten.pool": [
        _x("garten.platten_verlegen", "Den Weg rund um den Pool mit Platten belegen lassen.")],
    "garten.teich": [
        _x("garten.teich_pflege", "Den Teich einmal im Jahr reinigen lassen.")],
    "garten.zaun": [
        _x("garten.gartentor", "Ein weiteres Gartentor dazu setzen lassen.")],
    "garten.stuetzmauer": [
        _x("garten.gelaende_modellieren", "Das Gelände an der Mauer angleichen lassen.")],
    "garten.gartenhaus": [
        _x("garten.platten_verlegen", "Einen Weg zum Gartenhaus legen lassen.")],
    "garten.stubbenfraesen": [
        _x("garten.strauch_roden", "Alte Sträucher im selben Termin ausgraben lassen.")],
    "garten.strauch_roden": [
        _x("garten.straeucher_pflanzen", "An der Stelle neue Sträucher pflanzen lassen.")],
    "garten.pflaster_reparatur": [
        _x("garten.pflaster_reinigung", "Die ganze Fläche danach reinigen lassen.")],
    "garten.gartenplanung": [
        _x("garten.beet_anlegen", "Die geplanten Beete anlegen lassen.")],
    "garten.baumkontrolle": [
        _x("garten.baumschnitt", "Empfohlene Schnitte gleich ausführen lassen.")],
    "garten.gelaende_modellieren": [
        _x("garten.rasen_neu", "Auf der fertigen Fläche Rasen säen lassen.")],
    "garten.winterfest": [
        _x("garten.bewaesserung_wartung", "Die Bewässerung im selben Termin einwintern lassen.")],
}
assert not set(_AUDIT_GARTEN_CROSS_SELL) & set(CROSS_SELL)
CROSS_SELL.update(_AUDIT_GARTEN_CROSS_SELL)
CROSS_SELL["garten.hecke_roden"] = [
    *CROSS_SELL["garten.hecke_roden"],
    _x("garten.zaun", "Statt der Hecke einen Zaun setzen lassen.")]
# ── end Garten audit ──

# ── Sanitär audit ──
# § 35a EStG: the trade's default (Handwerkerleistung) fits every new job.
_AUDIT_SANITAER_CROSS_SELL = {
    "sanitaer.druckminderer": [
        _x("sanitaer.wasserfilter_wartung", "Den Filter zweimal im Jahr warten lassen."),
        _x("sanitaer.enthaertung", "Bei hartem Wasser zusätzlich eine Enthärtungsanlage einbauen.")],
    "sanitaer.kanalreinigung": [
        _x("sanitaer.rueckstausicherung", "Den Keller vor Rückstau aus dem Kanal schützen.")],
    "sanitaer.gaspruefung": [
        _x("sanitaer.therme_wartung", "Die Therme im selben Termin warten lassen.")],
    "sanitaer.trocknung": [
        _x("sanitaer.leckortung", "Ist die Ursache noch offen, zuerst das Leck orten lassen.")],
    "sanitaer.rohrbruch": [
        _x("sanitaer.trocknung", "Nasse Wände und Böden nach der Reparatur trocknen lassen.")],
}
assert not set(_AUDIT_SANITAER_CROSS_SELL) & set(CROSS_SELL)
CROSS_SELL.update(_AUDIT_SANITAER_CROSS_SELL)
NOTE_TARGETS.update({"leck_ort_unbekannt": "sanitaer.leckortung",
                     "hebeanlage_grauwasser": "sanitaer.hebeanlage_wartung"})
BUYER_NOTES.update({
    "vorwand_tausch": ("exkl", "Die Wand hinter dem WC wird geöffnet. Fliesen und Malen danach "
                               "sind nicht im Preis."),
    "oeffnung_ohne_schliessen": ("exkl", "Die Wand oder der Boden wird geöffnet. Schließen, "
                                         "Fliesen und Malen sind nicht im Preis."),
    "gasgeruch": ("risiko", "Bei Gasgeruch: kein Licht schalten, Fenster öffnen, Haus verlassen "
                            "und von draußen den Gasnotdienst rufen. In Österreich: 128."),
    "gas_reparatur": ("exkl", "Im Preis sind Prüfung und Befund. Eine Reparatur wird extra "
                              "angeboten."),
    "rohinst_umfang": ("exkl", "Im Preis sind die Leitungen. WC, Waschbecken, Armaturen und "
                               "Fliesen kommen extra."),
    "versetzen_umfang": ("exkl", "Fliesen und Malen danach sind nicht im Preis."),
    "trocknung_strom": ("vorbereitung", "Die Geräte laufen mit Ihrem Strom; er ist nicht im "
                                        "Preis."),
    "trocknung_ursache": ("vorbereitung", "Das Leck muss vorher repariert sein. Die Reparatur "
                                          "ist nicht im Preis."),
    "duschwc_strom": ("vorbereitung", "Neben dem WC muss eine Steckdose sein. Eine neue Leitung "
                                      "ist nicht im Preis."),
    "fallstrang_faserzement": ("risiko", "In sehr alten Rohren kann Asbest sein. Dann ist vorher "
                                         "eine Probe nötig; der Ausbau ist nicht im Preis."),
})
# ── end Sanitär audit ──

# ── Heizung audit ──
# § 35a EStG: the trade's default (Handwerkerleistung) fits every new job;
# sweeping, measuring and the Feuerstättenschau are named as such.
for _k, _rows in {
    "heizung.pumpe": [
        _x("heizung.hydraulischer_abgleich", "Die neue Pumpe gleich auf die Heizkörper abstimmen.")],
    "heizung.fbh_spuelen": [
        _x("heizung.einzelraum", "Danach jeden Raum einzeln regeln."),
        _x("heizung.hydraulischer_abgleich", "Hydraulischer Abgleich für einen effizienten Betrieb.")],
    "heizung.kessel_tausch": [
        _x("heizung.wartung", "Jährliche Wartung des neuen Kessels.", hw_typ="gas"),
        _x("heizung.heizungswasser", "Das Heizungswasser vor dem Füllen prüfen lassen.")],
    "heizung.fernwaerme": [
        _x("heizung.oeltank_entsorgen", "Den alten Öltank gleich mit entsorgen lassen."),
        _x("heizung.thermostatventile", "Alte Thermostatventile gleich mit erneuern.")],
    "heizung.edelstahlkamin": [
        _x("heizung.kaminofen", "Den Kaminofen gleich mit anschließen lassen.")],
    "heizung.kaminofen": [
        _x("heizung.ofen_reinigen", "Den Ofen jedes Jahr reinigen lassen.")],
    "heizung.solarthermie": [
        _x("heizung.solarthermie_wartung", "Regelmäßige Wartung der neuen Solaranlage.")],
    "rauchfangkehrer.kamera": [
        _x("rauchfangkehrer.ausschlagen", "Harten Ruß im Kamin entfernen lassen.")],
    "rauchfangkehrer.kehrung_tarif": [
        _x("rauchfangkehrer.ofen_reinigen", "Den Ofen im selben Termin reinigen lassen.")],
    "solar.pv_flachdach": [
        _x("solar.anlagencheck", "Regelmäßiger Anlagencheck der neuen PV-Anlage."),
        _x("solar.pv_reinigung", "Die Module später reinigen lassen.")],
    "solar.pv_umbau": [
        _x("solar.pv_reinigung", "Die Module vor der Montage reinigen lassen.")],
    "solar.pv_stoerung": [
        _x("solar.wechselrichter", "Ist der Wechselrichter defekt, das Gerät tauschen.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
# A solar firm does not see the electrician's check: its own twin.
CROSS_SELL["solar.pv_dach"] = [
    *CROSS_SELL["solar.pv_dach"],
    _x("solar.anlagencheck", "Regelmäßiger Anlagencheck der neuen PV-Anlage.")]
CROSS_SELL["solar.pv_reinigung"] = [
    *CROSS_SELL["solar.pv_reinigung"],
    _x("solar.anlagencheck", "Beim Reinigungstermin gleich die Anlage prüfen lassen.")]
NOTE_TARGETS.update({"pv_stoerung_teile": "solar.wechselrichter",
                     "geruest_hoch": "geruest.standard"})
BUYER_NOTES.update({
    "warmwasser_nicht_enthalten": ("exkl", "Ein Speicher für das Warmwasser ist nicht im Preis."),
    "wp_genehmigung": ("vorbereitung", "Für Bohrung oder Brunnen braucht es meist eine "
                                       "Bewilligung. Sie ist nicht im Preis."),
    "fbh_trocken_last": ("exkl", "Die Platten über der Heizung sind nicht im Preis."),
    "fernwaerme_versorger": ("exkl", "Die Anschlussgebühr und das Graben verrechnet der "
                                     "Fernwärmeversorger."),
    "abnahme_maengel": ("exkl", "Ein zweiter Termin nach einer Reparatur ist nicht im Preis."),
    "kaminbrand_sperre": ("risiko", "Nach einem Kaminbrand bitte nicht heizen, bis der Kamin "
                                    "geprüft ist."),
    "ofen_kalt": ("vorbereitung", "Der Ofen muss kalt sein. Bitte am Vortag nicht mehr heizen."),
    "einzelraum_strom": ("vorbereitung", "Beim Verteiler muss eine Steckdose sein."),
    "flachdach_statik": ("vorbereitung", "Ob das Dach die Anlage trägt, muss ein Fachmann "
                                         "bestätigen. Das ist nicht im Preis."),
    "pv_sturm": ("risiko", "Lose Module und Kabel bitte nicht berühren."),
})
# ── end Heizung audit ──

# ── Dach audit (audit_dach.py): Dach, Gerüst, Metallbau ──
# Renting out a scaffold that the customer uses, or letting one stand
# longer, is rent and no labour in the household: no § 35a credit.
TAX_35A_CLASS.update({"geruest.fahrgeruest": "none", "geruest.verlaengerung": "none"})
for _k, _rows in {
    "dach.blechdach": [
        _x("dach.rinne", "Die Dachrinne gleich mit erneuern."),
        _x("dach.kamin_verblechen", "Den Kamin gleich neu verblechen.")],
    "dach.flachdach_reparatur": [
        _x("dach.flachdach", "Ist die Abdichtung alt, das ganze Flachdach sanieren."),
        _x("dach.wartung", "Das Flachdach jedes Jahr prüfen lassen.", dw_dachart="flachdach")],
    "dach.rinne_reparatur": [
        _x("dach.rinne", "Eine alte Rinne ganz erneuern statt flicken.")],
    "dach.notabdeckung": [
        _x("dach.reparatur", "Den Sturmschaden danach richtig reparieren.", dr_art="sturm")],
    "dach.dachstuhl": [
        _x("dach.ziegel_umdecken", "Das Dach gleich neu decken.")],
    "dach.pv_ab_auf": [
        _x("dach.ziegel_umdecken", "Das Dach neu decken, solange die Module unten sind.")],
    "dach.windbrett": [
        _x("dach.verblechung", "Das Brett mit Blech abdecken, dann muss es nicht gestrichen "
                               "werden.", bv_teil="ortgang")],
    "dach.ziegel_umdecken": [
        _x("dach.rinne", "Die Dachrinne gleich mit erneuern."),
        _x("dach.kamin_verblechen", "Den Kamin gleich neu verblechen."),
        _x("dach.windbrett", "Alte Windbretter gleich mit tauschen.")],
    "geruest.standard": [
        _x("geruest.verlaengerung", "Steht das Gerüst länger, die Standzeit verlängern.")],
    "geruest.dachfang": [
        _x("geruest.verlaengerung", "Steht das Gerüst länger, die Standzeit verlängern.")],
    "metallbau.tor": [
        _x("metallbau.zaun", "Den Zaun neben dem Tor gleich mit erneuern.")],
    "metallbau.balkon": [
        _x("metallbau.glasgelaender", "Ein Geländer aus Glas statt Stahl.")],
    "metallbau.stahltreppe": [
        _x("metallbau.handlauf", "Einen zweiten Handlauf an der Wand montieren.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
NOTE_TARGETS.update({"dach_nur_sicherung": "dach.reparatur", "geruest_falls_noetig": "geruest.standard"})
BUYER_NOTES.update({
    "dach_nur_sicherung": ("exkl", "Das Dach wird nur gesichert. Die Reparatur kommt danach und "
                                   "kostet extra."),
    "dach_werktag": ("vorbereitung", "Nachts oder am Wochenende wird nur gesichert. Neu gedeckt "
                                     "wird an einem Werktag."),
    "flachdach_nur_abdichtung": ("exkl", "Das alte Dach bleibt darunter. Es muss trocken sein."),
    "geruest_falls_noetig": ("exkl", "Ein Gerüst ist nicht im Preis."),
    "geruest_oeffentlich": ("vorbereitung", "Steht das Gerüst auf dem Gehweg, braucht es eine "
                                            "Bewilligung. Sie ist nicht im Preis."),
    "fenstergitter_fluchtweg": ("vorbereitung", "Bitte vorher klären, ob das Fenster ein "
                                                "Fluchtweg ist."),
    "ersatzteile_extra": ("exkl", "Ersatzteile sind nicht im Preis."),
    "pv_elektriker_bauseits": ("vorbereitung", "Den Elektriker für die PV-Anlage bestellen Sie "
                                               "selbst."),
    "schweissen_brandschutz": ("vorbereitung", "Bitte alles Brennbare rund um die Stelle "
                                               "wegräumen."),
})
# ── end Dach audit ──

# ── Bau audit (audit_bau.py): Trockenbau, Maurer, Abriss ──
# § 35a Abs. 4 EStG (gesetze-im-internet.de, opened 1.1.2027): only work "in
# einem ... Haushalt des Steuerpflichtigen". A grave is not one. The BMF's
# Anlage 1 names "Abriss eines baufälligen Gebäudes mit anschließendem
# Neubau" as not favoured, and a whole house is pulled down for that.
TAX_35A_CLASS.update({"steinmetz.grabmal_neu": "none", "steinmetz.nachbeschriftung": "none",
                      "steinmetz.grabmal_abbau": "none", "abriss.haus": "none"})
for _k, _rows in {
    "trockenbau.staenderwand": [
        _x("trockenbau.brandschutzwand", "Muss die Wand Feuer aufhalten, als Brandschutzwand "
                                         "ausführen.")],
    "trockenbau.trockenestrich": [
        _x("abriss.estrich", "Liegt noch alter Estrich, diesen vorher abbrechen.")],
    "trockenbau.decke_abhaengen": [
        _x("trockenbau.rasterdecke", "Im Büro oder Lokal als Rasterdecke, dann bleiben die "
                                     "Leitungen zugänglich.")],
    "maurer.durchbruch": [
        _x("maurer.oeffnung_zumauern", "Die alte Tür gleich zumauern."),
        _x("maurer.putz_ausbessern", "Schäden am Putz rundherum ausbessern.")],
    "maurer.gartenmauer": [
        _x("abriss.gartenmauer", "Die alte Mauer vorher abbrechen.")],
    "maurer.riss_sanieren": [
        _x("maurer.putz_ausbessern", "Losen Putz neben dem Riss gleich erneuern.")],
    "abriss.decke": [
        _x("trockenbau.decke_abhaengen", "Danach eine neue Decke aus Gipskarton einbauen.")],
    "abriss.putz": [
        _x("putz.innenputz", "Danach die Wände neu verputzen.")],
    "abriss.bad": [
        _x("abriss.estrich", "Den Estrich in den Nachbarräumen gleich mit entfernen.")],
    "abriss.gebaeude": [
        _x("abriss.betonplatte", "Die Zufahrt oder Terrasse daneben gleich mit abbrechen.")],
    "abriss.gartenmauer": [
        _x("maurer.gartenmauer", "Danach eine neue Gartenmauer mauern.")],
    "abriss.faserzement": [
        _x("asbest.probe_analyse", "Ist nicht klar, ob Asbest enthalten ist, zuerst eine Probe "
                                   "untersuchen.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
NOTE_TARGETS.update({"asbest_altbau": "asbest.probe_analyse", "aussenwand_daemmung": "putz.fassade_verputzen"})
# ── end Bau audit ──

# ── Holz audit (audit_holz.py): Fenster, Glaser, Tischler, Küche, Polster ──
# § 35a EStG covers only what is done in the household (BFH 13.05.2020, VI R
# 4/18): workshop lines carry `offsite`; an upholstered piece that goes to the
# workshop earns nothing at all, one done at home does. Planning is no
# Handwerkerleistung on its own.
TAX_35A_CLASS.update({k: "none" for k in (
    "polster.sofa", "polster.stuhl", "polster.sessel", "polster.auffrischen", "polster.kissen",
    "kueche.planung")})
TAX_35A_BY_ANSWER.update({
    "polster.sofa": {"ps_ort": {"vor_ort": "handwerker"}},
    "polster.stuhl": {"sz_ort": {"vor_ort": "handwerker"}},
    "polster.sessel": {"ss_ort": {"vor_ort": "handwerker"}},
    "polster.auffrischen": {"pa_ort": {"vor_ort": "handwerker"}},
    "polster.reparatur": {"pr_ort": {"werkstatt": "none", "bringt": "none"}},
    "tischler.massivholz_aufarbeiten": {"ma_ort": {"werkstatt": "none"}},
})
for _k, _rows in {
    "glaser.notverglasung": [_x("glaser.scheibe", "Danach die neue Scheibe einbauen.")],
    "glaser.duschwand": [_x("glaser.spiegel_nach_mass", "Den Spiegel gleich mit anfertigen.")],
    "fenster.raffstore": [
        _x("fenster.insektenschutz", "Insektenschutz beim selben Termin aufmessen.")],
    "fenster.reparatur": [
        _x("fenster.wartung", "Die übrigen Fenster gleich einstellen lassen."),
        _x("fenster.tausch", "Ist das Fenster alt, lohnt sich oft ein neues.")],
    "fenster.balkontuer_tauschen": [
        _x("fenster.rolladen", "Einen Rollladen gleich mit einbauen.", groesse="tuer"),
        _x("fenster.insektenschutz", "Insektenschutz für die neue Tür.", is_art="drehrahmen")],
    "fenster.kastenfenster_sanieren": [
        _x("fenster.innensonnenschutz", "Rollo oder Plissee passend zum Fenster.")],
    "fenster.sonnenschutz_reparatur": [
        _x("fenster.rollladen_motorisieren", "Den Rollladen gleich auf Motor umrüsten.")],
    "tischler.innentuer": [
        _x("tischler.tuerblatt_tauschen", "Ist die Zarge gut, nur das Türblatt tauschen.")],
    "tischler.innentuer_richten": [
        _x("tischler.tuerblatt_tauschen", "Ist das Blatt zu stark beschädigt, ein neues.")],
    "tischler.moebel_reparatur": [
        _x("tischler.massivholz_aufarbeiten", "Die Oberfläche gleich auffrischen.")],
    "tischler.holztreppe_neu": [
        _x("tischler.stufen_belegen", "Ist die Treppe tragfähig, nur die Stufen belegen.")],
    "kueche.rueckwand": [
        _x("kueche.arbeitsplatte_stein", "Die Arbeitsplatte gleich mit erneuern.")],
    "kueche.arbeitsplatte_stein": [
        _x("kueche.spuele_tauschen", "Die Spüle gleich mit tauschen."),
        _x("kueche.rueckwand", "Eine Rückwand passend zur Platte.")],
    "kueche.auffrischen": [
        _x("kueche.rueckwand", "Eine neue Rückwand gleich mit montieren.")],
    "kueche.reparatur": [
        _x("montage.kuechenfronten_tauschen", "Sind die Fronten verschlissen, neue montieren.")],
    "polster.stuhl": [
        _x("polster.sessel", "Den Sessel im selben Stoff beziehen.")],
    "polster.sessel": [
        _x("polster.sofa", "Das Sofa im selben Stoff beziehen.")],
    "polster.reparatur": [
        _x("polster.auffrischen", "Durchgesessene Sitze gleich aufpolstern.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
BUYER_NOTES.update({
    "laibung_extra": ("exkl", "Verputzen, Ausmalen und eine größere Maueröffnung sind nicht im Preis."),
    "wdvs_konsolen": ("risiko", "An einer gedämmten Wand braucht es besondere Halterungen; sie kosten extra."),
    "hoehe_hilfsmittel": ("exkl", "Gerüst und Hebebühne sind nicht im Preis."),
    "foerderung_sonnenschutz_wien": ("vorbereitung", "In Wien kann es für Sonnenschutz außen eine Förderung geben; bitte vorher bei der MA 50 fragen."),
    "scheibe_werktag": ("inkl", "Zuerst wird die Öffnung gesichert, die neue Scheibe kommt an einem Werktag."),
    "tuer_rc_aufpreis": ("exkl", "Der Aufpreis für mehr Einbruchschutz ist nicht im Preis."),
    "tor_breite_aufmass": ("risiko", "Für Tore über 3 m Breite gibt es den Preis nach dem Aufmaß."),
    "schiebetuer_wand": ("exkl", "Das Öffnen der Wand, Verputzen und Ausmalen sind nicht im Preis."),
    "zarge_bleibt": ("risiko", "Der Türrahmen bleibt und muss gerade und fest sein."),
    "kueche_mass_umfang": ("exkl", "Elektrogeräte, Spüle, Armatur und neue Leitungen sind nicht im Preis."),
    "geraet_kunde": ("vorbereitung", "Bitte das neue Gerät besorgen und bereitstellen."),
    "kueche_anschluss": ("exkl", "Neue Wasser- oder Abflussleitungen sind nicht im Preis."),
    "waschtisch_umfang": ("exkl", "Waschbecken, Armatur und Wasseranschluss sind nicht im Preis."),
    "kuechenplanung_umfang": ("exkl", "Möbel, Geräte und Montage sind nicht im Preis."),
    "notverglasung_vorlaeufig": ("exkl", "Die neue Scheibe ist nicht im Preis."),
    "duschwand_umfang": ("exkl", "Duschwanne und Fliesen sind nicht im Preis."),
    "polster_gestell": ("risiko", "Schäden am Gestell sieht man oft erst nach dem Öffnen."),
})
NOTE_TARGETS.update({"notverglasung_vorlaeufig": "glaser.scheibe"})
# ── end Holz audit ──

# ── Fliesen/Boden audit (audit_fliesenboden.py) ──
import audit_fliesenboden as _audit_fliesenboden  # noqa: E402
TAX_35A_CLASS.update(_audit_fliesenboden.TAX_35A)
for _k, _rows in _audit_fliesenboden.CROSS_SELL.items():
    CROSS_SELL[_k] = CROSS_SELL.get(_k, []) + [_x(*r) for r in _rows]
BUYER_NOTES.update({
    "asbest_vor_1993": ("risiko", "In Böden und Klebern von Häusern mit Baubeginn vor November 1993 "
                                  "kann Asbest sein. Nennen Sie uns bitte das Baujahr. Eine Probe und "
                                  "eine Sanierung sind nicht im Preis."),
    "abdichtung_wand_fehlt": ("exkl", "Die Abdichtung der Wand ist noch nicht im Preis. Wie groß ist "
                                      "die Fläche an Dusche und Wanne?"),
    "terrasse_abdichtung_bestand": ("exkl", "Eine neue Abdichtung unter dem Belag ist nicht im Preis."),
    "stelzlager_gefaelle": ("exkl", "Ein Gefälle unter den Platten ist nicht im Preis."),
    "dickbett_staerke": ("risiko", "Wie dick das alte Mörtelbett ist, sieht man erst beim Abbruch. "
                                   "Ist es sehr dick, kostet es mehr."),
    "parkett_genagelt": ("exkl", "Die Holzunterkonstruktion ist nicht im Preis."),
})
BUYER_NOTES.update(_audit_fliesenboden.BUYER_NOTES)
NOTE_TARGETS.update({"asbest_vor_1993": "asbest.probe_analyse",
                     "abdichtung_wand_fehlt": "fliesen.abdichtung",
                     "restfeuchte_messung": "boden.belegreife",
                     "tuerblatt_kuerzen": "boden.tueren_kuerzen",
                     "terrasse_abdichtung_bestand": "fliesen.balkon_sanierung"})
NOTE_TARGETS.update(_audit_fliesenboden.NOTE_TARGETS)
# ── end Fliesen/Boden audit ──

# ── Service audit (audit_service.py): Reinigung, KFZ, Fahrrad, Gutachter ──
import audit_service as _audit_service  # noqa: E402
TAX_35A_CLASS.update(_audit_service.TAX_35A)
for _k, _rows in _audit_service.CROSS_SELL.items():
    CROSS_SELL[_k] = CROSS_SELL.get(_k, []) + [_x(*r) for r in _rows]
BUYER_NOTES.update(_audit_service.BUYER_NOTES)
NOTE_TARGETS.update(_audit_service.NOTE_TARGETS)
# ── end Service audit ──

# ── Montage audit (audit_montage.py): Montage and Umzug ──
# BMF 9.11.2016, Anlage 1: "Umzugsdienstleistungen für Privatpersonen" are
# favoured (Rdnr. 3: haushaltsnahe Dienstleistung); Sperrmüllabfuhr is not,
# and Rdnr. 12 leaves out work whose point is the disposal. Storage, rent, an
# authority's fee and an office are no work in the household. A piece of
# furniture moved on its own is not a removal, so it claims nothing.
TAX_35A_CLASS.update({k: "haushaltsnah" for k in (
    "umzug.wohnung", "umzug.klavier", "umzug.helfer_kleintransport", "umzug.team_stunde",
    "umzug.einpackservice")})
TAX_35A_CLASS.update({k: "none" for k in (
    "umzug.entruempelung", "umzug.einlagerung", "umzug.buero", "umzug.halteverbot",
    "umzug.moebellift", "umzug.einzeltransport")})
for _k, _rows in {
    "umzug.team_stunde": [
        _x("umzug.halteverbot", "Platz für den Lkw direkt vor dem Haus."),
        _x("umzug.einpackservice", "Den Hausrat vorher einpacken lassen.")],
    "umzug.einzeltransport": [
        _x("umzug.moebel_ab_aufbau", "Große Möbel zerlegen und wieder aufbauen.")],
    "umzug.buero": [
        _x("umzug.halteverbot", "Platz für den Lkw direkt vor dem Haus."),
        _x("umzug.entruempelung", "Alte Büromöbel gleich entsorgen.")],
    "umzug.kueche": [
        _x("montage.kueche_abbau", "Kommt die Küche nicht mit, abbauen und entsorgen.")],
    "umzug.moebellift": [
        _x("umzug.halteverbot", "Der Lift braucht einen freien Platz vor dem Haus.")],
    "umzug.moebel_ab_aufbau": [
        _x("umzug.kueche", "Die Küche gleich mit ab- und aufbauen.")],
    "montage.kueche_abbau": [
        _x("montage.kueche", "Die neue Küche gleich montieren.")],
    "montage.badmoebel": [
        _x("montage.bilder_spiegel", "Spiegel und Bilder gleich aufhängen.")],
    "montage.bilder_spiegel": [
        _x("montage.regal", "Regale beim selben Termin montieren."),
        _x("montage.gardinen_sonnenschutz", "Vorhangstangen beim selben Termin.")],
    "montage.plissee_rollo": [
        _x("montage.fliegengitter", "Fliegengitter beim selben Termin montieren.")],
    "montage.gartenbausatz": [
        _x("montage.garten_klein", "Gartenmöbel und Grill gleich mit aufbauen.")],
}.items():
    assert _k not in CROSS_SELL, _k
    CROSS_SELL[_k] = _rows
CROSS_SELL["umzug.wohnung"] = CROSS_SELL["umzug.wohnung"] + [
    _x("umzug.kueche", "Die Küche beim Umzug mitnehmen.")]
BUYER_NOTES.update({
    "versicherung_angebot": ("exkl", "Die zusätzliche Versicherung ist noch nicht im Preis."),
    "stimmen_angebot": ("exkl", "Das Stimmen ist noch nicht im Preis."),
    "packmaterial_angebot": ("exkl", "Kartons und Packmaterial sind noch nicht im Preis."),
    "helfer_anfahrt": ("exkl", "Die Anfahrt ist nicht im Preis und wird vorher vereinbart."),
    "hoehe_hilfsmittel_aussen": ("exkl", "Gerüst und Hubsteiger sind nicht im Preis."),
    "team_mindestdauer": ("risiko", "Bezahlt wird die Zeit vor Ort, mindestens zwei bis drei Stunden."),
    "buero_it": ("exkl", "Um Server und Netzwerk kümmert sich Ihre IT-Betreuung."),
    "packservice_umfang": ("vorbereitung", "Bitte Wertsachen, Dokumente und Medikamente selbst einpacken."),
    "moebellift_stellplatz": ("exkl", "Ein freier Platz vor dem Haus ist nötig; das Halteverbot ist nicht im Preis."),
    "halteverbot_frist": ("vorbereitung", "Bitte früh bestellen: Die Behörde braucht Vorlauf."),
    "kueche_abklemmen": ("exkl", "Das Abklemmen des Herds ist nicht im Preis."),
    "spiegel_strom": ("exkl", "Der Stromanschluss ist nicht im Preis."),
    "bausatz_behoerde": ("vorbereitung", "Bitte vorher bei der Gemeinde fragen, ob eine Meldung nötig ist."),
    "bkw_zustimmung": ("vorbereitung", "Bitte vorher die Zustimmung von Vermieter oder Eigentümergemeinschaft einholen."),
    "bkw_register": ("vorbereitung", "Sie melden die Anlage selbst im Marktstammdatenregister an."),
})
NOTE_TARGETS.update({"moebellift_stellplatz": "umzug.halteverbot"})
# ── end Montage audit ──


def apply(jobs) -> None:
    """Write the job-level tables onto the jobs; fail on a name that is not a
    job, an answer the form does not offer, or a class that does not exist."""
    by_key = {j.key: j for j in jobs}
    problems = []
    for key, cls in TAX_35A_CLASS.items():
        if key not in by_key:
            problems.append(f"35a: {key} is not a job")
        elif cls not in TAX_35A_CLASSES:
            problems.append(f"35a: {key} class {cls!r}")
        else:
            by_key[key].tax_35a_class = cls
    for key, table in TAX_35A_BY_ANSWER.items():
        form = {q.key: q for q in by_key[key].guided_form} if key in by_key else {}
        for qk, row in table.items():
            offered = {str(v) for v, _ in form[qk].options} if qk in form else set()
            if set(row) - offered or set(row.values()) - TAX_35A_CLASSES:
                problems.append(f"35a: {key}/{qk} {row}")
        if key in by_key:
            by_key[key].tax_35a_by_answer = {q: dict(r) for q, r in table.items()}
    for key, rows in CROSS_SELL.items():
        if key not in by_key:
            problems.append(f"cross_sell: {key} is not a job")
            continue
        for r in rows:
            target = by_key.get(r["job_key"])
            if not target or target.hidden or r["job_key"] == key:
                problems.append(f"cross_sell: {key} -> {r['job_key']} is not an offered job")
                continue
            form = {q.key for q in target.guided_form}
            if set(r["answers_preset"]) - form - {"qty"}:
                problems.append(f"cross_sell: {key} -> {r['job_key']} presets unknown answers")
        by_key[key].cross_sell = [dict(r) for r in rows]
    for key, axis in VERSION_AXIS.items():
        job = by_key.get(key)
        q = job and next((x for x in job.guided_form if x.key == axis["question"]), None)
        if not q or q.type != "choice":
            problems.append(f"version_axis: {key}/{axis['question']} is not a choice question")
            continue
        offered = {str(v) for v, _ in q.options}
        values = [v["value"] for v in axis["versions"]]
        if len(values) != 3 or set(values) - offered or len(set(values)) != 3:
            problems.append(f"version_axis: {key} needs three answers the form offers")
        if str(q.default) not in values:
            problems.append(f"version_axis: {key} must include the default {q.default!r}")
        job.version_axis = {"question": axis["question"],
                            "versions": [dict(v) for v in axis["versions"]]}
    assert not problems, "links_gold.py:\n  " + "\n  ".join(problems)


def apply_notes(notes: dict, jobs) -> None:
    """Note targets and buyer wording onto the NOTES table (export.py).
    A target must be a job (market_at-11: a note pointing at nothing fails
    the build)."""
    by_key = {j.key: j for j in jobs}
    problems = []
    for key, target in NOTE_TARGETS.items():
        if key not in notes:
            problems.append(f"note target: {key!r} is not a note")
        elif target not in by_key or by_key[target].hidden:
            problems.append(f"note target: {key} -> {target!r} is not an offered job")
        else:
            notes[key]["target_job_key"] = target
    for key, (kind, text) in BUYER_NOTES.items():
        if key not in notes:
            problems.append(f"buyer note: {key!r} is not a note")
        elif kind not in BUYER_KINDS or not text:
            problems.append(f"buyer note: {key} kind {kind!r}")
        else:
            notes[key]["buyer_de"] = text
            notes[key]["buyer_kind"] = kind
    assert not problems, "links_gold.py notes:\n  " + "\n  ".join(problems)

# Maler audit: what usually follows, within the same trade.
_AUDIT_MALER = {
    "maler.kuechenfronten": [
        _x("maler.fliesen_lackieren", "Den Fliesenspiegel in der Küche gleich mit lackieren.")],
    "maler.schimmelsanierung": [
        _x("maler.klimaplatten", "Klimaplatten an der kalten Außenwand gegen neuen Schimmel.")],
    "maler.stuckleisten": [
        _x("maler.decke", "Die Decke nach der Montage streichen.")],
    "maler.treppe_lackieren": [
        _x("maler.treppenhaus", "Die Wände an der Treppe gleich mit streichen.")],
}
assert not set(_AUDIT_MALER) & set(CROSS_SELL)
CROSS_SELL.update(_AUDIT_MALER)

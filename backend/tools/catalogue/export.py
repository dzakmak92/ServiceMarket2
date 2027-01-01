import sys, json; sys.path.insert(0,'.')
from dataclasses import asdict
from alljobs import ALL_JOBS
from axes import CONDITION_AXES, ACCESS_AXES
from services.op_quantity import source_question
import words  # Wave D words: per-country labels, aliases, buyer questions
from schema import (COND_UPLIFT, COND_SETUP_ADD, ACCESS_UPLIFT, HOURLY,
                    HOURLY_NOTDIENST, DISPOSAL_PER_T, NOTDIENST_FACTORS,
                    MIN_CALLOUT_NET, CONTAINER_FEE)
from schema import NOTDIENST_FACTORS_BY_TRADE  # Wave E P03
from schema import CREW_RATES, MARKUP_PCT  # Wave E P03

import rate_meta  # noqa: E402 — dated constants and region factors (Wave D)

JOBS = ALL_JOBS

# Site-visit necessity is DECLARED, not derived.
#
# The first version derived it from the hi/lo spread, which looked principled
# and was wrong. At 64 job types the spread turns out to measure what share of
# the price is variable labour, not how hidden the preconditions are: window
# cleaning topped the list at x4.35 because it is small and setup-dominated,
# while a boiler swap looked certain at x1.84 only because an 1,800-2,900 EUR
# appliance swamps the labour variance. Deriving the flag from it would have
# sent a tradesperson to inspect a window and quote a Wärmepumpe blind.
#
# These are the jobs where a precondition that cannot be seen from a photo or
# a phone call changes the scope materially: concealed build-up, concealed
# services, structural involvement, or a measurement that must be exact before
# anything is fabricated.
SITE_VISIT = {
    "fliesen.entfernen_duennbett", "fliesen.entfernen_dickbett",   # bed type unknown
    "fliesen.grossformat",                                         # Ebenheitstoleranz
    "fliesen.terrasse", "fliesen.treppe",                          # Aufbau, Aufmaß
    "boden.belag_entfernen",                                       # what is underneath
    "boden.ausgleich",                                             # how far out of level
    "boden.parkett_schleifen",                                     # residual wear layer
    "abriss.estrich", "abriss.nichttragende_wand",                 # what is underneath
    "maurer.durchbruch", "maurer.wand_mauern",                     # structural
    "sanitaer.rohrbruch",                                          # leak location
    "elektrik.leitung_verlegen", "elektrik.verteiler",             # concealed services
    # Wave C: route and board capacity (elek-02), and a whole flat behind
    # its plaster (elek-05) — both were fixed-price and blind.
    "elektrik.wallbox", "elektrik.wohnung_neuinstallation",
    "maler.tapete_entfernen", "maler.fassade",                     # layers, substrate
    "maler.wdvs",                                                  # Sockel, Details, Bauphysik
    "maler.schimmelsanierung", "maler.schimmel_putz",              # extent and cause
    "maler.risse_sanieren",                                        # structural or not
    "maler.bodenbeschichtung",                                     # substrate moisture
    "maler.holzfenster_streichen",                                 # rot under the paint
    "maler.klimaplatten",                                          # cause of the damp, substrate
    "dach.ziegel_umdecken", "dach.flachdach", "dach.rinne",        # substructure
    "fenster.tausch", "fenster.rolladen", "fenster.markise",       # Aufmaß, anchorage
    "glaser.scheibe", "steinmetz.fensterbank",                     # Aufmaß
    "tischler.einbauschrank", "tischler.innentuer",                # Aufmaß
    "kueche.montage", "kueche.demontage",                          # Anschlüsse, Aufmaß
    "heizung.waermepumpe", "heizung.fussbodenheizung",             # Heizlast, Aufbauhöhe
    "heizung.kaminofen",                                           # Rauchfang, Abstände
    "garten.pflaster", "garten.pool", "garten.zaun",               # Untergrund, Leitungen
    "garten.baumfaellung", "garten.baumschnitt",                   # Standsicherheit, Fallraum
    "garten.mauer_gabione", "garten.treppe_aussen",                # Geländesprung, Aufmaß
    "garten.drainage", "garten.terrasse_holz",                     # Untergrund, Gefälle
    "garten.bewaesserung",                                         # Leitungen, Wasserdruck
    "solar.pv_dach",                                               # Dachstatik
    "polster.sofa",                                                # Gestellzustand
    "gutachter.bauschaden",                                        # the visit IS the job
    "umzug.wohnung", "umzug.entruempelung",                        # volume, access
    # The Montage/Reinigung templates that were added straight to the JSON
    # carried this flag by hand. It belongs here, where the reason is written
    # down: a kitchen and an awning are both Aufmaß work — the fabricated part
    # has to fit an opening nobody has measured — and what graffiti sits on
    # decides whether the paint comes off at all.
    "montage.kueche", "montage.markise", "reinigung.graffiti",
    # Wave E P09b: the roof and the tank's place (Solarthermie), the meter
    # cabinet and the inverter that is there (battery retrofit).
    "heizung.solarthermie", "solar.speicher_nachruesten",
    # Wave E P11-data-fenster-montage (fenster_tueren-21, -02/-03/-04/-10/-15,
    # handwerker_klein-04/-08): a door, gate or lift made to measure, a
    # worktop or fronts cut to the kitchen, an opening in a wall.
    "haustuer.tausch", "garagentor.tausch", "fenster.hebeschiebetuer",
    "fenster.raffstore", "fenster.sicherheitstuer", "barrierefrei.treppenlift",
    "barrierefrei.tuerverbreiterung", "montage.arbeitsplatte_tauschen",
    "montage.kuechenfronten_tauschen",
    # Wave E P13-data-garten (garten-07/-08/-09): a wall that holds a slope,
    # a pond and a tank in ground nobody has dug.
    "garten.stuetzmauer", "garten.teich", "garten.zisterne",
}
# Wave E P09a: a boiler room, a tank and a chimney nobody has seen.
SITE_VISIT |= {"heizung.pelletheizung", "heizung.oeltank_entsorgen",
           "heizung.kamin_sanieren", "heizung.fbh_fraesen"}

# geb-24, svc-17 (catalogue Wave D): `labour_variance` (with its
# `labour_variance_note`), `quote_mode` and `small_job_premium` were written
# here for every job and read by nothing. `quote_mode` was
# `site_visit_required` spelled a second way ("regie" exactly where that is
# True), and the estimator and the routes only echoed it; turning it into a
# Regie quote would change what the pro sends, which is a product decision
# and not a catalogue fix. `labour_variance` was meant to rank jobs for the
# rate learning (`pro_rates`), which ranks nothing; `small_job_premium` stopped
# being sent in mal-13. All three are gone from the file; the site-visit flag
# carries the one fact `quote_mode` held.

NOTES = {
  # inn-15: TRGS 519 is a German rule; the Austrian quote says the same
  # thing without citing it.
  "asbest_vor_1990": {"severity":"critical","de":"Bei Bauteilen vor 1990 kann der Kleber bzw. Bodenbelag Asbest enthalten. Vor Abbruch ist eine Materialanalyse erforderlich; Arbeiten nach TRGS 519 sind nicht im Angebot enthalten.",
                      "de_country":{"AT":"Bei Bauteilen vor 1990 kann der Kleber bzw. Bodenbelag Asbest enthalten. Vor Abbruch ist eine Materialanalyse erforderlich; eine Asbestsanierung ist nicht im Angebot enthalten."}},
  "statik_nicht_tragend": {"severity":"critical","de":"Angebot gilt für nichttragende Bauteile. Die Tragfähigkeit ist bauseits bzw. durch einen Statiker zu bestätigen."},
  # Wave D words (elek-17): in Germany the periodic test is sold as "E-Check".
  "e_befund": {"severity":"high","de":"Elektrobefund bzw. Anlagenprüfung nicht enthalten. Bestehende Leitungen werden als normgerecht angenommen.",
               "de_country":{"DE":"Eine Prüfung der Elektroanlage (E-Check) ist nicht enthalten. Bestehende Leitungen werden als normgerecht angenommen."}},
  # calc-08, geb-20: "Rauchfangkehrer" is the Austrian word; a German quote
  # names the Schornsteinfeger.
  "rauchfangkehrer": {"severity":"high","de":"Behördliche Abnahme und Rauchfangkehrer-Befund sind nicht enthalten.",
                      "de_country":{"DE":"Abnahme und Bescheinigung durch den Schornsteinfeger sind nicht enthalten."}},
  "gasleitung_normgerecht": {"severity":"high","de":"Bestehende Gasleitung, Abgasführung und Elektroanschluss werden als normgerecht und weiterverwendbar angenommen."},
  "dickbett_mehraufwand": {"severity":"high","de":"Aufbau nicht einsehbar. Bei Dickbett-Verlegung entsteht Mehraufwand, der nach tatsächlichem Aufwand verrechnet wird."},
  # fl-11: each country's quote names its own standard (AT ÖNORM B 3407,
  # DE DIN 18534); `de` keeps both for a quote without a country.
  "abdichtung_nassbereich": {"severity":"high","de":"Verbundabdichtung im Nassbereich nach ÖNORM B 3407 / DIN 18534 ist enthalten.",
                             "de_country":{"AT":"Verbundabdichtung im Nassbereich nach ÖNORM B 3407 ist enthalten.",
                                           "DE":"Verbundabdichtung im Nassbereich nach DIN 18534 ist enthalten."}},
  "untergrund_tragfaehig": {"severity":"medium","de":"Angebot gilt für tragfähigen, trockenen Untergrund. Risse, Schimmel oder nicht tragfähige Altanstriche sind nicht enthalten."},
  "untergrund_eben": {"severity":"medium","de":"Untergrund wird als eben und tragfähig angenommen. Ausgleichsarbeiten sind nicht enthalten."},
  "altbau_untergrund": {"severity":"medium","de":"Bei Altbauten ist der Untergrund oft nicht lot- und fluchtgerecht. Ausgleich nach Aufwand."},
  # Attached only when the customer said they supply the scaffold. It was
  # also printed for "Gerüst wird benötigt", telling the customer to supply
  # the very scaffold they had just asked the painter to bring (mal-02).
  "geruest_nicht_enthalten": {"severity":"medium","de":"Das Gerüst wird bauseits gestellt; Auf- und Abbau sowie Standzeit sind nicht im Angebot enthalten."},
  "moebel_bauseits": {"severity":"low","de":"Möbel werden bauseits ausgeräumt bzw. mittig gestellt und abgedeckt."},
  "staub": {"severity":"low","de":"Staubschutz und tägliche Grobreinigung sind enthalten. Feinreinigung nicht enthalten."},
  "altgeraet_entsorgung": {"severity":"low","de":"Entsorgung des Altgeräts ist enthalten."},
  "witterung": {"severity":"low","de":"Ausführung witterungsabhängig; Verzögerungen begründen keinen Preisnachlass."},
  # Printed only for the answers that surcharge it. As a fixed note it said
  # "mit dem angegebenen Prozentsatz kalkuliert" on jobs where the covering —
  # the thing that is cut — is not in the price at all.
  "verschnitt_muster": {"severity":"low","de":"Diagonal-, Muster- oder versetzte Verlegung erhöht Verlegeaufwand und Verschnitt. Der Mehraufwand ist im Preis berücksichtigt; bei beigestelltem Material ist die Mehrmenge bei der Bestellung einzuplanen."},
  "dehnungsfuge": {"severity":"low","de":"Dehnungsfugen werden nach Herstellervorgabe ausgeführt."},
  "raumklima": {"severity":"low","de":"Raumklima 18-24 °C und 45-65 % rel. Luftfeuchte sind bauseits sicherzustellen."},
  "absperrventil": {"severity":"low","de":"Funktionsfähiges Absperrventil wird vorausgesetzt."},
  "folgeschaeden": {"severity":"medium","de":"Trocknung und Folgeschäden (Maler, Boden) sind nicht enthalten."},
  # The mould job paints the wall again itself, so "Folgeschäden (Maler …)
  # nicht enthalten" contradicted its own last line.
  "wasserschaden_trocknung": {"severity":"medium","de":"Nach einem Wasserschaden muss das Bauteil vor der Sanierung ausgetrocknet sein. Eine technische Trocknung ist nicht enthalten."},
  "oeffnung_wand": {"severity":"medium","de":"Öffnen und Verschließen von Wand bzw. Boden ist enthalten; Oberflächenwiederherstellung nicht."},
  "abtransport": {"severity":"low","de":"Abtransport und Deponiegebühren sind kalkuliert. Den Stellplatz für die Mulde und eine eventuell nötige Genehmigung stellt der Auftraggeber.",
    "de_country":{"AT":"Abtransport und Deponiegebühren sind kalkuliert. Den Stellplatz für die Mulde und eine allfällige Genehmigung stellt der Auftraggeber.",
                  "DE":"Abtransport und Deponiegebühren sind kalkuliert. Den Stellplatz für die Mulde und eine gegebenenfalls nötige Genehmigung stellt der Auftraggeber."}},

  # ── added with the wide build ────────────────────────────────────────
  "statik_pflicht": {"severity":"critical","de":"Eingriffe in tragende Bauteile erfordern eine statische Berechnung und Freigabe. Diese ist nicht im Angebot enthalten und muss vor Arbeitsbeginn vorliegen."},
  "statik_dach": {"severity":"critical","de":"Die Tragfähigkeit der Dachkonstruktion für die Zusatzlast ist vor Montage nachzuweisen."},
  "leitungen_im_boden": {"severity":"critical","de":"Vor Grabarbeiten sind Leitungspläne einzuholen. Schäden an nicht eingemessenen Leitungen sind nicht vom Angebot gedeckt."},
  "leitungsortung": {"severity":"high","de":"Vor dem Bohren wird eine Leitungsortung durchgeführt. Für nicht ortbare Altleitungen wird keine Haftung übernommen."},
  "brandschutz_abstand": {"severity":"high","de":"Die vorgeschriebenen Sicherheitsabstände zu brennbaren Bauteilen sind einzuhalten; bauseits zu prüfen."},
  "genehmigung_bau": {"severity":"high","de":"Baubehördliche Genehmigung ist bauseits einzuholen und nicht im Angebot enthalten."},
  "genehmigung_strasse": {"severity":"high","de":"Genehmigung für die Nutzung öffentlichen Grundes ist bauseits einzuholen."},
  # The PV job prices "Inbetriebnahme und Anmeldung" as its own position; the
  # note said the Anmeldung was not included.
  "netzanmeldung": {"severity":"high","de":"Die Anmeldung der Anlage beim Netzbetreiber ist enthalten; Zählertausch und Entgelte des Netzbetreibers sind es nicht."},
  # Wave D words (eng-15): each country's quote names its own standard;
  # `de` keeps both for a quote without a country.
  "heizlastberechnung": {"severity":"high","de":"Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach ÖNORM H 7500 / DIN EN 12831 wird empfohlen.",
                         "de_country":{"AT":"Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach ÖNORM H 7500 wird empfohlen.",
                                       "DE":"Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach DIN EN 12831 wird empfohlen."}},
  "geruest_erforderlich": {"severity":"high","de":"Für diese Arbeiten ist ein Gerüst erforderlich; es ist nicht im Angebot enthalten."},
  "aufmass_vor_fertigung": {"severity":"high","de":"Fertigung erst nach Aufmaß vor Ort. Maßabweichungen zum Plan können den Preis ändern."},
  "absturzsicherung_norm": {"severity":"high","de":"Ausführung nach ÖNORM B 5371 / DIN 18065 (Geländerhöhe, Öffnungsweiten).",
                            "de_country":{"AT":"Ausführung nach ÖNORM B 5371 (Geländerhöhe, Öffnungsweiten).",
                                          "DE":"Ausführung nach DIN 18065 (Geländerhöhe, Öffnungsweiten)."}},
  "windklasse": {"severity":"medium","de":"Die Windwiderstandsklasse steht in den Unterlagen des Herstellers. Bei Sturm muss die Markise eingefahren werden."},
  "hydraulischer_abgleich": {"severity":"medium","de":"Hydraulischer Abgleich ist nicht enthalten und wird gesondert angeboten."},
  "anlage_entleeren": {"severity":"medium","de":"Die Heizungsanlage muss für die Arbeiten entleert werden; Wiederbefüllung ist enthalten."},
  "estrich_folgt": {"severity":"medium","de":"Der neue Estrich über der Heizung ist nicht enthalten. Er wird vom Estrichleger eingebaut."},
  "aufbauhoehe": {"severity":"medium","de":"Die erforderliche Aufbauhöhe ist bauseits sicherzustellen; Türen sind ggf. zu kürzen."},
  "gefaelle": {"severity":"medium","de":"Ausreichendes Gefälle zur Entwässerung wird vorausgesetzt."},
  "entwaesserung": {"severity":"medium","de":"Entwässerung und Anschluss an den Kanal sind nicht enthalten."},
  "unterbau_tragfaehig": {"severity":"medium","de":"Angebot gilt für tragfähigen Untergrund. Bodenaustausch bei nicht tragfähigem Untergrund nach Aufwand."},
  "laibung_nacharbeit": {"severity":"medium","de":"Das Nacharbeiten der Laibungen ist enthalten, Malerarbeiten nicht."},
  "wand_lot": {"severity":"medium","de":"Wände werden als lot- und fluchtgerecht angenommen; Ausgleich nach Aufwand."},
  "anschluesse_vorhanden": {"severity":"medium","de":"Wasser-, Abwasser- und Elektroanschlüsse werden an geeigneter Position als vorhanden angenommen."},
  "stromanschluss_bauseits": {"severity":"medium","de":"Bauseitiger Stromanschluss an geeigneter Stelle wird vorausgesetzt."},
  "schallschutz": {"severity":"medium","de":"Einhaltung der Schallschutzgrenzwerte am Aufstellort ist zu prüfen."},
  "standzeit": {"severity":"medium","de":"Die Grundmiete umfasst vier Wochen Standzeit; darüber hinaus wird wochenweise verrechnet."},
  "grenzabstand": {"severity":"medium","de":"Grenzabstände und Zustimmung des Nachbarn sind bauseits zu klären."},
  # audit: the dates are § 39 Abs. 5 Nr. 2 BNatSchG (dejure.org), a German
  # law; in Austria the Länder decide, so no date is printed there.
  "vogelschutz_zeitraum": {"severity":"medium","de":"Ob für starke Rückschnitte in der Brutzeit Einschränkungen gelten, regelt das Landesrecht; bitte vor Auftrag prüfen.",
                           "de_country":{"DE":"Zwischen 1. März und 30. September sind nur schonende Form- und Pflegeschnitte erlaubt; Hecken und Gebüsche dürfen nicht stark zurückgeschnitten werden (§ 39 BNatSchG)."}},
  "halteverbot": {"severity":"medium","de":"Halteverbotszonen sind bauseits zu beantragen; Kosten nicht enthalten."},
  # Wave C (svc-06): printed for the answer that orders the zone, which adds
  # its fee as a line.
  "halteverbot_enthalten": {"severity":"low","de":"Die Halteverbotszone an den angegebenen Adressen wird beantragt und aufgestellt; die Gebühr ist enthalten."},
  # Printed only when a floor without lift is answered (svc-06); it used to
  # be printed on every move, "Erdgeschoss oder Lift" included.
  "kein_lift": {"severity":"medium","de":"Tragen ohne Aufzug ist für die angegebenen Stockwerke kalkuliert."},
  "versicherung": {"severity":"medium","de":"Transportversicherung deckt den gesetzlichen Rahmen; Höherwertversicherung auf Wunsch."},
  "wertgegenstaende": {"severity":"medium","de":"Wertgegenstände und persönliche Unterlagen sind vor Beginn zu entnehmen."},
  "raeumung_waehrend": {"severity":"medium","de":"Die Räume sind während der Behandlung und der Nachwirkzeit nicht zu betreten."},
  # Said "im Preis enthalten" on a job with no follow-up visit in it (svc-09).
  "nachkontrolle": {"severity":"medium","de":"Eine Nachkontrolle ist nicht enthalten; sie und weitere Behandlungen werden nach Aufwand verrechnet."},
  "laborkosten_extra": {"severity":"medium","de":"Laboranalysen und Materialprüfungen werden gesondert verrechnet."},
  "unabhaengigkeit": {"severity":"medium","de":"Das Gutachten wird unabhängig erstellt; ein bestimmtes Ergebnis kann nicht zugesagt werden."},
  "transport_werkstatt": {"severity":"low","de":"Abholung und Rücklieferung in die Werkstatt sind enthalten."},
  "stoff_bauseits_moeglich": {"severity":"low","de":"Beistellung des Bezugsstoffs durch den Auftraggeber ist möglich; Materialanteil entfällt dann."},
  "montageanleitung_bauseits": {"severity":"low","de":"Montageanleitung und Beschläge sind bauseits beizustellen."},
  "schluessel_uebergabe": {"severity":"low","de":"Schlüsselübergabe ist zu vereinbaren; Schlüsselverwaltung nach Absprache."},
  "erreichbarkeit": {"severity":"low","de":"Angebot gilt für vom Boden bzw. Innenraum erreichbare Flächen."},
  "identitaetsnachweis": {"severity":"low","de":"Ein Identitäts- und Wohnsitznachweis ist vor der Öffnung vorzulegen."},
  "nacht_zuschlag": {"severity":"low","de":"Notdienst-Stundensatz (Nacht, Sonn- und Feiertag) ist in den Positionen enthalten."},
  "regie_abrechnung": {"severity":"low","de":"Abrechnung nach tatsächlichem Aufwand; angefangene Viertelstunden werden gerundet."},
  # Wave D words (eng-15): in Germany the intervals are federal, the Kehr-
  # und Überprüfungsordnung (KÜO, 16.06.2009, last amended BGBl. 2025 I
  # Nr. 12 as cited by a Bundestag Lobbyregister statement found 24.12.2026;
  # gesetze-im-internet.de/k_o answered 503 that day), set per house in the
  # Feuerstättenbescheid. "Landesverordnung" is the Austrian situation.
  "behoerdlich_vorgeschrieben": {"severity":"low","de":"Leistung ist behördlich vorgeschrieben; Intervalle richten sich nach der Landesverordnung.",
                                 "de_country":{"DE":"Leistung ist gesetzlich vorgeschrieben; die Intervalle richten sich nach der Kehr- und Überprüfungsordnung (KÜO) und dem Feuerstättenbescheid."}},
  "rdks_sensoren": {"severity":"low","de":"RDKS-Sensoren werden geprüft; Ersatz bei Defekt nach Aufwand."},
  "verschleissteile_extra": {"severity":"low","de":"Verschleißteile (Kette, Bremsbeläge, Züge) sind nicht enthalten."},
  "altoel_entsorgung": {"severity":"low","de":"Altölentsorgung ist im Preis enthalten."},
  "aw_modellabhaengig": {"severity":"medium","de":"Der tatsächliche Zeitaufwand ist modellabhängig und richtet sich nach den Herstellervorgaben (Arbeitswerte)."},
  "bewaesserung_bauseits": {"severity":"low","de":"Bewässerung in den ersten Wochen ist bauseits sicherzustellen; ohne sie keine Anwachsgarantie."},
  "altbau_leitungen": {"severity":"high","de":"In Altbauten sind Leitungen häufig nicht normgerecht verlegt. Notwendige Anpassungen werden nach Aufwand verrechnet."},

  # ── Sanitär depth ────────────────────────────────────────────────────
  "bleirohre_vor_1970": {"severity":"critical","de":"Bleileitungen sind gesundheitsschädlich und in Gebäuden vor 1970 möglich. Wird Blei vorgefunden, ist der gesamte Strang zu tauschen; dies ist im Angebot nicht enthalten."},
  # "Mehraufwand … nicht enthalten" was printed for an answer that carries a
  # 15-35 % surcharge for exactly that Mehraufwand.
  "kein_absperrventil": {"severity":"high","de":"Ohne funktionierendes Absperrventil muss der Steigstrang abgesperrt werden. Die Abstimmung mit der Hausverwaltung erfolgt bauseits."},
  "fallstrang_verdacht": {"severity": "high", "de": "Sind mehrere Abläufe betroffen, liegt die Ursache meist im Fallstrang. Das Lösen ist bis zum kalkulierten Aufwand enthalten; weiterer Aufwand und eine Kamerabefahrung werden gesondert verrechnet."},
  "aufbauhoehe_kritisch": {"severity": "high", "de": "Das Öffnen des Bodens für den Ablauf ist enthalten. Liegen dort Träger oder Leitungen, die umgelegt werden müssen, wird das nach Aufwand verrechnet."},
  "abstimmung_hausgemeinschaft": {"severity":"high","de":"Arbeiten am Steigstrang erfordern Abstimmung mit Hausverwaltung und Miteigentümern sowie eine Wasserabschaltung."},
  "koordination_gewerke": {"severity":"high","de":"Die Koordination der Folgegewerke (Elektro, Maler) ist enthalten; deren Leistungen sind es nicht."},
  "elektro_anschluss": {"severity":"high","de":"Ein normgerechter Elektroanschluss mit ausreichender Absicherung wird vorausgesetzt; Anpassungen durch einen Elektriker sind nicht enthalten."},
  "gefaelle_ablauf": {"severity":"medium","de":"Das erforderliche Gefälle zum Ablauf muss herstellbar sein; andernfalls ist eine Pumpenlösung nötig."},
  "fliesen_anschluss": {"severity": "medium", "de": "Beim Wannentausch können angrenzende Fliesen beschädigt werden. Das Ausbessern der Wandfliesen ist nicht enthalten."},
  "fliesen_folgt": {"severity":"medium","de":"Fliesen- und Malerarbeiten erfolgen durch das Folgegewerk und sind nicht enthalten."},
  "fliesen_nicht_enthalten": {"severity":"medium","de":"Fliesen-, Maler- und Elektroarbeiten sind nicht enthalten."},
  "steigleitung_zusatz": {"severity": "medium", "de": "Die neuen Leitungen im Bad sind als eigene Position kalkuliert. Die Steigleitung im Haus ist nicht enthalten."},
  "bad_nicht_nutzbar": {"severity":"medium","de":"Das Bad ist während der Arbeiten nicht nutzbar. Ohne zweites WC ist eine Ersatzlösung bauseits zu organisieren."},
  "ersatzteil_verfuegbarkeit": {"severity":"medium","de":"Bei unbekanntem Hersteller kann die Ersatzteilbeschaffung Mehraufwand verursachen oder einen Komplettaustausch erfordern."},
  "kamera_empfohlen": {"severity":"medium","de":"Bei wiederkehrenden Verstopfungen wird eine Kamerabefahrung empfohlen, um die Ursache zu finden."},
  "fremdkoerper": {"severity":"medium","de":"Schäden durch Fremdkörper (Feuchttücher, Hygieneartikel) sind nicht vom Angebot gedeckt."},
  "wartungsstau": {"severity":"medium","de":"Bei länger zurückliegender Wartung ist mit zusätzlichem Reinigungs- und Teileaufwand zu rechnen. Ein üblicher Mehraufwand ist im Preis berücksichtigt; größere Reparaturen werden nach Aufwand verrechnet."},
  "protokoll_versicherung": {"severity":"low","de":"Das Protokoll ist für die Vorlage bei Versicherung oder Hausverwaltung geeignet."},
  "notdienst_pauschale": {"severity": "low", "de": "Der Preis umfasst Anfahrt und Erstdiagnose. Die Reparatur wird gesondert verrechnet."},
  # Wave D (gar-21): promised "reduzierte Sätze" that nothing priced; a
  # contract is now offered after acceptance (recur.py, /recurring/suggest).
  "wartungsvertrag": {"severity":"low","de":"Diese Leistung kann als Wartungsvertrag mit festen Terminen vereinbart werden."},
  # Per country (san-16). The old text sent German customers to KfW 455-B,
  # which takes no applications at present, and named an Austrian
  # "Pflegefonds" route that could not be confirmed, so the AT text names no
  # programme. DE, checked 23.12.2026:
  #   · kfw.de, Barrierereduzierung (455-B): "Diesen Zuschuss können Sie nicht
  #     mehr beantragen" / "Antragstellung ist auch in 2027 wieder möglich" /
  #     "Die Förderung startet daher erst im Verlauf des Jahres 2027"; a
  #     Vorhaben must not have begun, and "Als Beginn eines Vorhabens gilt der
  #     Abschluss von Liefer- oder Leistungsverträgen".
  #   · § 40 Abs. 4 Satz 2 SGB XI (gesetze-im-internet.de): "Die Zuschüsse
  #     dürfen einen Betrag in Höhe von 4 180 Euro je Maßnahme nicht
  #     übersteigen."
  # The KfW status changes with the federal budget, hence "Stand … bitte prüfen".
  "foerderung_barrierefrei": {"severity":"low","de":"Ob für den barrierefreien Umbau eine Förderung in Frage kommt, ist vor Auftragserteilung bei der zuständigen Förderstelle zu klären. Antragstellung ist nicht enthalten.",
                              "de_country":{"DE":"Förderung (Stand 12/2026, bitte prüfen): Der KfW-Zuschuss 455-B kann derzeit nicht beantragt werden; die KfW kündigt den Neustart für den Verlauf des Jahres 2027 an. Ein Antrag ist nur vor Abschluss des Auftrags möglich. Die Pflegekasse kann bis zu 4.180 € je Maßnahme bezuschussen (§ 40 Abs. 4 SGB XI). Antragstellung ist nicht enthalten."}},
  # Wave D words (int-18): "(ÖNORM B 2207 / IVD)" printed an Austrian norm
  # on German quotes, and neither citation could be confirmed to say this.
  # WKO Landesinnung der Installateure, "Wartungsfuge" (20.10.2026, opened
  # 24.12.2026): "Wartungsfugen unterliegen nicht der Gewährleistung
  # üblicher Verfugungsarbeiten." The sentence holds in both countries and
  # cites nothing.
  "silikon_wartungsfuge": {"severity":"low","de":"Silikonfugen sind Wartungsfugen: Sie sind regelmäßig zu prüfen und bei Bedarf zu erneuern. Normale Alterung und Bewegungen des Bauwerks sind kein Mangel. Die gesetzliche Gewährleistung bleibt unberührt.",
                           # Fliesen/Boden audit: a term that takes the warranty away does not bind a
                           # consumer (KSchG § 9 Abs. 1; BGB § 309 Nr. 8 b), both opened 1.1.2027).
                           "de_country":{"DE":"Silikonfugen sind Wartungsfugen: Sie sind regelmäßig zu prüfen und bei Bedarf zu erneuern. Normale Alterung und Bewegungen des Bauwerks sind kein Mangel. Die gesetzlichen Mängelansprüche bleiben unberührt."}},

  # ── Elektrik depth ───────────────────────────────────────────────────
  "klassische_nullung": {"severity":"critical","de":"Klassische Nullung ohne getrennten Schutzleiter entspricht nicht dem Stand der Technik. Ein Weiterbetrieb nach Eingriff ist unzulässig; die betroffenen Stromkreise sind zu sanieren. Nicht im Angebot enthalten."},
  "altanlage_unbekannt": {"severity":"high","de":"Der Zustand der Bestandsanlage ist nicht bekannt. Zeigt sich beim Öffnen eine nicht normgerechte Ausführung, sind Zusatzarbeiten erforderlich, die nach Aufwand verrechnet werden."},
  # Attached when no suitable RCD is there — and the FI is then its own priced
  # position, dropped when one is. It said "gesondert verrechnet" while the
  # total always carried 120-280 EUR of FI material (elek-02).
  "fi_typ_b": {"severity":"high","de":"Für Ladeeinrichtungen ist ein FI Typ B bzw. Typ A EV erforderlich. Da keiner vorhanden ist, ist die Ergänzung im Preis enthalten."},
  # Per country (elek-11). "ab 11 kW genehmigungspflichtig" is wrong for
  # Germany: § 19 Abs. 2 NAV (gesetze-im-internet.de, read 23.12.2026) —
  # "Auch Ladeeinrichtungen für Elektrofahrzeuge sind dem Netzbetreiber vor
  # deren Inbetriebnahme mitzuteilen. Deren Inbetriebnahme bedarf darüber
  # hinaus der vorherigen Zustimmung des Netzbetreibers, sofern ihre
  # Summen-Bemessungsleistung 12 Kilovoltampere je elektrischer Anlage
  # überschreitet". The Austrian rule sits in each Netzbetreiber's technical
  # conditions rather than in a statute on RIS, so the AT text states only
  # what the quote does and cites no threshold.
  "netzbetreiber_meldung": {"severity":"high","de":"Die Anmeldung der Ladeeinrichtung beim Netzbetreiber nach dessen technischen Anschlussbedingungen ist enthalten, eine allfällige Netzverstärkung nicht.",
                            "de_country":{"DE":"Ladeeinrichtungen sind dem Netzbetreiber vor Inbetriebnahme mitzuteilen (§ 19 Abs. 2 NAV); eine vorherige Zustimmung ist erst bei einer Summen-Bemessungsleistung über 12 kVA je Anlage nötig. Die Meldung ist enthalten, eine etwaige Netzverstärkung nicht."}},
  "wallbox_bauseits": {"severity":"medium","de":"Die Wallbox selbst ist nicht im Preis enthalten; sie wird bauseits beigestellt oder gesondert angeboten."},
  "neutralleiter_noetig": {"severity":"high","de":"Viele Smart-Home-Aktoren benötigen einen Neutralleiter in der Schalterdose. Fehlt er, ist eine Leitungsergänzung nötig; Mehraufwand nach Aufwand."},
  "anschluss_konzessioniert": {"severity":"high","de":"Der Anschluss darf nur durch ein konzessioniertes Elektrounternehmen erfolgen.",
                               "de_country":{"DE":"Der Anschluss darf nur durch einen eingetragenen Elektrofachbetrieb erfolgen."}},
  "neue_zuleitung_noetig": {"severity":"high","de":"Ohne vorhandene Anschlussdose ist eine neue Zuleitung vom Verteiler erforderlich; nicht im Angebot enthalten."},
  # Wave D words (elek-17, eng-15): a German E-Check ends in a Prüfprotokoll,
  # and German law sets no Land interval for a flat, so the DE text drops
  # "Landesrecht" and keeps the rest of the sentence unchanged.
  "befund_maengel_extra": {"severity":"medium","de":"Der Befund dokumentiert den Ist-Zustand. Die Behebung festgestellter Mängel ist nicht enthalten.",
                           "de_country":{"DE":"Das Prüfprotokoll dokumentiert den Ist-Zustand. Die Behebung festgestellter Mängel ist nicht enthalten."}},
  # Wave E P04 (bundles_upsell-12): the DE text named a 10-year interval no
  # German source gives; DGUV V3 per FORUM VERLAG (14.04.2023), see recur.py.
  # Elektrik audit. AT: ESV 2012 § 9 (jusline.at, 1.1.2027), workplaces only.
  "befund_intervall": {"severity":"medium","de":"Prüfintervalle richten sich nach der Nutzung und den Vorschriften des Landes.",
                       "de_country":{"AT":"In Arbeitsstätten ist die Elektroanlage nach ESV 2012 § 9 längstens alle 5 Jahre zu prüfen, bei geringer Belastung (z. B. Büro oder Handel) alle 10 Jahre, auf Baustellen jährlich.",
                                     "DE":"Prüfintervalle richten sich nach der Nutzung: in Betrieben nach DGUV Vorschrift 3 für ortsfeste Anlagen alle 4 Jahre."}},
  "befund_uebergabe": {"severity":"medium","de":"Für Verkauf oder Vermietung wird der Befund auf den Übergabestichtag ausgestellt.",
                       "de_country":{"DE":"Für Verkauf oder Vermietung wird das Prüfprotokoll auf den Übergabestichtag ausgestellt."}},
  # elek-12. The old text claimed a duty "in allen österreichischen
  # Bundesländern"; in Austria it is tied to new building and major
  # alteration, with an existing-building duty in one Land only — and the
  # sixteen German Landesbauordnungen could not each be read on an official
  # source here. So the note claims no duty; it says where the answer is.
  "rauchmelder_pflicht": {"severity":"medium","de":"Ob Rauchwarnmelder vorgeschrieben sind und wer sie warten muss (Eigentümer oder Mieter), richtet sich nach dem Baurecht des jeweiligen Landes."},
  "erdarbeiten_extra": {"severity":"medium","de":"Erdarbeiten für eine erdverlegte Zuleitung sind nicht enthalten."},
  "lastmanagement": {"severity":"medium","de":"Bei mehreren Ladepunkten oder begrenztem Hausanschluss ist ein Lastmanagement erforderlich."},
  "bestandsleitung_nutzbar": {"severity":"medium","de":"Angebot geht von einer nutzbaren Bestandsleitung aus. Ist sie es nicht, wird eine neue Leitung nach Aufwand verrechnet."},
  "neue_leitung_noetig": {"severity":"medium","de":"Eine neue Steuerleitung ist erforderlich; sie ist als eigene Position im Preis enthalten."},
  "folgearbeiten_nach_aufwand": {"severity":"medium","de":"Die Erstmaßnahme umfasst Eingrenzung und Sofortbehebung. Weitergehende Instandsetzung wird nach Aufwand verrechnet."},
  "mauerdurchbruch": {"severity":"medium","de":"Wanddurchführung wird fachgerecht abgedichtet; Putz- und Malerarbeiten sind nicht enthalten."},
  # `neue_zuleitung_noetig` says the feed is not included; on the socket job
  # the answer that attaches it carries a 45-90 % uplift for exactly that feed.
  "neue_zuleitung_enthalten": {"severity":"high","de":"Ohne vorhandenen Anschluss ist eine neue Zuleitung erforderlich; sie ist als eigene Position im Preis enthalten."},
  "arbeitsbuehne": {"severity":"medium","de":"Ab 3 m Raumhöhe ist eine Arbeitsbühne oder ein Gerüst erforderlich; nicht enthalten."},
  "system_bindung": {"severity":"low","de":"Die Auswahl bindet an ein Hersteller-Ökosystem; ein späterer Wechsel bedeutet Austausch der Aktoren."},
  "messprotokoll_netzwerk": {"severity":"low","de":"Ein Messprotokoll der Strecken ist enthalten."},
  "pruefplakette": {"severity":"low","de":"Geprüfte Geräte erhalten eine Prüfplakette mit Datum der nächsten Prüfung."},
  "abschaltung": {"severity":"medium","de":"Zeitweise Abschaltung der Stromversorgung ist erforderlich."},
  "foerderung": {"severity":"low","de":"Förderungsabwicklung ist nicht enthalten."},
  # ── Maler ────────────────────────────────────────────────────────────
  # The 0,5 m² line is the German Umweltbundesamt's (FAQ "Häufige Fragen bei
  # Schimmelbefall", read 24.12.2026). An Austrian quote does not cite a
  # German authority (mal-07): the AT text keeps the substance without it.
  "schimmel_grossflaechig": {"severity":"critical","de":"Ab etwa 0,5 m² Befall ist nach Umweltbundesamt-Leitfaden eine fachgerechte Sanierung mit Abschottung erforderlich. Ursachenklärung, Trocknung und ggf. Raumluftmessung sind nicht enthalten.",
                             "de_country":{"AT":"Bei größerflächigem Befall ist eine fachgerechte Sanierung mit Abschottung erforderlich. Ursachenklärung, Trocknung und ggf. Raumluftmessung sind nicht enthalten."}},
  # ── Wave C, Maler (mal-07, mal-09) ──
  "schimmel_nur_oberflaeche": {"severity":"high","de":"Das Angebot gilt für Befall an der Oberfläche des Anstrichs. Ist der Putz durchwachsen, muss er abgeschlagen und neu aufgebaut werden; das ist eine eigene Position."},
  "nachspachteln_nicht_enthalten": {"severity":"medium","de":"Das Nachspachteln von Löchern und Fehlstellen im Untergrund nach dem Entfernen ist nicht enthalten und wird gesondert angeboten."},
  "anstrich_nach_rissen": {"severity":"medium","de":"Die sanierten Risse bleiben sichtbar, bis die Wandfläche gestrichen ist. Der Anstrich ist nicht enthalten und wird gesondert angeboten."},
  "fassade_ausbessern": {"severity":"medium","de":"Ausbesserungen an Putzschäden und Rissen sind nicht enthalten; sie werden nach Aufmaß vor Ort gesondert angeboten."},
  "schimmel_ursache_extra": {"severity":"high","de":"Die Sanierung behandelt den Befall, nicht die Ursache. Ohne Beseitigung der Feuchtequelle tritt der Schaden wieder auf; Ursachenermittlung und bauliche Maßnahmen sind nicht enthalten."},
  "leimfarbe_altanstrich": {"severity":"high","de":"Alte Leim- oder Kalkfarben sind nicht überstreichbar und müssen vollständig abgewaschen werden. Der Mehraufwand ist erst nach Freilegen einer Probefläche bezifferbar."},
  "bleifarbe_vor_1960": {"severity":"high","de":"Anstriche vor etwa 1960 können Blei enthalten. Trockenes Schleifen ist dann unzulässig; staubarme Verfahren sind nicht im Angebot enthalten."},
  "fassade_haftung": {"severity":"high","de":"Die Tragfähigkeit des Altanstrichs wird vor Ort mittels Kratz- und Klebebandprobe geprüft. Ist der Untergrund kreidend oder nicht tragfähig, sind Zusatzarbeiten erforderlich."},
  "wdvs_details": {"severity":"high","de":"Sockelausbildung, Laibungen, Rollladenkästen, Fensterbänke und Dachanschluss sind gesondert zu bewerten. Sie bestimmen die Bauphysik des Systems und sind hier nur pauschal berücksichtigt.",
                   # Wave D words: the Austrian word for the shutter box.
                   "de_country":{"AT":"Sockelausbildung, Laibungen, Rollbalkenkästen, Fensterbänke und Dachanschluss sind gesondert zu bewerten. Sie bestimmen die Bauphysik des Systems und sind hier nur pauschal berücksichtigt."}},
  # Both answers carry an uplift, so the third coat and the Isoliergrund are
  # in the total already. The notes said "nicht enthalten … gesondert
  # ausgewiesen", which reads as billing them twice (mal-03).
  "deckkraft_farbwechsel": {"severity":"medium","de":"Bei deutlichem Farbwechsel, besonders dunkel auf hell oder bei intensiven Farbtönen, ist ein dritter Anstrich erforderlich. Er ist im Preis berücksichtigt."},
  "nikotin_sperrgrund": {"severity":"medium","de":"Nikotin-, Ruß- und Wasserflecken schlagen durch Dispersionsfarbe durch. Der dafür nötige Isoliergrund ist im Preis berücksichtigt."},
  "untergrund_ausbessern": {"severity":"medium","de":"Das Ausbessern rissiger oder abblätternder Stellen (lose Teile entfernen, Risse schließen, spachteln) ist im Preis berücksichtigt. Großflächige Putzschäden, Schimmel und Feuchteschäden sind nicht enthalten."},
  "altanstrich_entfernen": {"severity":"medium","de":"Das Entfernen loser und abblätternder Altanstriche ist im Preis berücksichtigt. Schäden am Holz darunter werden nach Aufwand verrechnet."},
  "trocknung_nutzung": {"severity":"medium","de":"Zwischen den Anstrichen sind Trocknungszeiten einzuhalten. Die Räume sind während der Arbeiten und mindestens 24 Stunden danach nur eingeschränkt nutzbar."},
  "lack_demontage": {"severity":"medium","de":"Beschläge, Griffe und Dichtungen werden demontiert und wieder montiert. Defekte Beschläge werden nicht ersetzt."},
  "musteranstrich": {"severity":"low","de":"Farbtöne und Strukturen wirken auf der Fläche anders als auf der Musterkarte. Ein Musteranstrich vor Ausführung wird empfohlen und ist gesondert zu beauftragen."},
  "holzschutz_intervall": {"severity":"low","de":"Holzschutz an bewitterten Bauteilen ist je nach Ausrichtung alle 3 bis 6 Jahre zu erneuern. Der Anstrich ist keine dauerhafte Versiegelung."},
  # ── Boden & Fliesen ──────────────────────────────────────────────────
  "restfeuchte_messung": {"severity":"high","de":"Vor Verlegung ist die Belegreife des Estrichs mittels CM-Messung nachzuweisen (Zementestrich max. 2,0 CM-%, mit Fußbodenheizung 1,8). Die Messung ist nicht enthalten; bei zu hoher Restfeuchte verschiebt sich der Termin.",
                          # fixbuddy.at (12.2026): the Austrian limits changed on 1 September 2026
                          # with ÖNORM B 5236, "ältere Tabellen sind überholt". The new values
                          # were not read, so the Austrian text names the standard only.
                          "de_country":{"AT":"Vor Verlegung ist die Belegreife des Estrichs mittels CM-Messung nachzuweisen; es gelten die Grenzwerte der ÖNORM B 5236. Die Messung ist nicht enthalten; bei zu hoher Restfeuchte verschiebt sich der Termin."}},
  "fbh_aufheizprotokoll": {"severity":"high","de":"Bei Fußbodenheizung ist ein Aufheiz- bzw. Funktionsheizprotokoll erforderlich und vor Verlegebeginn vorzulegen. Erstellung ist nicht enthalten."},
  "frostsicher_aussen": {"severity":"high","de":"Außenbeläge werden frostsicher verlegt. Gefälle, Abdichtung und Drainage müssen vorhanden sein und sind nicht enthalten."},
  "grossformat_zweiter_mann": {"severity":"medium","de":"Großformate ab 60x120 werden zu zweit im Kombiverfahren mit Nivelliersystem verlegt; dieser Aufwand ist im Preis enthalten."},
  # 120x240 carries a 25-45 % uplift; the note said it was "gesondert bewertet".
  "grossformat_xxl": {"severity":"medium","de":"Für Formate ab 120x240 ist der zusätzliche Aufwand für Transport, Zuschnitt und Verlegung im Preis berücksichtigt."},
  # Where a job prices a Spachtel- or Nivellier-position of its own,
  # "Ausgleichsarbeiten sind nicht enthalten" contradicted the line above it
  # (fl-13, inn-03). What is in and what is not, said once.
  "ausgleich_teilweise": {"severity":"medium","de":"Das Spachteln bzw. Nivellieren kleinerer Unebenheiten ist im Preis enthalten. Ein vollflächiger Ausgleich größerer Höhenunterschiede ist nicht enthalten und wird nach Aufwand verrechnet."},
  # fl-01: five tiling jobs printed "Verbundabdichtung … ist enthalten" for a
  # bathroom while pricing no Abdichtung. Until it is priced as a position
  # (catalogue Wave C), the quote says so.
  "abdichtung_nicht_enthalten": {"severity":"high","de":"Eine Verbundabdichtung im Nassbereich nach ÖNORM B 3407 / DIN 18534 ist nicht enthalten und wird bei Bedarf gesondert angeboten.",
                                 # Wave D words: per country, as abdichtung_nassbereich (fl-11).
                                 "de_country":{"AT":"Eine Verbundabdichtung im Nassbereich nach ÖNORM B 3407 ist nicht enthalten und wird bei Bedarf gesondert angeboten.",
                                               "DE":"Eine Verbundabdichtung im Nassbereich nach DIN 18534 ist nicht enthalten und wird bei Bedarf gesondert angeboten."}},
  # Printed only for the answer that prices the sealing (Fliesen/Boden audit).
  "terrasse_abdichtung": {"severity":"high","de":"Die neue Abdichtung mit den Anschlüssen ist enthalten. Der tragende Untergrund wird als normgerecht angenommen."},
  # On the tiler's own Abdichtung, "erfolgen durch das Folgegewerk" named the
  # tiler as somebody else (fl-13).
  "belag_folgt": {"severity":"medium","de":"Fliesen- und Malerarbeiten auf der Abdichtung sind nicht Teil dieser Position und werden gesondert angeboten."},
  # Glued vinyl used the painter's "Zwischen den Anstrichen …" (inn-14).
  "kleber_aushaerten": {"severity":"medium","de":"Bei vollflächiger Verklebung ist der Belag bis zur Aushärtung des Klebstoffs nach Herstellerangabe nur eingeschränkt belastbar."},
  "belag_nicht_enthalten": {"severity":"medium","de":"Der Preis umfasst die Verlegung samt dem Material, das in den Positionen steht. Fliesen bzw. Bodenbelag sind nicht enthalten und werden gesondert verrechnet."},
  "tuerblatt_kuerzen": {"severity":"medium","de":"Durch die neue Aufbauhöhe können Türblätter zu kürzen sein. Tischlerarbeiten sind nicht enthalten."},
  "schleifen_restdicke": {"severity":"medium","de":"Abschleifen setzt eine ausreichende Nutzschicht voraus. Bei zu geringer Restdicke oder durchgeschliffenen Stellen ist eine Sanierung nicht möglich; die Prüfung erfolgt vor Ort."},
  "fliesen_ersatz_farbton": {"severity":"medium","de":"Ohne Ersatzfliesen aus derselben Charge ist ein exakt gleicher Farbton und Kaliber nicht erreichbar. Ein sichtbarer Unterschied ist kein Mangel."},
  "fugenfarbe_abweichung": {"severity":"low","de":"Neue Fugenmasse trocknet farblich anders auf als die gealterte Bestandsfuge. Teilerneuerungen bleiben sichtbar."},
  # ── Wave C, Fliesen und Boden ────────────────────────────────────────
  # E15/calc-09: "Belag wird beigestellt" printed the same note on both
  # answers. The default answer now says who supplies the covering.
  "belag_beigestellt": {"severity":"medium","de":"Fliesen bzw. Bodenbelag werden beigestellt. Der Preis umfasst die Verlegung samt dem Material, das in den Positionen steht."},
  # fl-07: tiles on floorboards price an Entkopplungsmatte.
  "entkopplung_enthalten": {"severity":"medium","de":"Auf Holzdielen ist eine Entkopplungsmatte enthalten. Das Befestigen oder Ersetzen schadhafter Dielen ist nicht enthalten."},
  # fl-08: the Aufheizprotokoll is a laying document; taking tiles off a
  # heated floor is slower work round the pipes, and that is priced.
  "fbh_rohre_schonend": {"severity":"high","de":"Über der Fußbodenheizung wird langsamer und von Hand abgetragen; der Mehraufwand ist berücksichtigt. Lage und Tiefe der Heizrohre sind vor Beginn bekanntzugeben."},
  # fl-10: "Fertigung erst nach Aufmaß" was written for made-to-measure
  # windows and stairs, not for tiles cut on site.
  "treppe_aufmass": {"severity":"medium","de":"Stufenanzahl und Stufenmaße werden vor Ort aufgemessen. Abweichungen von den Angaben ändern den Preis."},
  # ── Garten & Außenbereich ────────────────────────────────────────────
  "baumschutz_satzung": {"severity":"critical","de":"Fällungen und starke Rückschnitte sind vielerorts genehmigungspflichtig (AT: Baumschutzgesetze der Länder und Gemeinden, DE: kommunale Baumschutzsatzungen). Die Genehmigung ist bauseits einzuholen und muss vor Arbeitsbeginn vorliegen."},
  # Since Wave C the answer that prints this also prices one day of lift.
  "skt_erforderlich": {"severity":"high","de":"Arbeiten in der Krone erfolgen mit Seilklettertechnik oder Hubarbeitsbühne durch qualifiziertes Personal. Die angegebenen Miettage der Hubarbeitsbühne sind kalkuliert; die Stellplatzgenehmigung ist bauseits einzuholen."},
  "stueckfaellung": {"severity":"high","de":"Bei beengtem Fallraum wird der Baum in Stücken abgetragen und abgeseilt. Der Mehraufwand gegenüber einer Fällung im Ganzen ist im Preis enthalten."},
  # audit: § 93 Abs. 5 StVO (jusline.at): the contractor steps into the
  # owner's place; in Germany the owner keeps the duty to check (lto.de on
  # LG Köln 15 O 169/23, 04.01.2024).
  "raeumpflicht_uebertragung": {"severity":"high","de":"Mit diesem Vertrag übernimmt der Auftragnehmer die Räum- und Streupflicht im vereinbarten Umfang.",
                                "de_country":{"AT":"Mit diesem Vertrag übernimmt der Auftragnehmer die Räum- und Streupflicht nach § 93 StVO im vereinbarten Umfang; er tritt insoweit an die Stelle des Eigentümers.",
                                              "DE":"Mit diesem Vertrag übernimmt der Auftragnehmer das Räumen und Streuen im vereinbarten Umfang. Die Pflicht zur Kontrolle bleibt beim Eigentümer."}},
  "wasseranschluss_bauseits": {"severity":"medium","de":"Wasseranschluss mit ausreichendem Druck und Durchfluss ist bauseits bereitzustellen. Druckerhöhung ist nicht enthalten."},
  "streumittel_vorgabe": {"severity":"medium","de":"Auftausalz ist in vielen Gemeinden auf Gehwegen untersagt. Die örtliche Vorgabe ist bauseits zu prüfen."},
  "bereitschaft_pauschale": {"severity":"medium","de":"Eine 24-Stunden-Bereitschaft wird als Saisonpauschale unabhängig von der Anzahl der Einsätze verrechnet."},
  "bodenaustausch_moeglich": {"severity":"medium","de":"Bei verdichteten Baustellenflächen kann ein Bodenaustausch erforderlich sein. Dieser ist nicht enthalten und wird nach tatsächlichem Aufwand verrechnet."},
  "stubben_extra": {"severity":"medium","de":"Wurzelstock fräsen oder roden ist nicht enthalten und wird gesondert angeboten."},
  "winterfest_machen": {"severity":"medium","de":"Entleeren und Winterfestmachen der Anlage ist eine jährlich wiederkehrende Leistung und nicht im Einbaupreis enthalten."},
  "kanalanschluss_genehmigung": {"severity":"medium","de":"Die Einleitung von Drainagewasser in den Kanal ist genehmigungspflichtig und vielerorts unzulässig. Die Klärung erfolgt bauseits."},
  "anwachsgarantie": {"severity":"low","de":"Eine Anwachsgarantie setzt die vereinbarte Bewässerung und Pflege voraus und ist nur mit Pflegevertrag möglich."},
  "gruenschnitt_entsorgung": {"severity":"low","de":"Abtransport und Entsorgung des Grünschnitts sind kalkuliert."},
  "gruenschnitt_verbleibt": {"severity":"low","de":"Der Grünschnitt verbleibt vor Ort; der Entsorgungsanteil entfällt."},
  "aushub_verbleibt": {"severity":"low","de":"Der Aushub verbleibt am Grundstück; Abtransport und Deponiegebühren entfallen. Zwischenlagerung ist bauseits zu ermöglichen."},
  # AT carries a Mindesteinsatz for garden care (schema.MIN_CALLOUT_NET,
  # lokali.at); DE has no sourced minimum, so its quote does not claim one.
  "mindestpauschale": {"severity":"low","de":"Für kleine Flächen gilt eine Mindestpauschale je Einsatz — Anfahrt und Rüstzeit fallen unabhängig von der Größe an.",
                       "de_country":{"DE":"Anfahrt und Rüstzeit fallen je Einsatz unabhängig von der Flächengröße an; bei kleinen Flächen machen sie den Großteil des Preises aus."}},
  "rollrasen_sofort_verlegen": {"severity":"low","de":"Rollrasen muss innerhalb von 24 Stunden nach Lieferung verlegt und gewässert werden. Der Termin ist witterungs- und lieferabhängig."},
  # ── Garten, catalogue Wave C ──────────────────────────────────────────
  # Wave E P13-data-garten (garten-10): the drive is an answer now.
  "tor_standard": {"severity":"low","de":"Das Tor ist als handbetätigtes Standardtor kalkuliert. Tore mit Antrieb sind als eigene Antwort wählbar; Sondermaße und Sonderanfertigungen werden gesondert angeboten."},
  "holz_verbleibt": {"severity":"low","de":"Stammholz und Häckselgut verbleiben vor Ort; der Entsorgungsanteil entfällt."},
  "faellgenehmigung_auflagen": {"severity":"medium","de":"Die Fällgenehmigung liegt laut Auftraggeber vor. Auflagen aus dem Bescheid, etwa eine Ersatzpflanzung, sind nicht im Angebot enthalten."},
  # BDEW/DVGW Landesgruppe Berlin-Brandenburg, Leitfaden Gartenwasser
  # (03.06.2021): drip lines and underground sprinklers are fluid category 5
  # under DIN EN 1717 (gar-18).
  "rueckfluss_en1717": {"severity":"high","de":"Eine Bewässerungsanlage am Trinkwassernetz ist nach ÖNORM EN 1717 bzw. DIN EN 1717 gegen Rückfließen abzusichern (Flüssigkeitskategorie 5). Die Sicherungseinrichtung ist nicht im Angebot enthalten.",
                        # Wave D words: the same EN, in each country's edition.
                        "de_country":{"AT":"Eine Bewässerungsanlage am Trinkwassernetz ist nach ÖNORM EN 1717 gegen Rückfließen abzusichern (Flüssigkeitskategorie 5). Die Sicherungseinrichtung ist nicht im Angebot enthalten.",
                                      "DE":"Eine Bewässerungsanlage am Trinkwassernetz ist nach DIN EN 1717 gegen Rückfließen abzusichern (Flüssigkeitskategorie 5). Die Sicherungseinrichtung ist nicht im Angebot enthalten."}},
  "eigenwasser_pumpe": {"severity":"medium","de":"Für Brunnen- oder Zisternenwasser ist eine Pumpe bzw. ein Hauswasserwerk erforderlich; sie ist nicht im Angebot enthalten. Eine Wasseranalyse wird empfohlen: eisenhaltiges Wasser verfärbt Beläge und setzt Düsen zu."},
  "sickerschacht_separat": {"severity":"medium","de":"Ein Sickerschacht ist nicht im Angebot enthalten und wird gesondert angeboten. Die Versickerung ist bauseits zu klären."},
  # DIN 4095 (1990-06, "Baugrund; Dränung zum Schutz baulicher Anlagen;
  # Planung, Bemessung und Ausführung", partly replaced by DIN 4095-1:2026-06,
  # dinmedia.de). No AT norm is named: ÖNORM B 2501's scope over Dränung
  # could not be confirmed.
  "draenung_gebaeude": {"severity":"medium","de":"Das Angebot gilt für eine Drainage im Garten. Eine Dränung zum Schutz von Gebäuden erfordert eine eigene Planung und Bemessung.",
                        "de_country":{"DE":"Das Angebot gilt für eine Drainage im Garten. Eine Dränung zum Schutz von Gebäuden ist nach DIN 4095 zu planen und zu bemessen."}},
  "gelaender_separat": {"severity":"low","de":"Geländer und Handlauf sind nicht enthalten und werden gesondert angeboten."},
  # ── added when the last seven deep-trade jobs got guided forms ───────
  "vorwand_erforderlich": {"severity":"high","de":"Der Umbau von Stand-WC auf wandhängend erfordert eine Vorwandinstallation mit Spülkasten und tragendem Element. Fliesen-, Trockenbau- und Malerarbeiten sind nicht enthalten."},
  "fi_nachruesten": {"severity":"high","de":"Ohne FI-Schutzschalter entspricht die Anlage nicht dem Stand der Technik. Bei Eingriffen in den Verteiler ist die Nachrüstung erforderlich (ÖVE/ÖNORM E 8001, DIN VDE 0100-410) und wird gesondert angeboten."},
  # ── Elektrik, Wave C ─────────────────────────────────────────────────
  # The FI on `verteiler_klein` is a priced position now, kept unless the
  # answer says one is there (elek-06); "wird gesondert angeboten" sat over
  # a total that contained it. No norm is cited: none was read here.
  "fi_nachruesten_enthalten": {"severity":"high","de":"Ein FI-Schutzschalter ist nicht vorhanden oder nicht bekannt. Die Nachrüstung ist im Preis enthalten und entfällt, wenn ein geeigneter FI vorhanden ist."},
  # Lights and spots: the fitting is the customer's (elek-13 review: "note
  # that the fitting itself is not included"). Only Kleinmaterial is priced.
  "leuchte_bauseits": {"severity":"medium","de":"Leuchten, Spots und Leuchtmittel sind nicht enthalten und werden bauseits beigestellt."},

  # ── replacing notes that were true of a different job ────────────────
  #
  # Each of these took the place of a note that was correct somewhere in the
  # catalogue and wrong where it had been attached. A note that describes
  # another trade's work is worse than no note: it is a written assumption
  # the customer is held to, and the pro who sends it has implicitly claimed
  # to have read it. The originals are all still in use where they belong.
  #
  # `absturzsicherung_norm` cites ÖNORM B 5371 / DIN 18065 — the geometry of
  # stair balustrades, handrail heights and gap widths. Correct for an outdoor
  # stair and a metalwork balustrade. On a 2.5 m hedge and a 4 m facade the
  # question is not balustrade geometry, it is working at height.
  "hoehenarbeit_sicherung": {"severity":"high","de":"Ab dieser Arbeitshöhe ist eine Absturzsicherung erforderlich. Ob Leiter, Hubarbeitsbühne oder Gerüst hängt von Standfläche und Dauer ab; Hubarbeitsbühne und Gerüst sind nicht im Angebot enthalten."},

  # `windklasse` says the awning is to be retracted in a storm. A fixed
  # privacy screen cannot be retracted; what it does is stand there and take
  # the load.
  "windlast_fest": {"severity":"medium","de":"Eine feste Wand nimmt die volle Windlast auf und kann nicht eingefahren werden. Pfosten und Fundamente sind auf die örtliche Windlast auszulegen; ab 180 cm Höhe ist ein größerer Fundamentquerschnitt erforderlich."},

  # `statik_pflicht` is about intervening in a building's load-bearing
  # elements. A free-standing garden wall is not one; the calculation it needs
  # is for earth pressure, which is a different document.
  "statik_stuetzmauer": {"severity":"critical","de":"Eine Stützmauer nimmt Erddruck auf. Ab etwa 1 m Höhe, bei Hanglage oder bei Belastung der Geländeoberkante ist eine statische Bemessung erforderlich. Sie ist nicht im Angebot enthalten und muss vor Arbeitsbeginn vorliegen."},

  # Same note, on a pool. A GFK basin set into a garden touches no part of the
  # building; what decides whether it can be built as quoted is the ground.
  "pool_untergrund": {"severity":"high","de":"Bodenplatte und Hinterfüllung sind für tragfähigen, ebenen Boden kalkuliert. Bei drückendem Grundwasser, Hanglage oder nicht tragfähigem Boden ist eine gesonderte Bemessung erforderlich; sie ist nicht enthalten."},

  # `versicherung` is a removals note: it insures the customer's belongings in
  # transit. On a felling the exposure is what the tree lands on.
  "faellung_haftung": {"severity":"medium","de":"Der Fallbereich ist vor Arbeitsbeginn zu räumen."},

  # `anlage_entleeren` drains the heating system. That is what a plumber does
  # to change a radiator, not what a painter does to lacquer one.
  "heizkoerper_kalt": {"severity":"medium","de":"Der Heizkörper muss kalt sein und die Heizung während der Arbeiten und der Trocknung abgeschaltet bleiben."},
  # "Abmontieren ist nicht erforderlich und nicht enthalten" was printed with
  # the answer "Heizkörper abnehmen", which carries a 30-60 % uplift (mal-03).
  "heizkoerper_demontage": {"severity":"medium","de":"Der Heizkörper wird zum Lackieren abgenommen und wieder montiert; dieser Mehraufwand ist im Preis berücksichtigt. Absperren, Entleeren und Wiederbefüllen der Heizung durch einen Installateur sind nicht enthalten."},

  # `stoff_bauseits_moeglich` offers to let the customer supply the covering
  # fabric — an upholsterer's arrangement, on a wallpapering job.
  "tapete_bauseits_moeglich": {"severity":"low","de":"Beistellung der Tapete durch den Auftraggeber ist möglich; der Materialanteil entfällt dann. Für Maßhaltigkeit, Chargengleichheit und ausreichende Menge beigestellter Ware wird nicht gehaftet."},

  # `holzschutz_intervall` is about weather-exposed timber outdoors. An oiled
  # parquet floor indoors needs maintenance on a different schedule and for a
  # different reason.
  "oel_nachpflege": {"severity":"low","de":"Geölte Böden brauchen eine Nachpflege — je nach Beanspruchung nach 6 bis 12 Monaten, danach jährlich. Pflegeöl und Nachpflege sind nicht enthalten."},

  # `trocknung_nutzung` talks about drying times between coats of paint.
  # Levelling compound has no coats.
  "ausgleich_trocknung": {"severity":"medium","de":"Die Ausgleichsmasse muss vor dem Belag durchtrocknen — je nach Schichtdicke und Produkt 1 bis 7 Tage. Der Raum ist in dieser Zeit nicht begehbar und nicht belegreif."},

  # ── whether the thing being fitted is in the price ───────────────────
  #
  # The catalogue holds three pairs of templates for the same work at very
  # different prices, because one of each pair supplies the item and the other
  # only fits it. Nothing said so. The worst was the door: "Innentür inkl.
  # Zarge tauschen" at 397-1093 EUR against "Innentür tauschen (Blatt und
  # Zarge)" at 129-440 EUR — the second names the leaf and the frame in its own
  # label while excluding both from its price.
  #
  # `belag_nicht_enthalten` has said this for floors and tiles since the first
  # build. These are the same sentence for everything else.
  "element_bauseits": {"severity":"medium","de":"Das zu montierende Element wird bauseits beigestellt und ist nicht im Preis enthalten. Der Preis umfasst Montage sowie Befestigungs- und Dichtmaterial."},
  "element_enthalten": {"severity":"low","de":"Das Element ist im Preis enthalten. Die Spanne entspricht der angegebenen Ausführung; eine höherwertige Ausführung wird gesondert verrechnet."},

  # `asbest_vor_1990` is about the adhesive under a covering that is being
  # taken up. A tradesperson chasing a wall for a socket or opening a floor to
  # get at a burst pipe is exposed to a different set of materials, and telling
  # that customer their floor adhesive may contain asbestos describes work that
  # is not happening. See `notes_for` in the estimator.
  # ── added with the Wave A note audit ──────────────────────────────────
  # Flat roof: the operations lay insulation and two layers of membrane on
  # what is there; none removes anything and the disposal is 0 EUR, but the
  # job carried "Abtransport und Deponiegebühren sind kalkuliert" (geb-06).
  "rueckbau_nicht_enthalten": {"severity":"high","de":"Das Angebot gilt für den Aufbau auf einem tragfähigen, trockenen Bestand. Rückbau und Entsorgung des alten Dachaufbaus sind nicht enthalten."},
  # ── Wave C, Dach/Heizung/Solar & more ──
  # Roof: a fibre-cement covering from before 1990 is removed by a licensed
  # specialist and is hazardous waste, so the answer drops the removal.
  "faserzement_altdeckung": {"severity":"critical","de":"Faserzementplatten aus der Zeit vor 1990 können Asbest enthalten. Abnehmen und Entsorgen der Altdeckung sind nicht enthalten; sie erfolgen durch einen dafür zugelassenen Fachbetrieb."},
  # Heat pump: the oil tank is its own trade's work (cleaning, certificate).
  "oeltank_nicht_enthalten": {"severity":"medium","de":"Entleeren, Reinigen und Entsorgen des Öltanks sind nicht enthalten und werden gesondert angeboten."},
  # Underfloor heating in an existing floor: co2online 2026, +20-30 EUR/m².
  "fbh_rueckbau": {"severity":"medium","de":"Das Entfernen von Bodenbelag und altem Estrich ist im Preis berücksichtigt."},
  "stoff_bauseits": {"severity":"low","de":"Der Bezugsstoff wird vom Auftraggeber beigestellt; der Materialanteil entfällt. Für Menge und Eignung des beigestellten Stoffs wird nicht gehaftet."},
  "treppenhaus_monatlich": {"severity":"low","de":"Preis je Besuch. Im Monat ergibt sich bei wöchentlicher Reinigung rund das 4,3-Fache, bei 14-täglicher Reinigung rund das 2,2-Fache."},
  "unterhalt_monatlich": {"severity":"low","de":"Preis je Einsatz. Im Monat ergibt sich bei wöchentlicher Reinigung rund das 4,3-Fache, bei dreimal pro Woche das 13-Fache und bei täglicher Reinigung (Montag bis Freitag) das 21,7-Fache."},
  # § 12 Abs. 3 Nr. 1 and Nr. 4 UStG (gesetze-im-internet.de/ustg_1980/__12.html,
  # read 23.12.2026), also restated in the BMF-Schreiben of 27.02.2023
  # (III C 2 - S 7220/22/10002 :010): 0 % "für die
  # Lieferungen von Solarmodulen an den Betreiber einer
  # Photovoltaikanlage, einschließlich der für den Betrieb … wesentlichen
  # Komponenten und der Speicher …, wenn die Photovoltaikanlage auf oder in
  # der Nähe von Privatwohnungen, Wohnungen sowie öffentlichen und anderen
  # Gebäuden, die für dem Gemeinwohl dienende Tätigkeiten genutzt werden,
  # installiert wird. Die Voraussetzungen des Satzes 1 gelten als erfüllt,
  # wenn die installierte Bruttoleistung der Photovoltaikanlage laut
  # Marktstammdatenregister (MaStR) nicht mehr als 30 kW (peak) beträgt oder
  # betragen wird." … "Auch … die Installation unterliegt dem Nullsteuersatz".
  "nullsteuersatz_pv": {"severity":"high","de":"Lieferung und Installation an den Betreiber unterliegen dem Nullsteuersatz nach § 12 Abs. 3 UStG, wenn die Anlage auf oder in der Nähe eines Wohngebäudes installiert wird; bei einer Bruttoleistung laut Marktstammdatenregister bis 30 kW (peak) gelten die Voraussetzungen als erfüllt."},
  "pv_ust_pruefen": {"severity":"high","de":"Über 30 kW (peak) gilt die Vereinfachungsregel des § 12 Abs. 3 UStG nicht; ob der Nullsteuersatz anwendbar ist, ist im Einzelfall zu prüfen. Das Angebot weist den Regelsteuersatz aus."},

  # ── Wave C, Sanitär (san-02, san-07) ─────────────────────────────────
  # The customer supplies the WC, basin, tap or screen ("Wer liefert?").
  # The wording follows `stoff_bauseits` and `tapete_bauseits_moeglich`.
  "produkt_bauseits": {"severity": "medium", "de": "Das Produkt wird vom Auftraggeber beigestellt; der Produktpreis entfällt. Der Preis umfasst Montage sowie Anschluss- und Dichtmaterial. Ob das Produkt passt, wird vor der Montage geprüft. Für Mängel des Produkts selbst ist dessen Verkäufer zuständig."},
  # Rohrbruch, "Wasser ist abgestellt": nein. It used to print the note about
  # a missing shut-off valve, which says something else.
  "wasser_nicht_abgestellt": {"severity":"high","de":"Das Wasser ist noch nicht abgestellt. Bitte schließen Sie bis zum Eintreffen den Haupt- oder Wohnungsabsperrhahn, sofern er erreichbar ist."},
  # Rohrbruch out of hours: make safe now, repair on the next working day.
  "reparatur_werktag": {"severity":"medium","de":"Außerhalb der regulären Arbeitszeit wird die Schadensstelle abgesichert und provisorisch abgedichtet. Die Reparatur und, soweit nötig, Leckortung und Öffnen erfolgen am nächsten Werktag und sind zum regulären Stundensatz kalkuliert."},

  # Wave D words (inn-15, int-18): TRGS 519 is a German rule; the Austrian
  # quote says the same as `asbest_vor_1990` does there, citing nothing.
  "asbest_bauteile_vor_1990": {"severity":"critical","de":"In Gebäuden vor 1990 können Wand- und Deckenaufbauten, Rohrisolierungen, Schächte und Brandabschottungen asbesthaltig sein. Wird beim Öffnen Verdachtsmaterial angetroffen, werden die Arbeiten unterbrochen und eine Materialanalyse veranlasst. Analyse und Arbeiten nach TRGS 519 sind nicht im Angebot enthalten.",
                               "de_country":{"AT":"In Gebäuden vor 1990 können Wand- und Deckenaufbauten, Rohrisolierungen, Schächte und Brandabschottungen asbesthaltig sein. Wird beim Öffnen Verdachtsmaterial angetroffen, werden die Arbeiten unterbrochen und eine Materialanalyse veranlasst. Analyse und Asbestsanierung sind nicht im Angebot enthalten."}},
  # ── Wave C: Montage, Küche, Tischler, Fenster, Glaser (mon-06, mon-12,
  # mon-13, mon-20) ─────────────────────────────────────────────────────
  # `altgeraet_entsorgung` speaks of an appliance; a window, a door or a pane
  # is a building part.
  "altbauteil_entsorgung": {"severity":"low","de":"Ausbau und Entsorgung der alten Bauteile sind enthalten."},
  # Motorised shutters and awnings: the fitter plugs the motor into what is
  # there; a new fixed connection is the electrician's job, priced by them
  # (meister-job Markise 09/2026: Elektriker-Anschluss about 125 gross).
  "elektro_festanschluss": {"severity":"medium","de":"Der Motor wird an einen vorhandenen, abgesicherten Stromanschluss an geeigneter Stelle angeschlossen. Ein neuer fester 230-V-Anschluss ist Arbeit einer Elektrofachkraft und nicht enthalten."},
  # Replaces `e_befund` on the kitchen fit: the point is not an inspection of
  # the installation but who connects a 400 V cooker.
  "herd_elektrofachkraft": {"severity":"medium","de":"Der Anschluss von Elektroherd oder Kochfeld an den Drehstromanschluss (400 V) ist Arbeit einer Elektrofachkraft und nicht enthalten."},

  # ── Wave D, Heizung und Klima (heizung_klima.py) ─────────────────────
  # The Viessmann AT price list (06/2026) and daibau (21.11.2025) both
  # include 5 m of lines and one wall opening up to 40 cm in the montage,
  # and Viessmann leaves the supply cable to the outdoor unit to the
  # customer's electrician.
  "klima_leitung_5m": {"severity":"medium","de":"Kältemittel-, Kondensat- und Steuerleitung bis 5 m und ein Wanddurchbruch bis 40 cm Wandstärke sind enthalten; Mehrlängen werden je Meter verrechnet."},
  "klima_elektro_bauseits": {"severity":"high","de":"Die elektrische Zuleitung mit eigener Absicherung bis zum Außengerät ist bauseits herzustellen und nicht enthalten."},
  "klima_geraet_bauseits": {"severity":"medium","de":"Das Klimagerät stellt der Auftraggeber bei; es ist nicht im Preis enthalten."},
  "heizung_teile_nach_befund": {"severity":"medium","de":"Größere Ersatzteile wie Steuerplatine oder Wärmetauscher sind nicht enthalten und werden nach Befund angeboten."},
  # DE: BEG EM, Förderrichtlinie vom 17.07.2026 (in Kraft 21.07.2026, opened
  # 24.12.2026): Nr. 5.4 a / 8.4.1 d Heizungsoptimierung 15 %, iSFP-Bonus
  # 5 %; höchstens fünf Wohneinheiten; Mindestinvestition 300 EUR brutto
  # (Nr. 5); Anlage älter als zwei, fossil höchstens zwanzig Jahre, Verfahren
  # B (Anlage TMA Nr. 4.1); Antrag vor Vorhabenbeginn (Nr. 9.2.1). AT: no
  # programme checked, so the general sentence.
  "foerderung_abgleich": {"severity":"low","de":"Ob eine Förderung möglich ist, ist vor Auftragserteilung bei der zuständigen Förderstelle zu klären; die Antragstellung ist nicht enthalten.",
                          "de_country":{"DE":"Förderung nach BEG EM (Richtlinie vom 17.07.2026, gültig ab 21.07.2026): Der hydraulische Abgleich nach Verfahren B wird als Heizungsoptimierung mit 15 % gefördert, mit individuellem Sanierungsfahrplan mit 20 %, in Gebäuden mit höchstens fünf Wohneinheiten und ab 300 € förderfähigen Kosten (brutto). Die Heizung muss älter als zwei Jahre sein, eine Öl- oder Gasheizung höchstens zwanzig Jahre alt. Der Antrag ist vor Vorhabenbeginn zu stellen; die Antragstellung ist nicht enthalten."}},

  # ── Wave E P09b (solar_gold.py, heizung_klima.py klima.*) ─────────────
  # Worded without the scope words of note_claims.py: none of these says
  # what a line contains, only what is offered apart or assumed.
  # ADAC (03.12.2026): "Bei einer Nachrüstung können zusätzliche Arbeiten am
  # Zählerschrank erforderlich sein".
  "speicher_zaehlerschrank": {"severity":"medium","de":"Reicht der vorhandene Zählerschrank für den Speicher nicht aus, wird seine Erneuerung gesondert angeboten."},
  "netzbetreiber_entgelte_speicher": {"severity":"medium","de":"Entgelte und Auflagen des Netzbetreibers gehören nicht zu diesem Angebot."},
  "speicher_notstrom_gesondert": {"severity":"medium","de":"Für Not- oder Ersatzstrom sind eine Umschalteinrichtung und zusätzliche Verdrahtung nötig; sie werden nach Besichtigung gesondert angeboten."},
  "pv_reinigung_ohne_chemie": {"severity":"low","de":"Gereinigt wird mit aufbereitetem Wasser und weicher Bürste, ohne Reinigungsmittel."},
  # 42watt.de "PV reinigen" (23.12.2026), intervals by roof and location.
  "pv_reinigung_intervall_schraeg": {"severity":"low","de":"Richtwert für die nächste Reinigung: auf einem Schrägdach ab 20° in einem Wohngebiet alle 3 bis 6 Jahre."},
  "pv_reinigung_intervall_flach": {"severity":"low","de":"Richtwert für die nächste Reinigung: auf einem Flachdach oder flach geneigten Dach alle 1 bis 3 Jahre."},
  "pv_reinigung_intervall_belastet": {"severity":"low","de":"Richtwert für die nächste Reinigung: in der Nähe von Industrie, Hauptstraßen oder Bahnlinien alle 1 bis 2 Jahre, bei Tierhaltung in der Nähe häufiger."},
  "pv_check_reparatur_gesondert": {"severity":"medium","de":"Mängel, die bei der Prüfung gefunden werden, werden nach Befund gesondert angeboten."},
  "pv_check_ertrag": {"severity":"low","de":"Bei Ertragsverlust oder nach einem Unwetter wird zuerst gemessen; Ursache und Behebung stehen erst danach fest."},
  "solarthermie_heizung_bestand": {"severity":"medium","de":"Die vorhandene Heizung und Warmwasserbereitung werden als funktionsfähig angenommen; Anpassungen daran werden nach Aufwand verrechnet."},
  "lueftung_elektro_bauseits": {"severity":"high","de":"Der Stromanschluss der Lüftungsgeräte durch eine Elektrofachkraft gehört nicht zu diesem Angebot."},
  # ADAC (30.06.2026): only devices with a heating function count for the
  # KfW grant; no amount is printed (COMMON not_doing).
  "klima_heizen": {"severity":"low","de":"Zum Heizen wird ein Gerät mit Heizfunktion (Luft-Luft-Wärmepumpe) eingesetzt. Ob dafür eine Förderung möglich ist, ist vor Auftragserteilung bei der Förderstelle zu klären."},
  "klima_kaeltemittel_undicht": {"severity":"medium","de":"Fehlt Kältemittel, ist der Kältekreis meist undicht; eine Dichtheitsprüfung wird empfohlen."},
  # Wave E P11-data-fenster-montage. ADAC (15.06.2026): "6 %
  # Steigung", 36 cm Höhe → 6 m Rampe. hausjournal (05.02.2022): WDVS needs
  # Klemmstangen instead of drilled anchors.
  "rampe_steigung": {"severity":"medium","de":"Für Rollstuhlfahrer wird eine Steigung von höchstens 6 % empfohlen: eine Höhe von 36 cm braucht rund 6 m Rampe. Für größere Höhen wird eine feste Rampe nach Besichtigung angeboten."},
  "katzennetz_klemmstangen": {"severity":"low","de":"Ohne Bohren in die Fassade wird das Netz an Klemmstangen zwischen Boden und Decke des Balkons befestigt. Die Decke muss dafür tragfähig sein."},
  # Wave E P13-data-garten. No height, area or Land is named for a permit
  # or a static calculation: the Bauordnungen were not read (COMMON
  # not_doing), so the notes say what to clarify, not what applies.
  "maehroboter_geraet": {"severity":"low","de":"Der Mähroboter selbst ist nicht im Preis; er wird nach Modell gesondert angeboten."},
  "stuetzmauer_statik": {"severity":"medium","de":"Ob für die Mauer eine statische Bemessung oder eine Bewilligung nötig ist, hängt von Höhe, Hang und Bauordnung ab und ist vor Auftragserteilung zu klären. Eine Statik ist nicht enthalten."},
  "gartenhaus_bausatz": {"severity":"low","de":"Der Bausatz des Gartenhauses wird bauseits gestellt und ist nicht im Preis."},
  "gartenhaus_genehmigung": {"severity":"medium","de":"Ob das Gartenhaus bewilligungs- oder anzeigepflichtig ist, regeln Bauordnung und Gemeinde; das ist bauseits zu klären."},
  "gartenhaus_strom": {"severity":"low","de":"Der Stromanschluss des Gartenhauses ist nicht enthalten und wird von einem Elektrofachbetrieb gesondert angeboten."},
  "tor_antrieb": {"severity":"low","de":"Der Torantrieb ist mit Gerät und Montage kalkuliert. Der Stromanschluss bis zum Tor ist nicht enthalten."},
  "winterdienst_je_einsatz": {"severity":"medium","de":"Abgerechnet wird je Einsatz: Der Preis gilt für einen Einsatz auf der angegebenen Fläche. Eine vereinbarte Bereitschaftspauschale wird für die Saison verrechnet."},
}

# Wave E P06-data-maler-geruest: the scaffold in the façade price, paint
# systems, façade repairs, Stuck, and the new Maler jobs (maler_gold.py).
NOTES.update({
  "geruest_enthalten": {"severity":"medium","de":"Das Fassadengerüst ist im Preis enthalten: An- und Abtransport, Auf- und Abbau und die Standzeit laut Position „Gerüstmiete“."},
  # Maler audit (audit_maler.py).
  "leiter_grenze": {"severity":"high","de":"Dieses Angebot rechnet ohne Gerüst. Sind Flächen von der Leiter nicht sicher erreichbar, etwa ab dem dritten Geschoss, ist ein Gerüst nötig; es wird dann gesondert angeboten."},
  "moebel_verruecken": {"severity":"low","de":"Verrücken und Abdecken der Möbel im Raum ist im Preis berücksichtigt. Kleinteile und Wertsachen räumt der Auftraggeber vorher weg."},
  "anstrich_nach_spachteln": {"severity":"medium","de":"Der Anstrich nach dem Spachteln ist nicht enthalten und wird gesondert angeboten."},
  "fenster_abkleben": {"severity":"low","de":"Beschläge, Glas und Dichtungen werden abgeklebt, nicht demontiert."},
  "setzriss_ursache": {"severity":"high","de":"Die Ursache eines durchgehenden Risses ist vor der Sanierung fachlich zu klären. Diese Klärung ist nicht enthalten; arbeitet der Bauteil weiter, kann der Riss wiederkommen.",
                       "de_country":{"DE":"Die Ursache eines durchgehenden Risses ist vor der Sanierung fachlich zu klären. Diese Klärung ist nicht enthalten; arbeitet das Bauteil weiter, kann der Riss wiederkommen."}},
  "holz_vorbereitung": {"severity":"medium","de":"Reinigen und Anschleifen des vergrauten Holzes ist enthalten. Morsche Teile werden nicht ersetzt; ihr Austausch wird gesondert angeboten."},
  "lasur_intervall": {"severity":"low","de":"Anstriche auf Holz im Freien müssen regelmäßig erneuert werden: Dünnschichtlasur etwa alle 2 bis 4 Jahre, Dickschichtlasur etwa alle 4 bis 6 Jahre, je nach Ausrichtung."},
  "oel_intervall": {"severity":"low","de":"Geölte Terrassendielen im Freien brauchen etwa alle 1 bis 2 Jahre eine neue Ölschicht."},
  "boden_trocken": {"severity":"medium","de":"Angebot gilt für einen trockenen, festen Boden. Große Ausbrüche und breite Risse werden gesondert angeboten."},
  "boden_feuchte": {"severity":"high","de":"Die Feuchtigkeitssperre ist enthalten. Sie hält Feuchte unter der Beschichtung zurück, beseitigt aber nicht die Ursache; diese ist gesondert zu klären."},
  "regie_material": {"severity":"medium","de":"Farbe und Material werden nach tatsächlichem Verbrauch zusätzlich abgerechnet."},
  "farbe_beigestellt": {"severity":"low","de":"Farbe und Material stellt der Auftraggeber. Für Eignung und Menge beigestellter Ware wird nicht gehaftet."},
  "ansatz_sichtbar": {"severity":"medium","de":"Wird nur die Stelle gestrichen, kann sie sich je nach Alter der Farbe und Lichteinfall leicht abzeichnen. Ein gleichmäßiges Bild gibt nur der Anstrich der ganzen Fläche."},
  "wasser_ursache_offen": {"severity":"critical","de":"Die Wasserursache muss vor Beginn behoben und die Stelle trocken sein. Leckortung und Trocknung sind nicht enthalten; sonst kommt der Fleck wieder."},
  "farbton_unbekannt": {"severity":"medium","de":"Der vorhandene Farbton wird nach Augenmaß oder Messung nachgestellt. Eine leichte Abweichung ist möglich."},
  "versicherung_maler": {"severity":"low","de":"Die Schadstellen werden vor Beginn und nach Abschluss fotografiert. Die Zusage der Versicherung holt der Auftraggeber vorher ein."},
  "fliesenlack_aushaerten": {"severity":"medium","de":"Fliesenlack härtet über mehrere Tage aus. Bis zur Freigabe laut Herstellerangabe bleiben die Flächen trocken und unbelastet."},
  "fliesenlack_belastung": {"severity":"high","de":"Auf Böden und in der Dusche nutzt sich lackierte Fliese schneller ab als glasierte. Kratzer und Ablösungen durch Nutzung oder stehendes Wasser sind dort auf Dauer nicht zu vermeiden."},
  "fliesen_lose": {"severity":"high","de":"Lose oder gerissene Fliesen müssen vor dem Lackieren befestigt oder ersetzt werden. Das ist nicht enthalten und wird gesondert angeboten."},
  "miete_zustimmung": {"severity":"medium","de":"In einer Mietwohnung holt der Auftraggeber die Zustimmung des Vermieters vor Beginn ein."},
  "lack_aushaerten": {"severity":"medium","de":"Der Lack ist nach dem Trocknen benutzbar, aber erst nach einigen Wochen voll belastbar. Bis dahin nur feucht und ohne Scheuermittel reinigen."},
  "lack_haftprobe": {"severity":"high","de":"Auf dieser Oberfläche haftet Lack nicht von selbst. Vor Beginn wird eine Probefläche angelegt; haftet sie nicht, wird die Ausführung neu besprochen."},
  "holz_inhaltsstoffe": {"severity":"medium","de":"Holz kann Harz und Farbstoffe abgeben. Der Isoliergrund hält sie zurück; an Ästen kann trotzdem eine leichte Verfärbung durchkommen."},
  "tuer_offen": {"severity":"medium","de":"Die Tür muss während Anstrich und Trocknung mehrere Stunden offen stehen. Der Auftraggeber sorgt für die Aufsicht."},
  "brandschutztuer_lack": {"severity":"high","de":"Eine Brandschutztür darf nur nach Angabe des Herstellers beschichtet werden. Die Angaben zur Tür (Typenschild) legt der Auftraggeber vor Beginn vor."},
  "treppe_gesperrt": {"severity":"medium","de":"Die Treppe ist während Anstrich und Trocknung nicht begehbar. Auf Wunsch wird jede zweite Stufe lackiert; der Zusatzaufwand wird gesondert angeboten."},
  "stuck_gips_besichtigung": {"severity":"medium","de":"Gipsleisten sind schwer und werden angesetzt oder gedübelt. Der Preis gilt vorbehaltlich einer Besichtigung der Decke."},
  "led_elektriker": {"severity":"medium","de":"LED-Bänder, Netzteil und Anschluss sind nicht enthalten. Den Anschluss macht eine Elektrofachkraft."},
  "leisten_beigestellt": {"severity":"low","de":"Die Leisten stellt der Auftraggeber. Etwa 10 % Verschnitt sind einzuplanen; für Menge und Maßhaltigkeit wird nicht gehaftet."},
  "klimaplatten_anstrich": {"severity":"high","de":"Auf Klimaplatten gehört nur diffusionsoffene Farbe wie Silikat- oder Kalkfarbe. Dispersionsfarbe, Tapete und dicht gestellte Möbel heben die Wirkung auf."},
  "klimaplatten_waermeschutz": {"severity":"medium","de":"Der Nachweis des Wärme- und Feuchteschutzes für die Außenwand ist nicht enthalten."},
  "gipsputz_klimaplatten": {"severity":"high","de":"Gipsputz ist für den mineralischen Kleber nicht immer geeignet. Ob er grundiert oder entfernt werden muss, zeigt die Besichtigung; die Mehrarbeit wird gesondert angeboten."},
  "schimmel_vorher": {"severity":"high","de":"Der Schimmel muss entfernt sein, bevor Platten an die Wand kommen. Die Schimmelsanierung ist nicht enthalten und wird gesondert angeboten."},
  "klimaplatten_ursache": {"severity":"critical","de":"Klimaplatten helfen gegen Kondenswasser, nicht gegen Wasser aus Leitungen, Dach oder Erdreich. Die Ursache der Feuchte ist vor Beginn zu klären; die Klärung ist nicht enthalten."},
  "holz_morsch": {"severity":"medium","de":"Morsche Teile werden nicht ersetzt; ihr Austausch wird gesondert angeboten."},
  "laeden_montiert": {"severity":"medium","de":"Fensterläden, die hängen bleiben, werden nur an den zugänglichen Flächen gestrichen. Die Flächen hinter Bändern und Wandhaltern bleiben unbehandelt."},
  "silikat_untergrund": {"severity":"medium","de":"Silikatfarbe haftet nur auf mineralischem Untergrund wie Kalk-, Zement- oder Silikatputz. Auf Dispersionsanstrichen ist vorher eine Probefläche anzulegen."},
  "stuck_besichtigung": {"severity":"medium","de":"Stuckprofile und Rosetten sind nicht im Flächenpreis enthalten. Sie werden nach Besichtigung gesondert angeboten."},
  "fassade_risse_enthalten": {"severity":"medium","de":"Das Füllen von Haarrissen ist enthalten. Putzabplatzungen und breitere Risse sind nicht enthalten und werden nach Aufmaß gesondert angeboten."},
  "fassade_ausbesserung_enthalten": {"severity":"medium","de":"Das Ausbessern einzelner Putzabplatzungen ist für die angegebene Fläche enthalten. Weitere Schadstellen werden nach Aufmaß abgerechnet."},
  "fassade_putz_besichtigung": {"severity":"high","de":"Großflächige Putzschäden müssen vor dem Anstrich saniert werden. Die Putzsanierung ist nicht enthalten und wird nach Besichtigung gesondert angeboten."},
  "treppenhaus_nutzung": {"severity":"low","de":"Das Treppenhaus bleibt während der Arbeiten begehbar; Stufen und Podeste werden abgedeckt. Die Bewohner sind vorab von der Hausverwaltung zu informieren."},
  "metall_rost": {"severity":"medium","de":"Loser Altlack und loser Rost werden entfernt. Eine Entrostung bis auf das blanke Metall, etwa durch Strahlen, ist nicht enthalten und wird nach Besichtigung angeboten."},
  "mikrozement_fliesen": {"severity":"medium","de":"Alte Fliesen müssen fest sitzen. Das Befestigen oder Entfernen loser Fliesen ist nicht enthalten."},
})

# Wave E P07-data-boden-fliesen: the covering priced, doors priced, who
# clears the room, nailed parquet, the stone not impregnated (boden_gold.py).
NOTES.update({
  "belag_enthalten": {"severity":"medium","de":"Fliesen bzw. Bodenbelag sind in der gewählten Qualität samt Verschnitt im Preis enthalten, ebenso die Verlegung mit dem Material, das in den Positionen steht."},
  "tuerblatt_kuerzen_enthalten": {"severity":"medium","de":"Das Kürzen der angegebenen Türblätter ist im Preis enthalten. Weitere Tischlerarbeiten (Zargen, Beschläge) sind nicht enthalten."},
  "moebel_boden": {"severity":"medium","de":"Der Raum ist vor Arbeitsbeginn bauseits zu räumen. Möbelrücken ist nicht enthalten und wird bei Bedarf nach Aufwand verrechnet."},
  "parkett_genagelt": {"severity":"medium","de":"Genagelt oder geschraubt wird auf einen tragfähigen Holzuntergrund. Blindboden und Lagerhölzer sind nicht enthalten. Über Heizrohren wird nicht genagelt."},
  "naturstein_impraegnierung": {"severity":"medium","de":"Eine Imprägnierung des Natursteins ist nicht enthalten und wird bei Bedarf gesondert angeboten."},
})

# Wave E P08-data-sanitaer: notes of the new Sanitär jobs. The intervals are
# read off the pages cited beside each job (sanitaer_gold_b.py); the norms
# are quoted as the pages state them, with "bitte prüfen" where the page is
# not the norm or the law itself.
_P08_NOTES = {
  "hebeanlage_wartung": {"severity":"medium","de":"Hebeanlagen sind regelmäßig zu warten (DIN EN 12056-4: Einfamilienhaus jährlich, Mehrfamilienhaus halbjährlich, Gewerbe vierteljährlich; Stand 09/2024, bitte prüfen). Die Wartung ist nicht enthalten."},
  "hebeanlage_intervall": {"severity":"low","de":"Im Mehrfamilienhaus ist die Wartung alle sechs Monate, im Gewerbe alle drei Monate vorgesehen (DIN EN 12056-4; Stand 09/2024, bitte prüfen). Der Preis gilt je Termin."},
  "erdarbeiten_bauseits": {"severity":"medium","de":"Erdarbeiten für den Pumpenschacht (Aushub und Verfüllen) sind nicht enthalten."},
  "rueckstau_wartung": {"severity":"medium","de":"Rückstausicherungen sind nach DIN EN 13564 zweimal im Jahr zu warten (Erftverband, Rückstauhandbuch, Stand 11/2020). Die Wartung ist nicht enthalten."},
  "rueckstau_intervall": {"severity":"low","de":"Nach DIN EN 13564 ist die Rückstausicherung zweimal im Jahr zu warten (Erftverband, Rückstauhandbuch, Stand 11/2020). Der Preis gilt je Termin."},
  "rueckstau_boden": {"severity":"medium","de":"Der Bodenbelag über der Öffnung wird nicht wiederhergestellt; Fliesen- und Belagsarbeiten sind nicht enthalten."},
  "salz_betrieb": {"severity":"low","de":"Regeneriersalz für den Betrieb (etwa 30–80 € im Jahr) ist nicht enthalten."},
  "legionellen_pflicht": {"countries": ["DE"], "severity": "medium", "de": "Untersuchungspflicht nach § 31 TrinkwV bei gewerblicher oder öffentlicher Abgabe, wenn es Duschen gibt und der Speicher mehr als 400 Liter oder eine Leitung mehr als 3 Liter fasst: bei Vermietung mindestens alle drei Jahre. Ein- und Zweifamilienhäuser sind ausgenommen (Stand 01/2027, bitte prüfen)."},
  "legionellen_gewerbe": {"countries": ["DE"], "severity": "low", "de": "Bei öffentlicher Nutzung ist die Untersuchung mindestens jährlich vorgesehen, sofern das Gesundheitsamt keinen längeren Abstand festlegt; bei rein gewerblicher Nutzung mindestens alle drei Jahre (§ 31 TrinkwV, Stand 01/2027, bitte prüfen)."},
  "leckortung_oeffnen": {"severity":"medium","de":"Das Öffnen von Wand oder Boden und die Reparatur der Leitung sind nicht enthalten."},
  "armatur_reparatur_tausch": {"severity":"low","de":"Sind für die Armatur keine Ersatzteile mehr erhältlich, wird ein Tausch gesondert angeboten."},
  "kueche_ausschnitt": {"severity":"medium","de":"Ein neuer oder vergrößerter Ausschnitt in der Arbeitsplatte ist nicht enthalten."},
  "duschwanne_fliesen": {"severity":"medium","de":"Beim Wechsel der Duschwanne können angrenzende Fliesen beschädigt werden. Fliesenarbeiten sind nicht enthalten."},
  "gaeste_wc_umfang": {"severity":"medium","de":"Sanitärobjekte und Armatur sind in der Mittelklasse angesetzt; höherwertige Produkte werden nach Auswahl verrechnet."},
}
assert not set(_P08_NOTES) & set(NOTES), "Wave E P08 note duplicates an existing key"
NOTES.update(_P08_NOTES)
# sanitaer-09: in Germany a lead pipe is no longer a risk to point out but
# banned. verbraucherzentrale.de "Bleileitungen verboten" (Stand 02.02.2026,
# opened 24.12.2026): "Seit dem 12. Januar 2026 sind Bleirohre und
# bleihaltige Bauteile verboten." The law itself (TrinkwV) could not be
# opened (gesetze-im-internet.de 503), hence "bitte prüfen".
assert "de_country" not in NOTES["bleirohre_vor_1970"]
NOTES["bleirohre_vor_1970"]["de_country"] = {"DE": "Bleileitungen sind gesundheitsschädlich. Seit dem 12. Januar 2026 sind Bleirohre und bleihaltige Bauteile in der Trinkwasser-Installation verboten (Verbraucherzentrale, Stand 02.02.2026, bitte prüfen). Wird Blei vorgefunden, ist der gesamte Strang zu tauschen; dies ist im Angebot nicht enthalten."}

# Wave E P09a (heizung_gold.py). § 60b GModG (formerly GEG), read
# 24.12.2026 on lxgesetze.de/gmodg/60b, last amended 23.07.2026: Abs. 1
# (scope, deadlines, the four checks) and Abs. 5 (written result). The law
# was renamed and amended in July 2026, hence "bitte prüfen".
NOTES.update({
  "fbh_fraesen_pruefung": {"severity":"medium","de":"Der vorhandene Estrich muss tragfähig und dick genug für die Rohrkanäle sein. Estrichstärke und Lage vorhandener Leitungen werden vor dem Fräsen geprüft."},
  "heizungspruefung_60b": {"severity":"medium","de":"Geprüft werden die Einstellung des Wärmeerzeugers, die Umwälzpumpe, die Dämmung von Rohrleitungen und Armaturen und die mögliche Absenkung der Vorlauftemperatur. Das Ergebnis wird schriftlich dokumentiert.",
                           "de_country":{"DE":"Heizungsprüfung nach § 60b Gebäudemodernisierungsgesetz (bis Juli 2026 GEG; Stand 12/2026, bitte prüfen): vorgeschrieben für wasserführende Heizungen, die keine Wärmepumpe sind, in Gebäuden mit mindestens sechs Wohnungen oder Nutzungseinheiten; bei Einbau vor dem 1. Oktober 2009 bis zum 30. September 2027, sonst binnen eines Jahres nach Ablauf von 15 Jahren. Geprüft werden die Einstellung des Wärmeerzeugers, die Umwälzpumpe, die Dämmung von Rohrleitungen und Armaturen und die mögliche Absenkung der Vorlauftemperatur. Das Ergebnis wird schriftlich dokumentiert."}},
})

# Wave E P10-data-elektrik ────────────────────────────────────────────────
# Notes of the new Elektrik jobs (elektrik_gold.py) and options. None claims
# what a price contains (no SCOPE_WORDS), except where note_claims.py says.
_P10_NOTES = {
  "gz_herstellerangabe": {"severity":"medium","de":"Absicherung und Leitungsquerschnitt richten sich nach der Herstellerangabe des Geräts. Ein Gerät mit 400 V braucht einen dreipoligen Leitungsschutzschalter und eine fünfadrige Leitung; das wird vor Ort abgestimmt."},
  "bs_vorschrift": {"severity":"medium","de":"Ob für das Gebäude ein Blitzschutz vorgeschrieben ist, regeln Bauordnung und Normen des Landes; bitte vorab prüfen."},
  "bs_fundamenterder": {"severity":"medium","de":"Im Neubau wird ein Fundamenterder vorausgesetzt, an den die Ableitungen angeschlossen werden."},
  "video_erfassungsbereich": {"severity":"medium","de":"Den Bildbereich der Kameras vor der Montage festlegen: Ob Gehweg oder Nachbargrundstück im Bild sein dürfen, regelt das Datenschutzrecht."},
  "geraet_bauseits": {"severity":"medium","de":"Das Gerät stellt der Auftraggeber; Montage und Anschluss erfolgen nach Herstellerangabe."},
  "alarm_aufschaltung": {"severity":"medium","de":"Laufende Kosten für eine Aufschaltung auf eine Notrufzentrale oder einen Wachdienst kommen gesondert dazu."},
  "sat_zustimmung": {"severity":"medium","de":"In Miet- und Eigentumswohnungen vor der Montage die Zustimmung von Vermieter bzw. Eigentümergemeinschaft einholen."},
  "nb_zaehlerschrank": {"severity":"medium","de":"Zählerschrank, Hausanschluss und Fundamenterder sind eigene Positionen und werden gesondert angeboten."},
  "nachtspeicher_asbest": {"severity":"critical","de":"Asbesthaltige Nachtspeicheröfen darf nur ein nach TRGS 519 zugelassener Fachbetrieb ausbauen. Der Preis gilt nur, wenn ein solcher Betrieb die Arbeit ausführt."},
  "nachtspeicher_ungeprueft": {"severity":"critical","de":"Der Preis gilt nur für asbestfreie Geräte. Ob ein Gerät belastet ist, zeigt das Typenschild oder eine Prüfung vorab; belastete Geräte baut nur ein dafür zugelassener Fachbetrieb aus."},
  "ir_stromkreis": {"severity":"medium","de":"Mehrere Heizpaneele brauchen meist einen eigenen, passend abgesicherten Stromkreis. Ob der vorhandene reicht, wird vor Ort geprüft; ein neuer Stromkreis wird gesondert angeboten."},
  # Verbraucherzentrale (30.03.2026): "spätestens nach zehn Jahren" tauschen.
  "rauchmelder_tausch_10j": {"severity":"medium","de":"Rauchwarnmelder sind spätestens nach zehn Jahren zu tauschen (Verbraucherzentrale, Stand 30.03.2026); der Tausch steht als Position auf Wunsch im Angebot."},
  "rauchmelder_230v": {"severity":"medium","de":"Ein fest angeschlossener 230-V-Melder wird von einer Elektrofachkraft angeschlossen; ein Anschluss an der Decke wird vorausgesetzt."},
  # Verbraucherzentrale Niedersachsen (Stand 24.08.2026), opened 24.12.2026.
  "bkw_anmeldung": {"severity":"medium","de":"Das Balkonkraftwerk selbst gehört nicht zu diesem Angebot; ob und wo es anzumelden ist, bitte vorab klären.",
                    "de_country":{"DE":"Das Balkonkraftwerk selbst gehört nicht zu diesem Angebot. Eine Anmeldung beim Netzbetreiber ist nicht mehr nötig; die Registrierung im Marktstammdatenregister genügt (Verbraucherzentrale Niedersachsen, Stand 24.08.2026).",
                                  "AT":"Das Balkonkraftwerk selbst gehört nicht zu diesem Angebot; die Meldung beim Netzbetreiber bitte vorab klären."}},
  "leuchte_aussen": {"severity":"low","de":"Für außen eine Leuchte mit passender Schutzart wählen, mindestens IP44."},
  # As `netzbetreiber_meldung` (§ 19 Abs. 2 NAV, the DE text above).
  "wallbox_22kw": {"severity":"high","de":"Für eine Wallbox mit 22 kW bitte vor der Bestellung die Zustimmung des Netzbetreibers einholen. Wird die Wallbox mitgeliefert, gilt der angegebene Gerätepreis für 11 kW; für 22 kW ist er zu bestätigen.",
                   "de_country":{"DE":"Über 12 kVA Summen-Bemessungsleistung ist die vorherige Zustimmung des Netzbetreibers nötig (§ 19 Abs. 2 NAV); eine 22-kW-Wallbox daher vor der Bestellung beantragen. Wird die Wallbox mitgeliefert, gilt der angegebene Gerätepreis für 11 kW; für 22 kW ist er zu bestätigen."}},
  "wallbox_mfh": {"severity":"medium","de":"Im Mehrparteienhaus vorab klären: Zustimmung von Eigentümergemeinschaft oder Vermieter, Leitungsweg in der Tiefgarage und Lastmanagement."},
  "zaehlerschrank_alt": {"severity":"medium","de":"Reicht der alte Zählerschrank für die Wallbox nicht aus, wird seine Erneuerung gesondert angeboten."},
  "kanal_nach_aufmass": {"severity":"medium","de":"Kabelkanal und Aufputzmaterial werden nach Aufmaß verrechnet."},
  # elektrik-03: without the unverified Netzentgelt figure; the § 14a text
  # itself was not opened at an official source (gesetze-im-internet.de
  # answered 503 on 24.12.2026), hence "bitte prüfen".
  "zs_14a": {"severity":"high","countries":["DE"],"de":"Wärmepumpe, Wallbox, Klimaanlage und Stromspeicher mit mehr als 4,2 kW, die seit 1. Januar 2024 in Betrieb gehen, müssen vom Netzbetreiber dimmbar sein (§ 14a EnWG, Bundesnetzagentur). Für die nötige Mess- und Steuertechnik sorgt der Betreiber; im Zählerschrank ist dafür Platz vorzusehen."},
}
assert not set(_P10_NOTES) & set(NOTES), "Wave E P10 note duplicates an existing note"
NOTES.update(_P10_NOTES)
# elektrik-07: the critical note names the job that fixes it (links_gold).
assert NOTES["klassische_nullung"]["de"].endswith("Nicht im Angebot enthalten.")
NOTES["klassische_nullung"]["de"] = NOTES["klassische_nullung"]["de"].replace(
    "Nicht im Angebot enthalten.",
    "Die Sanierung ist nicht Teil dieses Angebots und wird je Raum als eigene Position angeboten.")
# Concealed services, structure and asbestos: priced after a visit.
SITE_VISIT |= {"elektrik.blitzschutz", "elektrik.neubau_haus", "elektrik.raum_neu_verkabeln",
               "elektrik.nachtspeicher_demontage", "elektrik.alarmanlage"}
# ── end Wave E P10-data-elektrik ──

# Elektrik audit (1 January 2027) ─────────────────────────────────────────
# Notes of the corrected jobs and of audit_elektrik.py. `countries` limits a
# note to the country whose rule it states (estimator.notes_for). Pages
# opened on 1.1.2027: Land Tirol Informationsblatt Balkonanlagen (03/2024),
# DEHN DS273 (11/2021), Bundesnetzagentur "Steuerbare
# Verbrauchseinrichtungen", ESV 2012 § 9 (jusline.at), ElWG § 76 (BGBl. I
# 91/2025, RIS), Verordnung (EU) 2025/656 (EUR-Lex), WKO Prüfungen für
# Arbeitsstätten (01.01.2026), AUVA Checkliste, clean-invoice.com
# Erdkabelverlegung (30.03.2026).
_AUDIT_ELEKTRIK_NOTES = {
  "maler_putz_nicht_enthalten": {"severity":"medium","de":"Maler-, Putz- und Trockenbauarbeiten sind nicht enthalten."},
  "decke_tragfaehig": {"severity":"medium","de":"Das Angebot setzt eine tragfähige Decke oder Wand voraus."},
  "uess_de": {"severity":"high","countries":["DE"],"de":"Wird ein Zählerplatz oder Verteiler neu errichtet, erneuert oder erweitert, ist Überspannungsschutz einzubauen (DIN VDE 0100-443). Er ist hier abgewählt und nicht enthalten."},
  "bkw_anschluss": {"severity":"high","de":"Welcher Anschluss zulässig ist, bitte vorab nach den Vorgaben des Landes klären.",
                    "de_country":{"AT":"Der Anschluss über Stecker und Steckdose ist in Österreich umstritten: Nach Ansicht der Bundesinnung für Elektrotechnik dürfen Erzeugungsanlagen nicht so mit dem Endstromkreis verbunden werden (Informationsblatt des Landes Tirol, März 2024). Ein Festanschluss mit eigenem Stromkreis vermeidet das; bitte mit dem Netzbetreiber abstimmen.",
                                  "DE":"Eine Schuko-Steckdose ist nur bis 960 Wp Modulleistung zulässig. Darüber, bis höchstens 2.000 Wp und 800 VA Wechselrichterleistung, ist eine Einspeisesteckdose (Wieland) vorgeschrieben (Verbraucherzentrale Niedersachsen, Stand 24.08.2026)."}},
  "geraete_intervall": {"severity":"medium","de":"Prüfintervalle richten sich nach der Nutzung und den Vorschriften des Landes.",
                        "de_country":{"AT":"Ortsveränderliche Geräte der Schutzklasse I sind in Arbeitsstätten nach ESV 2012 § 9 längstens alle 5 Jahre zu prüfen, bei geringer Belastung (z. B. Büro) alle 10 Jahre, auf Baustellen jährlich.",
                                      "DE":"Ortsveränderliche Geräte sind in Betrieben nach DGUV Vorschrift 3 alle 6 Monate zu prüfen, auf Baustellen alle 3 Monate; bei geringer Fehlerquote sind längere Abstände möglich."}},
  "wallbox_14a": {"severity":"high","countries":["DE"],"de":"Eine Wallbox mit mehr als 4,2 kW muss vom Netzbetreiber dimmbar sein (§ 14a EnWG, für Anlagen ab 1. Januar 2024). Für die nötige Mess- und Steuertechnik sorgt der Betreiber; dafür gibt es ein reduziertes Netzentgelt (Bundesnetzagentur)."},
  "wallbox_iso": {"severity":"medium","de":"Für neu errichtete Ladepunkte gelten ab 1. Jänner 2027 die Vorgaben der Verordnung (EU) 2025/656 (EN ISO 15118-20). Ob die gewählte Wallbox sie erfüllt, bitte vom Hersteller bestätigen lassen.",
                  "de_country":{"DE":"Für neu errichtete Ladepunkte gelten ab 1. Januar 2027 die Vorgaben der Verordnung (EU) 2025/656 (EN ISO 15118-20). Ob die gewählte Wallbox sie erfüllt, bitte vom Hersteller bestätigen lassen."}},
  "unterverteiler_enthalten": {"severity":"medium","de":"Im Verteiler ist kein Platz frei. Ein kleiner Unterverteiler ist als eigene Position im Preis enthalten."},
  "video_rekorder_extra": {"severity":"medium","de":"Rekorder, PoE-Switch und Speicher sind nicht enthalten."},
  "pv_check_gross": {"severity":"medium","de":"Bei Anlagen über 30 kWp hängt die Prüfzeit von der Zahl der Stränge ab; der Preis wird nach dem Anlagenplan bestätigt."},
  # audit_elektrik.py
  "regie_maengel": {"severity":"medium","de":"Die Stundenzahl ist eine Schätzung nach dem Befund. Ob danach alle Mängel behoben sind, bestätigt eine neue Prüfung; sie wird gesondert angeboten."},
  "regie_material_elektro": {"severity":"medium","de":"Material wird nach tatsächlichem Verbrauch zusätzlich abgerechnet."},
  "erdung_messung": {"severity":"high","de":"Wie viele Erder nötig sind, hängt vom Boden und von der Netzform ab und zeigt sich erst bei der Messung. Reicht der Wert nicht aus, wird ein weiterer Erder gesondert angeboten."},
  "erdung_befund": {"severity":"medium","de":"Behoben wird der Mangel an der Erdung. Andere Mängel aus dem Befund werden gesondert angeboten."},
  "erder_fels": {"severity":"high","de":"In Fels lässt sich ein Tiefenerder oft nicht einschlagen. Der Preis wird nach der Besichtigung bestätigt."},
  "graben_bauseits": {"severity":"medium","de":"Der Graben wird bauseits ausgehoben und verfüllt: üblich sind etwa 80 cm Tiefe im Garten und 60 cm unter befestigten Flächen."},
  "graben_nicht_enthalten": {"severity":"medium","de":"Grabarbeiten für das Erdkabel sind nicht enthalten."},
  "pflaster_wiederverlegen": {"severity":"medium","de":"Vorhandenes Pflaster wird wieder verlegt. Neue Steine sind nicht enthalten."},
  "luefter_schacht": {"severity":"medium","de":"Hängen mehrere Wohnungen am selben Schacht, sind Brandschutz und Zustimmung der Hausverwaltung vorab zu klären."},
  "baustrom_kosten": {"severity":"high","de":"Entgelte des Netzbetreibers und der Stromverbrauch sind nicht enthalten."},
  "baustrom_dauer": {"severity":"low","de":"Steht der Verteiler länger, wird die Miete je weiterem Monat verrechnet."},
  "notstrom_trennung": {"severity":"high","de":"Der Umschalter trennt das Haus sicher vom Netz. Der Einbau ist mit dem Netzbetreiber abzustimmen."},
  "notstrom_geraet": {"severity":"medium","de":"Aggregat, Speicher und Wechselrichter sind nicht enthalten. Ob das Gerät für den Notbetrieb geeignet ist, bitte vom Hersteller bestätigen lassen."},
  "notstrom_erdung": {"severity":"high","de":"Der Notbetrieb braucht eine eigene Erdung. Fehlt sie, wird sie gesondert angeboten."},
  "wr_passend": {"severity":"medium","de":"Der neue Wechselrichter muss zu Modulen, Strängen und Speicher passen. Das wird anhand der Unterlagen der Anlage geprüft."},
  "wr_garantie": {"severity":"medium","de":"Bitte vor dem Tausch klären, ob der Hersteller Gerät oder Einbau auf Garantie übernimmt."},
  "wr_groesse": {"severity":"medium","de":"Der Gerätepreis für Anlagen über 10 kWp ist eine Schätzung und wird mit dem gewählten Gerät bestätigt."},
  "pa_umfang": {"severity":"high","de":"Module, Unterkonstruktion, Gleichstromleitungen und Wechselrichter (Gerät) sind nicht enthalten."},
  "pa_steuerung_at": {"severity":"high","countries":["AT"],"de":"Neue und wesentlich geänderte Erzeugungsanlagen ab 3,68 kW müssen seit 1. Juni 2026 mit einer Steuereinrichtung ausgestattet sein; die Kosten trägt der Betreiber (ElWG § 76)."},
  "pa_steuer_de": {"severity":"medium","countries":["DE"],"de":"Für die Installation einer PV-Anlage bis 30 kWp an einem Wohngebäude kann der Steuersatz 0 % gelten (§ 12 Abs. 3 UStG). Ob das auch für diesen Teilauftrag gilt, prüft der Betrieb vor der Rechnung."},
  "pa_steuerbox_geraet": {"severity":"medium","de":"Das Steuergerät selbst ist nicht enthalten; welches nötig ist, gibt der Netzbetreiber vor."},
  "notlicht_intervall": {"severity":"medium","de":"Prüfintervalle richten sich nach der Nutzung und den Vorschriften des Landes.",
                         "de_country":{"AT":"Sicherheitsbeleuchtung in Arbeitsstätten ist jährlich zu prüfen, längstens alle 15 Monate (WKO, Stand 01.01.2026). Die monatliche Funktionsprüfung macht der Betreiber."}},
  "notlicht_getrennt": {"severity":"high","de":"Notleuchten bleiben unverändert und werden gesondert geprüft."},
  "wlan_reichweite": {"severity":"low","de":"Wie weit das WLAN reicht, hängt von Wänden und Decken ab. Nach der Messung kann ein weiterer Access-Point nötig sein."},
}
assert not set(_AUDIT_ELEKTRIK_NOTES) & set(NOTES), "Elektrik audit note duplicates an existing note"
NOTES.update(_AUDIT_ELEKTRIK_NOTES)
SITE_VISIT |= {"elektrik.zaehlerschrank", "elektrik.erdung", "elektrik.erdkabel",
               "elektrik.baustrom", "elektrik.gartenbeleuchtung", "elektrik.notstrom",
               "elektrik.pv_anschluss"}
# ── end Elektrik audit ──

# ── Garten audit ─────────────────────────────────────────────────────
# Notes of the corrected jobs and of audit_garten.py. Opened 1 January 2027:
# § 39 BNatSchG (dejure.org), § 12 TrinkwV (buzer.de).
_AUDIT_GARTEN_NOTES = {
  "leitungen_eingemessen": {"severity":"medium","de":"Die Lage der Leitungen im Boden ist laut Auftraggeber bekannt. Die Pläne sind vor Arbeitsbeginn zu übergeben."},
  "winterdienst_werktags": {"severity":"high","de":"Der Dienst gilt nur an Werktagen. An Samstagen, Sonn- und Feiertagen bleibt die Pflicht beim Eigentümer."},
  "holzpflege_intervall": {"severity":"low","de":"Holz im Freien vergraut mit der Zeit. Regelmäßiges Reinigen und Ölen hält die Farbe; die Pflege ist nicht enthalten."},
  "treppe_gelaender": {"severity":"high","de":"Geländer und Handlauf sind nicht enthalten. Ob eine Absturzsicherung nötig ist, ist vor Ausführung zu klären."},
  "gehoelz_beseitigen": {"severity":"high","countries":["DE"],"de":"Hecken, Gebüsche und andere Gehölze dürfen vom 1. März bis 30. September nicht beseitigt werden (§ 39 BNatSchG). Die Arbeit wird außerhalb dieser Zeit ausgeführt."},
  "maehroboter_gross": {"severity":"medium","de":"Der Preis für Flächen über 800 m² ist eine Schätzung und wird nach der Besichtigung bestätigt."},
  "zisterne_hausnutzung": {"severity":"high","de":"Das Leitungsnetz im Haus und die Nachspeisung mit Trinkwasser sind nicht enthalten. Regenwasser und Trinkwasser dürfen nicht verbunden sein.",
                           "de_country":{"DE":"Das Leitungsnetz im Haus und die Nachspeisung mit Trinkwasser sind nicht enthalten. Die Anlage ist dem Gesundheitsamt spätestens vier Wochen vor Baubeginn anzuzeigen (§ 12 TrinkwV)."}},
  # audit_garten.py
  "platten_stelzlager": {"severity":"medium","de":"Stelzlager brauchen einen festen, ebenen Untergrund mit Gefälle, zum Beispiel Beton."},
  "duengen_waessern": {"severity":"low","de":"Nach dem Düngen ist der Rasen bauseits zu wässern, wenn es nicht regnet."},
  "duengen_herbst": {"severity":"low","de":"Herbstdünger wird im Herbst ausgebracht; der Termin richtet sich nach dem Wetter."},
  "duengen_kalk": {"severity":"low","de":"Ob der Boden Kalk braucht, zeigt ein pH-Test. Er ist nicht enthalten."},
  "bewaesserung_teile": {"severity":"medium","de":"Ersatzteile sind nicht enthalten und werden nach Verbrauch verrechnet."},
  "tor_ersatzteile": {"severity":"medium","de":"Kleinteile sind kalkuliert. Größere Ersatzteile werden nach der Besichtigung gesondert angeboten."},
  "pflaster_ursache": {"severity":"medium","de":"Zeigt sich beim Öffnen eine andere Ursache, etwa ein undichtes Rohr, wird deren Behebung gesondert angeboten."},
  "pflaster_wurzeln": {"severity":"high","de":"Das Kappen von Wurzeln kann den Baum schwächen. Bei geschützten Bäumen ist vorher die Gemeinde zu fragen."},
  "zaun_bestand": {"severity":"low","de":"Neue Teile können sich in Farbe und Maß vom bestehenden Zaun unterscheiden."},
  "baumkontrolle_umfang": {"severity":"medium","de":"Die Kontrolle erfolgt mit freiem Auge vom Boden aus. Untersuchungen mit Geräten und ein Gutachten sind nicht enthalten."},
  "baumkontrolle_gefahr": {"severity":"high","de":"Bis zur Kontrolle ist der Bereich unter dem Baum bauseits abzusperren."},
  "planung_umfang": {"severity":"medium","de":"Einreichpläne, Vermessung und Genehmigungen sind nicht enthalten."},
  "planung_anrechnung": {"severity":"low","de":"Wird der Garten danach durch uns gebaut, wird der Betrag der Planung bei der Schlussrechnung abgezogen."},
  "boden_tragfaehig_garten": {"severity":"medium","de":"Der Preis gilt für normalen Boden ohne Fels, Bauschutt und Altlasten."},
  "grab_ordnung": {"severity":"medium","de":"Die Ordnung des Friedhofs ist einzuhalten. Gebühren des Friedhofs sind nicht enthalten."},
  "wiese_kontrolle": {"severity":"medium","de":"Die Fläche ist vor dem Mähen bauseits von Steinen, Draht und Müll zu befreien."},
  "teich_tiere": {"severity":"medium","de":"Fische und andere Tiere werden vor Beginn bauseits umgesetzt, wenn das Wasser abgelassen wird."},
}
assert not set(_AUDIT_GARTEN_NOTES) & set(NOTES), "Garten audit note duplicates an existing note"
NOTES.update(_AUDIT_GARTEN_NOTES)
SITE_VISIT |= {"garten.platten_verlegen", "garten.gartentor", "garten.pflaster_reparatur",
               "garten.zaun_reparatur", "garten.gartenplanung", "garten.gelaende_modellieren",
               "garten.natursteinmauer", "garten.winterfest", "garten.teich_pflege"}
# ── end Garten audit ──

# ── Sanitär audit ────────────────────────────────────────────────────
# Opened 1 January 2027: § 43 GModG (haufe.de, buzer.de), §§ 31 and 51
# TrinkwV (buzer.de), § 19 Abs. 2 NAV (gesetze.legal, ra.de), Notruf 128
# (oesterreich.gv.at), § 9 KSchG (jusline.at: a consumer's warranty cannot be
# excluded, which is why no note here says it is).
_AUDIT_SANITAER_NOTES = {
  "blei_strang": {"severity":"critical","de":"Bleileitungen sind gesundheitsschädlich. Der Ersatz des angebotenen Strangs ist enthalten, weitere Bleileitungen im Gebäude nicht.",
                  "de_country":{"DE":"Bleileitungen sind gesundheitsschädlich und in der Trinkwasser-Installation seit dem 12. Januar 2026 verboten (Verbraucherzentrale, Stand 02.02.2026, bitte prüfen). Der Ersatz des angebotenen Strangs ist enthalten, weitere Bleileitungen im Gebäude nicht."}},
  "vorwand_tausch": {"severity":"high","de":"Für den neuen Unterputz-Spülkasten wird die Vorwand geöffnet. Fliesen-, Trockenbau- und Malerarbeiten sind nicht enthalten."},
  "gasleitung_ohne_abgas": {"severity":"high","de":"Bestehende Gasleitung und Elektroanschluss werden als normgerecht und weiterverwendbar angenommen. Die neue Abgasanlage ist als eigene Position kalkuliert; der Preis gilt vorbehaltlich der Prüfung vor Ort."},
  "abgas_ungeklaert": {"severity":"high","de":"Bestehende Gasleitung und Elektroanschluss werden als normgerecht angenommen. Ob die Abgasführung bleiben kann, ist vor der Bestellung zu klären; eine neue Abgasanlage ist nicht enthalten."},
  "gas_gmodg_de": {"severity":"high","countries":["DE"],"de":"Gasheizungen, die nach dem 29. Juli 2026 in ein bestehendes Gebäude eingebaut werden, müssen einen wachsenden Anteil klimaneutraler Brennstoffe nutzen: 10 % ab 2029, 15 % ab 2030, 30 % ab 2035 und 60 % ab 2040 (§ 43 GModG, Stand 01/2027, bitte prüfen)."},
  "leck_ort_unbekannt": {"severity":"medium","de":"Der Preis gilt für eine Schadensstelle. Wo sie liegt, zeigt erst die Leckortung; weitere undichte Stellen werden nach Aufwand verrechnet."},
  "oeffnung_ohne_schliessen": {"severity":"medium","de":"Das Öffnen von Wand oder Boden ist enthalten. Schließen, Verputzen, Fliesen und Malen sind nicht enthalten."},
  "wannenarmatur_bestand": {"severity":"low","de":"Die vorhandene Wannenarmatur wird weiterverwendet. Eine neue ist nicht enthalten."},
  "wand_schief": {"severity":"medium","de":"Die Wände sind nicht gerade. Der übliche Ausgleich mit Profilen ist kalkuliert; größere Abweichungen werden nach Aufwand verrechnet."},
  "silikonfuge_pflege": {"severity":"low","de":"Silikonfugen sind Wartungsfugen. Sie sind regelmäßig zu prüfen und bei Bedarf zu erneuern."},
  "hebeanlage_grauwasser": {"severity":"medium","de":"Die Kleinhebeanlage ist nur für Wasser ohne Fäkalien. Sie braucht eine Steckdose in der Nähe und regelmäßige Wartung; beides ist nicht enthalten."},
  "legionellen_stelle": {"severity":"medium","countries":["DE"],"de":"Probennahme und Untersuchung erfolgen durch eine zugelassene Untersuchungsstelle."},
  "dh_netzbetreiber": {"severity":"high","countries":["DE"],"de":"Ein zusätzlicher Durchlauferhitzer erhöht die benötigte Leistung und ist dem Netzbetreiber mitzuteilen (§ 19 Abs. 2 NAV). Je nach dessen Anschlussbedingungen ist eine Zustimmung nötig."},
  # audit_sanitaer.py
  "regie_stoerung": {"severity":"medium","de":"Die Fehlersuche wird nach Zeit verrechnet, auch wenn sich die Ursache nicht gleich findet."},
  "regie_material_sanitaer": {"severity":"low","de":"Material und Ersatzteile werden nach Verbrauch verrechnet und sind nicht enthalten."},
  "regie_material_kunde": {"severity":"low","de":"Das Material stellt der Auftraggeber. Für Mängel des Materials ist dessen Verkäufer zuständig."},
  "druckminderer_wartung": {"severity":"low","de":"Druckminderer und Filter brauchen regelmäßige Wartung. Sie ist nicht enthalten."},
  "hws_platz": {"severity":"medium","de":"Der Preis gilt für eine gut zugängliche Leitung nach dem Wasserzähler mit genug Platz."},
  "aussenhahn_winter": {"severity":"medium","de":"Auch ein frostsicherer Hahn friert ein, wenn im Winter ein Schlauch oder eine Kupplung daran bleibt. Bitte vor dem ersten Frost abnehmen."},
  "aussenhahn_fassade": {"severity":"medium","de":"Die Bohrung wird abgedichtet. Arbeiten an Putz, Farbe oder Wärmedämmung der Fassade sind nicht enthalten."},
  "gasgeruch": {"severity":"critical","de":"Bei Gasgeruch: nichts einschalten, Fenster öffnen, Gashahn schließen, Haus verlassen und von draußen den Notdienst des Gasnetzbetreibers rufen.",
                "de_country":{"AT":"Bei Gasgeruch: nichts einschalten, Fenster öffnen, Gashahn schließen, Haus verlassen und von draußen den Gasnotruf 128 rufen."}},
  "gas_reparatur": {"severity":"high","de":"Der Preis umfasst die Prüfung und den Befund. Mängel werden im Befund genannt; ihre Behebung wird gesondert angeboten."},
  "gas_intervall": {"severity":"low","de":"Die Abstände der Überprüfung richten sich nach dem Landesrecht; in Wien sind es höchstens 15 Jahre (MA 36, bitte prüfen).",
                    "de_country":{"DE":"Die Gebrauchsfähigkeit der Gasleitung ist alle 12 Jahre zu prüfen (DVGW-TRGI 2018, laut Netzbetreiber; bitte prüfen)."}},
  "kanal_grenze": {"severity":"medium","de":"Der Preis gilt bis zum kalkulierten Aufwand. Lässt sich die Leitung nicht frei machen, wird das weitere Vorgehen vorher abgestimmt."},
  "kanal_zugang": {"severity":"medium","de":"Ein Putzstück oder Schacht muss zugänglich sein. Freilegen ist nicht enthalten."},
  "geraet_bestand": {"severity":"low","de":"Das Gerät steht bereit und der Wasser-, Abfluss- und Stromanschluss ist vorhanden. Am Ende wird ein Probelauf gemacht."},
  "rohinst_umfang": {"severity":"high","de":"Enthalten sind die Leitungen im Raum bis zu den Anschlüssen. Sanitärobjekte, Armaturen, Fliesen und die Steigleitung im Haus sind nicht enthalten."},
  "versetzen_umfang": {"severity":"medium","de":"Fliesen-, Putz- und Malerarbeiten nach dem Schließen der Wand sind nicht enthalten."},
  "fallstrang_faserzement": {"severity":"critical","de":"Alte Abwasserrohre aus Faserzement können Asbest enthalten. Sie werden erst nach einer Probe und durch einen dafür befugten Betrieb ausgebaut; das ist nicht enthalten."},
  "fallstrang_bewohner": {"severity":"medium","de":"Während der Arbeiten können alle Wohnungen am Strang WC und Abflüsse nicht benutzen. Die Abstimmung erfolgt bauseits."},
  "trocknung_strom": {"severity":"medium","de":"Der Strom der Trocknungsgeräte kommt vom Auftraggeber und ist nicht enthalten."},
  "trocknung_dauer": {"severity":"medium","de":"Die Trocknungsdauer ist geschätzt. Abgerechnet werden die tatsächlichen Gerätetage bis zur Freimessung."},
  "trocknung_ursache": {"severity":"high","de":"Das Leck muss behoben sein, bevor getrocknet wird. Die Reparatur ist nicht enthalten."},
  "gasgeraet_befund": {"severity":"high","de":"Ob das Gerät am vorhandenen Abgasweg betrieben werden darf, bestätigt der Rauchfangkehrer. Sein Befund ist nicht enthalten."},
  "gasherd_duesen": {"severity":"medium","de":"Der Gasherd muss für die vorhandene Gasart geeignet sein. Ein Umbau der Düsen ist nicht enthalten."},
  "wasserzaehler_eichung": {"severity":"low","de":"Wasserzähler müssen regelmäßig getauscht werden. In Österreich ist ein Abstand von fünf Jahren üblich (Stadtwerk Bregenz, 2024).",
                            "de_country":{"DE":"Die Eichfrist für Wasserzähler beträgt sechs Jahre (ista, bitte prüfen)."}},
  "wasserzaehler_versorger": {"severity":"medium","de":"Den Hauptzähler tauscht meist der Wasserversorger. Ein Gartenwasserzähler ist vorab mit ihm abzustimmen."},
  "duschwc_strom": {"severity":"high","de":"Ein Dusch-WC braucht Strom neben dem WC. Die Zuleitung durch einen Elektriker ist nicht enthalten."},
  "paneele_untergrund": {"severity":"medium","de":"Die Wand muss trocken, fest und eben sein. Ausgleich oder Abbruch loser Fliesen ist nicht enthalten."},
  "filter_hygiene": {"severity":"low","de":"Nicht rückspülbare Filter werden etwa alle sechs Monate getauscht, rückspülbare etwa alle zwei Monate gespült."},
}
assert not set(_AUDIT_SANITAER_NOTES) & set(NOTES), "Sanitär audit note duplicates a note"
NOTES.update(_AUDIT_SANITAER_NOTES)
SITE_VISIT |= {"sanitaer.rohinstallation", "sanitaer.fallstrang", "sanitaer.trocknung",
               "sanitaer.anschluss_versetzen", "sanitaer.wandpaneele"}
# ── end Sanitär audit ──

# ── Heizung audit ────────────────────────────────────────────────────
# Opened 1 January 2027: Kehrtarif Wien 2026, KÜO figures and AwSV duties as
# 42watt states them, WKO and BMLUK on the Kesseltausch (subsidies.py).
_AUDIT_HEIZUNG_NOTES = {
  "fbh_trocken_last": {"severity":"medium","de":"Trockenestrich bzw. Lastverteilschicht über dem Trockensystem ist nicht enthalten."},
  "wp_genehmigung": {"severity":"high","de":"Erdbohrung und Brunnen brauchen in der Regel eine wasserrechtliche Bewilligung. Antrag und Gebühren sind nicht enthalten."},
  "wp_wasser_richtwert": {"severity":"high","de":"Der Brunnenausbau ist ein Richtwert nach Baukostendaten. Tiefe und Wassermenge zeigt erst die Probebohrung."},
  "oeltank_fachbetrieb_de": {"severity":"high","countries":["DE"],"de":"Anlagen über 1.000 Liter und jeden Erdtank darf nur ein Fachbetrieb nach AwSV stilllegen. Ist eine Prüfung durch Sachverständige nötig, wird sie gesondert verrechnet (bitte prüfen)."},
  "oeltank_erdtank": {"severity":"medium","de":"Ob der Erdtank ausgebaut oder verfüllt wird, entscheidet die zuständige Behörde. Das Wiederherstellen von Garten und Belägen ist nicht enthalten."},
  "oeltank_restoel_menge": {"severity":"medium","de":"Die Restölmenge ist geschätzt und wird nach dem Absaugen genau verrechnet."},
  "warmwasser_nicht_enthalten": {"severity":"medium","de":"Ein Warmwasserspeicher ist nicht enthalten."},
  "pv_reinigung_buehne": {"severity":"medium","de":"Miete und Stellplatz der Hubarbeitsbühne sind nicht enthalten und werden gesondert angeboten."},
  # audit_heizung.py
  "kehrtarif_land": {"severity":"medium","countries":["AT"],"de":"Grundlage ist der Höchsttarif für Wien 2026 (LGBl. Nr. 66/2025). Der Tarif für 2027 ist vor dem Angebot zu prüfen."},
  "kehrtarif_anderes_land": {"severity":"high","countries":["AT"],"de":"Jedes Bundesland hat einen eigenen Höchsttarif. Die Preise sind vor dem Angebot an den Tarif des Landes anzupassen."},
  "tarif_land_at": {"severity":"medium","countries":["AT"],"de":"Für diese Arbeit kann der Höchsttarif des Bundeslandes gelten; der Preis darf ihn nicht überschreiten (bitte prüfen)."},
  "abnahme_maengel": {"severity":"medium","de":"Werden Mängel gefunden, ist nach der Behebung ein weiterer Termin nötig; er ist nicht enthalten."},
  "abnahme_zustaendig_de": {"severity":"high","countries":["DE"],"de":"Die Bescheinigung für eine neue Feuerstätte stellt der bevollmächtigte Bezirksschornsteinfeger aus; die Gebühr richtet sich nach Landesrecht (bitte prüfen)."},
  "abnahme_wieder": {"severity":"medium","de":"Ein lange unbenützter Kamin wird vor der Benützung gekehrt und geprüft; die Kehrung ist nicht enthalten."},
  "messung_grenzwert": {"severity":"medium","de":"Werden Grenzwerte nicht eingehalten, ist das Gerät einzustellen und neu zu messen; beides ist nicht enthalten."},
  "ausbrennen_sicherheit": {"severity":"high","de":"Der Kamin muss vorher geprüft und frei zugänglich sein. Schäden durch alte Risse im Kamin sind nicht enthalten."},
  "kamera_sanierung": {"severity":"medium","de":"Der Preis umfasst die Untersuchung. Eine Sanierung wird nach dem Ergebnis gesondert angeboten."},
  "kaminbrand_sperre": {"severity":"critical","de":"Nach einem Kaminbrand darf der Kamin erst wieder benützt werden, wenn er geprüft und freigegeben ist."},
  "reinigung_keine_wartung": {"severity":"medium","de":"Die Reinigung ersetzt nicht die Wartung durch den Heizungsbetrieb."},
  "ofen_kalt": {"severity":"low","de":"Der Ofen muss beim Termin kalt sein. Bitte am Vortag nicht mehr heizen."},
  "ofen_teile": {"severity":"medium","de":"Ersatzteile wie Scheibe, Zündung oder Gebläse sind nicht enthalten und werden nach Befund angeboten."},
  "fss_hoheitlich": {"severity":"medium","countries":["DE"],"de":"Die Gebühr ist durch die Kehr- und Überprüfungsordnung festgelegt (1,40 € je Arbeitswert, Stand 12/2026). Zuständig ist der bevollmächtigte Bezirksschornsteinfeger."},
  "stilllegen_meldung": {"severity":"medium","de":"Die Stilllegung ist dem zuständigen Rauchfangkehrer zu melden.",
                         "de_country":{"DE":"Die Stilllegung ist dem bevollmächtigten Bezirksschornsteinfeger zu melden."}},
  "lueftung_zugang": {"severity":"medium","de":"Gerät und alle Ventile müssen frei zugänglich sein. Fehlende Reinigungsöffnungen werden gesondert verrechnet."},
  "rauch_notruf": {"severity":"critical","de":"Bei Feuer oder Rauch im Raum: Haus verlassen und die Feuerwehr rufen (122).",
                   "de_country":{"DE":"Bei Feuer oder Rauch im Raum: Haus verlassen und die Feuerwehr rufen (112)."}},
  "kamin_hoehe": {"severity":"high","de":"Höhe der Mündung und Abstand zu Fenstern richten sich nach dem Baurecht. Ob eine Baubewilligung nötig ist, ist vor Beginn zu klären.",
                  "de_country":{"DE":"Höhe der Mündung und Abstand zu Fenstern richten sich nach dem Baurecht. Ob eine Baugenehmigung nötig ist, ist vor Beginn zu klären."}},
  "geruest_hoch": {"severity":"medium","de":"Der Preis gilt für Arbeiten von der Leiter aus. Ein Gerüst oder eine Hubarbeitsbühne wird bei Bedarf gesondert angeboten."},
  "fernwaerme_versorger": {"severity":"high","de":"Anschlussgebühr, Hausanschlussleitung und Grabarbeiten verrechnet der Fernwärmeversorger; sie sind nicht enthalten."},
  "fbh_spuelen_rohr": {"severity":"medium","de":"Alte Kunststoffrohre können spröde sein. Undichte Stellen, die beim Spülen sichtbar werden, werden gesondert repariert."},
  "heizungswasser_norm": {"severity":"low","de":"Die Anforderungen an das Füllwasser richten sich nach ÖNORM H 5195 und den Angaben des Kesselherstellers.",
                          "de_country":{"DE":"Die Anforderungen an das Füllwasser richten sich nach VDI 2035 und den Angaben des Kesselherstellers."}},
  "pumpe_passend": {"severity":"low","de":"Der Preis gilt für eine Pumpe im Einfamilienhaus mit gleicher Einbaulänge. Größere Pumpen werden nach Typenschild angeboten."},
  "heizkoerper_zweiter_termin": {"severity":"medium","de":"Der zweite Termin zum Anbauen ist im Preis berücksichtigt."},
  "einzelraum_strom": {"severity":"medium","de":"Am Heizkreisverteiler muss eine Steckdose vorhanden sein. Ein neuer Stromanschluss ist nicht enthalten."},
  "pv_umbau_zustand": {"severity":"medium","de":"Der Zustand der Module wird vor dem Abbau festgehalten. Defekte Module oder Stecker werden gesondert verrechnet."},
  "pv_stoerung_teile": {"severity":"medium","de":"Enthalten ist die Fehlersuche. Geräte wie ein neuer Wechselrichter werden nach Befund angeboten."},
  "pv_sturm": {"severity":"high","de":"Nach einem Unwetter bitte lose Module und Kabel nicht berühren. Fotos für die Versicherung vor der Reparatur aufnehmen."},
  "flachdach_statik": {"severity":"critical","de":"Die Tragfähigkeit des Daches für Module und Ballast ist vor Montage nachzuweisen; der Nachweis ist nicht enthalten."},
  "flachdach_dichtung": {"severity":"high","de":"Die Dachabdichtung muss dicht und noch lange haltbar sein. Ausbessern oder Erneuern ist nicht enthalten."},
}
assert not set(_AUDIT_HEIZUNG_NOTES) & set(NOTES), "Heizung audit note duplicates a note"
NOTES.update(_AUDIT_HEIZUNG_NOTES)
SITE_VISIT |= {"rauchfangkehrer.ausschlagen", "heizung.edelstahlkamin", "heizung.fernwaerme",
               "heizung.kessel_tausch", "solar.pv_umbau", "solar.pv_flachdach", "solar.notstrom"}
# ── end Heizung audit ──

# ── Wave E P12-data-dach-bau ─────────────────────────────────────────
# Site visits for the new jobs where what is behind the wall, under the
# floor or in the ground decides the work (bau_gold.SITE_VISIT), and the
# Gaube (Statik, Aufmaß).
import bau_gold as _p12_bau  # noqa: E402
SITE_VISIT |= _p12_bau.SITE_VISIT | {"dach.gaube"}
# Legal statements cite the page they were read on and say "bitte prüfen"
# where that page is not the official text (BRIEF). TRGS is a German rule:
# the Austrian text names a "befugten Betrieb" instead.
NOTES.update({
  "rinne_reinigen_umfang": {"severity":"low","de":"Laub und Schlamm aus der Rinne werden mitgenommen und entsorgt. Schäden an Rinne, Rinnenhaltern oder Fallrohren werden gemeldet und gesondert angeboten."},
  "folgeschaeden_dach": {"severity":"medium","de":"Folgeschäden durch eingedrungenes Wasser an Dämmung, Decken und Innenräumen sind nicht enthalten."},
  "flachdach_zweimal": {"severity":"low","de":"Flachdächer sollten zweimal im Jahr kontrolliert werden, im Frühjahr und im Herbst."},
  "ueberdachung_genehmigung": {"severity":"high","de":"Ob eine Genehmigung nötig ist, regelt die Bauordnung; bitte vor Auftrag bei der Gemeinde prüfen. Antrag und Gebühren sind nicht im Angebot enthalten.",
                               "de_country":{"DE":"Ob eine Baugenehmigung nötig ist, regelt die Landesbauordnung; Größe, Abstand zur Grenze und Lage entscheiden. Bitte vor Auftrag beim Bauamt prüfen. Antrag und Gebühren sind nicht im Angebot enthalten.",
                                             "AT":"Ob eine Baubewilligung oder Bauanzeige nötig ist, regelt die Bauordnung des Bundeslandes; bitte vor Auftrag bei der Gemeinde prüfen. Einreichung und Gebühren sind nicht im Angebot enthalten."}},
  "fundament_bauseits": {"severity":"medium","de":"Fundamente sind vorhanden bzw. werden bauseits hergestellt; sie sind nicht im Angebot enthalten."},
  "gruendach_statik": {"severity":"high","de":"Die Tragfähigkeit des Dachs für die zusätzliche Last des Gründachs (extensiv etwa 60–150 kg/m², intensiv etwa 300–1.000 kg/m²) ist vorab bauseits bzw. durch einen Statiker zu bestätigen; die statische Prüfung ist nicht im Angebot enthalten."},
  "vordach_wdvs": {"severity":"medium","de":"An einer gedämmten Fassade (Wärmedämmverbundsystem) sind besondere Abstandsmontagesysteme nötig; der Mehraufwand wird nach Befund angeboten."},
  "gaube_extras": {"severity":"high","de":"Fenster, Innenausbau der Gaube und die Baugenehmigung sind nicht im Angebot enthalten und werden gesondert angeboten."},
  "gmodg_36_daemmpflicht": {"severity":"high","de":"Bei einer Dacherneuerung können Mindestanforderungen an die Dämmung gelten; bitte prüfen. Die Dämmung wird als eigene Position angeboten.",
                            "de_country":{"DE":"Wird mehr als 10 % der Dachfläche erneuert, verlangt § 36 GModG eine Dämmung auf einen U-Wert von höchstens 0,24 W/(m²K) (Steildach; Stand: 42watt.de, 12/2026, bitte prüfen). Ausgenommen sind Dächer, die nach dem 31.12.1983 nach energiesparrechtlichen Vorschriften errichtet oder erneuert wurden (Anlage 7 GModG). Die Dämmung wird als eigene Position angeboten.",
                                          "AT":"Bei einer Dacherneuerung können nach der Bauordnung des Bundeslandes Mindestanforderungen an die Dämmung gelten; bitte prüfen. Die Dämmung wird als eigene Position angeboten."}},
  "gmodg_35_geschossdecke": {"severity":"medium","de":"Ob eine Pflicht zur Dämmung der obersten Geschossdecke besteht, bitte vor Auftrag prüfen.",
                             "de_country":{"DE":"Nach § 35 GModG ist die oberste Geschossdecke auf einen U-Wert von höchstens 0,24 W/(m²K) zu dämmen. Bei selbst bewohnten Ein- und Zweifamilienhäusern gilt die Pflicht für neue Eigentümer innerhalb von zwei Jahren nach dem Eigentümerwechsel (Stand: 42watt.de 12/2026 und co2online.de 04.09.2025, bitte prüfen).",
                                           "AT":"Ob eine Pflicht zur Dämmung der obersten Geschossdecke besteht, richtet sich nach der Bauordnung des Bundeslandes; bitte prüfen."}},
  "kerndaemmung_voraussetzung": {"severity":"high","de":"Voraussetzung ist eine durchgehende, trockene Luftschicht im zweischaligen Mauerwerk; sie wird vor Beginn geprüft. Ein Gerüst oder eine Hubarbeitsbühne wird bei Bedarf gesondert angeboten."},
  "feuchte_ursache": {"severity":"high","de":"Die Ursache der Feuchte (aufsteigend, seitlich eindringend, Kondensat oder Leitungsschaden) ist vor Beginn zu klären; ein Feuchtegutachten ist nicht im Angebot enthalten."},
  "feuchte_mischmauerwerk": {"severity":"medium","de":"Bei Bruchstein- oder Mischmauerwerk ist der Verbrauch an Injektionsmittel schwer vorherzusagen; Mehrverbrauch wird nach Aufwand verrechnet."},
  "leitungen_erdreich": {"severity":"high","de":"Leitungen im Erdreich (Wasser, Strom, Gas, Kanal) sind vor dem Aufgraben bauseits anzugeben. Pflaster, Beete und Wege an der Hauswand werden nicht wiederhergestellt."},
  "kernbohrung_bewehrung": {"severity":"medium","de":"Bohrungen durch tragende Decken und Wände nur nach Freigabe; die Lage der Bewehrung und von Leitungen ist vorher zu klären."},
  "bodenplatte_baugrund": {"severity":"medium","de":"Angebot gilt für tragfähigen, ebenen Baugrund. Ein Bodengutachten ist nicht im Angebot enthalten."},
  "abbruch_anzeige": {"severity":"high","de":"Ob für den Abbruch eine Anzeige oder Genehmigung nötig ist, regelt die Bauordnung; die Abklärung ist nicht im Angebot enthalten.",
                      "de_country":{"DE":"Ob für den Abbruch eine Anzeige oder Genehmigung nötig ist, regelt die Landesbauordnung; die Abklärung ist nicht im Angebot enthalten.",
                                    "AT":"Ob für den Abbruch eine Anzeige oder Genehmigung nötig ist, regelt die Bauordnung des Bundeslandes; die Abklärung ist nicht im Angebot enthalten."}},
  "asbest_labor_nach_aufwand": {"severity":"high","de":"Die Laboranalyse wird je Probe zum Laborpreis gesondert verrechnet; sie ist nicht im Angebot enthalten."},
  "asbest_nach_begehung": {"severity":"critical","de":"Asbestarbeiten erfolgen nach TRGS 519 durch einen Betrieb mit sachkundiger Person. Der Preis ist ein Richtwert; verbindlich wird er nach Begehung und Materialanalyse.",
                           "de_country":{"AT":"Asbestarbeiten erfolgen durch einen dafür befugten Betrieb. Der Preis ist ein Richtwert; verbindlich wird er nach Begehung und Materialanalyse."}},
  "grabmal_genehmigung": {"severity":"medium","de":"Für das Aufstellen und Abbauen ist eine Genehmigung der Friedhofsverwaltung nötig; deren Gebühr ist nicht im Angebot enthalten."},
  "isfp_foerderung": {"severity":"medium","de":"Ob eine Förderung möglich ist, bitte vor Auftrag bei der Förderstelle prüfen; die Antragstellung ist nicht im Angebot enthalten.",
                      "de_country":{"DE":"Die Energieberatung für Wohngebäude mit Sanierungsfahrplan wird vom Bund bezuschusst; der Zuschuss beträgt 50 % des Honorars, höchstens 650 € bei ein oder zwei Wohnungen und 850 € ab drei. Die Beratung darf erst nach der Bewilligung beginnen; die aktuellen Bedingungen bitte vorab beim BAFA prüfen. Die Antragstellung ist nicht im Angebot enthalten.",
                                    "AT":"Der individuelle Sanierungsfahrplan ist ein deutsches Förderinstrument. In Österreich bitte die Förderstellen von Bund und Land anfragen; die Antragstellung ist nicht im Angebot enthalten."}},
  "statik_enthalten": {"severity":"critical","de":"Eingriffe in tragende Bauteile erfordern eine statische Berechnung und Freigabe vor Arbeitsbeginn. Eine Pauschale für den Statiker ist kalkuliert; aufwendigere Nachweise werden nach Aufwand verrechnet."},
})
# dach_fassade-01: the asbestos removal is priced now (dach_gold.ASBEST_OPS).
NOTES["faserzement_altdeckung"] = {
  "severity":"critical","de":"Faserzementplatten, die bis 31.10.1993 verlegt wurden, können Asbest enthalten. Abnehmen, Verpacken und Entsorgen der Altdeckung nach TRGS 519 durch eine sachkundige Person sind im Angebot enthalten (Schutzmaßnahmen, Baustelleneinrichtung, Deponie). Nur anbieten, wenn Ihr Betrieb diese Sachkunde hat oder ein Subunternehmer mit Sachkunde arbeitet.",
  "de_country":{"AT":"Faserzementplatten, die bis Ende 1993 verlegt wurden, können Asbest enthalten. Abnehmen, Verpacken und Entsorgen der Altdeckung durch einen Betrieb, den die Arbeitsinspektion als ermächtigt führt (Grenzwerteverordnung, BGBl. II 339/2025), sind im Angebot enthalten (Schutzmaßnahmen, Baustelleneinrichtung, Deponie). Nur anbieten, wenn Ihr Betrieb gelistet ist oder ein gelisteter Subunternehmer arbeitet."}}
# end Wave E P12-data-dach-bau

# ── Dach audit (audit_dach.py): Dach, Gerüst, Metallbau ──
# Anlage 7 GModG (buzer.de, opened 1.1.2027): 0.24 for the roof covering,
# 0.20 for waterproofing, not for a part built or renewed after 31.12.1983
# under energy rules. ÖNORM B 4119: named by the audit's checker. Vienna's
# fee: WKO Wien, Gebrauchsabgabe 2027, all districts.
import audit_dach as _audit_dach  # noqa: E402
_AUDIT_DACH_NOTES = {
  "gmodg_36_flachdach": {"severity":"high","de":"Bei einer neuen Abdichtung können Mindestanforderungen an die Dämmung gelten; bitte vor Auftrag prüfen.",
    "de_country":{"DE":"Wird die Abdichtung auf mehr als 10 % der Dachfläche erneuert, verlangt § 36 GModG mit Anlage 7 einen U-Wert von höchstens 0,20 W/(m²K). Ausgenommen sind Dächer, die nach dem 31.12.1983 nach energiesparrechtlichen Vorschriften errichtet oder erneuert wurden. Bitte vor Auftrag prüfen.",
                  "AT":"Bei einer neuen Abdichtung können nach der Bauordnung des Bundeslandes Mindestanforderungen an die Dämmung gelten; bitte vor Auftrag prüfen."}},
  "flachdach_nur_abdichtung": {"severity":"high","de":"Die neue Abdichtung kommt auf den Bestand. Er muss tragfähig und trocken sein und genug Gefälle zum Ablauf haben. Rückbau und Entsorgung des alten Dachaufbaus sind nicht enthalten."},
  "flachdach_reparatur_wetter": {"severity":"medium","de":"Abgedichtet wird auf trockenem Untergrund. Bei Regen oder Frost wird zuerst nur gesichert; der zweite Termin wird gesondert verrechnet."},
  "unterdach_norm": {"severity":"medium","de":"Über bewohnten Räumen wird unter der Deckung ein dichtes Unterdach ausgeführt.",
    "de_country":{"AT":"Über bewohnten Räumen wird unter der Deckung ein dichtes Unterdach ausgeführt. Maßgeblich ist die ÖNORM B 4119; bitte die Ausführung für Dachneigung und Schneelast prüfen."}},
  "geruest_falls_noetig": {"severity":"low","de":"Falls ein Gerüst nötig ist, wird es gesondert angeboten."},
  "dach_werktag": {"severity":"medium","de":"Die Teilfläche wird an einem Werktag neu eingedeckt. Außerhalb der Werkzeit wird das Dach nur gesichert."},
  "dach_nur_sicherung": {"severity":"high","de":"Das Dach wird nur gesichert. Die endgültige Reparatur erfolgt an einem Werktag und wird gesondert angeboten."},
  "geruest_oeffentlich": {"severity":"high","de":"Steht das Gerüst auf öffentlichem Grund, ist dafür eine Bewilligung nötig. Ansuchen und Gebühren sind nicht im Angebot enthalten.",
    "de_country":{"DE":"Steht das Gerüst auf öffentlichem Grund, ist eine Sondernutzungserlaubnis der Gemeinde nötig. Antrag und Gebühren sind nicht im Angebot enthalten.",
                  "AT":"Steht das Gerüst auf öffentlichem Grund, ist dafür eine Bewilligung nötig. Ansuchen und Gebühren sind nicht im Angebot enthalten. In Wien beträgt die Gebrauchsabgabe 2027 in den ersten sechs Monaten 9,40 € je m² und Monat (WKO Wien)."}},
  "geruest_umbau_nachweis": {"severity":"high","de":"Vor dem Umbau wird geprüft, ob das Gerüst danach noch standsicher ist. Ist dafür ein statischer Nachweis nötig, wird er gesondert angeboten."},
  "fenstergitter_fluchtweg": {"severity":"high","de":"Vor der Montage ist zu klären, ob das Fenster als Fluchtweg dient. Dann muss sich das Gitter von innen öffnen lassen."},
  "zuleitung_elektriker": {"severity":"medium","de":"Die Stromzuleitung wird von einem Elektriker angeschlossen und geprüft. Grabarbeiten sind nicht enthalten."},
  "ersatzteile_extra": {"severity":"medium","de":"Ersatzteile wie Motor oder Steuerung werden nach der Fehlersuche gesondert angeboten."},
  "schweissen_brandschutz": {"severity":"high","de":"Brennbares im Umkreis der Schweißstelle ist vorher wegzuräumen. Nach dem Schweißen bleibt eine Brandwache vor Ort."},
  "pv_elektriker_bauseits": {"severity":"medium","de":"Freischalten und Wiederinbetriebnahme der PV-Anlage übernimmt ein vom Auftraggeber beauftragter Elektriker."},
}
assert not set(_AUDIT_DACH_NOTES) & set(NOTES), "Dach audit note duplicates a note"
NOTES.update(_AUDIT_DACH_NOTES)
# Made to measure, or a statics question: a visit first.
SITE_VISIT |= _audit_dach.SITE_VISIT | {"ueberdachung.terrassendach", "metallbau.gelaender"}
# ── end Dach audit ──

# ── Bau audit (audit_bau.py): Trockenbau, Maurer, Abriss ──
# § 5a GefStoffV (lxgesetze.de), Recyclinggips-Verordnung BGBl. II 415/2024
# (wko.at), § 8 GewAbfV (lxgesetze.de), ÖNORM B 3151 above 750 t (usp.gv.at), ESanMV Anlage 1 and 3
# (gesetze-im-internet.de): all opened 1.1.2027.
import audit_bau as _audit_bau  # noqa: E402
_AUDIT_BAU_NOTES = {
  "asbest_altbau": {"severity":"critical","de":"In älteren Gebäuden können Kleber, Beläge, Putze, Spachtelmassen und Platten Asbest enthalten. Bei Verdacht wird vor dem Abbruch eine Probe untersucht. Untersuchung und Asbestarbeiten sind nicht im Angebot enthalten.",
    "de_country":{"DE":"In Gebäuden, deren Bau vor dem 31.10.1993 begonnen hat, können Kleber, Beläge, Putze, Spachtelmassen und Platten Asbest enthalten. Der Auftraggeber teilt dem Betrieb vor Beginn das Baujahr schriftlich mit, bei Baujahr 1993 bis 1996 das Datum des Baubeginns (§ 5a GefStoffV, auch für private Haushalte). Bei Verdacht wird vor dem Abbruch eine Probe untersucht. Untersuchung und Asbestarbeiten sind nicht im Angebot enthalten."}},
  "recyclinggips": {"severity":"medium","de":"Gipsplatten und Calciumsulfatestrich werden getrennt vom übrigen Bauschutt gesammelt.",
    "de_country":{"AT":"Gipsplatten, Gipsfaserplatten und Calciumsulfatestrich sind nach der Recyclinggips-Verordnung ab der kleinsten Menge getrennt zu sammeln und trocken zu lagern. Dafür ist ein trockener, abgedeckter Platz nötig.",
                  "DE":"Baustoffe auf Gipsbasis werden getrennt vom übrigen Bauschutt gesammelt, soweit das technisch möglich und zumutbar ist (§ 8 GewAbfV)."}},
  "bodenplatte_umfang": {"severity":"medium","de":"Leitungen unter der Platte, Erdung, Randdämmung und ein Gefälle außen sind nicht im Angebot enthalten. Ob eine Frostschürze nötig ist, hängt von Boden und Nutzung ab."},
  "kellergraben_umfang": {"severity":"high","de":"Der Graben wird mit dem ausgehobenen Boden wieder verfüllt. Überschüssiger Boden, ein Verbau der Grube und das Abpumpen von Wasser sind nicht im Angebot enthalten."},
  "estg_35c_daemmwert": {"countries":["DE"],"severity":"medium","de":"Für die Steuerermäßigung nach § 35c EStG darf der U-Wert höchstens 0,14 W/(m²K) bei der obersten Geschossdecke und 0,25 W/(m²K) bei der Kellerdecke betragen. Die Dämmdicke ist danach festzulegen."},
  "gmodg_36_dach_innen": {"severity":"medium","de":"Die Dämmdicke richtet sich nach der Sparrenhöhe. Ob Mindestanforderungen an den Wärmeschutz gelten, bitte vor Auftrag prüfen."},
  "trockenestrich_untergrund": {"severity":"medium","de":"Der Untergrund muss trocken und tragfähig sein. Der Boden wird höher; das Kürzen von Türen ist nicht enthalten."},
  "trockenestrich_fbh": {"severity":"medium","de":"Die Fußbodenheizung und dafür geeignete Platten sind nicht enthalten und werden gesondert angeboten."},
  "anstrich_extra": {"severity":"low","de":"Das Streichen danach ist nicht enthalten."},
  "wc_element_extra": {"severity":"medium","de":"Das WC-Element und der Anschluss durch den Installateur sind nicht enthalten."},
  "brandschutz_nachweis": {"severity":"high","de":"Ausgeführt wird ein geprüftes System nach Angabe des Herstellers. Die nötige Brandschutzklasse gibt der Auftraggeber oder der Planer vor."},
  "trocknung_vorher": {"severity":"high","de":"Das Leck muss behoben und die Konstruktion trocken sein, bevor neue Platten montiert werden. Die Trocknung ist nicht enthalten."},
  "decke_ueber_raster": {"severity":"medium","de":"Leuchten, Lüftung und Kabel über der Decke sind nicht enthalten. Sie müssen vor dem Schließen der Decke fertig sein."},
  "regie_material_bau": {"severity":"medium","de":"Material wird nach tatsächlichem Verbrauch zusätzlich abgerechnet."},
  "material_beigestellt_bau": {"severity":"medium","de":"Das Material stellt der Auftraggeber bei. Es muss bei Arbeitsbeginn vollständig vor Ort sein."},
  "bauschutt_regie": {"severity":"medium","de":"Bauschutt und Container werden nach tatsächlichem Anfall zusätzlich abgerechnet."},
  "putz_trocknet": {"severity":"low","de":"Frischer Putz muss vor dem Streichen einige Wochen trocknen. Die Stelle kann danach sichtbar bleiben."},
  "aussenwand_daemmung": {"severity":"medium","de":"Die Dämmung und der Außenputz der geschlossenen Öffnung sind nicht enthalten und werden gesondert angeboten."},
  "aussenwand_umfang": {"severity":"medium","de":"Fundament, Putz, Dämmung, Fenster und Türen sind nicht enthalten."},
  "gartenmauer_bewilligung": {"severity":"medium","de":"Ab welcher Höhe eine Mauer eine Genehmigung braucht, regelt das Baurecht; die Abklärung ist nicht im Angebot enthalten.",
    "de_country":{"AT":"Ab welcher Höhe eine Mauer eine Bewilligung braucht, regelt die Bauordnung des Bundeslandes; die Abklärung ist nicht im Angebot enthalten.",
                  "DE":"Ab welcher Höhe eine Mauer eine Genehmigung braucht, regelt die Landesbauordnung; die Abklärung ist nicht im Angebot enthalten."}},
  "riss_ursache": {"severity":"high","de":"Bewegt sich der Riss noch, kommt er wieder. Die Ursache ist vorher zu klären; ein Statiker oder Gutachter ist nicht im Angebot enthalten."},
  "beton_saegen_wasser": {"severity":"medium","de":"Beim Sägen fallen Kühlwasser und Betonschlamm an. Wasser- und Stromanschluss stellt der Auftraggeber. Leitungen im Schnittbereich sind vorher anzugeben."},
  "haus_leitungen": {"severity":"high","de":"Strom, Gas, Wasser, Fernwärme und Telefon müssen vor Beginn von den Versorgern abgetrennt sein. Die Abmeldung und deren Kosten sind nicht im Angebot enthalten."},
  "rueckbau_750t": {"countries":["AT"],"severity":"high","de":"Fallen mehr als 750 Tonnen Abbruchabfälle an, erkundet eine rückbaukundige Person vorher die Schad- und Störstoffe (ÖNORM B 3151). Diese Erkundung ist nicht im Angebot enthalten."},
  "haus_richtwert": {"severity":"high","de":"Der Preis ist ein Richtwert. Verbindlich wird er nach einer Begehung, wenn Bauart, Keller und Schadstoffe bekannt sind."},
  "nachbar_beweis": {"severity":"high","de":"Der Zustand des Nachbargebäudes wird vor Beginn dokumentiert. Das Abdichten und Verputzen der freigelegten Nachbarwand ist nicht enthalten."},
  "alte_mineralwolle": {"severity":"high","de":"Alte Mineralwolle kann krebsverdächtige Fasern abgeben. Sie wird staubarm ausgebaut und in Säcken verpackt."},
  "bad_wasser_ab": {"severity":"medium","de":"Nach dem Rückbau ist das Bad nicht benutzbar. Neue Leitungen, Abdichtung und Fliesen sind nicht enthalten."},
}
assert not set(_AUDIT_BAU_NOTES) & set(NOTES), "Bau audit note duplicates a note"
NOTES.update(_AUDIT_BAU_NOTES)
SITE_VISIT |= _audit_bau.SITE_VISIT
# ── end Bau audit ──

# ── Holz audit (audit_holz.py): Fenster, Glaser, Tischler, Küche, Polster ──
# § 18 Abs. 6 SanDekVO 2008 (RIS, in force 23.09.2026) and the Landtag's
# answer of 20.10.2026 (MA 50): a grant for outside shading in blocks of
# flats. The same paragraph lost the security door on 1.1.2026 (LGBl. für
# Wien 56/2025). BAFA, Gebäudehülle: outside shading "mit optimierter
# Tageslichtversorgung". All opened 1.1.2027.
import audit_holz as _audit_holz  # noqa: E402
_AUDIT_HOLZ_NOTES = {
  "laibung_extra": {"severity":"medium","de":"Das Nacharbeiten der Laibungen, Verputz- und Malerarbeiten sowie eine Vergrößerung der Maueröffnung sind nicht enthalten."},
  "wdvs_konsolen": {"severity":"high","de":"Spezialkonsolen mit thermischer Trennung für die gedämmte Wand sind nicht enthalten und werden nach Aufmaß angeboten."},
  "hoehe_hilfsmittel": {"severity":"medium","de":"Gearbeitet wird von innen oder von der Leiter. Gerüst und Hebebühne sind nicht enthalten."},
  "foerderung_sonnenschutz_wien": {"countries":["AT"],"severity":"low","de":"In Wien kann für außenliegenden Sonnenschutz in Mehrwohnungshäusern eine Förderung möglich sein (MA 50); bitte vor Auftrag prüfen."},
  "foerderung_sonnenschutz_de": {"countries":["DE"],"severity":"low","de":"Ein BAFA-Zuschuss setzt Sonnenschutz außen mit optimierter Tageslichtversorgung voraus. Ob das Produkt das erfüllt, bitte vor Auftrag mit dem Energieberater prüfen."},
  "scheibe_werktag": {"severity":"high","de":"Die endgültige Scheibe wird nach Aufmaß an einem Werktag eingebaut."},
  "tuer_rc_aufpreis": {"severity":"medium","de":"Der Aufpreis für die Widerstandsklasse ist nicht enthalten. Er richtet sich nach dem Angebot des Herstellers."},
  "tor_breite_aufmass": {"severity":"high","de":"Der Preis gilt für ein Tor bis 3 m Breite. Breitere Tore werden nach Aufmaß angeboten."},
  "led_steckdose": {"severity":"low","de":"Die Leuchten werden eingesteckt. Eine Steckdose beim Schrank muss vorhanden sein."},
  "moebel_ersatzteile": {"severity":"low","de":"Gibt es das passende Ersatzteil nicht mehr, wird ein gleichwertiges verwendet oder ein Umbau gesondert angeboten."},
  "tuer_sondertuer": {"severity":"high","de":"Brandschutztüren und Glastüren werden nicht gekürzt."},
  "zarge_bleibt": {"severity":"medium","de":"Die vorhandene Zarge bleibt. Sie muss gerade, fest und unbeschädigt sein."},
  "schiebetuer_wand": {"severity":"high","de":"Der Einbaukasten wird gesetzt. Öffnen und Schließen der Wand, Putz- und Malerarbeiten sind nicht enthalten."},
  "moebel_zeichnung": {"severity":"medium","de":"Gefertigt wird nach der Zeichnung, die der Auftraggeber freigibt. Spätere Änderungen werden gesondert angeboten."},
  "waschtisch_umfang": {"severity":"medium","de":"Waschbecken, Armatur und Wasseranschluss sind nicht enthalten."},
  "kueche_mass_umfang": {"severity":"high","de":"Elektrogeräte, Spüle und Armatur sowie neue Wasser- und Stromleitungen sind nicht enthalten."},
  "oberflaeche_probe": {"severity":"low","de":"Farbe und Glanz ändern sich durch das Schleifen. Vorher wird an einer kleinen Stelle probiert."},
  "treppe_holz_bauordnung": {"severity":"high","de":"Steigung, Auftritt und Geländerhöhe werden beim Aufmaß nach der geltenden Bauordnung festgelegt. Ein Geländer ist nur enthalten, wenn es als Position angeführt ist."},
  "geraet_kunde": {"severity":"medium","de":"Das neue Gerät stellt der Auftraggeber bei. Wasser-, Abfluss- und Stromanschluss müssen vorhanden sein."},
  "spuele_kunde": {"severity":"medium","de":"Spüle und Armatur stellt der Auftraggeber bei. Eine neue Spüle muss zum Ausschnitt in der Arbeitsplatte passen."},
  "kueche_umzug_masse": {"severity":"medium","de":"In der neuen Wohnung passen die Maße oft nicht genau. Neue Schränke, Blenden und Geräte werden gesondert angeboten."},
  "kueche_anschluss": {"severity":"medium","de":"Angeschlossen wird an vorhandene Eckventile und Abflüsse. Neue Leitungen sind nicht enthalten."},
  "rueckwand_aufmass": {"severity":"medium","de":"Die Rückwand wird nach Aufmaß gefertigt, wenn die Arbeitsplatte montiert ist. Danach lässt sich das Maß nicht mehr ändern."},
  "stein_schablone": {"severity":"medium","de":"Das Aufmaß für die Steinplatte erfolgt nach dem Einbau der Unterschränke. Sie müssen das Gewicht der Platte tragen."},
  "kuechenplanung_umfang": {"severity":"low","de":"Möbel, Geräte und Montage der Küche sind nicht enthalten."},
  "fenster_ersatzteile": {"severity":"medium","de":"Für ältere Modelle gibt es nicht immer Ersatzteile. Dann wird ein Ersatz gesondert angeboten."},
  "kastenfenster_denkmal": {"severity":"medium","de":"Steht das Gebäude unter Denkmalschutz, ist die Arbeit vorher mit der Behörde abzustimmen."},
  "notverglasung_vorlaeufig": {"severity":"high","de":"Die Öffnung wird vorläufig geschlossen. Die neue Scheibe wird nach Aufmaß gesondert angeboten."},
  "duschwand_umfang": {"severity":"medium","de":"Das Aufmaß erfolgt nach dem Verfliesen. Duschwanne, Fliesen und Abdichtung des Bodens sind nicht enthalten."},
  "polster_muster": {"severity":"low","de":"Große Muster und Streifen brauchen mehr Stoff. Der Mehrverbrauch wird nach der Stoffwahl verrechnet."},
  "polster_gestell": {"severity":"medium","de":"Schäden am Gestell zeigen sich oft erst nach dem Öffnen. Sie werden vor der Reparatur gesondert angeboten."},
}
assert not set(_AUDIT_HOLZ_NOTES) & set(NOTES), "Holz audit note duplicates a note"
NOTES.update(_AUDIT_HOLZ_NOTES)
SITE_VISIT |= _audit_holz.SITE_VISIT
# ── end Holz audit ──

# ── Fliesen/Boden audit (audit_fliesenboden.py) ──
# Opened 1.1.2027. Asbestos in Germany: Umweltbundesamt and BG BAU (ban since
# 31 October 1993), GefStoffV § 5a (who has the work done says when building
# began). CAF: DIN 18560-1 (baulinks.de, 0.5 CM-%); clean-invoice and the
# Viennese firm both keep it out of wet rooms without sealing.
import audit_fliesenboden as _audit_fliesenboden  # noqa: E402
_AUDIT_FLIESENBODEN_NOTES = {
  "asbest_vor_1993": {"countries":["DE"],"severity":"critical","de":"Bei Gebäuden mit Baubeginn vor dem 31. Oktober 1993 können Kleber und Bodenbelag Asbest enthalten. Der Auftraggeber nennt vor Beginn schriftlich das Baujahr, bei 1993 bis 1996 das Datum des Baubeginns. Eine Materialprobe und Arbeiten nach TRGS 519 sind nicht im Angebot enthalten."},
  "parkett_klick_massiv": {"severity":"high","de":"Massivparkett und Massivholzdielen werden in der Regel verklebt oder verschraubt, nicht schwimmend verlegt. Bitte die Verlegeart prüfen."},
  "estrich_caf": {"severity":"medium","de":"Fließestrich auf Calciumsulfatbasis verträgt keine dauerhafte Nässe. Im Bad ist darauf eine Abdichtung nötig; sie ist nicht enthalten."},
  "estrich_fbh_dicke": {"severity":"high","de":"Über den Rohren einer Fußbodenheizung reichen 5 cm Estrich meist nicht. Die Dicke wird nach Rohrhöhe und Überdeckung festgelegt."},
  "stelzlager_gefaelle": {"severity":"medium","de":"Die Platten liegen auf Stelzlagern waagrecht. Das Gefälle muss in der Abdichtung darunter vorhanden sein und ist nicht enthalten."},
  "terrasse_abdichtung_bestand": {"severity":"high","de":"Auf Balkon, Dachterrasse und über Räumen wird eine dichte, intakte Abdichtung vorausgesetzt. Eine neue Abdichtung ist nicht enthalten."},
  "abdichtung_wand_fehlt": {"severity":"high","de":"Für dieses Bad ist keine Abdichtung der Wand enthalten. An Dusche und Badewanne ist sie nötig; bitte die Fläche angeben."},
  "dickbett_staerke": {"severity":"medium","de":"Kalkuliert ist ein übliches Mörtelbett von 15 bis 40 mm. Ein dickeres Bett wird nach Aufwand abgerechnet; liegen die Fliesen im Dünnbett, wird es günstiger."},
}
_AUDIT_FLIESENBODEN_NOTES.update(_audit_fliesenboden.NOTES)
assert not set(_AUDIT_FLIESENBODEN_NOTES) & set(NOTES), "Fliesen/Boden audit note duplicates a note"
NOTES.update(_AUDIT_FLIESENBODEN_NOTES)
SITE_VISIT |= _audit_fliesenboden.SITE_VISIT
# ── end Fliesen/Boden audit ──

# ── Montage audit (audit_montage.py): Montage and Umzug ──
# Opened 1.1.2027: the removal firm's page (Halteverbot "mindestens 10
# Werktage" before, two hours minimum, time from arrival) and meister-job on
# the lift (up to the 6th to 8th floor). Register: Verbraucherzentrale
# Niedersachsen, as on `bkw_anmeldung`.
import audit_montage as _audit_montage  # noqa: E402
_AUDIT_MONTAGE_NOTES = {
  "versicherung_angebot": {"countries":["AT"],"severity":"medium","de":"Die zusätzliche Versicherung ist noch nicht im Preis. Sie wird nach dem Wert der Stücke gesondert angeboten."},
  "stimmen_angebot": {"countries":["AT"],"severity":"low","de":"Das Stimmen nach dem Transport ist noch nicht im Preis und wird gesondert angeboten."},
  "packmaterial_angebot": {"countries":["AT"],"severity":"low","de":"Kartons und Packmaterial sind noch nicht im Preis und werden nach Stückzahl gesondert angeboten."},
  "fluegel_gewicht": {"severity":"medium","de":"Sehr schwere Konzertflügel werden oft nach Gewicht angeboten. Hersteller und Modell bitte vorab nennen."},
  "helfer_anfahrt": {"severity":"low","de":"Anfahrt und Mindesteinsatz werden vor dem Termin vereinbart und gesondert angeboten."},
  "hoehe_hilfsmittel_aussen": {"severity":"medium","de":"Gearbeitet wird von der Leiter. Gerüst und Hubsteiger sind nicht enthalten."},
  "team_mindestdauer": {"severity":"low","de":"Die Zeit zählt ab dem Eintreffen an der ersten Adresse. Üblich ist ein Mindesteinsatz von zwei bis drei Stunden."},
  "buero_it": {"severity":"medium","de":"Server, Netzwerk und Telefonanlage baut die IT-Betreuung des Auftraggebers ab und wieder auf."},
  "packservice_umfang": {"severity":"medium","de":"Wertsachen, Dokumente und Medikamente packt der Auftraggeber selbst."},
  "moebellift_stellplatz": {"severity":"medium","de":"Der Lift braucht vor dem Haus einen freien, festen Stellplatz. Halteverbotszone und Genehmigungen sind nicht enthalten."},
  "moebellift_hoehe": {"severity":"medium","de":"Ob der Lift den 6. Stock oder höher erreicht, wird vorab geprüft."},
  "halteverbot_frist": {"severity":"medium","de":"Die Zone ist rechtzeitig vor dem Termin zu beantragen.",
                        "de_country":{"AT":"Die Zone ist rechtzeitig zu beantragen, in Wien mindestens zehn Werktage vor dem Termin."}},
  "halteverbot_kurz": {"severity":"high","de":"Ob die Genehmigung so kurzfristig noch möglich ist, entscheidet die Behörde."},
  "bausatz_zustand": {"severity":"low","de":"Ältere Möbel aus Spanplatten halten nicht immer einen zweiten Aufbau aus. Fehlende Beschläge werden gesondert verrechnet."},
  "kueche_abklemmen": {"severity":"medium","de":"Wasser wird an den Eckventilen abgesperrt. Den Herd klemmt eine Elektrofachkraft ab; das ist nicht enthalten."},
  "kueche_weiter": {"severity":"medium","de":"Verklebte oder verputzte Teile lassen sich nicht immer unbeschädigt ausbauen."},
  "bild_gewicht": {"severity":"medium","de":"Bei schweren Stücken bestimmt die Wand die Befestigung. Maße und Gewicht bitte vorab nennen."},
  "spiegel_strom": {"severity":"medium","de":"Den Stromanschluss für Licht oder Steckdose macht eine Elektrofachkraft; er ist nicht enthalten."},
  "bausatz_anleitung": {"severity":"low","de":"Aufgebaut wird nach der Anleitung des Herstellers. Fehlende oder beschädigte Teile liefert der Verkäufer nach."},
  "bausatz_behoerde": {"severity":"medium","de":"Ob das Gartenhaus gemeldet oder genehmigt werden muss, klärt der Auftraggeber vorab mit der Gemeinde."},
  "bkw_voraussetzung": {"countries":["DE"],"severity":"medium","de":"Eine geeignete Steckdose am Aufstellort und ein tragfähiger Untergrund müssen vorhanden sein."},
  "bkw_register": {"countries":["DE"],"severity":"medium","de":"Der Betreiber registriert das Balkonkraftwerk selbst im Marktstammdatenregister."},
  "bkw_zustimmung": {"countries":["DE"],"severity":"high","de":"Vor der Montage ist die Zustimmung des Vermieters oder der Eigentümergemeinschaft einzuholen."},
}
assert not set(_AUDIT_MONTAGE_NOTES) & set(NOTES), "Montage audit note duplicates a note"
NOTES.update(_AUDIT_MONTAGE_NOTES)
SITE_VISIT |= _audit_montage.SITE_VISIT
# ── end Montage audit ──

# ── Service audit (audit_service.py): Reinigung, KFZ, Fahrrad, Gutachter ──
import audit_service as _audit_service  # noqa: E402
assert not set(_audit_service.NOTES) & set(NOTES), "Service audit note duplicates a note"
NOTES.update(_audit_service.NOTES)
SITE_VISIT |= _audit_service.SITE_VISIT
# ── end Service audit ──

# ── Wave E P14-data-service (wide3.py Umzug/Reinigung, service_gold.py) ──
# Worded without the scope words of note_claims.py: none of these says what
# a line contains, only what is offered apart, agreed or assumed.
NOTES.update({
  # meister-job.de Umzugslift (2.9.2026): packages of 1 to 3 hours. No AT price.
  "moebellift": {"severity":"low","de":"Der Möbellift wird mit Bedienung für bis zu drei Stunden je Adresse angesetzt; längere Einsätze werden nach Aufwand verrechnet.",
                 "de_country":{"AT":"Der Möbellift wird nach Angebot des Liftverleihs gesondert verrechnet."}},
  "endreinigung_uebergabe": {"severity":"low","de":"Für die Wohnungsübergabe kann eine Nachreinigung bei Beanstandung durch den Vermieter vereinbart werden (Abnahmegarantie)."},
  "marder_besichtigung": {"severity":"high","de":"Bei Mardern werden Zugang und Maßnahmen bei einer Besichtigung festgelegt; der Preis steht erst danach fest."},
  "schaedling_waerme": {"severity":"medium","de":"Eine Wärmebehandlung wird nach Besichtigung gesondert angeboten."},
  "hausmeister_umfang": {"severity":"medium","de":"Die Pauschale gilt je Wohneinheit und Monat für Kontrollgänge und Betreuung; Reparaturen und Material werden nach Aufwand verrechnet."},
  "hausmeister_module": {"severity":"low","de":"Gartenpflege und Winterdienst werden als eigene Leistungen angeboten."},
  "haushalt_reinigungsmittel": {"severity":"low","de":"Reinigungsmittel und Geräte stellt der Haushalt, wenn nicht anders vereinbart."},
  "haushalt_termine": {"severity":"low","de":"Die Termine folgen dem vereinbarten Rhythmus; ein ausgefallener Termin wird nach Absprache nachgeholt."},
  "wespen_abstand": {"severity":"low","de":"Halten Sie bis zum Termin Abstand zum Nest und lassen Sie Fenster in der Nähe geschlossen."},
  "wespen_geruest": {"severity":"high","de":"Der Preis steht erst nach einer Besichtigung fest. Gerüst oder Hubsteiger sind nicht enthalten."},
  # ADAC (06.2026, DE): umsiedeln nur "mit Genehmigung des zuständigen
  # Umweltamts". For AT no page was read: the AT text only says to ask.
  "hornissen_genehmigung": {"severity":"high","de":"Ein Hornissennest wird nur mit Genehmigung des zuständigen Umweltamts umgesiedelt; sie ist vorab einzuholen.",
                            "de_country":{"AT":"Ob für ein Hornissennest eine behördliche Genehmigung nötig ist, ist vorab bei der zuständigen Behörde zu klären."}},
  "klavier_fernstrecke": {"severity":"low","de":"Fernstrecken werden als Beiladung gesondert angeboten."},
  "einlagerung_transport": {"severity":"medium","de":"Ein- und Auslagerung sowie der Transport zum Lager werden gesondert angeboten."},
  "helfer_transporter": {"severity":"low","de":"Der Kleintransporter wird gesondert angeboten."},
  "teppich_trocknung": {"severity":"low","de":"Wäsche und Trocknung erfolgen in der Werkstatt; den Liefertermin nennt der Betrieb bei der Abholung."},
  "nach_besichtigung": {"severity":"high","de":"Der Preis wird nach einer Besichtigung festgelegt."},
})
# ── end Wave E P14-data-service ──

# ── Notes belong to the job they describe ────────────────────────────────
#
# A note is a term the customer is held to, and the pro who sends the quote
# has implicitly claimed to have read it. So a note that is true of a
# different job is worse than a missing one — and there were eleven of them:
# an awning's "retract it in a storm" on a fixed privacy screen, a stair
# balustrade standard on hedge trimming, a removals firm's transit insurance
# on a tree felling, "drain the heating system" on lacquering a radiator.
#
# There is no way to check meaning from here. What can be checked is the
# vocabulary: a note whose distinctive words name a thing this job's trade
# does not work on is at least worth a second look. The list below is the
# result of that second look, so it is an allow-list of pairings a human has
# read and accepted rather than a rule the generator can infer — new
# combinations fail and have to be looked at once.
NOTE_TRADE_WORDS = {
    # word in the note text: the trades it can honestly appear in
    "Markise":      {"fenster", "montage"},
    "Rollrasen":    {"garten"},
    "Estrich":      {"boden", "fliesen", "heizung", "abriss", "maurer"},
    "Heizungsanlage": {"heizung", "sanitaer"},
    "Bezugsstoff":  {"polster"},
    "bewitterten":  {"maler", "garten", "dach"},
    "Transportversicherung": {"umzug"},
    "ÖNORM B 5371": {"metallbau", "garten", "trockenbau", "maurer"},
    "Fahrzeug":     {"kfz", "fahrrad"},
    "Anstrichen":   {"maler", "boden"},
}
_wrong = []
for j in ALL_JOBS:
    attached = set(j.note_keys or [])
    for op in j.operations:
        attached |= set(op.note_keys or [])
    for q in j.guided_form:
        attached |= set((q.note_if or {}).values())
    attached |= {r["note"] for r in j.note_rules}
    for key in sorted(attached):
        text = NOTES.get(key, {}).get("de", "")
        for word, trades in NOTE_TRADE_WORDS.items():
            if word in text and j.trade not in trades:
                _wrong.append(f"{j.key} ({j.trade}) carries {key!r}, which says {word!r}")
assert not _wrong, (
    "notes attached to a job whose trade they do not describe — either the "
    "note is on the wrong job or NOTE_TRADE_WORDS needs the trade adding:\n  "
    + "\n  ".join(_wrong))

# A note that says what the price contains has to agree with the price, in
# every answer state the form can produce — see note_claims.py.
import note_claims  # noqa: E402 — the table above is what it checks
_claims = note_claims.check(ALL_JOBS, NOTES)
assert not _claims, (
    "notes that contradict the priced lines:\n  " + "\n  ".join(_claims))

# The quantity a form opens with is the size the estimate is shown for, so it
# has to be a size the job is actually quoted at. E-Befund opened on "12
# Stromkreise" for a job whose typical size is one installation and priced the
# inspection twelve times (int-04).
_qty_out = []
for j in ALL_JOBS:
    for q in j.guided_form:
        if (q.affects == "qty" and q.unit == j.unit and isinstance(q.default, (int, float))
                and not j.typical_size[0] <= q.default <= max(j.typical_size[1], j.typical_size[0])):
            _qty_out.append(f"{j.key}/{q.key} default {q.default} outside typical "
                            f"size {j.typical_size}")
assert not _qty_out, "quantity defaults outside the typical size:\n  " + "\n  ".join(_qty_out)

# Wave D (int-20, E17, E18): the integrity review's rules as hard asserts —
# rate-key units, answer tables and defaults, dead questions, the shape of
# every source, confidence no higher than the sources earn, and every band
# holding at the size the app opens on with gross bands taken net. See
# harness.py; its allow-lists may only shrink.
# Wave E P04: note targets and buyer wording onto NOTES, before the harness
# (a note whose target is not a job fails here), and the bundles and
# subsidies tables (bundles.py, subsidies.py).
import links_gold  # noqa: E402
links_gold.apply_notes(NOTES, ALL_JOBS)
import harness  # noqa: E402
import sources as _sources  # noqa: E402
_harness = harness.run(ALL_JOBS)
assert not _harness, "catalogue harness:\n" + "\n".join(
    f"  [{rule}] {p}" for rule, ps in _harness.items() for p in ps)
# Wave E P04: allow-listed jobs that have their words now (reported only).
for _p in harness.stale_job_words(ALL_JOBS):
    print(f"harness (report): {_p}")
# Wave E P05-data-de-fit: dated sources (warning only, see harness.stale_sources).
_stale = harness.stale_sources(ALL_JOBS)
for _p in _stale:
    print(f"harness (warning): {_p}")
if _stale:
    print(f"harness (warning): {len(_stale)} sources older than "
          f"{harness.STALE_MONTHS} months or undated")

out = {"version": 1, "countries": ["AT","DE"],
       "modifiers": {"condition_uplift": COND_UPLIFT, "condition_setup_add": COND_SETUP_ADD,
                     "access_uplift": ACCESS_UPLIFT,
                     # The wording each trade uses for those two uplifts. Same
                     # keys, same order, same default — see axes.py.
                     "condition_axes": {k: asdict(a) for k, a in CONDITION_AXES.items()},
                     "access_axes": {k: asdict(a) for k, a in ACCESS_AXES.items()}},
       "hourly_rates": HOURLY, "hourly_notdienst": HOURLY_NOTDIENST,
       # Wave B contract §1-3; sources beside the constants in schema.py.
       "notdienst_factors": NOTDIENST_FACTORS,
       # Wave E P03 (elektrik-05): per rate trade, read before the row above.
       "notdienst_factors_by_trade": NOTDIENST_FACTORS_BY_TRADE,
       # Wave E P03 (calc_tool-08, -04): Helfer ratio and EK Aufschlag.
       "crew_rates": CREW_RATES,
       "markup_pct": MARKUP_PCT,
       "min_callout_net": MIN_CALLOUT_NET,
       "container_fee": CONTAINER_FEE,
       "disposal_per_tonne": DISPOSAL_PER_T,
       # Wave D (E27, rates-06/15): each constant above with its date and
       # source, and the regional factor on the catalogue hourly rate.
       "rate_meta": rate_meta.dated_constants(),
       "region_factors": rate_meta.region_block(),
       "site_visit_required": sorted(SITE_VISIT),
       "notes": NOTES, "jobs": []}
# Wave E P04: packages of existing jobs and dated subsidy programmes.
import bundles as _bundles  # noqa: E402
import subsidies as _subsidies  # noqa: E402
out["bundles"] = _bundles.table(ALL_JOBS)
out["subsidies"] = _subsidies.table(ALL_JOBS)

words.validate(ALL_JOBS)


def _country_labels(job, where):
    """Wave D words: `label_de_country`, written only where it is set."""
    row = words.label_country(job.key, where)
    return {"label_de_country": row} if row else {}


def _words(job):
    """Wave D words: the customer's words and questions, only where set."""
    at, de = words.aliases(job.key)
    bq = words.buyer_questions(job)
    return {**({"aliases_de_at": at} if at else {}),
            **({"aliases_de_de": de} if de else {}),
            **({"buyer_questions": bq} if bq else {}),
            **({"photo_requests": list(words.PHOTO_REQUESTS[job.key])}
               if job.key in words.PHOTO_REQUESTS else {})}


def _scales(job, key):
    """Operations whose quantity is read from the answer to `key` (`qty_from`)."""
    return [o.key for o in job.operations if source_question(o.qty_from) == key]


for j in JOBS:
    out["jobs"].append({
        "key": j.key, "trade": j.trade, "label_de": j.label_de, "unit": j.unit,
        **_country_labels(j, "job"),
        "setup_hours": j.setup_hours, "typical_size": j.typical_size,
        "market_band_at": j.market_band_at, "market_band_de": j.market_band_de,
        # Offered there without a market range (JobType.offer_without_band).
        **({"offer_without_band": list(j.offer_without_band)}
           if j.offer_without_band else {}),
        **({"no_min_callout": True} if j.no_min_callout else {}),
        "band_basis": j.band_basis, "sources": j.sources,
        "confidence": j.confidence,
        # Wave D (E17, int-08, E18): what each country's sources earn (the
        # declared confidence, capped), which country's sources back each
        # band ("none" = no figure for either), the VAT the band is in and
        # the date of its newest figure. Derived in sources.py.
        "confidence_by_country": _sources.confidence_by_country(j),
        **_sources.band_meta(j),
        "group": j.group, "segment": j.segment,
        "messy": j.messy, "emergency_capable": j.emergency_capable,
        "condition_axis": j.condition_axis, "access_axis": j.access_axis,
        "vat_treatment_de": j.vat_de or None,
        **({"vat_treatment_at": j.vat_at} if j.vat_at else {}),
        **({"no_public_price": j.no_public_price} if j.no_public_price else {}),
        # Written only where set: the trade's own rate is the default.
        **({"rate_trade": j.rate_trade} if j.rate_trade else {}),
        # geb-18: written only where set; the estimator's default otherwise.
        **({"setup_label_de": j.setup_label_de} if j.setup_label_de else {}),
        # Wave D: off the picker although the trade is offered — folded into
        # `superseded_by`, or not sourced yet. Written only where set.
        **({"hidden": True} if j.hidden else {}),
        **({"superseded_by": j.superseded_by} if j.superseded_by else {}),
        # Wave D (E25): written only where set, see recur.py.
        **({"recurrence": j.recurrence} if j.recurrence else {}),
        # Written only where set (see JobType.hours_factor).
        **({"hours_factor": j.hours_factor} if j.hours_factor else {}),
        **({"setup_sourced": True} if j.setup_sourced else {}),
        # Wave E P03: the band per answer (JobType.band_by_answer), only where set.
        **({"band_by_answer": {qk: {str(a): bands for a, bands in t.items()}
                               for qk, t in j.band_by_answer.items()}}
           if j.band_by_answer else {}),
        # Wave E P04 (links_gold.py): written only where set.
        **({"tax_35a_class": j.tax_35a_class} if j.tax_35a_class else {}),
        **({"tax_35a_by_answer": j.tax_35a_by_answer} if j.tax_35a_by_answer else {}),
        **({"cross_sell": j.cross_sell} if j.cross_sell else {}),
        **({"version_axis": j.version_axis} if j.version_axis else {}),
        "guided_form": [{
            "key": q.key, "label_de": q.label_de, "type": q.type, "unit": q.unit,
            **_country_labels(j, f"q:{q.key}"),
            "options": q.options, "affects": q.affects, "default": q.default,
            "note_if": {str(k): v for k, v in q.note_if.items()},
            "help_de": q.help_de,
            # What this answer does to the number. Empty on a question that
            # only attaches a note — which the UI shows as such rather than
            # letting the pro guess which taps matter.
            "uplift": {str(k): v for k, v in q.uplift.items()},
            "material_uplift": {str(k): v for k, v in q.material_uplift.items()},
            "drops": {str(k): v for k, v in q.drops.items()},
            "drops_disposal": {str(k): v for k, v in q.drops_disposal.items()},
            # Written only where set, so the other questions stay byte-stable.
            **({"uplift_void_if": q.uplift_void_if} if q.uplift_void_if else {}),
            # Wave C: the operations this answer adds, and the operations
            # whose quantity this number sets (`qty_from`) — both written only
            # where set. `scales` is derived here, the one marker the card
            # reads (`catalogue_ui.decorate_question`), so the screen can tell
            # a cable length that prices metres from one that is only noted.
            **({"adds": {str(k): v for k, v in q.adds.items()}} if q.adds else {}),
            **({"scales": _scales(j, q.key)} if _scales(j, q.key) else {}),
            **({"derive": q.derive} if q.derive else {}),
            # Sanitär audit: answers of another question that void this one.
            **({"ignored_if": {k: [str(v) for v in vs] for k, vs in q.ignored_if.items()}}
               if q.ignored_if else {}),
            # The line texts an answer changes (Question.op_labels).
            **({"op_labels": {str(k): v for k, v in q.op_labels.items()}}
               if q.op_labels else {}),
            # Wave D (gar-12): what the answer does to the tonnage.
            **({"debris_uplift": {str(k): v for k, v in q.debris_uplift.items()}}
               if q.debris_uplift else {}),
            # Wave E P03: the operations an answer's range is scoped to.
            **({"material_uplift_ops": {str(k): v for k, v in q.material_uplift_ops.items()}}
               if q.material_uplift_ops else {}),
            **({"uplift_ops": {str(k): v for k, v in q.uplift_ops.items()}}
               if q.uplift_ops else {}),
        } for q in j.guided_form],
        "note_keys": j.note_keys,
        # Notes that need two answers together (JobType.note_rules).
        **({"note_rules": j.note_rules} if j.note_rules else {}),
        "site_visit_required": j.key in SITE_VISIT,
        "operations": [{
            "key": o.key, "label_de": o.label_de, "unit": o.unit, "kind": o.kind,
            **_country_labels(j, f"op:{o.key}"),
            "hours_per_unit": o.hours_per_unit,
            "material_per_unit": o.material_per_unit,
            "waste_factor": o.waste_factor,
            "debris_kg_per_unit": o.debris_kg_per_unit,
            "debris_type": o.debris_type,
            "optional": o.optional, "tier_min": o.tier_min,
            "note_keys": o.note_keys,
            # Wave B contract §3, §4, §6 — written only where set.
            **({"uplift_exempt": True} if o.uplift_exempt else {}),
            **({"fee_net": o.fee_net} if o.fee_net else {}),
            **({"only_if": o.only_if} if o.only_if else {}),
            **({"disposal": {"type": o.debris_type, "container": o.container}}
               if o.container else {}),
            # Wave C (schema.Operation) — written only where set. `qty_from`
            # is read by `services/op_quantity.py`; `rate_trade` here is the
            # operation's own rate class, not the job's.
            **({"qty_from": o.qty_from} if o.qty_from else {}),
            **({"rate_trade": o.rate_trade} if o.rate_trade else {}),
            **({"weekday_rate": True} if o.weekday_rate else {}),
            **({"sourced_hours": True} if o.sourced_hours else {}),
            **({"offsite": True} if o.offsite else {}),
            **({"answers_apply": True} if o.answers_apply else {}),
            **({"material_by_country": o.material_by_country} if o.material_by_country else {}),
        } for o in j.operations],
        **_words(j),
    })

import pathlib
# Written straight to the file the app loads, not to a copy beside the
# generator. The copy is how the two drifted: 13 job types and three trades
# were edited into `backend/data/estimation_catalogue.json` by hand and the
# generator went on emitting a catalogue that no longer described the product.
# One destination means a regeneration either reproduces what ships or fails
# the harness — it cannot quietly disagree with it.
DEST = pathlib.Path(__file__).resolve().parents[2] / "data" / "estimation_catalogue.json"
DEST.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
print("jobs:", len(out["jobs"]), "| notes:", len(NOTES), "->", DEST)
regie=[j for j in out["jobs"] if j["site_visit_required"]]
conf={}
for j in out["jobs"]: conf[j["confidence"]]=conf.get(j["confidence"],0)+1
print(f"\nsite visit required: {len(regie)}/{len(out['jobs'])} "
      f"({100*len(regie)//len(out['jobs'])}%)")
print("confidence:", conf)
for _c in ("AT", "DE"):
    _cc = {}
    for j in out["jobs"]:
        _v = j["confidence_by_country"][_c]
        _cc[_v] = _cc.get(_v, 0) + 1
    print(f"confidence {_c}:", _cc)
groups={}
for j in out["jobs"]: groups[j["group"]]=groups.get(j["group"],0)+1
print("groups covered:", len(groups))

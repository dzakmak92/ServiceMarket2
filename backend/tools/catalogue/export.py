import sys, json; sys.path.insert(0,'.')
from dataclasses import asdict
from alljobs import ALL_JOBS
from axes import CONDITION_AXES, ACCESS_AXES
from engine import estimate
from schema import (COND_UPLIFT, COND_SETUP_ADD, ACCESS_UPLIFT, HOURLY,
                    HOURLY_NOTDIENST, DISPOSAL_PER_T)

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
    "maler.tapete_entfernen", "maler.fassade",                     # layers, substrate
    "maler.wdvs",                                                  # Sockel, Details, Bauphysik
    "maler.schimmelsanierung",                                     # extent and cause
    "maler.risse_sanieren",                                        # structural or not
    "maler.bodenbeschichtung",                                     # substrate moisture
    "maler.holzfenster_streichen",                                 # rot under the paint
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
}

# Kept as a separate signal with an honest name: how much of the price is
# variable labour rather than fixed material. High means the pro's own rate
# matters most, which is exactly where the feedback loop pays off.
LABOUR_VARIANCE_NOTE = ("share of price that is variable labour; high values "
                        "converge fastest once pro_rates has real data")

NOTES = {
  "asbest_vor_1990": {"severity":"critical","de":"Bei Bauteilen vor 1990 kann der Kleber bzw. Bodenbelag Asbest enthalten. Vor Abbruch ist eine Materialanalyse erforderlich; Arbeiten nach TRGS 519 sind nicht im Angebot enthalten."},
  "statik_nicht_tragend": {"severity":"critical","de":"Angebot gilt für nichttragende Bauteile. Die Tragfähigkeit ist bauseits bzw. durch einen Statiker zu bestätigen."},
  "e_befund": {"severity":"high","de":"Elektrobefund bzw. Anlagenprüfung nicht enthalten. Bestehende Leitungen werden als normgerecht angenommen."},
  "rauchfangkehrer": {"severity":"high","de":"Behördliche Abnahme und Rauchfangkehrer-Befund sind nicht enthalten."},
  "gasleitung_normgerecht": {"severity":"high","de":"Bestehende Gasleitung, Abgasführung und Elektroanschluss werden als normgerecht und weiterverwendbar angenommen."},
  "dickbett_mehraufwand": {"severity":"high","de":"Aufbau nicht einsehbar. Bei Dickbett-Verlegung entsteht Mehraufwand, der nach tatsächlichem Aufwand verrechnet wird."},
  "abdichtung_nassbereich": {"severity":"high","de":"Verbundabdichtung im Nassbereich nach ÖNORM B 3407 / DIN 18534 ist enthalten."},
  "untergrund_tragfaehig": {"severity":"medium","de":"Angebot gilt für tragfähigen, trockenen Untergrund. Risse, Schimmel oder nicht tragfähige Altanstriche sind nicht enthalten."},
  "untergrund_eben": {"severity":"medium","de":"Untergrund wird als eben und tragfähig angenommen. Ausgleichsarbeiten sind nicht enthalten."},
  "altbau_untergrund": {"severity":"medium","de":"Bei Altbauten ist der Untergrund oft nicht lot- und fluchtgerecht. Ausgleich nach Aufwand."},
  "geruest_nicht_enthalten": {"severity":"medium","de":"Gerüst ist nicht im Angebot enthalten und wird bauseits beigestellt."},
  "moebel_bauseits": {"severity":"low","de":"Möbel werden bauseits ausgeräumt bzw. mittig gestellt und abgedeckt."},
  "staub": {"severity":"low","de":"Staubschutz und tägliche Grobreinigung sind enthalten. Feinreinigung nicht enthalten."},
  "altgeraet_entsorgung": {"severity":"low","de":"Entsorgung des Altgeräts ist enthalten."},
  "witterung": {"severity":"low","de":"Ausführung witterungsabhängig; Verzögerungen begründen keinen Preisnachlass."},
  "verschnitt_muster": {"severity":"low","de":"Verschnitt ist mit dem angegebenen Prozentsatz kalkuliert. Diagonal- oder Musterverlegung erhöht den Verschnitt."},
  "dehnungsfuge": {"severity":"low","de":"Dehnungsfugen werden nach Herstellervorgabe ausgeführt."},
  "raumklima": {"severity":"low","de":"Raumklima 18-24 °C und 45-65 % rel. Luftfeuchte sind bauseits sicherzustellen."},
  "absperrventil": {"severity":"low","de":"Funktionsfähiges Absperrventil wird vorausgesetzt."},
  "folgeschaeden": {"severity":"medium","de":"Trocknung und Folgeschäden (Maler, Boden) sind nicht enthalten."},
  "oeffnung_wand": {"severity":"medium","de":"Öffnen und Verschließen von Wand bzw. Boden ist enthalten; Oberflächenwiederherstellung nicht."},
  "abtransport": {"severity":"low","de":"Abtransport und Deponiegebühren sind kalkuliert; Mulde bauseits stellplatzpflichtig."},

  # ── added with the wide build ────────────────────────────────────────
  "statik_pflicht": {"severity":"critical","de":"Eingriffe in tragende Bauteile erfordern eine statische Berechnung und Freigabe. Diese ist nicht im Angebot enthalten und muss vor Arbeitsbeginn vorliegen."},
  "statik_dach": {"severity":"critical","de":"Die Tragfähigkeit der Dachkonstruktion für die Zusatzlast ist vor Montage nachzuweisen."},
  "leitungen_im_boden": {"severity":"critical","de":"Vor Grabarbeiten sind Leitungspläne einzuholen. Schäden an nicht eingemessenen Leitungen sind nicht vom Angebot gedeckt."},
  "leitungsortung": {"severity":"high","de":"Vor dem Bohren wird eine Leitungsortung durchgeführt. Für nicht ortbare Altleitungen wird keine Haftung übernommen."},
  "brandschutz_abstand": {"severity":"high","de":"Die vorgeschriebenen Sicherheitsabstände zu brennbaren Bauteilen sind einzuhalten; bauseits zu prüfen."},
  "genehmigung_bau": {"severity":"high","de":"Baubehördliche Genehmigung ist bauseits einzuholen und nicht im Angebot enthalten."},
  "genehmigung_strasse": {"severity":"high","de":"Genehmigung für die Nutzung öffentlichen Grundes ist bauseits einzuholen."},
  "netzanmeldung": {"severity":"high","de":"Anmeldung beim Netzbetreiber und Zählertausch sind nicht im Angebot enthalten."},
  "heizlastberechnung": {"severity":"high","de":"Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach ÖNORM H 7500 / DIN EN 12831 wird empfohlen."},
  "geruest_erforderlich": {"severity":"high","de":"Für diese Arbeiten ist ein Gerüst erforderlich; es ist nicht im Angebot enthalten."},
  "aufmass_vor_fertigung": {"severity":"high","de":"Fertigung erst nach Aufmaß vor Ort. Maßabweichungen zum Plan können den Preis ändern."},
  "absturzsicherung_norm": {"severity":"high","de":"Ausführung nach ÖNORM B 5371 / DIN 18065 (Geländerhöhe, Öffnungsweiten)."},
  "windklasse": {"severity":"medium","de":"Markise ist für die angegebene Windklasse ausgelegt; bei Sturm einzufahren."},
  "hydraulischer_abgleich": {"severity":"medium","de":"Hydraulischer Abgleich ist nicht enthalten und wird gesondert angeboten."},
  "anlage_entleeren": {"severity":"medium","de":"Die Heizungsanlage muss für die Arbeiten entleert werden; Wiederbefüllung ist enthalten."},
  "estrich_folgt": {"severity":"medium","de":"Estricharbeiten sind nicht enthalten und erfolgen durch das Folgegewerk."},
  "aufbauhoehe": {"severity":"medium","de":"Die erforderliche Aufbauhöhe ist bauseits sicherzustellen; Türen sind ggf. zu kürzen."},
  "gefaelle": {"severity":"medium","de":"Ausreichendes Gefälle zur Entwässerung wird vorausgesetzt."},
  "entwaesserung": {"severity":"medium","de":"Entwässerung und Anschluss an den Kanal sind nicht enthalten."},
  "unterbau_tragfaehig": {"severity":"medium","de":"Angebot gilt für tragfähigen Untergrund. Bodenaustausch bei nicht tragfähigem Untergrund nach Aufwand."},
  "laibung_nacharbeit": {"severity":"medium","de":"Innen- und Außenlaibungen sind nachzuarbeiten; Malerarbeiten nicht enthalten."},
  "wand_lot": {"severity":"medium","de":"Wände werden als lot- und fluchtgerecht angenommen; Ausgleich nach Aufwand."},
  "anschluesse_vorhanden": {"severity":"medium","de":"Wasser-, Abwasser- und Elektroanschlüsse werden an geeigneter Position als vorhanden angenommen."},
  "stromanschluss_bauseits": {"severity":"medium","de":"Bauseitiger Stromanschluss an geeigneter Stelle wird vorausgesetzt."},
  "schallschutz": {"severity":"medium","de":"Einhaltung der Schallschutzgrenzwerte am Aufstellort ist zu prüfen."},
  "standzeit": {"severity":"medium","de":"Die Grundmiete umfasst vier Wochen Standzeit; darüber hinaus wird wochenweise verrechnet."},
  "grenzabstand": {"severity":"medium","de":"Grenzabstände und Zustimmung des Nachbarn sind bauseits zu klären."},
  "vogelschutz_zeitraum": {"severity":"medium","de":"Radikalschnitt ist zwischen 1. März und 30. September gesetzlich eingeschränkt."},
  "halteverbot": {"severity":"medium","de":"Halteverbotszonen sind bauseits zu beantragen; Kosten nicht enthalten."},
  "kein_lift": {"severity":"medium","de":"Tragen ohne Aufzug ist kalkuliert; ab dem 3. Obergeschoss entsteht Mehraufwand."},
  "versicherung": {"severity":"medium","de":"Transportversicherung deckt den gesetzlichen Rahmen; Höherwertversicherung auf Wunsch."},
  "wertgegenstaende": {"severity":"medium","de":"Wertgegenstände und persönliche Unterlagen sind vor Beginn zu entnehmen."},
  "raeumung_waehrend": {"severity":"medium","de":"Die Räume sind während der Behandlung und der Nachwirkzeit nicht zu betreten."},
  "nachkontrolle": {"severity":"medium","de":"Eine Nachkontrolle ist im Preis enthalten; weitere Behandlungen nach Aufwand."},
  "laborkosten_extra": {"severity":"medium","de":"Laboranalysen und Materialprüfungen werden gesondert verrechnet."},
  "unabhaengigkeit": {"severity":"medium","de":"Das Gutachten wird unabhängig erstellt; ein bestimmtes Ergebnis kann nicht zugesagt werden."},
  "transport_werkstatt": {"severity":"low","de":"Abholung und Rücklieferung in die Werkstatt sind enthalten."},
  "stoff_bauseits_moeglich": {"severity":"low","de":"Beistellung des Bezugsstoffs durch den Auftraggeber ist möglich; Materialanteil entfällt dann."},
  "montageanleitung_bauseits": {"severity":"low","de":"Montageanleitung und Beschläge sind bauseits beizustellen."},
  "schluessel_uebergabe": {"severity":"low","de":"Schlüsselübergabe ist zu vereinbaren; Schlüsselverwaltung nach Absprache."},
  "erreichbarkeit": {"severity":"low","de":"Angebot gilt für vom Boden bzw. Innenraum erreichbare Flächen."},
  "identitaetsnachweis": {"severity":"low","de":"Ein Identitäts- und Wohnsitznachweis ist vor der Öffnung vorzulegen."},
  "nacht_zuschlag": {"severity":"low","de":"Für Einsätze außerhalb der Geschäftszeiten gelten Zuschläge."},
  "regie_abrechnung": {"severity":"low","de":"Abrechnung nach tatsächlichem Aufwand; angefangene Viertelstunden werden gerundet."},
  "behoerdlich_vorgeschrieben": {"severity":"low","de":"Leistung ist behördlich vorgeschrieben; Intervalle richten sich nach der Landesverordnung."},
  "rdks_sensoren": {"severity":"low","de":"RDKS-Sensoren werden geprüft; Ersatz bei Defekt nach Aufwand."},
  "verschleissteile_extra": {"severity":"low","de":"Verschleißteile (Kette, Bremsbeläge, Züge) sind nicht enthalten."},
  "altoel_entsorgung": {"severity":"low","de":"Altölentsorgung ist im Preis enthalten."},
  "aw_modellabhaengig": {"severity":"medium","de":"Der tatsächliche Zeitaufwand ist modellabhängig und richtet sich nach den Herstellervorgaben (Arbeitswerte)."},
  "bewaesserung_bauseits": {"severity":"low","de":"Bewässerung in den ersten Wochen ist bauseits sicherzustellen; ohne sie keine Anwachsgarantie."},
  "altbau_leitungen": {"severity":"high","de":"In Altbauten sind Leitungen häufig nicht normgerecht verlegt. Notwendige Anpassungen werden nach Aufwand verrechnet."},

  # ── Sanitär depth ────────────────────────────────────────────────────
  "bleirohre_vor_1970": {"severity":"critical","de":"Bleileitungen sind gesundheitsschädlich und in Gebäuden vor 1970 möglich. Wird Blei vorgefunden, ist der gesamte Strang zu tauschen; dies ist im Angebot nicht enthalten."},
  "kein_absperrventil": {"severity":"high","de":"Ohne funktionierendes Absperrventil muss der Steigstrang abgesperrt werden. Abstimmung mit der Hausverwaltung und Mehraufwand sind nicht enthalten."},
  "fallstrang_verdacht": {"severity":"high","de":"Sind mehrere Abläufe betroffen, liegt die Ursache meist im Fallstrang. Fallstrangreinigung und ggf. Kamerabefahrung werden gesondert verrechnet."},
  "aufbauhoehe_kritisch": {"severity":"high","de":"Für eine bodengleiche Dusche ist eine ausreichende Aufbauhöhe erforderlich. Ist sie nicht gegeben, sind Ablaufvariante oder Aufbau anzupassen; Mehraufwand nach Aufwand."},
  "abstimmung_hausgemeinschaft": {"severity":"high","de":"Arbeiten am Steigstrang erfordern Abstimmung mit Hausverwaltung und Miteigentümern sowie eine Wasserabschaltung."},
  "koordination_gewerke": {"severity":"high","de":"Die Koordination der Folgegewerke (Elektro, Maler) ist enthalten; deren Leistungen sind es nicht."},
  "elektro_anschluss": {"severity":"high","de":"Ein normgerechter Elektroanschluss mit ausreichender Absicherung wird vorausgesetzt; Anpassungen durch einen Elektriker sind nicht enthalten."},
  "gefaelle_ablauf": {"severity":"medium","de":"Das erforderliche Gefälle zum Ablauf muss herstellbar sein; andernfalls ist eine Pumpenlösung nötig."},
  "fliesen_anschluss": {"severity":"medium","de":"Beim Wannentausch werden angrenzende Fliesen beschädigt. Fliesenarbeiten sind nicht enthalten."},
  "fliesen_folgt": {"severity":"medium","de":"Fliesen- und Malerarbeiten erfolgen durch das Folgegewerk und sind nicht enthalten."},
  "fliesen_nicht_enthalten": {"severity":"medium","de":"Fliesen-, Maler- und Elektroarbeiten sind nicht enthalten."},
  "steigleitung_zusatz": {"severity":"medium","de":"Die Erneuerung der Zuleitungen ist als Zusatzposition kalkuliert."},
  "bad_nicht_nutzbar": {"severity":"medium","de":"Das Bad ist während der Arbeiten nicht nutzbar. Ohne zweites WC ist eine Ersatzlösung bauseits zu organisieren."},
  "ersatzteil_verfuegbarkeit": {"severity":"medium","de":"Bei unbekanntem Hersteller kann die Ersatzteilbeschaffung Mehraufwand verursachen oder einen Komplettaustausch erfordern."},
  "kamera_empfohlen": {"severity":"medium","de":"Bei wiederkehrenden Verstopfungen wird eine Kamerabefahrung empfohlen, um die Ursache zu finden."},
  "fremdkoerper": {"severity":"medium","de":"Schäden durch Fremdkörper (Feuchttücher, Hygieneartikel) sind nicht vom Angebot gedeckt."},
  "wartungsstau": {"severity":"medium","de":"Bei länger zurückliegender Wartung ist mit zusätzlichem Reinigungs- und Teileaufwand zu rechnen."},
  "protokoll_versicherung": {"severity":"low","de":"Das Protokoll ist für die Vorlage bei Versicherung oder Hausverwaltung geeignet."},
  "notdienst_pauschale": {"severity":"low","de":"Die Anfahrtspauschale wird bei Auftragserteilung angerechnet."},
  "wartungsvertrag": {"severity":"low","de":"Im Rahmen eines Wartungsvertrags gelten reduzierte Sätze und ein bevorzugter Termin."},
  "foerderung_barrierefrei": {"severity":"low","de":"Für barrierefreie Umbauten bestehen Förderungen (AT: Länder/Pflegefonds, DE: KfW 455-B, Pflegekasse). Antragstellung ist nicht enthalten."},
  "silikon_wartungsfuge": {"severity":"low","de":"Silikonfugen sind Wartungsfugen und von der Gewährleistung ausgenommen (ÖNORM B 2207 / IVD)."},

  # ── Elektrik depth ───────────────────────────────────────────────────
  "klassische_nullung": {"severity":"critical","de":"Klassische Nullung ohne getrennten Schutzleiter entspricht nicht dem Stand der Technik. Ein Weiterbetrieb nach Eingriff ist unzulässig; die betroffenen Stromkreise sind zu sanieren. Nicht im Angebot enthalten."},
  "altanlage_unbekannt": {"severity":"high","de":"Der Zustand der Bestandsanlage ist nicht bekannt. Zeigt sich beim Öffnen eine nicht normgerechte Ausführung, sind Zusatzarbeiten erforderlich, die nach Aufwand verrechnet werden."},
  "fi_typ_b": {"severity":"high","de":"Für Ladeeinrichtungen ist ein FI Typ B bzw. Typ A EV erforderlich. Ist keiner vorhanden, wird er ergänzt und gesondert verrechnet."},
  "netzbetreiber_meldung": {"severity":"high","de":"Ladeeinrichtungen sind beim Netzbetreiber zu melden, ab 11 kW genehmigungspflichtig. Die Meldung ist enthalten, eine allfällige Netzverstärkung nicht."},
  "neutralleiter_noetig": {"severity":"high","de":"Viele Smart-Home-Aktoren benötigen einen Neutralleiter in der Schalterdose. Fehlt er, ist eine Leitungsergänzung nötig; Mehraufwand nach Aufwand."},
  "anschluss_konzessioniert": {"severity":"high","de":"Der Anschluss darf nur durch ein konzessioniertes Elektrounternehmen erfolgen."},
  "neue_zuleitung_noetig": {"severity":"high","de":"Ohne vorhandene Anschlussdose ist eine neue Zuleitung vom Verteiler erforderlich; nicht im Angebot enthalten."},
  "verteiler_erweiterung": {"severity":"medium","de":"Im Verteiler ist kein Platz frei. Erweiterung oder Tausch wird gesondert angeboten."},
  "befund_maengel_extra": {"severity":"medium","de":"Der Befund dokumentiert den Ist-Zustand. Die Behebung festgestellter Mängel ist nicht enthalten."},
  "befund_intervall": {"severity":"medium","de":"Prüfintervalle richten sich nach Nutzung und Landesrecht (Wohnung meist 10 Jahre, Gewerbe kürzer)."},
  "befund_uebergabe": {"severity":"medium","de":"Für Verkauf oder Vermietung wird der Befund auf den Übergabestichtag ausgestellt."},
  "rauchmelder_pflicht": {"severity":"medium","de":"Rauchwarnmelderpflicht besteht in allen österreichischen Bundesländern und deutschen Ländern; Wartung obliegt je nach Landesrecht Eigentümer oder Mieter."},
  "erdarbeiten_extra": {"severity":"medium","de":"Erdarbeiten für eine erdverlegte Zuleitung sind nicht enthalten."},
  "lastmanagement": {"severity":"medium","de":"Bei mehreren Ladepunkten oder begrenztem Hausanschluss ist ein Lastmanagement erforderlich."},
  "bestandsleitung_nutzbar": {"severity":"medium","de":"Angebot geht von einer nutzbaren Bestandsleitung aus. Ist sie es nicht, wird eine neue Leitung nach Aufwand verrechnet."},
  "neue_leitung_noetig": {"severity":"medium","de":"Eine neue Steuerleitung ist erforderlich und gesondert kalkuliert."},
  "folgearbeiten_nach_aufwand": {"severity":"medium","de":"Die Erstmaßnahme umfasst Eingrenzung und Sofortbehebung. Weitergehende Instandsetzung wird nach Aufwand verrechnet."},
  "mauerdurchbruch": {"severity":"medium","de":"Wanddurchführung wird fachgerecht abgedichtet; Putz- und Malerarbeiten sind nicht enthalten."},
  "arbeitsbuehne": {"severity":"medium","de":"Ab 3 m Raumhöhe ist eine Arbeitsbühne oder ein Gerüst erforderlich; nicht enthalten."},
  "system_bindung": {"severity":"low","de":"Die Auswahl bindet an ein Hersteller-Ökosystem; ein späterer Wechsel bedeutet Austausch der Aktoren."},
  "messprotokoll_netzwerk": {"severity":"low","de":"Ein Messprotokoll der Strecken ist enthalten."},
  "pruefplakette": {"severity":"low","de":"Geprüfte Geräte erhalten eine Prüfplakette mit Datum der nächsten Prüfung."},
  "abschaltung": {"severity":"medium","de":"Zeitweise Abschaltung der Stromversorgung ist erforderlich."},
  "foerderung": {"severity":"low","de":"Förderungsabwicklung ist nicht enthalten."},
  # ── Maler ────────────────────────────────────────────────────────────
  "schimmel_grossflaechig": {"severity":"critical","de":"Ab etwa 0,5 m² Befall ist nach Umweltbundesamt-Leitfaden eine fachgerechte Sanierung mit Abschottung erforderlich. Ursachenklärung, Trocknung und ggf. Raumluftmessung sind nicht enthalten."},
  "schimmel_ursache_extra": {"severity":"high","de":"Die Sanierung behandelt den Befall, nicht die Ursache. Ohne Beseitigung der Feuchtequelle tritt der Schaden wieder auf; Ursachenermittlung und bauliche Maßnahmen sind nicht enthalten."},
  "leimfarbe_altanstrich": {"severity":"high","de":"Alte Leim- oder Kalkfarben sind nicht überstreichbar und müssen vollständig abgewaschen werden. Der Mehraufwand ist erst nach Freilegen einer Probefläche bezifferbar."},
  "bleifarbe_vor_1960": {"severity":"high","de":"Anstriche vor etwa 1960 können Blei enthalten. Trockenes Schleifen ist dann unzulässig; staubarme Verfahren sind nicht im Angebot enthalten."},
  "fassade_haftung": {"severity":"high","de":"Die Tragfähigkeit des Altanstrichs wird vor Ort mittels Kratz- und Klebebandprobe geprüft. Ist der Untergrund kreidend oder nicht tragfähig, sind Zusatzarbeiten erforderlich."},
  "wdvs_details": {"severity":"high","de":"Sockelausbildung, Laibungen, Rollladenkästen, Fensterbänke und Dachanschluss sind gesondert zu bewerten. Sie bestimmen die Bauphysik des Systems und sind hier nur pauschal berücksichtigt."},
  "deckkraft_farbwechsel": {"severity":"medium","de":"Bei deutlichem Farbwechsel, besonders dunkel auf hell oder bei intensiven Farbtönen, ist ein dritter Anstrich erforderlich. Dieser ist im Grundpreis nicht enthalten und wird gesondert ausgewiesen."},
  "nikotin_sperrgrund": {"severity":"medium","de":"Nikotin-, Ruß- und Wasserflecken schlagen durch Dispersionsfarbe durch. Ein Isoliergrund ist erforderlich und wird gesondert ausgewiesen."},
  "trocknung_nutzung": {"severity":"medium","de":"Zwischen den Anstrichen sind Trocknungszeiten einzuhalten. Die Räume sind während der Arbeiten und mindestens 24 Stunden danach nur eingeschränkt nutzbar."},
  "lack_demontage": {"severity":"medium","de":"Beschläge, Griffe und Dichtungen werden demontiert und wieder montiert. Defekte Beschläge werden nicht ersetzt."},
  "musteranstrich": {"severity":"low","de":"Farbtöne und Strukturen wirken auf der Fläche anders als auf der Musterkarte. Ein Musteranstrich vor Ausführung wird empfohlen und ist gesondert zu beauftragen."},
  "holzschutz_intervall": {"severity":"low","de":"Holzschutz an bewitterten Bauteilen ist je nach Ausrichtung alle 3 bis 6 Jahre zu erneuern. Der Anstrich ist keine dauerhafte Versiegelung."},
  # ── Boden & Fliesen ──────────────────────────────────────────────────
  "restfeuchte_messung": {"severity":"high","de":"Vor Verlegung ist die Belegreife des Estrichs mittels CM-Messung nachzuweisen (Zementestrich max. 2,0 CM-%, mit Fußbodenheizung 1,8). Die Messung ist nicht enthalten; bei zu hoher Restfeuchte verschiebt sich der Termin."},
  "fbh_aufheizprotokoll": {"severity":"high","de":"Bei Fußbodenheizung ist ein Aufheiz- bzw. Funktionsheizprotokoll erforderlich und vor Verlegebeginn vorzulegen. Erstellung ist nicht enthalten."},
  "frostsicher_aussen": {"severity":"high","de":"Außenbeläge werden frostsicher und mit Gefälle ausgeführt. Bestehende Abdichtung und Untergrundaufbau werden als normgerecht angenommen."},
  "grossformat_zweiter_mann": {"severity":"medium","de":"Großformate ab 60x120 werden zu zweit im Kombiverfahren mit Nivelliersystem verlegt. Ab 120x240 steigt der Aufwand nochmals deutlich und wird gesondert bewertet."},
  "belag_nicht_enthalten": {"severity":"medium","de":"Der Preis umfasst Verlegung und Verlegematerial (Kleber, Fuge, Dämmung). Fliesen bzw. Bodenbelag sind nicht enthalten und werden gesondert verrechnet."},
  "tuerblatt_kuerzen": {"severity":"medium","de":"Durch die neue Aufbauhöhe können Türblätter zu kürzen sein. Tischlerarbeiten sind nicht enthalten."},
  "schleifen_restdicke": {"severity":"medium","de":"Abschleifen setzt eine ausreichende Nutzschicht voraus. Bei zu geringer Restdicke oder durchgeschliffenen Stellen ist eine Sanierung nicht möglich; die Prüfung erfolgt vor Ort."},
  "fliesen_ersatz_farbton": {"severity":"medium","de":"Ohne Ersatzfliesen aus derselben Charge ist ein exakt gleicher Farbton und Kaliber nicht erreichbar. Ein sichtbarer Unterschied ist kein Mangel."},
  "fugenfarbe_abweichung": {"severity":"low","de":"Neue Fugenmasse trocknet farblich anders auf als die gealterte Bestandsfuge. Teilerneuerungen bleiben sichtbar."},
  # ── Garten & Außenbereich ────────────────────────────────────────────
  "baumschutz_satzung": {"severity":"critical","de":"Fällungen und starke Rückschnitte sind vielerorts genehmigungspflichtig (AT: Baumschutzgesetze der Länder und Gemeinden, DE: kommunale Baumschutzsatzungen). Die Genehmigung ist bauseits einzuholen und muss vor Arbeitsbeginn vorliegen."},
  "skt_erforderlich": {"severity":"high","de":"Arbeiten in der Krone erfolgen mit Seilklettertechnik oder Hubarbeitsbühne durch qualifiziertes Personal. Bühnenmiete und Stellplatzgenehmigung sind gesondert zu bewerten."},
  "stueckfaellung": {"severity":"high","de":"Bei beengtem Fallraum wird der Baum in Stücken abgetragen und abgeseilt. Der Mehraufwand gegenüber einer Fällung im Ganzen wird nach tatsächlichem Aufwand verrechnet."},
  "raeumpflicht_uebertragung": {"severity":"high","de":"Die Räum- und Streupflicht bleibt beim Eigentümer und wird durch diesen Vertrag vertraglich übertragen. Umfang, Zeitfenster und Dokumentation sind im Vertrag festzuhalten."},
  "wasseranschluss_bauseits": {"severity":"medium","de":"Wasseranschluss mit ausreichendem Druck und Durchfluss ist bauseits bereitzustellen. Druckerhöhung ist nicht enthalten."},
  "streumittel_vorgabe": {"severity":"medium","de":"Auftausalz ist in vielen Gemeinden auf Gehwegen untersagt. Die örtliche Vorgabe ist bauseits zu prüfen."},
  "bereitschaft_pauschale": {"severity":"medium","de":"Eine 24-Stunden-Bereitschaft wird als Saisonpauschale unabhängig von der Anzahl der Einsätze verrechnet."},
  "bodenaustausch_moeglich": {"severity":"medium","de":"Bei verdichteten Baustellenflächen kann ein Bodenaustausch erforderlich sein. Dieser ist nicht enthalten und wird nach tatsächlichem Aufwand verrechnet."},
  "stubben_extra": {"severity":"medium","de":"Wurzelstock fräsen oder roden ist nicht enthalten und wird gesondert angeboten."},
  "winterfest_machen": {"severity":"medium","de":"Entleeren und Winterfestmachen der Anlage ist eine jährlich wiederkehrende Leistung und nicht im Einbaupreis enthalten."},
  "kanalanschluss_genehmigung": {"severity":"medium","de":"Die Einleitung von Drainagewasser in den Kanal ist genehmigungspflichtig und vielerorts unzulässig. Die Klärung erfolgt bauseits."},
  "wasseranalyse": {"severity":"low","de":"Bei Brunnen- oder Zisternenwasser ist eine Wasseranalyse zu empfehlen; eisenhaltiges Wasser verfärbt Beläge und setzt Düsen zu."},
  "anwachsgarantie": {"severity":"low","de":"Eine Anwachsgarantie setzt die vereinbarte Bewässerung und Pflege voraus und ist nur mit Pflegevertrag möglich."},
  "gruenschnitt_entsorgung": {"severity":"low","de":"Abtransport und Entsorgung des Grünschnitts sind kalkuliert."},
  "gruenschnitt_verbleibt": {"severity":"low","de":"Der Grünschnitt verbleibt vor Ort; der Entsorgungsanteil entfällt."},
  "aushub_verbleibt": {"severity":"low","de":"Der Aushub verbleibt am Grundstück; Abtransport und Deponiegebühren entfallen. Zwischenlagerung ist bauseits zu ermöglichen."},
  "mindestpauschale": {"severity":"low","de":"Für kleine Flächen gilt eine Mindestpauschale je Einsatz — Anfahrt und Rüstzeit fallen unabhängig von der Größe an."},
  "rollrasen_sofort_verlegen": {"severity":"low","de":"Rollrasen muss innerhalb von 24 Stunden nach Lieferung verlegt und gewässert werden. Der Termin ist witterungs- und lieferabhängig."},
  "tor_separat": {"severity":"low","de":"Tore und Türen sind nicht im Laufmeterpreis enthalten und werden gesondert angeboten."},
  "gelaender_separat": {"severity":"low","de":"Geländer und Handlauf sind nicht enthalten und werden gesondert angeboten."},
  # ── added when the last seven deep-trade jobs got guided forms ───────
  "vorwand_erforderlich": {"severity":"high","de":"Der Umbau von Stand-WC auf wandhängend erfordert eine Vorwandinstallation mit Spülkasten und tragendem Element. Fliesen-, Trockenbau- und Malerarbeiten sind nicht enthalten."},
  "fi_nachruesten": {"severity":"high","de":"Ohne FI-Schutzschalter entspricht die Anlage nicht dem Stand der Technik. Bei Eingriffen in den Verteiler ist die Nachrüstung erforderlich (ÖVE/ÖNORM E 8001, DIN VDE 0100-410) und wird gesondert angeboten."},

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
  "pool_untergrund": {"severity":"high","de":"Grubensohle, Magerbetonbett und Hinterfüllung erfolgen nach Herstellervorgabe. Bei drückendem Grundwasser, Hanglage oder nicht tragfähigem Boden ist eine gesonderte Bemessung erforderlich; sie ist nicht enthalten."},

  # `versicherung` is a removals note: it insures the customer's belongings in
  # transit. On a felling the exposure is what the tree lands on.
  "faellung_haftung": {"severity":"medium","de":"Für Schäden an Gebäuden, Leitungen und Bepflanzung im Fallbereich besteht Haftpflichtversicherung. Der Fallbereich ist vor Arbeitsbeginn zu räumen; nicht entfernte Gegenstände sind nicht gedeckt."},

  # `anlage_entleeren` drains the heating system. That is what a plumber does
  # to change a radiator, not what a painter does to lacquer one.
  "heizkoerper_kalt": {"severity":"medium","de":"Der Heizkörper muss kalt sein und die Heizung während der Arbeiten und der Trocknung abgeschaltet bleiben. Entleeren oder Abmontieren ist nicht erforderlich und nicht enthalten."},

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
  "asbest_bauteile_vor_1990": {"severity":"critical","de":"In Gebäuden vor 1990 können Wand- und Deckenaufbauten, Rohrisolierungen, Schächte und Brandabschottungen asbesthaltig sein. Wird beim Öffnen Verdachtsmaterial angetroffen, werden die Arbeiten unterbrochen und eine Materialanalyse veranlasst. Analyse und Arbeiten nach TRGS 519 sind nicht im Angebot enthalten."},
}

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
    for key in sorted(attached):
        text = NOTES.get(key, {}).get("de", "")
        for word, trades in NOTE_TRADE_WORDS.items():
            if word in text and j.trade not in trades:
                _wrong.append(f"{j.key} ({j.trade}) carries {key!r}, which says {word!r}")
assert not _wrong, (
    "notes attached to a job whose trade they do not describe — either the "
    "note is on the wrong job or NOTE_TRADE_WORDS needs the trade adding:\n  "
    + "\n  ".join(_wrong))

out = {"version": 1, "countries": ["AT","DE"],
       "modifiers": {"condition_uplift": COND_UPLIFT, "condition_setup_add": COND_SETUP_ADD,
                     "access_uplift": ACCESS_UPLIFT,
                     # The wording each trade uses for those two uplifts. Same
                     # keys, same order, same default — see axes.py.
                     "condition_axes": {k: asdict(a) for k, a in CONDITION_AXES.items()},
                     "access_axes": {k: asdict(a) for k, a in ACCESS_AXES.items()}},
       "hourly_rates": HOURLY, "hourly_notdienst": HOURLY_NOTDIENST,
       "disposal_per_tonne": DISPOSAL_PER_T,
       "site_visit_required": sorted(SITE_VISIT),
       "labour_variance_note": LABOUR_VARIANCE_NOTE,
       "notes": NOTES, "jobs": []}

for j in JOBS:
    q = sum(j.typical_size)/2
    r = estimate(j, q, country="AT")
    spread = r["total"][1]/r["total"][0]
    small = estimate(j, j.typical_size[0], country="AT")
    large = estimate(j, j.typical_size[1]*2, country="AT")
    premium = ((small["per_unit"][0]+small["per_unit"][1])/2) / \
              ((large["per_unit"][0]+large["per_unit"][1])/2)
    out["jobs"].append({
        "key": j.key, "trade": j.trade, "label_de": j.label_de, "unit": j.unit,
        "setup_hours": j.setup_hours, "typical_size": j.typical_size,
        "market_band_at": j.market_band_at, "market_band_de": j.market_band_de,
        "band_basis": j.band_basis, "sources": j.sources,
        "confidence": j.confidence, "group": j.group, "segment": j.segment,
        "messy": j.messy, "emergency_capable": j.emergency_capable,
        "condition_axis": j.condition_axis, "access_axis": j.access_axis,
        "guided_form": [{
            "key": q.key, "label_de": q.label_de, "type": q.type, "unit": q.unit,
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
        } for q in j.guided_form],
        "note_keys": j.note_keys,
        "labour_variance": round(spread, 2),
        "site_visit_required": j.key in SITE_VISIT,
        "quote_mode": "regie" if j.key in SITE_VISIT else "fixed",
        "small_job_premium": round(premium, 2),
        "operations": [{
            "key": o.key, "label_de": o.label_de, "unit": o.unit, "kind": o.kind,
            "hours_per_unit": o.hours_per_unit,
            "material_per_unit": o.material_per_unit,
            "waste_factor": o.waste_factor,
            "debris_kg_per_unit": o.debris_kg_per_unit,
            "debris_type": o.debris_type,
            "optional": o.optional, "tier_min": o.tier_min,
            "note_keys": o.note_keys,
        } for o in j.operations],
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
groups={}
for j in out["jobs"]: groups[j["group"]]=groups.get(j["group"],0)+1
print("groups covered:", len(groups))

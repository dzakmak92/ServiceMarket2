"""Every note that says what the price contains has to agree with the price.

A note is a promise the pro forwards to the customer. "Die Verbundabdichtung
ist enthalten" over a bathroom floor that prices no Abdichtung, "Gerüst wird
bauseits beigestellt" printed for the answer "Gerüst wird benötigt", "der
dritte Anstrich wird gesondert ausgewiesen" on an answer whose 25 % uplift is
that third coat: each of these sold the customer one thing and priced another
(findings fl-01, mal-02, mal-03, svc-09, geb-06, inn-03, inn-14, elek-02).

So every note whose German text speaks about scope — enthalten, kalkuliert,
berücksichtigt, im Preis, entfällt — has an entry in `NOTE_CLAIMS` saying
what the arithmetic must look like wherever the note is printed, and `check`
walks every job in every answer state the form can produce:

  * every question at its default (how the app opens and how the bands are
    validated), and
  * each single answer changed from there.

In each state it works out which operations are priced — optional ones, ones
above the standard tier and ones the answers drop are not — and which notes
the estimator prints, and tests each claim. A new scope note without an entry
fails the export, so the next "ist enthalten" has to say what it rests on.

The regexes match an operation's key or German label.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import audit_fliesenboden
import audit_service
from schema import op_qty
from services.answer_match import by_answer

# Words that make a note a statement about what the price contains.
SCOPE_WORDS = re.compile(r"enthalten|kalkuliert|im Preis|berücksichtigt|entfällt|inbegriffen")

TIER_RANK = {"basic": 0, "standard": 1, "premium": 2}


@dataclass(frozen=True)
class Claim:
    """What has to hold wherever the note is printed.

    needs       — an active operation matches this regex
    forbids     — no active operation matches this regex
    debris      — True: something is carted away (debris after drops) /
                  False: nothing is
    waste       — an active operation carries a Verschnitt factor
    material    — an active operation carries material
    priced      — the note comes from an answer, and that answer moves the
                  price (uplift, material or a dropped line); a fixed note
                  cannot say a variant is "berücksichtigt"
    unpriced    — if the note comes from an answer, that answer does not add
                  to the price ("nicht enthalten" on a surcharged answer)
    drop_offered— the form has an answer that removes a line ("Beistellung …
                  möglich; Materialanteil entfällt dann")
    neutral     — no arithmetic claim; the reason says why
    """
    needs: Optional[str] = None
    forbids: Optional[str] = None
    debris: Optional[bool] = None
    waste: bool = False
    material: bool = False
    priced: bool = False
    unpriced: bool = False
    drop_offered: bool = False
    neutral: str = ""
    # `needs` is also met when the answer that printed the note is the one
    # surcharged for that work ("Unterputz" on a TV bracket prices the chase).
    or_priced: bool = False
    # Jobs where the arithmetic is right for a reason the rules cannot see.
    except_jobs: dict = field(default_factory=dict)


N = lambda reason: Claim(neutral=reason)  # noqa: E731 — a table, read as one

NOTE_CLAIMS: dict[str, Claim] = {
    # Printed only when the estimator applied the Notdienst factor to the
    # labour lines (estimator.notes_for, emergency=notdienst > 1.0).
    "nacht_zuschlag": N("attached by the estimator only when the Notdienst factor is in the line uplift"),
    # ── what is included ─────────────────────────────────────────────
    "abdichtung_nassbereich": Claim(needs=r"[Aa]bdicht"),
    "terrasse_abdichtung": Claim(needs=r"^abdichtung_neu$"),
    "altgeraet_entsorgung": Claim(needs=r"[Dd]emont|[Ee]ntfern|[Aa]bbau|[Aa]usbau|[Ee]ntsorg|[Tt]ausch"),
    "oeffnung_wand": Claim(
        needs=r"[Öö]ffn|[Ss]chließ|[Ss]chlitz|[Dd]urchbruch|[Ss]temm|[Ff]räs", or_priced=True),
    "abtransport": Claim(debris=True),
    "gruenschnitt_entsorgung": Claim(debris=True),
    "netzanmeldung": Claim(needs=r"[Aa]nmeldung"),
    "netzbetreiber_meldung": Claim(needs=r"Anmeld|Meldung"),
    "anlage_entleeren": Claim(needs=r"[Ee]ntleer|[Bb]efüll"),
    "transport_werkstatt": Claim(needs=r"Abholung|Transport|Rücklieferung"),
    "altoel_entsorgung": Claim(needs=r"Öl"),
    "fi_typ_b": Claim(needs=r"\bFI\b|^fi$"),
    "fi_nachruesten_enthalten": Claim(needs=r"\bFI\b|^fi$"),
    "messprotokoll_netzwerk": Claim(needs=r"[Mm]ess|[Pp]rotokoll"),
    "grossformat_zweiter_mann": Claim(needs=r"Kombi|[Nn]ivellier"),
    "ausgleich_teilweise": Claim(needs=r"[Ss]pachtel|[Nn]ivellier|[Aa]usgleich"),
    "mauerdurchbruch": Claim(needs=r"[Dd]urchführung|[Dd]urchbruch", or_priced=True,
                             forbids=r"Putz|Maler|[Aa]nstrich"),
    "element_enthalten": Claim(material=True),
    # Wave C (Montage, Küche, Tischler, Fenster, Glaser).
    "altbauteil_entsorgung": Claim(needs=r"[Ee]ntsorg"),
    "elektro_festanschluss": Claim(forbids=r"Zuleitung|Festanschluss|Elektriker"),
    "herd_elektrofachkraft": Claim(forbids=r"400 V|Drehstrom|Herd"),
    "steigleitung_zusatz": Claim(needs=r"leitungen im Bad", forbids=r"Steigleitung"),
    "neue_leitung_noetig": Claim(priced=True),
    "neue_zuleitung_enthalten": Claim(priced=True),
    "wartungsstau": Claim(priced=True),
    "deckkraft_farbwechsel": Claim(priced=True),
    "nikotin_sperrgrund": Claim(priced=True),
    "untergrund_ausbessern": Claim(priced=True),
    "altanstrich_entfernen": Claim(priced=True),
    "grossformat_xxl": Claim(priced=True),
    "verschnitt_muster": Claim(priced=True),
    "heizkoerper_demontage": Claim(priced=True),
    "stoff_bauseits": Claim(priced=True),
    "gruenschnitt_verbleibt": Claim(priced=True, debris=False),
    "stoff_bauseits_moeglich": Claim(drop_offered=True),
    # Wave C (Sanitär): the "kunde" answer removes the product line; the
    # make-safe note rides on the night-only operation and names the repair
    # lines that are priced beside it.
    "produkt_bauseits": Claim(priced=True),
    "reparatur_werktag": Claim(needs=r"[Rr]eparatur"),
    "tapete_bauseits_moeglich": Claim(drop_offered=True),
    # Wave C, Fliesen und Boden.
    "entkopplung_enthalten": Claim(needs=r"[Ee]ntkoppl"),
    "fbh_rohre_schonend": Claim(priced=True),

    # ── what is not included ─────────────────────────────────────────
    "abdichtung_nicht_enthalten": Claim(forbids=r"[Aa]bdicht"),
    "e_befund": Claim(forbids=r"[Bb]efund|Anlagenprüfung|Messungen nach"),
    "rauchfangkehrer": Claim(forbids=r"Rauchfangkehrer|Abnahme"),
    # Not `unpriced`: a surcharge for plasterboard or a hollow wall pays for
    # handling that substrate, not for repairing it. Where the surcharge IS
    # the repair, the answer prints `untergrund_ausbessern` instead.
    "untergrund_tragfaehig": Claim(forbids=r"[Rr]iss|Schimmel"),
    "untergrund_eben": Claim(forbids=r"[Ss]pachtel|[Nn]ivellier|[Aa]usgleich"),
    "geruest_nicht_enthalten": Claim(forbids=r"Gerüst"),
    "geruest_erforderlich": Claim(forbids=r"Gerüst"),
    # The "Bühne" answer on Regie work surcharges the hours of working from
    # one, not its hire; the note is about the hire.
    "arbeitsbuehne": Claim(forbids=r"[Bb]ühne|Gerüst"),
    "hoehenarbeit_sicherung": Claim(forbids=r"[Bb]ühne|Gerüst"),
    "folgeschaeden": Claim(forbids=r"Trocknung|Maler|[Aa]nstrich"),
    "wasserschaden_trocknung": Claim(forbids=r"technische Trocknung|Trocknungsgerät|Bautrockn"),
    "statik_pflicht": Claim(forbids=r"[Ss]tatische|Berechnung|Freigabe"),
    "statik_stuetzmauer": Claim(forbids=r"[Ss]tatik|Bemessung"),
    "pool_untergrund": Claim(forbids=r"Bemessung"),
    "hydraulischer_abgleich": Claim(forbids=r"[Aa]bgleich"),
    "estrich_folgt": Claim(forbids=r"(?<!Alten )Estrich"),
    "entwaesserung": Claim(forbids=r"Kanal"),
    "laibung_nacharbeit": Claim(forbids=r"Maler|[Aa]nstrich"),
    "nachkontrolle": Claim(forbids=r"Nachkontrolle"),
    "verschleissteile_extra": Claim(forbids=r"Verschleiß|Kette|Bremsbel"),
    "bleirohre_vor_1970": Claim(forbids=r"Blei"),
    "elektro_anschluss": Claim(forbids=r"Elektroanschluss|Absicherung"),
    "fliesen_anschluss": Claim(forbids=r"Fliesen (verlegen|kleben|ergänzen)|[Vv]erfliesen"),
    "fliesen_folgt": Claim(forbids=r"Fliesen (verlegen|kleben)|[Vv]erfliesen|Maler|[Aa]nstrich"),
    "fliesen_nicht_enthalten": Claim(forbids=r"Fliesen (verlegen|kleben)|[Vv]erfliesen|Maler|[Aa]nstrich"),
    "vorwand_erforderlich": Claim(forbids=r"Fliesen (verlegen|kleben)|[Vv]erfliesen|Maler|[Aa]nstrich|Trockenbau"),
    "foerderung": Claim(forbids=r"Förder|Antrag"),
    "foerderung_barrierefrei": Claim(forbids=r"Förder|Antrag"),
    "klassische_nullung": Claim(forbids=r"Nullung|Schutzleiter"),
    "wallbox_bauseits": Claim(forbids=r"Wallbox \(Gerät\)|Ladestation liefern"),
    "leuchte_bauseits": Claim(forbids=r"Leuchtmittel|Leuchte liefern|Spots liefern"),
    "neue_zuleitung_noetig": Claim(unpriced=True),
    "befund_maengel_extra": Claim(forbids=r"Mängel|Behebung"),
    "erdarbeiten_extra": Claim(forbids=r"Erdarbeit|Graben|Künette"),
    "schimmel_grossflaechig": Claim(forbids=r"Ursach|Raumluft"),
    "schimmel_ursache_extra": Claim(forbids=r"Ursach"),
    # Wave C, Maler.
    "nachspachteln_nicht_enthalten": Claim(forbids=r"[Ss]pachtel"),
    "anstrich_nach_rissen": Claim(forbids=r"[Aa]nstrich|[Ss]treich"),
    "fassade_ausbessern": Claim(forbids=r"[Aa]usbesser|[Rr]iss"),
    "bleifarbe_vor_1960": Claim(forbids=r"staubarm"),
    "asbest_vor_1990": Claim(forbids=r"TRGS|Asbest"),
    "restfeuchte_messung": Claim(forbids=r"CM-Messung|Restfeuchte"),
    "fbh_aufheizprotokoll": Claim(forbids=r"Aufheiz"),
    "tuerblatt_kuerzen": Claim(forbids=r"Türblatt|[Tt]üren kürzen", unpriced=True),
    # Wave E P07-data-boden-fliesen (boden_gold.py).
    "tuerblatt_kuerzen_enthalten": Claim(needs=r"Türblatt"),
    "belag_enthalten": Claim(needs=r"^(belag|fertigsockel)$", material=True, waste=True),
    "moebel_boden": Claim(forbids=r"Möbel", unpriced=True),
    "naturstein_impraegnierung": Claim(forbids=r"Imprägn"),
    "wasseranschluss_bauseits": Claim(forbids=r"Druckerhöh"),
    "bodenaustausch_moeglich": Claim(forbids=r"Bodenaustausch"),
    "stubben_extra": Claim(forbids=r"Wurzel|Stubben|Stock"),
    "winterfest_machen": Claim(forbids=r"[Ww]interfest|[Ee]ntleer"),
    # ── Garten, catalogue Wave C ──
    "tor_standard": Claim(priced=True, needs=r"[Tt]or\b|Gartentür"),
    "holz_verbleibt": Claim(priced=True, debris=False),
    "faellgenehmigung_auflagen": Claim(forbids=r"Ersatzpflanz|Auflage"),
    "rueckfluss_en1717": Claim(forbids=r"Systemtrenner|Rückfl|Sicherungseinrichtung"),
    "eigenwasser_pumpe": Claim(forbids=r"Pumpe|Hauswasserwerk"),
    "sickerschacht_separat": Claim(forbids=r"[Ss]ickerschacht"),
    "skt_erforderlich": Claim(needs=r"[Bb]ühne"),
    "gelaender_separat": Claim(forbids=r"Geländer|Handlauf"),
    "oel_nachpflege": Claim(forbids=r"Nachpflege|Pflegeöl"),
    "rueckbau_nicht_enthalten": Claim(forbids=r"Rückbau|Abbruch|[Dd]emont|[Ee]ntfern", debris=False),
    # ── Wave C, Dach/Heizung/Solar & more ──
    "faserzement_altdeckung": Claim(forbids=r"Altdeckung|[Aa]bdeck", debris=False),
    "oeltank_nicht_enthalten": Claim(forbids=r"[Tt]ank"),
    "fbh_rueckbau": Claim(priced=True),

    # ── scope words, but no claim the arithmetic can test ────────────
    "staub": N("Staubschutz and daily sweeping sit in the setup line "
               "(Anfahrt, Einrichten und Schutz) every job carries."),
    "koordination_gewerke": N("coordination is the pro's own time in setup; the "
                              "other trades are excluded in the same sentence."),
    # Wave C (svc-06): printed by the floor answers, which surcharge it.
    "kein_lift": Claim(priced=True),
    "genehmigung_bau": N("an authority's permit, never a priced line."),
    "belag_beigestellt": N("names who supplies the covering; the material lines "
                           "are consumables (Kleber, Fuge), never the covering."),
    # Wave C (svc-06): "nicht enthalten" unless the answer orders the zone.
    "halteverbot": Claim(forbids=r"Halteverbot"),
    "halteverbot_enthalten": Claim(needs=r"Halteverbot"),
    "belag_nicht_enthalten": N("the material lines are consumables (Kleber, Fuge); "
                               "the covering itself is never a line."),
    "element_bauseits": N("the element is never a line on these jobs; the "
                          "sentence names the fixing material that is."),
    "wdvs_details": N("says the details are only covered as a lump; no line "
                      "claims them in detail."),
    "asbest_bauteile_vor_1990": N("a hazard warning; no job prices TRGS 519 work."),
    # ── Wave D, Heizung und Klima ──
    "klima_leitung_5m": Claim(needs=r"bis 5 m"),
    "klima_elektro_bauseits": Claim(forbids=r"Zuleitung"),
    "klima_geraet_bauseits": Claim(forbids=r"Klimagerät"),
    "heizung_teile_nach_befund": Claim(forbids=r"Platine|Wärmetauscher(?! reinigen)"),
    "foerderung_abgleich": Claim(forbids=r"Förder|Antrag"),
    # Wave E P06-data-maler-geruest
    "geruest_enthalten": Claim(needs=r"[Gg]erüst"),
    "stuck_besichtigung": Claim(forbids=r"[Ss]tuck"),
    "fassade_risse_enthalten": Claim(needs=r"[Rr]iss", forbids=r"[Pp]utzabplatz|putz_ausbessern"),
    "fassade_ausbesserung_enthalten": Claim(needs=r"[Pp]utzabplatz"),
    "fassade_putz_besichtigung": Claim(forbids=r"[Pp]utzabplatz|[Pp]utzsanier|[Rr]iss"),
    "metall_rost": Claim(needs=r"Altlack", forbids=r"[Bb]lank|[Ss]trahl"),
    # Elektrik audit
    "maler_putz_nicht_enthalten": Claim(forbids=r"Maler|[Aa]nstrich|[Ss]treichen|Trockenbau|[Vv]erputz"),
    "uess_de": Claim(forbids=r"Überspannungsschutz"),
    "unterverteiler_enthalten": Claim(needs=r"Unterverteiler"),
    "video_rekorder_extra": Claim(forbids=r"Rekorder liefern|PoE-Switch|Speicher"),
    "graben_nicht_enthalten": Claim(forbids=r"Graben"),
    "pflaster_wiederverlegen": Claim(needs=r"Pflaster", forbids=r"Steine liefern"),
    "baustrom_kosten": Claim(forbids=r"Netzentgelt|Stromverbrauch"),
    "notstrom_geraet": Claim(forbids=r"Aggregat|Speicher|Wechselrichter"),
    "pa_umfang": Claim(forbids=r"Module|Unterkonstruktion|Gleichstrom|Wechselrichter liefern"),
    "pa_steuerbox_geraet": Claim(forbids=r"Steuergerät liefern"),
    # Maler audit
    "leiter_grenze": N("says the scaffold is absent, and the answer drops its lines"),
    "moebel_verruecken": Claim(priced=True),
    "anstrich_nach_spachteln": Claim(forbids=r"[Aa]nstrich|[Ss]treichen"),
    "setzriss_ursache": Claim(forbids=r"[Gg]utachten|Statik"),
    "holz_vorbereitung": Claim(needs=r"schleif", forbids=r"[Aa]ustausch|ersetzen"),
    "boden_trocken": Claim(forbids=r"Ausbr[uü]ch"),
    "boden_feuchte": Claim(needs=r"Feuchtigkeitssperre"),
    "wasser_ursache_offen": Claim(forbids=r"[Oo]rtung|[Tt]rocknung"),
    "fliesen_lose": Claim(forbids=r"Fliese.*(befestig|ersetz)"),
    "led_elektriker": Claim(forbids=r"LED-B|Netzteil|[Aa]nschluss"),
    "klimaplatten_waermeschutz": Claim(forbids=r"[Nn]achweis"),
    "schimmel_vorher": Claim(forbids=r"[Ss]chimmel"),
    "klimaplatten_ursache": Claim(forbids=r"[Kk]lärung|[Gg]utachten"),
    "mikrozement_fliesen": Claim(forbids=r"[Ff]liese"),
    # Wave E P11-data-fenster-montage
    # Wave E P13-data-garten
    "maehroboter_geraet": Claim(forbids=r"^geraet$|Mähroboter \(Gerät\)"),
    "stuetzmauer_statik": Claim(forbids=r"Statik"),
    "gartenhaus_bausatz": Claim(forbids=r"^bausatz$|Bausatz liefern"),
    "gartenhaus_strom": Claim(forbids=r"Strom|Elektr"),
    "tor_antrieb": Claim(priced=True, needs=r"[Aa]ntrieb", forbids=r"Stromanschluss"),
}

# Wave E P08-data-sanitaer: the scope notes of sanitaer_gold_b.py.
_P08_CLAIMS = {
    "hebeanlage_wartung": Claim(forbids=r"[Ww]artung"),
    "erdarbeiten_bauseits": Claim(forbids=r"Aushub|Erdarbeit|Verfüll"),
    "rueckstau_wartung": Claim(forbids=r"[Ww]artung"),
    "rueckstau_boden": Claim(forbids=r"Fliesen|Belag"),
    "salz_betrieb": Claim(forbids=r"[Ss]alz"),
    "leckortung_oeffnen": Claim(forbids=r"[Öö]ffnen|Reparatur|reparatur"),
    "kueche_ausschnitt": Claim(forbids=r"Ausschnitt|Arbeitsplatte"),
    "duschwanne_fliesen": Claim(forbids=r"Fliesen"),
}
assert not set(_P08_CLAIMS) & set(NOTE_CLAIMS)
NOTE_CLAIMS.update(_P08_CLAIMS)

# Wave E P12-data-dach-bau: the scope notes of the new jobs, and the
# Faserzement note, which now says the asbestos removal is priced.
NOTE_CLAIMS.update({
    "folgeschaeden_dach": Claim(forbids=r"Dämmung|Innenraum"),
    "ueberdachung_genehmigung": Claim(forbids=r"Genehmigung|Antrag|Bewilligung"),
    "fundament_bauseits": Claim(forbids=r"[Ff]undament"),
    "gruendach_statik": Claim(forbids=r"[Ss]tati"),
    "gaube_extras": Claim(forbids=r"Fenster|Innenausbau|Genehmigung"),
    "feuchte_ursache": Claim(forbids=r"[Gg]utachten"),
    "bodenplatte_baugrund": Claim(forbids=r"[Gg]utachten"),
    "abbruch_anzeige": Claim(forbids=r"Anzeige|Genehmigung"),
    "asbest_labor_nach_aufwand": Claim(forbids=r"[Ll]aborpreis|Laboranalyse|Analyse"),
    "grabmal_genehmigung": Claim(forbids=r"Genehmigung|Gebühr"),
    "isfp_foerderung": Claim(forbids=r"Antrag|Förder"),
    "statik_enthalten": Claim(needs=r"Statiker"),
    "faserzement_altdeckung": Claim(needs=r"[Aa]sbest", debris=True),
})
# end Wave E P12-data-dach-bau

# Garten audit: the corrected notes and those of audit_garten.py.
NOTE_CLAIMS.update({
    "stueckfaellung": Claim(needs=r"abseilen"),
    "holzpflege_intervall": Claim(forbids=r"[Öö]len|[Ll]asieren"),
    "treppe_gelaender": Claim(forbids=r"[Gg]eländer"),
    "zisterne_hausnutzung": Claim(forbids=r"Nachspeis|Leitungsnetz"),
    "duengen_kalk": Claim(forbids=r"pH"),
    "bewaesserung_teile": Claim(forbids=r"[Ee]rsatzteil"),
    "tor_ersatzteile": Claim(needs=r"Teile tauschen"),
    "baumkontrolle_umfang": Claim(forbids=r"[Gg]utachten|Bohr"),
    "planung_umfang": Claim(forbids=r"Einreich|Vermess"),
    "grab_ordnung": Claim(forbids=r"[Gg]ebühr"),
})
# Sanitär audit: the corrected notes and those of audit_sanitaer.py.
_DONE_BY_OTHERS = r"Fliesen (verlegen|kleben)|[Vv]erfliesen|Maler|[Aa]nstrich"
NOTE_CLAIMS.update({
    "blei_strang": Claim(needs=r"Rohr verlegen"),
    "vorwand_tausch": Claim(needs=r"Vorwand", forbids=_DONE_BY_OTHERS),
    "gasleitung_ohne_abgas": Claim(needs=r"Abgasanlage"),
    "abgas_ungeklaert": Claim(forbids=r"Abgasanlage"),
    "oeffnung_ohne_schliessen": Claim(needs=r"[Öö]ffn", forbids=r"(Wand|Boden|Schacht).* schließen|" + _DONE_BY_OTHERS),
    "wand_schief": N("how crooked a wall the base price covers, no line"),
    "regie_material_sanitaer": Claim(forbids=r"Material"),
    "wannenarmatur_bestand": Claim(forbids=r"[Aa]rmatur"),
    "silikonfuge_pflege": Claim(forbids=r"Wartung"),
    "hebeanlage_grauwasser": Claim(needs=r"Kleinhebeanlage", forbids=r"Steckdose|Wartung"),
    "aufbauhoehe_kritisch": Claim(needs=r"Gefälle|Ablauf"),
    "fallstrang_verdacht": Claim(forbids=r"[Kk]amera"),
    "notdienst_pauschale": Claim(forbids=r"[Rr]eparatur"),
    "druckminderer_wartung": Claim(forbids=r"Wartung"),
    "aussenhahn_fassade": Claim(needs=r"Außenwand", forbids=_DONE_BY_OTHERS),
    "gas_reparatur": Claim(needs=r"Befund", forbids=r"[Rr]eparatur|Mängel"),
    "kanal_zugang": Claim(forbids=r"[Ff]reileg"),
    "kanal_grenze": N("how far the offer goes, no line"),
    "rohinst_umfang": Claim(needs=r"leitungen verlegen",
                            forbids=r"Estrich|Steigleitung|WC montieren|" + _DONE_BY_OTHERS),
    "versetzen_umfang": Claim(forbids=_DONE_BY_OTHERS),
    "fallstrang_faserzement": Claim(forbids=r"Asbest|Probe nehmen"),
    "trocknung_strom": Claim(forbids=r"Strom"),
    "trocknung_dauer": Claim(needs=r"je Tag"),
    "trocknung_ursache": Claim(forbids=r"[Rr]eparatur|[Ll]eck"),
    "gasgeraet_befund": Claim(forbids=r"Befund|Rauchfangkehrer"),
    "gasherd_duesen": Claim(forbids=r"[Dd]üse"),
    "duschwc_strom": Claim(forbids=r"Zuleitung|Elektr"),
    "paneele_untergrund": Claim(forbids=r"[Aa]usgleich|abschlagen"),
})
# Heizung audit: the corrected notes and those of audit_heizung.py.
NOTE_CLAIMS.update({
    "fbh_trocken_last": Claim(forbids=r"[Tt]rockenestrich|Lastverteil"),
    "wp_genehmigung": Claim(forbids=r"Bewilligung|Genehmigung|Antrag"),
    "wp_wasser_richtwert": Claim(needs=r"Richtwert"),
    "oeltank_fachbetrieb_de": Claim(forbids=r"Sachverständige"),
    "oeltank_erdtank": Claim(needs=r"Erdtank", forbids=r"Garten wiederherstellen"),
    "oeltank_restoel_menge": Claim(needs=r"Restöl"),
    "warmwasser_nicht_enthalten": Claim(forbids=r"Warmwasserspeicher"),
    "pv_reinigung_buehne": Claim(forbids=r"[Bb]ühne"),
    "abnahme_maengel": Claim(forbids=r"zweiter Termin|Nachprüfung"),
    "abnahme_wieder": Claim(forbids=r"[Kk]ehr"),
    "messung_grenzwert": Claim(forbids=r"[Ee]instell"),
    "ausbrennen_sicherheit": N("damage by old cracks, no priced line repairs the flue"),
    "kamera_sanierung": Claim(forbids=r"[Ss]anier"),
    "reinigung_keine_wartung": Claim(forbids=r"Wartung"),
    "ofen_teile": Claim(forbids=r"Zündung|Gebläse"),
    "lueftung_zugang": Claim(forbids=r"Reinigungsöffnung"),
    "geruest_hoch": Claim(forbids=r"Gerüst|[Bb]ühne"),
    "fernwaerme_versorger": Claim(forbids=r"Grabarbeit|Hausanschlussleitung|Anschlussgebühr"),
    "heizkoerper_zweiter_termin": Claim(needs=r"anbauen"),
    "einzelraum_strom": Claim(forbids=r"Steckdose|Stromanschluss"),
    "fbh_spuelen_rohr": Claim(forbids=r"[Rr]eparatur"),
    "pv_umbau_zustand": Claim(forbids=r"defekte"),
    # Holz audit
    "laibung_extra": Claim(forbids=r"[Ll]aibung|[Vv]erputz|Maler"),
    "wdvs_konsolen": Claim(forbids=r"[Ss]pezialkonsole|thermisch"),
    "wespen_geruest": Claim(forbids=r"Gerüst|[Hh]ubsteiger"),
    "hoehe_hilfsmittel": Claim(forbids=r"Gerüst|[Hh]ebebühne"),
    "foerderung_sonnenschutz_wien": N("points at a grant to check"),
    "foerderung_sonnenschutz_de": N("points at a grant to check"),
    "scheibe_werktag": Claim(needs=r"Scheibe|[Vv]erglas"),
    "tuer_rc_aufpreis": Claim(forbids=r"RC ?[234]|Widerstandsklasse"),
    "tor_breite_aufmass": N("the limit of the price"),
    "led_steckdose": N("what must be there"),
    "moebel_ersatzteile": N("what happens when a part is gone"),
    "tuer_sondertuer": N("a door that is not cut"),
    "zarge_bleibt": Claim(forbids=r"[Zz]arge"),
    "schiebetuer_wand": Claim(forbids=r"Putz|Maler|Wand öffnen"),
    "moebel_zeichnung": N("what the work follows"),
    "waschtisch_umfang": Claim(forbids=r"Waschbecken|Armatur|Wasseranschluss"),
    "kueche_mass_umfang": Claim(forbids=r"[Ss]püle mit|[Kk]üchenarmatur|[Ll]eitung verlegen"),
    "oberflaeche_probe": N("how the colour is agreed"),
    "treppe_holz_bauordnung": N("who sets the measures"),
    "geraet_kunde": Claim(forbids=r"Gerät liefern"),
    "spuele_kunde": Claim(forbids=r"Einbauspüle mit|^Küchenarmatur$"),
    "kueche_umzug_masse": Claim(forbids=r"[Bb]lende|neue.*Schr[aä]nk"),
    "kueche_anschluss": Claim(forbids=r"neue.*[Ll]eitung|Leitung verlegen"),
    "rueckwand_aufmass": N("when the panel is measured"),
    "stein_schablone": N("when the top is measured"),
    "kuechenplanung_umfang": Claim(forbids=r"[Mm]ontieren|Montage"),
    "fenster_ersatzteile": N("what happens when a part is gone"),
    "kastenfenster_denkmal": N("a permit the customer checks"),
    "notverglasung_vorlaeufig": Claim(forbids=r"[Ii]solierglas|[Ss]cheibe nach Maß"),
    "duschwand_umfang": Claim(forbids=r"[Ff]liese|[Dd]uschwanne"),
    "polster_muster": N("how the fabric is charged"),
    "polster_gestell": N("damage that shows later"),
    # Fliesen/Boden audit
    "asbest_vor_1993": Claim(forbids=r"TRGS|Asbest|Materialprobe"),
    "parkett_klick_massiv": N("a combination to check"),
    "parkett_genagelt": Claim(needs=r"^nageln$", forbids=r"Blindboden|Lagerhölzer"),
    "estrich_caf": Claim(forbids=r"[Aa]bdicht"),
    "estrich_fbh_dicke": N("how the thickness is set"),
    "stelzlager_gefaelle": Claim(needs=r"Stelzlager", forbids=r"[Gg]efälle(?! prüfen)|^verlegen$"),
    "terrasse_abdichtung_bestand": Claim(forbids=r"^abdichtung_neu$|Abdichtung mit"),
    "frostsicher_aussen": Claim(forbids=r"[Aa]bdicht|[Dd]rain|[Gg]efälle"),
    "abdichtung_wand_fehlt": Claim(forbids=r"[Aa]bdicht"),
    "dickbett_staerke": Claim(needs=r"Mörtelbett"),
    **audit_fliesenboden.claims(Claim, N),
    **audit_service.claims(Claim, N),
    # Montage audit
    "versicherung_angebot": N("the line has no Austrian price, the note says so"),
    "stimmen_angebot": N("the line has no Austrian price, the note says so"),
    "packmaterial_angebot": N("the line has no Austrian price, the note says so"),
    "fluegel_gewicht": N("what the firm needs to know"),
    "helfer_anfahrt": Claim(forbids=r"Anfahrt"),
    "hoehe_hilfsmittel_aussen": Claim(forbids=r"Gerüst|[Hh]ubsteiger"),
    "team_mindestdauer": N("how the time is counted"),
    "buero_it": Claim(forbids=r"Server|Netzwerk|Telefon"),
    "packservice_umfang": N("what the customer packs"),
    "moebellift_stellplatz": Claim(forbids=r"Halteverbot|Genehmigung"),
    "moebellift_hoehe": N("the limit of the lift"),
    "halteverbot_frist": Claim(needs=r"beantragen"),
    "halteverbot_kurz": N("the authority decides"),
    "bausatz_zustand": N("what old furniture can do"),
    "kueche_abklemmen": Claim(forbids=r"Herd|[Ss]tarkstrom"),
    "kueche_weiter": N("damage that cannot be ruled out"),
    "bild_gewicht": N("what the firm needs to know"),
    "spiegel_strom": Claim(forbids=r"[Ss]tromanschluss"),
    "bausatz_anleitung": N("what the work follows"),
    "bausatz_behoerde": N("a permit the customer checks"),
    "bkw_voraussetzung": N("what must be there"),
    "bkw_register": N("the operator's duty"),
    "bkw_zustimmung": N("a consent the customer obtains"),
    # Bau audit
    "asbest_altbau": Claim(forbids=r"TRGS|[Ll]aboranalyse"),
    "recyclinggips": N("how the waste is kept apart"),
    "bodenplatte_umfang": Claim(forbids=r"Erdung|Gefälle|Randdämmung"),
    "kellergraben_umfang": Claim(needs=r"[Vv]erfüllen", forbids=r"Verbau|abpumpen"),
    "estg_35c_daemmwert": N("points at a tax rule"),
    "gmodg_36_dach_innen": N("points at a legal duty"),
    "trockenestrich_untergrund": Claim(forbids=r"Tür"),
    "trockenestrich_fbh": Claim(forbids=r"[Ff]ußbodenheizung"),
    "anstrich_extra": Claim(forbids=r"[Ss]treichen|Anstrich"),
    "wc_element_extra": Claim(forbids=r"WC-Element"),
    "brandschutz_nachweis": N("who sets the class"),
    "trocknung_vorher": Claim(forbids=r"[Tt]rocknung"),
    "decke_ueber_raster": Claim(forbids=r"Leuchten anschließen|Kabel"),
    "regie_material_bau": N("how material is billed"),
    "material_beigestellt_bau": N("who brings the material"),
    "bauschutt_regie": N("how rubble is billed"),
    "putz_trocknet": N("drying time"),
    "aussenwand_daemmung": Claim(forbids=r"[Dd]ämm"),
    "aussenwand_umfang": Claim(forbids=r"Fundament|[Pp]utz|[Dd]ämm"),
    "gartenmauer_bewilligung": Claim(forbids=r"Bewilligung|Genehmigung"),
    "riss_ursache": Claim(forbids=r"Statiker|Gutachte"),
    "beton_saegen_wasser": N("what the site has to offer"),
    "haus_leitungen": Claim(forbids=r"abmelden|Hausanschluss"),
    "rueckbau_750t": Claim(forbids=r"[Ee]rkundung"),
    "haus_richtwert": N("the price is a guide"),
    "nachbar_beweis": Claim(forbids=r"Nachbar"),
    "alte_mineralwolle": Claim(needs=r"[Dd]ämmung"),
    "bad_wasser_ab": Claim(forbids=r"Abdichtung|neue Leitung"),
    # Dach audit
    "gmodg_36_flachdach": N("points at a legal duty"),
    "flachdach_nur_abdichtung": Claim(forbids=r"Rückbau|abtragen|ausbauen"),
    "flachdach_reparatur_wetter": N("when the work is done"),
    "unterdach_norm": Claim(needs=r"Unterdach"),
    "geruest_falls_noetig": Claim(forbids=r"Gerüst"),
    "dach_werktag": Claim(needs=r"[Tt]eilfläche"),
    "dach_nur_sicherung": Claim(forbids=r"eindecken"),
    "geruest_oeffentlich": Claim(forbids=r"Gebühr|Bewilligung|Genehmigung"),
    "geruest_umbau_nachweis": Claim(forbids=r"[Nn]achweis|Statik"),
    "fenstergitter_fluchtweg": N("asks to settle the escape route"),
    "zuleitung_elektriker": Claim(needs=r"[Zz]uleitung", forbids=r"[Gg]rab"),
    "ersatzteile_extra": Claim(forbids=r"Ersatzteil"),
    "schweissen_brandschutz": Claim(needs=r"Brandwache"),
    "pv_elektriker_bauseits": Claim(forbids=r"freischalten|Wiederinbetriebnahme"),
    "pv_stoerung_teile": Claim(needs=r"Fehler suchen", forbids=r"Wechselrichter"),
    "flachdach_statik": Claim(forbids=r"[Ss]tatik|Nachweis"),
    "flachdach_dichtung": Claim(forbids=r"Dachabdichtung"),
})


@dataclass(frozen=True)
class _SetupLine:
    """The setup position, as `check` sees an operation."""
    label_de: str
    key: str = "setup"
    note_keys: tuple = ()
    debris_kg_per_unit: tuple = (0.0, 0.0)
    waste_factor: float = 0.0
    material_per_unit: tuple = (0.0, 0.0)


def _matches(rx: str, op) -> bool:
    return bool(re.search(rx, op.key) or re.search(rx, op.label_de))


def _get(q, table: dict, answer):
    """The row of `q`'s answer table for `answer`; a yes/no reads as the
    estimator reads it (services/answer_match.py, Wave C merge)."""
    return by_answer(q.type, table, answer)


def _moves_price(q, answer) -> bool:
    return bool((_get(q, q.uplift, answer) or (0, 0)) != (0, 0)
                or (_get(q, q.material_uplift, answer) or (0, 0)) != (0, 0)
                or _get(q, q.drops, answer)
                or _get(q, q.drops_disposal, answer)
                or _get(q, q.adds, answer)
                # Wave D (gar-12): an answer that only moves the tonnage.
                or (_get(q, q.debris_uplift, answer) or (0, 0)) != (0, 0))


def _states(job):
    """Defaults, then each single answer changed from the defaults."""
    base = {q.key: q.default for q in job.guided_form if q.default is not None}
    yield dict(base)
    for q in job.guided_form:
        if q.type == "choice":
            alts = [o[0] for o in q.options]
        elif q.type == "bool":
            alts = [True, False]
        else:
            continue
        for a in alts:
            if a != base.get(q.key):
                yield {**base, q.key: a}


def _printed(job, answers, active):
    """{note_key: the (question, answer) that attached it, or None}."""
    out: dict[str, Optional[tuple]] = {k: None for k in job.note_keys}
    for op in active:
        for k in op.note_keys:
            out.setdefault(k, None)
    for q in job.guided_form:
        if q.key not in answers:
            continue
        k = _get(q, q.note_if, answers[q.key])
        if k:
            # A note fixed on the job stays fixed; the answer only adds it.
            if k not in out:
                out[k] = (q, answers[q.key])
    for rule in job.note_rules:
        if all(answers.get(qk) in wanted for qk, wanted in rule["if"].items()):
            out.setdefault(rule["note"], None)
    return out


def check(jobs, notes: dict) -> list[str]:
    """Problems, one line each. Empty means every scope note holds."""
    problems: list[str] = []
    for key, note in notes.items():
        if SCOPE_WORDS.search(note["de"]) and key not in NOTE_CLAIMS:
            problems.append(f"note {key!r} speaks about scope but has no entry in "
                            f"note_claims.NOTE_CLAIMS: {note['de'][:70]}…")
    seen = set()
    for job in jobs:
        offers_drop = any(any(t for t in q.drops.values()) for q in job.guided_form)
        for answers in _states(job):
            dropped, no_disposal, added = set(), set(), set()
            for q in job.guided_form:
                if q.key in answers:
                    dropped.update(_get(q, q.drops, answers[q.key]) or ())
                    no_disposal.update(_get(q, q.drops_disposal, answers[q.key]) or ())
                    added.update(_get(q, q.adds, answers[q.key]) or ())
            # An operation only an answer adds (`adds`) is out otherwise.
            dropped |= {k for q in job.guided_form for v in q.adds.values()
                        for k in v} - added
            # An `optional` operation an answer adds is priced like any
            # other (the service variant of `adds`, Wave C).
            active = [op for op in job.operations
                      if (not op.optional or op.key in added) and op.key not in dropped
                      and TIER_RANK.get(op.tier_min, 0) <= TIER_RANK["standard"]
                      # Wave C: a position sized by an answer that opens at 0
                      # is priced only once a number is given (`qty_from`).
                      and op_qty(job, op, 1.0, answers) > 0]
            # A job that names its setup line (geb-18) says on it what the
            # setup contains — the heating system drained and refilled once
            # per job (geb-09) — so that line is a priced line here too.
            if getattr(job, "setup_label_de", ""):
                active.append(_SetupLine(job.setup_label_de))
            for k, source in _printed(job, answers, active).items():
                c = NOTE_CLAIMS.get(k)
                if c is None or c.neutral:
                    continue
                if job.key in c.except_jobs:
                    continue
                fail = []
                if (c.needs and not any(_matches(c.needs, op) for op in active)
                        and not (c.or_priced and source is not None and _moves_price(*source))):
                    fail.append(f"no priced line matches /{c.needs}/")
                if c.forbids:
                    hit = [op.label_de for op in active if _matches(c.forbids, op)]
                    if hit:
                        fail.append(f"priced line(s) {hit} contradict it")
                if c.debris is not None:
                    carted = any((op.debris_kg_per_unit[1] > 0 or op.kind == "disposal")
                                 and op.key not in no_disposal
                                 for op in active)
                    if carted != c.debris:
                        fail.append("nothing is carted away" if c.debris
                                    else "debris is priced")
                if c.waste and not any(op.waste_factor > 0 for op in active):
                    fail.append("no line carries Verschnitt")
                if c.material and not any(op.material_per_unit[1] > 0 for op in active):
                    fail.append("no line carries material")
                if c.priced and (source is None or not _moves_price(*source)):
                    fail.append("printed without an answer that moves the price")
                if c.unpriced and source is not None and _moves_price(*source):
                    fail.append(f"printed for {source[0].key}={source[1]!r}, "
                                f"which is surcharged")
                if c.drop_offered and not offers_drop:
                    fail.append("no answer removes a line")
                for f in fail:
                    msg = f"{k}: {f} — {job.key}"
                    if msg not in seen:
                        seen.add(msg)
                        problems.append(f"{msg} (answers {answers})")
    return problems

"""What a quote says about whether its price is binding.

A quote made in the calculator is a Kostenvoranschlag priced from a few
answers given at a distance. Whether the business stands behind that figure
is a choice the pro makes per quote (`quotes.kva_binding`, migration 080), and
the clause printed on the PDF and the customer's page follows the pro's
country. One place for the wording, so the PDF and the portal cannot drift.

The statute text this is written against, as read on the official sources in
December 2026. Only what these paragraphs say is restated; nothing else is
promised or excluded.

AT — RIS, Konsumentenschutzgesetz (Gesetzesnummer 10002462), § 5:
  Abs. 1: "Für die Erstellung eines Kostenvoranschlags im Sinn des § 1170a
  ABGB durch den Unternehmer hat der Verbraucher ein Entgelt nur dann zu
  zahlen, wenn er vorher auf diese Zahlungspflicht hingewiesen worden ist."
  Abs. 2: "Wird dem Vertrag ein Kostenvoranschlag des Unternehmers zugrunde
  gelegt, so gilt dessen Richtigkeit als gewährleistet, wenn nicht das
  Gegenteil ausdrücklich erklärt ist."

AT — RIS, ABGB (Gesetzesnummer 10001622), § 1170a:
  Abs. 1: "Ist dem Vertrage ein Kostenvoranschlag unter ausdrücklicher
  Gewährleistung für seine Richtigkeit zugrunde gelegt, so kann der
  Unternehmer auch bei unvorhergesehener Größe oder Kostspieligkeit der
  veranschlagten Arbeiten keine Erhöhung des Entgelts fordern."
  Abs. 2: "Ist ein Voranschlag ohne Gewährleistung zugrunde gelegt und erweist
  sich eine beträchtliche Überschreitung als unvermeidlich, so kann der
  Besteller unter angemessener Vergütung der vom Unternehmer geleisteten
  Arbeit vom Vertrage zurücktreten. Sobald sich eine solche Überschreitung als
  unvermeidlich herausstellt, hat der Unternehmer dies dem Besteller
  unverzüglich anzuzeigen, widrigenfalls er jeden Anspruch wegen der
  Mehrarbeiten verliert."

DE — gesetze-im-internet.de, BGB § 649 (Kostenanschlag):
  Abs. 1: "Ist dem Vertrag ein Kostenanschlag zugrunde gelegt worden, ohne dass
  der Unternehmer die Gewähr für die Richtigkeit des Anschlags übernommen hat,
  und ergibt sich, dass das Werk nicht ohne eine wesentliche Überschreitung
  des Anschlags ausführbar ist, so steht dem Unternehmer, wenn der Besteller
  den Vertrag aus diesem Grund kündigt, nur der im § 645 Abs. 1 bestimmte
  Anspruch zu."
  Abs. 2: "Ist eine solche Überschreitung des Anschlags zu erwarten, so hat der
  Unternehmer dem Besteller unverzüglich Anzeige zu machen."

The wording below has not been reviewed by a lawyer. It should be before it
is relied on.
"""
from __future__ import annotations

from typing import Optional

LABEL_BINDING = "Verbindlicher Kostenvoranschlag"
LABEL_NONBINDING = "Unverbindlicher Kostenvoranschlag"

# § 1170a Abs. 2 ABGB, § 5 Abs. 2 KSchG: the opposite stated expressly, and
# what the customer may do if a substantial overrun becomes unavoidable.
AT_NONBINDING = (
    "Für die Richtigkeit dieses Kostenvoranschlags wird keine Gewähr geleistet "
    "(§ 5 Abs. 2 KSchG, § 1170a Abs. 2 ABGB). Erweist sich eine beträchtliche "
    "Überschreitung als unvermeidlich, zeigen wir Ihnen dies unverzüglich an; Sie "
    "können dann unter angemessener Vergütung der bereits geleisteten Arbeit vom "
    "Vertrag zurücktreten.")
# § 1170a Abs. 1 ABGB.
AT_BINDING = (
    "Für die Richtigkeit dieses Kostenvoranschlags wird ausdrücklich Gewähr "
    "geleistet. Eine Erhöhung des Entgelts wegen unvorhergesehener Größe oder "
    "Kostspieligkeit der veranschlagten Arbeiten wird nicht gefordert "
    "(§ 1170a Abs. 1 ABGB).")
# § 649 Abs. 1 and 2 BGB.
DE_NONBINDING = (
    "Für die Richtigkeit dieses Kostenanschlags wird keine Gewähr übernommen "
    "(§ 649 BGB). Ist eine wesentliche Überschreitung zu erwarten, zeigen wir "
    "Ihnen dies unverzüglich an (§ 649 Abs. 2 BGB).")
# The case § 649 Abs. 1 BGB distinguishes: the contractor has taken on the
# guarantee for the accuracy of the estimate. Nothing beyond that is stated.
DE_BINDING = (
    "Für die Richtigkeit dieses Kostenanschlags übernehmen wir die Gewähr "
    "(vgl. § 649 Abs. 1 BGB).")

# The existing site-visit reservation (migration 051), kept word for word.
SITE_VISIT = ("Der Preis steht unter dem Vorbehalt einer Besichtigung vor Ort "
              "und wird danach bestätigt.")


def clause(country: Optional[str], binding: Optional[bool],
           site_visit: bool = False) -> Optional[dict]:
    """The label and sentence for one quote, or None when nothing is stated.

    `binding` None is a quote made before migration 080 or by hand: it went out
    without a statement and is not given one now — except on a site-visit
    quote, which has always printed "unverbindlich" and still does. A site
    visit makes the price provisional by definition, so it overrides a binding
    flag rather than printing two contradicting sentences.
    """
    if site_visit:
        binding = False
    if binding is None:
        return None
    de = (country or "").upper() == "DE"
    if binding:
        return {"binding": True, "label": LABEL_BINDING,
                "text": DE_BINDING if de else AT_BINDING}
    text = DE_NONBINDING if de else AT_NONBINDING
    if site_visit:
        text = f"{text} {SITE_VISIT}"
    return {"binding": False, "label": LABEL_NONBINDING, "text": text}

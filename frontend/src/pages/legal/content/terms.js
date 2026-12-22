/**
 * Terms of Service (AGB), German and English.
 *
 * Rewritten for what the product is: software for trade businesses (B2B
 * SaaS). The earlier text described a two-sided marketplace with a contact
 * fee per accepted quote, a chat and a 29 €/month Pro plan — none of which
 * exists — and every signup recorded consent to it.
 *
 * German is the binding version; English is a convenience translation.
 * Turkish and Spanish readers get the English text (see `pick` in
 * LegalDoc.jsx): a translation of a draft that counsel has not seen yet is
 * one more text that can contradict the binding one.
 *
 * `todo` nodes are facts only the operator can supply. They render as amber
 * placeholders and must not be guessed.
 *
 * Status: DRAFT. Must be reviewed by an Austrian lawyer before it is used.
 */
const MAIL = 'contact@servicemarket.at';
const OPERATOR = 'Dienstleistungen in der automatischen Datenverarbeitung und Informationstechnik';

export const TERMS = {
  de: {
    title: 'Allgemeine Geschäftsbedingungen',
    intro: [
      { lead: [
        'Diese Allgemeinen Geschäftsbedingungen ("AGB") regeln die Nutzung der Software ',
        { b: 'ServiceMarket' }, ' unter servicemarket.at. Anbieter ist ', { b: OPERATOR }, ', ',
        { todo: 'Inhaber-Name / Firma — to be filled' }, ', ', { todo: 'Geschäftsadresse — to be filled' },
        ' ("ServiceMarket", "wir").',
      ] },
      { note: ['Status: Entwurf, anwaltliche Prüfung ausständig. Verbindlich ist ausschließlich die deutsche Fassung.'] },
    ],
    sections: [
      { id: 'scope', heading: '1. Geltungsbereich', blocks: [
        { p: ['Diese AGB gelten für alle Verträge über die Nutzung von ServiceMarket. ServiceMarket richtet sich ausschließlich an Unternehmer im Sinne des § 1 KSchG bzw. § 14 BGB, insbesondere Handwerks- und Dienstleistungsbetriebe ("Kunde"). Ein Vertragsschluss mit Verbrauchern ist ausgeschlossen.'] },
        { p: ['Abweichende Bedingungen des Kunden gelten nur, wenn wir ihnen ausdrücklich in Textform zustimmen.'] },
      ] },
      { id: 'contract', heading: '2. Vertragsschluss und Konto', blocks: [{ ul: [
        ['Der Vertrag kommt mit Abschluss der Registrierung zustande. Mit der Registrierung bestätigt der Kunde, als Unternehmer zu handeln.'],
        ['Der Kunde hält seine Zugangsdaten geheim und ist für Handlungen unter seinem Konto verantwortlich, soweit er sie zu vertreten hat.'],
        ['Die Angaben im Konto (insbesondere Firmendaten, UID-Nummer und Bankverbindung) sind wahrheitsgemäß und aktuell zu halten; sie werden auf die Belege des Kunden gedruckt.'],
      ] }] },
      { id: 'service', heading: '3. Leistungsbeschreibung', blocks: [
        { p: ['ServiceMarket ist eine Software, die über das Internet bereitgestellt wird. Sie unterstützt den Kunden insbesondere bei:'] },
        { ul: [
          ['Kalkulation und Angebotserstellung,'],
          ['Auftrags- und Projektverwaltung (Aufgaben, Material, Bautagebuch, Nachträge),'],
          ['Rechnungserstellung, Zahlungserfassung und Stornorechnungen,'],
          ['einem Kundenportal, über das Endkunden des Kunden Angebote, Nachträge und den Auftragsstand einsehen und freigeben können,'],
          ['einer Übersicht über steuerlich relevante Beträge.'],
        ] },
        { p: ['Der Funktionsumfang kann sich weiterentwickeln. Wesentliche Funktionen, die der Kunde nutzt, werden wir nicht ohne angemessene Vorankündigung einstellen.'] },
        { p: ['Wir bemühen uns um eine hohe Verfügbarkeit, sichern während der Pilotphase aber keine bestimmte Verfügbarkeit zu. Wartungsarbeiten kündigen wir nach Möglichkeit vorab an.'] },
      ] },
      { id: 'responsibility', heading: '4. Verantwortung des Kunden für seine Belege', blocks: [
        { p: ['ServiceMarket ist ein Werkzeug und ersetzt keine Steuer- oder Rechtsberatung. Der Kunde bleibt dafür verantwortlich, dass seine Angebote und Rechnungen den gesetzlichen Anforderungen entsprechen (insbesondere § 11 UStG bzw. § 14 dUStG), dass Steuersätze und Steuerbefreiungen zutreffen und dass er seine Aufbewahrungspflichten (etwa § 132 BAO bzw. § 147 AO) erfüllt.'] },
        { p: ['Der Kunde prüft die erzeugten Belege vor dem Versand. Wir empfehlen, Rechnungen zusätzlich außerhalb von ServiceMarket zu archivieren.'] },
      ] },
      { id: 'fees', heading: '5. Entgelt (Pilotphase)', blocks: [{ ul: [
        ['Während der Pilotphase sind alle Funktionen freigeschaltet. Ein Entgelt fällt nur an, soweit es mit dem Kunden individuell vereinbart ist; es wird per Rechnung abgerechnet.'],
        ['Es erfolgt keine automatische Abbuchung von Karte oder Konto.'],
        ['Die Einführung oder Änderung eines Entgelts kündigen wir mindestens einen Monat vor Wirksamwerden in Textform an. Der Kunde kann den Vertrag bis zu diesem Zeitpunkt kündigen.'],
      ] }] },
      { id: 'data', heading: '6. Daten des Kunden und Auftragsverarbeitung', blocks: [
        { p: ['Die Daten, die der Kunde über seine eigenen Kunden, Mitarbeiter und Auftragnehmer in ServiceMarket erfasst, verarbeiten wir ausschließlich in seinem Auftrag. Für diese Daten ist der Kunde Verantwortlicher im Sinne der DSGVO.'] },
        { p: ['Die ', { a: 'Vereinbarung zur Auftragsverarbeitung (AVV)', href: '/avv' }, ' ist Bestandteil dieser AGB und wird mit ihnen abgeschlossen.'] },
        { p: ['Wie wir die Daten des Kunden selbst (Konto- und Vertragsdaten) verarbeiten, beschreibt die ', { a: 'Datenschutzerklärung', href: '/privacy' }, '.'] },
      ] },
      { id: 'portal', heading: '7. Kundenportal und Endkunden', blocks: [{ p: [
        'Über das Kundenportal erhalten Endkunden des Kunden einen Link zu Angeboten, Nachträgen, Rechnungen und zum Auftragsstand. Verträge über die beauftragten Leistungen kommen ausschließlich zwischen dem Kunden und seinem Endkunden zustande. ServiceMarket wird nicht Vertragspartei und übernimmt keine Gewähr für die Leistungen des Kunden.',
      ] }] },
      { id: 'conduct', heading: '8. Zulässige Nutzung', blocks: [
        { p: ['Der Kunde verpflichtet sich, ServiceMarket nicht für rechtswidrige Zwecke zu nutzen, insbesondere keine Inhalte hochzuladen, die Rechte Dritter verletzen, und die Sicherheit der Software nicht zu beeinträchtigen. Automatisierte Zugriffe sind nur mit unserer Zustimmung zulässig.'] },
        { p: ['Bei schwerwiegenden Verstößen können wir das Konto nach Vorwarnung, bei Gefahr im Verzug auch sofort, sperren.'] },
      ] },
      { id: 'rights', heading: '9. Nutzungsrechte', blocks: [{ p: [
        'Der Kunde erhält für die Vertragsdauer ein nicht ausschließliches, nicht übertragbares Recht, ServiceMarket für eigene Geschäftszwecke zu nutzen. Die Inhalte des Kunden bleiben seine; wir nutzen sie nur, soweit es für den Betrieb der Software erforderlich ist.',
      ] }] },
      { id: 'liability', heading: '10. Gewährleistung und Haftung', blocks: [
        { p: ['Wir haften unbeschränkt bei Vorsatz und grober Fahrlässigkeit sowie für Personenschäden. Bei leichter Fahrlässigkeit haften wir nicht, soweit gesetzlich zulässig.'] },
        { p: ['Die Haftung für entgangenen Gewinn, mittelbare Schäden und Folgeschäden ist – außer bei Vorsatz – ausgeschlossen. Im Übrigen ist die Haftung je Schadensfall mit ', { todo: 'Haftungshöchstbetrag — to be decided' }, ' begrenzt.'] },
        { p: ['Für Datenverlust haften wir nur in dem Umfang, der bei regelmäßiger Datensicherung durch den Kunden (Export) ebenfalls eingetreten wäre.'] },
      ] },
      { id: 'term', heading: '11. Laufzeit, Kündigung und Datenexport', blocks: [{ ul: [
        ['Der Vertrag läuft auf unbestimmte Zeit. Beide Seiten können ihn jederzeit zum Ende eines Kalendermonats kündigen; der Kunde auch durch Löschen seines Kontos.'],
        ['Das Recht zur außerordentlichen Kündigung aus wichtigem Grund bleibt unberührt.'],
        ['Der Kunde kann seine Daten vor Vertragsende exportieren. Nach Vertragsende löschen wir die Daten gemäß der AVV. Gesetzliche Aufbewahrungspflichten des Kunden für seine Belege erfüllt der Kunde durch den Export selbst.'],
      ] }] },
      { id: 'changes', heading: '12. Änderungen dieser AGB', blocks: [{ p: [
        'Änderungen dieser AGB teilen wir dem Kunden mindestens einen Monat vor Inkrafttreten in Textform mit. Widerspricht der Kunde nicht bis zum Inkrafttreten, gelten die Änderungen als angenommen; auf diese Folge weisen wir in der Mitteilung hin. Widerspricht er, kann jede Seite den Vertrag zum Inkrafttreten kündigen.',
      ] }] },
      { id: 'final', heading: '13. Schlussbestimmungen', blocks: [{ ul: [
        ['Es gilt österreichisches Recht unter Ausschluss des UN-Kaufrechts und der Verweisungsnormen des internationalen Privatrechts.'],
        ['Gerichtsstand ist das sachlich zuständige Gericht am Sitz von ServiceMarket: ', { todo: 'Gericht — to be filled' }, '.'],
        ['Sollte eine Bestimmung unwirksam sein, bleibt der Vertrag im Übrigen wirksam.'],
        ['Kontakt: ', { a: MAIL, href: `mailto:${MAIL}` }],
      ] }] },
    ],
  },

  en: {
    title: 'Terms of Service',
    intro: [
      { lead: [
        'These Terms of Service ("Terms") govern the use of the software ', { b: 'ServiceMarket' },
        ' at servicemarket.at, provided by ', { b: OPERATOR }, ', ',
        { todo: 'Inhaber-Name / Firma — to be filled' }, ', ', { todo: 'Geschäftsadresse — to be filled' },
        ' ("ServiceMarket", "we").',
      ] },
      { note: ['Status: draft, pending review by counsel. This English text is a convenience translation; only the German version is binding.'] },
    ],
    sections: [
      { id: 'scope', heading: '1. Scope', blocks: [
        { p: ['These Terms apply to every contract for the use of ServiceMarket. ServiceMarket is offered only to businesses within the meaning of § 1 KSchG / § 14 BGB, in particular trade and service businesses ("Customer"). We do not contract with consumers.'] },
        { p: ['Conflicting terms of the Customer apply only if we agree to them expressly in writing.'] },
      ] },
      { id: 'contract', heading: '2. Contract and account', blocks: [{ ul: [
        ['The contract is concluded when registration is completed. By registering, the Customer confirms that it acts as a business.'],
        ['The Customer keeps its login credentials secret and is responsible for activity under its account to the extent it is at fault.'],
        ['Account details (in particular company data, VAT number and bank details) must be accurate and kept up to date; they are printed on the Customer\'s documents.'],
      ] }] },
      { id: 'service', heading: '3. The service', blocks: [
        { p: ['ServiceMarket is software provided over the internet. It supports the Customer in particular with:'] },
        { ul: [
          ['calculations and quotes,'],
          ['job and project management (tasks, material, site diary, change orders),'],
          ['invoicing, payment tracking and credit notes,'],
          ['a customer portal where the Customer\'s own clients can view and approve quotes, change orders and job progress,'],
          ['an overview of tax-relevant amounts.'],
        ] },
        { p: ['Features may evolve. We will not withdraw essential features the Customer uses without reasonable notice.'] },
        { p: ['We aim for high availability but guarantee no particular availability during the pilot phase. We announce maintenance in advance where possible.'] },
      ] },
      { id: 'responsibility', heading: '4. The Customer\'s responsibility for its documents', blocks: [
        { p: ['ServiceMarket is a tool and does not replace tax or legal advice. The Customer remains responsible for its quotes and invoices meeting statutory requirements (in particular § 11 UStG AT / § 14 UStG DE), for VAT rates and exemptions being correct, and for meeting its retention duties (e.g. § 132 BAO / § 147 AO).'] },
        { p: ['The Customer checks generated documents before sending them. We recommend archiving invoices outside ServiceMarket as well.'] },
      ] },
      { id: 'fees', heading: '5. Fees (pilot phase)', blocks: [{ ul: [
        ['During the pilot phase every feature is switched on. A fee is payable only where individually agreed with the Customer; it is billed by invoice.'],
        ['Nothing is charged to a card or debited automatically.'],
        ['We announce the introduction or change of a fee in writing at least one month before it takes effect. The Customer may terminate the contract up to that date.'],
      ] }] },
      { id: 'data', heading: '6. Customer data and data processing', blocks: [
        { p: ['Data the Customer records in ServiceMarket about its own clients, staff and subcontractors is processed by us solely on the Customer\'s behalf. The Customer is the controller of that data under the GDPR.'] },
        { p: ['The ', { a: 'Data Processing Agreement (AVV)', href: '/avv' }, ' forms part of these Terms and is concluded with them.'] },
        { p: ['How we process the Customer\'s own account and contract data is described in the ', { a: 'Privacy Policy', href: '/privacy' }, '.'] },
      ] },
      { id: 'portal', heading: '7. Customer portal and end clients', blocks: [{ p: [
        'Through the customer portal the Customer\'s clients receive a link to quotes, change orders, invoices and job progress. Contracts for the work are concluded solely between the Customer and its client. ServiceMarket is not a party to them and gives no warranty for the Customer\'s work.',
      ] }] },
      { id: 'conduct', heading: '8. Acceptable use', blocks: [
        { p: ['The Customer will not use ServiceMarket for unlawful purposes, in particular will not upload content that infringes third-party rights, and will not compromise the security of the software. Automated access requires our consent.'] },
        { p: ['For serious breaches we may suspend the account after a warning, or immediately where there is imminent danger.'] },
      ] },
      { id: 'rights', heading: '9. Rights of use', blocks: [{ p: [
        'For the term of the contract the Customer receives a non-exclusive, non-transferable right to use ServiceMarket for its own business. The Customer\'s content remains the Customer\'s; we use it only as needed to operate the software.',
      ] }] },
      { id: 'liability', heading: '10. Warranty and liability', blocks: [
        { p: ['We are liable without limitation for intent and gross negligence and for personal injury. We are not liable for slight negligence, to the extent permitted by law.'] },
        { p: ['Liability for lost profit, indirect and consequential damage is excluded except in cases of intent. Otherwise liability per incident is limited to ', { todo: 'Haftungshöchstbetrag — to be decided' }, '.'] },
        { p: ['For loss of data we are liable only to the extent the loss would also have occurred had the Customer backed up its data regularly (export).'] },
      ] },
      { id: 'term', heading: '11. Term, termination and data export', blocks: [{ ul: [
        ['The contract runs for an indefinite period. Either side may terminate it at any time with effect from the end of a calendar month; the Customer also by deleting its account.'],
        ['The right to terminate for good cause is unaffected.'],
        ['The Customer can export its data before the contract ends. After the contract ends we delete the data in accordance with the AVV. The Customer meets its own statutory retention duties for its documents by exporting them.'],
      ] }] },
      { id: 'changes', heading: '12. Changes to these Terms', blocks: [{ p: [
        'We notify the Customer of changes to these Terms in writing at least one month before they take effect. If the Customer does not object before then, the changes are deemed accepted; the notice will point this out. If the Customer objects, either side may terminate the contract with effect from that date.',
      ] }] },
      { id: 'final', heading: '13. Final provisions', blocks: [{ ul: [
        ['Austrian law applies, excluding the UN Convention on Contracts for the International Sale of Goods and the conflict-of-law rules.'],
        ['Place of jurisdiction is the competent court at ServiceMarket\'s seat: ', { todo: 'Gericht — to be filled' }, '.'],
        ['If a provision is invalid, the rest of the contract remains in force.'],
        ['Contact: ', { a: MAIL, href: `mailto:${MAIL}` }],
      ] }] },
    ],
  },
};

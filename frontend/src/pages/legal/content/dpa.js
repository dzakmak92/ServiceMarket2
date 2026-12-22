/**
 * Vereinbarung zur Auftragsverarbeitung (AVV, Art. 28 DSGVO), German and
 * English.
 *
 * Pros store their own clients' names, addresses, quotes, invoices, photos
 * and signatures in ServiceMarket, which makes ServiceMarket their processor.
 * There was no AVV at all. It is concluded together with the AGB (§ 6 there).
 *
 * The technical measures listed are the ones the code actually implements;
 * anything that depends on the hosting set-up is a `todo` for the operator to
 * confirm rather than a claim. Status: DRAFT, pending review by counsel.
 */
const MAIL = 'contact@servicemarket.at';

export const DPA = {
  de: {
    title: 'Vereinbarung zur Auftragsverarbeitung (AVV)',
    intro: [
      { lead: [
        'Diese Vereinbarung gilt zwischen dem Betrieb, der ServiceMarket nutzt ("Verantwortlicher"), und ServiceMarket ("Auftragsverarbeiter"). Sie ist Bestandteil der ',
        { a: 'AGB', href: '/terms' }, ' und wird mit ihnen abgeschlossen.',
      ] },
      { note: ['Status: Entwurf, anwaltliche Prüfung ausständig.'] },
    ],
    sections: [
      { id: 'subject', heading: '1. Gegenstand und Dauer', blocks: [{ p: [
        'Der Auftragsverarbeiter verarbeitet personenbezogene Daten im Auftrag des Verantwortlichen, soweit dieser sie in ServiceMarket erfasst. Die Vereinbarung gilt für die Dauer des Nutzungsvertrags und darüber hinaus, solange der Auftragsverarbeiter noch Daten des Verantwortlichen verarbeitet.',
      ] }] },
      { id: 'nature', heading: '2. Art, Zweck, Daten und Betroffene', blocks: [{ ul: [
        [{ b: 'Zweck: ' }, 'Bereitstellung der Software – Kalkulation, Angebote, Aufträge und Projekte, Rechnungen, Kundenportal.'],
        [{ b: 'Art: ' }, 'Speichern, Anzeigen, Übermitteln an vom Verantwortlichen bestimmte Empfänger (z. B. per Portal-Link), Erzeugen von Belegen, Löschen.'],
        [{ b: 'Datenarten: ' }, 'Namen, Anschriften, E-Mail-Adressen, Telefonnummern, Auftrags- und Leistungsdaten, Angebots- und Rechnungsdaten, Zahlungsinformationen, Fotos, Unterschriften, Notizen.'],
        [{ b: 'Betroffene: ' }, 'Kunden und Interessenten des Verantwortlichen sowie deren Ansprechpartner, Mitarbeiter und Auftragnehmer des Verantwortlichen.'],
      ] }] },
      { id: 'instructions', heading: '3. Weisungen', blocks: [{ p: [
        'Der Auftragsverarbeiter verarbeitet die Daten nur auf dokumentierte Weisung des Verantwortlichen. Als Weisung gelten der Nutzungsvertrag und die Bedienung der Software durch den Verantwortlichen. Hält der Auftragsverarbeiter eine Weisung für rechtswidrig, weist er den Verantwortlichen unverzüglich darauf hin.',
      ] }] },
      { id: 'confidentiality', heading: '4. Vertraulichkeit', blocks: [{ p: [
        'Personen, die beim Auftragsverarbeiter Zugang zu den Daten haben, sind zur Vertraulichkeit verpflichtet (§ 6 DSG).',
      ] }] },
      { id: 'toms', heading: '5. Technische und organisatorische Maßnahmen (Art. 32 DSGVO)', blocks: [{ ul: [
        ['Übertragung ausschließlich verschlüsselt (HTTPS/TLS).'],
        ['Passwörter nur als bcrypt-Hash gespeichert.'],
        ['Mandantentrennung: jede Abfrage ist auf den Betrieb beschränkt, dem die Daten gehören.'],
        ['Dateien liegen in nicht öffentlichen Speicherbereichen und werden nur über zeitlich begrenzte, signierte Links ausgeliefert.'],
        ['Portal-Links für Endkunden enthalten ein zufälliges, nicht erratbares Token.'],
        ['Verschlüsselung ruhender Daten, Datensicherung und Wiederherstellung: ', { todo: 'gemäß Hosting-Anbieter — to be confirmed' }, '.'],
        ['Zugriff der Betreiber auf Produktionsdaten: ', { todo: 'Zugriffskonzept — to be confirmed' }, '.'],
      ] }] },
      { id: 'subprocessors', heading: '6. Unterauftragsverarbeiter', blocks: [
        { p: ['Der Verantwortliche genehmigt allgemein den Einsatz folgender Unterauftragsverarbeiter:'] },
        { ul: [
          [{ b: 'Supabase' }, ' – Datenbank und Dateispeicher; Standort: ', { todo: 'Region — to be confirmed' }, '.'],
          [{ b: 'Vercel' }, ' – Hosting der Anwendung; Standort: ', { todo: 'Region — to be confirmed' }, '.'],
          [{ b: 'Resend' }, ' – Versand von E-Mails, soweit der Verantwortliche E-Mails über ServiceMarket versendet.'],
        ] },
        { p: ['Über beabsichtigte Änderungen informiert der Auftragsverarbeiter den Verantwortlichen mindestens vier Wochen vorher in Textform. Der Verantwortliche kann aus wichtigem datenschutzrechtlichem Grund widersprechen und, wenn keine Einigung zustande kommt, den Vertrag kündigen. Der Auftragsverarbeiter verpflichtet Unterauftragsverarbeiter vertraglich auf ein gleichwertiges Schutzniveau.'] },
      ] },
      { id: 'support', heading: '7. Unterstützung des Verantwortlichen', blocks: [{ ul: [
        ['Der Auftragsverarbeiter unterstützt den Verantwortlichen bei der Erfüllung von Betroffenenrechten (Art. 15–22 DSGVO), soweit dieser sie nicht selbst über die Software erfüllen kann, und leitet Anfragen Betroffener an ihn weiter.'],
        ['Er unterstützt bei Datenschutz-Folgenabschätzungen und Konsultationen der Aufsichtsbehörde (Art. 35, 36 DSGVO), soweit sie ServiceMarket betreffen.'],
        ['Verletzungen des Schutzes personenbezogener Daten meldet er dem Verantwortlichen unverzüglich, möglichst innerhalb von 48 Stunden nach Kenntnis, mit den Angaben nach Art. 33 Abs. 3 DSGVO, soweit verfügbar.'],
      ] }] },
      { id: 'deletion', heading: '8. Löschung und Rückgabe', blocks: [{ p: [
        'Der Verantwortliche kann seine Daten jederzeit exportieren. Nach Vertragsende löscht der Auftragsverarbeiter die Daten, sofern keine gesetzliche Pflicht zur Aufbewahrung besteht. Die Löschung erfolgt nach Ablauf der in der Datenschutzerklärung genannten Frist, spätestens innerhalb von ', { todo: 'Löschfrist inkl. Backups — to be confirmed' }, '.',
      ] }] },
      { id: 'audits', heading: '9. Nachweise und Kontrollen', blocks: [{ p: [
        'Der Auftragsverarbeiter stellt dem Verantwortlichen die Informationen zur Verfügung, die zum Nachweis der Einhaltung dieser Vereinbarung nötig sind, und ermöglicht Überprüfungen nach angemessener Vorankündigung, während der Geschäftszeiten und ohne Gefährdung der Daten anderer Kunden.',
      ] }] },
      { id: 'final', heading: '10. Schlussbestimmungen', blocks: [{ p: [
        'Die Haftung richtet sich nach Art. 82 DSGVO; im Übrigen gelten die AGB. Bei Widersprüchen geht diese Vereinbarung den AGB vor, soweit es um den Schutz personenbezogener Daten geht. Kontakt: ', { a: MAIL, href: `mailto:${MAIL}` }, '.',
      ] }] },
    ],
  },

  en: {
    title: 'Data Processing Agreement (AVV)',
    intro: [
      { lead: [
        'This agreement applies between the business using ServiceMarket ("Controller") and ServiceMarket ("Processor"). It forms part of the ',
        { a: 'Terms', href: '/terms' }, ' and is concluded with them.',
      ] },
      { note: ['Status: draft, pending review by counsel. Convenience translation; only the German version is binding.'] },
    ],
    sections: [
      { id: 'subject', heading: '1. Subject and duration', blocks: [{ p: [
        'The Processor processes personal data on the Controller\'s behalf to the extent the Controller records it in ServiceMarket. The agreement runs for the term of the service contract and beyond, as long as the Processor still processes the Controller\'s data.',
      ] }] },
      { id: 'nature', heading: '2. Nature, purpose, data and data subjects', blocks: [{ ul: [
        [{ b: 'Purpose: ' }, 'providing the software – calculations, quotes, jobs and projects, invoices, customer portal.'],
        [{ b: 'Nature: ' }, 'storing, displaying, transmitting to recipients chosen by the Controller (e.g. via a portal link), generating documents, deleting.'],
        [{ b: 'Data: ' }, 'names, addresses, email addresses, phone numbers, job and service data, quote and invoice data, payment information, photos, signatures, notes.'],
        [{ b: 'Data subjects: ' }, 'the Controller\'s clients and prospects and their contact persons, the Controller\'s staff and subcontractors.'],
      ] }] },
      { id: 'instructions', heading: '3. Instructions', blocks: [{ p: [
        'The Processor processes the data only on documented instructions from the Controller. The service contract and the Controller\'s use of the software count as instructions. If the Processor considers an instruction unlawful, it informs the Controller without delay.',
      ] }] },
      { id: 'confidentiality', heading: '4. Confidentiality', blocks: [{ p: [
        'Persons at the Processor with access to the data are bound to confidentiality (§ 6 DSG).',
      ] }] },
      { id: 'toms', heading: '5. Technical and organisational measures (Art. 32 GDPR)', blocks: [{ ul: [
        ['Transmission only encrypted (HTTPS/TLS).'],
        ['Passwords stored only as bcrypt hashes.'],
        ['Tenant separation: every query is limited to the business that owns the data.'],
        ['Files are kept in non-public storage and served only through time-limited signed links.'],
        ['Portal links for end clients contain a random, unguessable token.'],
        ['Encryption at rest, backup and restore: ', { todo: 'gemäß Hosting-Anbieter — to be confirmed' }, '.'],
        ['Operator access to production data: ', { todo: 'Zugriffskonzept — to be confirmed' }, '.'],
      ] }] },
      { id: 'subprocessors', heading: '6. Sub-processors', blocks: [
        { p: ['The Controller gives general authorisation for the following sub-processors:'] },
        { ul: [
          [{ b: 'Supabase' }, ' – database and file storage; location: ', { todo: 'Region — to be confirmed' }, '.'],
          [{ b: 'Vercel' }, ' – application hosting; location: ', { todo: 'Region — to be confirmed' }, '.'],
          [{ b: 'Resend' }, ' – sending email, where the Controller sends email through ServiceMarket.'],
        ] },
        { p: ['The Processor informs the Controller in writing at least four weeks before an intended change. The Controller may object on reasonable data-protection grounds and, failing agreement, terminate the contract. The Processor binds sub-processors contractually to an equivalent level of protection.'] },
      ] },
      { id: 'support', heading: '7. Assistance', blocks: [{ ul: [
        ['The Processor assists the Controller with data-subject requests (Art. 15–22 GDPR) where the Controller cannot meet them itself through the software, and forwards requests it receives.'],
        ['It assists with data protection impact assessments and prior consultation (Art. 35, 36 GDPR) as far as they concern ServiceMarket.'],
        ['It notifies the Controller of personal data breaches without undue delay, where possible within 48 hours of becoming aware, with the information under Art. 33(3) GDPR as far as available.'],
      ] }] },
      { id: 'deletion', heading: '8. Deletion and return', blocks: [{ p: [
        'The Controller can export its data at any time. After the contract ends the Processor deletes the data unless the law requires it to be kept. Deletion takes place after the period stated in the Privacy Policy, at the latest within ', { todo: 'Löschfrist inkl. Backups — to be confirmed' }, '.',
      ] }] },
      { id: 'audits', heading: '9. Evidence and audits', blocks: [{ p: [
        'The Processor provides the information needed to demonstrate compliance with this agreement and allows audits on reasonable notice, during business hours and without putting other customers\' data at risk.',
      ] }] },
      { id: 'final', heading: '10. Final provisions', blocks: [{ p: [
        'Liability follows Art. 82 GDPR; otherwise the Terms apply. Where they conflict on the protection of personal data, this agreement prevails. Contact: ', { a: MAIL, href: `mailto:${MAIL}` }, '.',
      ] }] },
    ],
  },
};

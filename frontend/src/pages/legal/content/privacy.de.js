/**
 * Datenschutzerklärung — Deutsch, die verbindliche Fassung.
 *
 * Neu geschrieben für das, was das Produkt ist: Software für Betriebe. Die
 * frühere Fassung beschrieb einen Marktplatz ("Vermittlung passender
 * Betriebe", "Abrechnung von Kontaktentgelten", Stripe) und war als Entwurf
 * markiert. Status: weiterhin ENTWURF, anwaltliche Prüfung ausständig.
 */
import { MAIL, DSB, OPERATOR } from './privacy.en.js';

export const DE = {
  title: 'Datenschutzerklärung',
  intro: [
    { lead: [
      'Diese Datenschutzerklärung erläutert, wie ', { b: OPERATOR },
      ' ("ServiceMarket", "wir") personenbezogene Daten im Zusammenhang mit der Software ServiceMarket unter ',
      { a: 'servicemarket.at', href: 'https://servicemarket.at' },
      ' verarbeitet. Sie richtet sich nach der Datenschutz-Grundverordnung (DSGVO) und dem österreichischen Datenschutzgesetz (DSG).',
    ] },
    { note: ['Status: Entwurf, anwaltliche Prüfung ausständig.'] },
  ],
  sections: [
    { id: 'controller', heading: '1. Verantwortlicher', blocks: [{ p: [
      { b: OPERATOR }, { br: 1 },
      'Inhaber: ', { todo: 'Inhaber-Name — to be filled' }, { br: 1 },
      'Geschäftsanschrift: ', { todo: 'Geschäftsadresse — to be filled' }, { br: 1 },
      'E-Mail: ', { a: MAIL, href: `mailto:${MAIL}` },
    ] }] },
    { id: 'roles', heading: '2. Wer wofür verantwortlich ist', blocks: [
      { p: [{ b: 'Wir als Verantwortlicher: ' }, 'für die Daten der Betriebe, die ServiceMarket nutzen (Konto- und Vertragsdaten), und für Besucher dieser Website.'] },
      { p: [{ b: 'Wir als Auftragsverarbeiter: ' }, 'für die Daten, die ein Betrieb über seine eigenen Kunden, Mitarbeiter und Auftragnehmer erfasst – etwa Namen, Adressen, Angebote, Rechnungen, Fotos und Unterschriften. Verantwortlicher dafür ist der jeweilige Betrieb; wir verarbeiten diese Daten nur nach seinen Weisungen gemäß der ', { a: 'Vereinbarung zur Auftragsverarbeitung', href: '/avv' }, '.'] },
      { p: ['Sind Sie Kunde eines Betriebs und haben Sie zum Beispiel einen Link zu einem Angebot erhalten, wenden Sie sich mit Fragen zu Ihren Daten bitte zuerst an diesen Betrieb. Wir unterstützen ihn bei der Beantwortung.'] },
    ] },
    { id: 'data', heading: '3. Welche Daten wir als Verantwortlicher verarbeiten', blocks: [{ ul: [
      [{ b: 'Kontodaten' }, ' – Name, E-Mail-Adresse, Passwort (nur als bcrypt-Hash gespeichert), Telefonnummer, Sprache, Land. Zweck: Konto und Vertrag. Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO.'],
      [{ b: 'Firmendaten' }, ' – Firmenname, Anschrift, UID-Nummer, Steuernummer, Bankverbindung, Logo. Zweck: Darstellung auf den Belegen des Betriebs. Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO.'],
      [{ b: 'Firmendokumente (freiwillig)' }, ' – Gewerbeschein, Meisterbrief, Versicherungsnachweis. Zweck: Prüfung und Anzeige der zugehörigen Abzeichen. Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO.'],
      [{ b: 'Einwilligungsnachweis' }, ' – Zeitpunkt der Zustimmung zu AGB und Datenschutzerklärung, Version der Texte, IP-Adresse und Browserkennung. Zweck: Nachweis. Rechtsgrundlage: Art. 6 Abs. 1 lit. c und f DSGVO.'],
      [{ b: 'Technische Zugriffsdaten' }, ' – IP-Adresse, Zeitpunkt, aufgerufene Adresse, Browserkennung. Zweck: Betrieb und Sicherheit. Rechtsgrundlage: Art. 6 Abs. 1 lit. f DSGVO. Speicherdauer: ', { todo: 'Speicherdauer der Server-Logs — to be confirmed' }, '.'],
    ] }] },
    { id: 'recipients', heading: '4. Dienstleister und Empfänger', blocks: [
      { p: ['Wir setzen folgende Dienstleister als Auftragsverarbeiter ein:'] },
      { ul: [
        [{ b: 'Supabase' }, ' – Datenbank und Dateispeicher. Serverstandort: ', { todo: 'Region — to be confirmed' }, '.'],
        [{ b: 'Vercel' }, ' – Hosting der Anwendung. Serverstandort: ', { todo: 'Region — to be confirmed' }, '.'],
        [{ b: 'Resend' }, ' – Versand von System-E-Mails (z. B. Passwort zurücksetzen).'],
        [{ b: 'Cloudflare (Turnstile)' }, ' – Schutz der Registrierung vor automatisierten Anmeldungen.'],
      ] },
      { p: ['Soweit Daten dabei in Länder außerhalb des EWR übermittelt werden, geschieht das auf Grundlage von ', { todo: 'Angemessenheitsbeschluss (EU-US Data Privacy Framework) bzw. Standardvertragsklauseln je Anbieter — to be confirmed' }, '.'] },
      { p: ['Für Wettervorhersagen zum Einsatzort wird nur ein Ort bzw. Koordinaten an Open-Meteo übermittelt, kein Name. Kartenansichten laden Kartenkacheln von OpenStreetMap; dabei wird Ihre IP-Adresse an die OpenStreetMap Foundation übermittelt.'] },
      { p: ['Schriftarten werden von unserem eigenen Server ausgeliefert; es werden keine Anfragen an Google gestellt.'] },
    ] },
    { id: 'cookies', heading: '5. Cookies und Analyse', blocks: [{ p: [
      'Wir verwenden nur technisch notwendige Cookies, um Sie angemeldet zu halten, und speichern Ihre Spracheinstellung im Browser. Analyse- oder Marketingdienste setzen wir derzeit nicht ein. Sollte sich das ändern, geschieht es nur mit Ihrer Einwilligung (Art. 6 Abs. 1 lit. a DSGVO), die Sie jederzeit über "Cookie-Einstellungen" im Fußbereich widerrufen können.',
    ] }] },
    { id: 'retention', heading: '6. Speicherdauer', blocks: [{ ul: [
      ['Kontodaten speichern wir für die Dauer des Vertrags. Nach einer Kontolöschung gilt eine Frist von sieben Tagen, in der die Löschung rückgängig gemacht werden kann; danach werden die Daten gelöscht.'],
      ['Daten, die wir aus steuer- oder unternehmensrechtlichen Gründen aufbewahren müssen (z. B. unsere eigenen Rechnungen an Betriebe, § 132 BAO: sieben Jahre), werden bis zum Ablauf dieser Frist gesperrt aufbewahrt.'],
      ['Die Aufbewahrung der Belege, die ein Betrieb mit ServiceMarket erstellt, obliegt dem Betrieb (siehe AGB und AVV).'],
    ] }] },
    { id: 'rights', heading: '7. Ihre Rechte', blocks: [
      { p: ['Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung, Datenübertragbarkeit und Widerspruch (Art. 15–21 DSGVO) sowie das Recht, eine Einwilligung jederzeit zu widerrufen. Viele dieser Rechte können Sie direkt unter ', { a: 'Datenrechte', href: '/data-rights' }, ' ausüben, sonst per E-Mail an ', { a: MAIL, href: `mailto:${MAIL}` }, '.'] },
      { p: ['Sie können sich bei der Österreichischen Datenschutzbehörde beschweren: ', { a: 'www.dsb.gv.at', href: DSB }, '.'] },
    ] },
    { id: 'automated', heading: '8. Keine automatisierte Entscheidung', blocks: [{ p: [
      'Wir treffen keine Entscheidungen, die ausschließlich auf automatisierter Verarbeitung beruhen und Ihnen gegenüber rechtliche Wirkung entfalten (Art. 22 DSGVO).',
    ] }] },
  ],
};

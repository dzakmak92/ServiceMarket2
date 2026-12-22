/**
 * Privacy Policy — English convenience translation of privacy.de.js, which
 * is the binding text. Turkish and Spanish readers get this version too (see
 * `pick` in LegalDoc.jsx) until counsel has signed off on the German one.
 *
 * GDPR article references and Austrian statute citations stay as written:
 * they identify a provision, and a translated identifier cannot be looked up.
 */
export const MAIL = 'contact@servicemarket.at';
export const DSB = 'https://www.dsb.gv.at';
export const OPERATOR =
  'Dienstleistungen in der automatischen Datenverarbeitung und Informationstechnik';

export const EN = {
  title: 'Privacy Policy',
  intro: [
    { lead: [
      'This Privacy Policy explains how ', { b: OPERATOR },
      ' ("ServiceMarket", "we") processes personal data in connection with the ServiceMarket software at ',
      { a: 'servicemarket.at', href: 'https://servicemarket.at' },
      '. It follows the General Data Protection Regulation (GDPR) and the Austrian Data Protection Act (DSG).',
    ] },
    { note: ['Status: draft, pending review by counsel. Convenience translation; only the German version is binding.'] },
  ],
  sections: [
    { id: 'controller', heading: '1. Controller', blocks: [{ p: [
      { b: OPERATOR }, { br: 1 },
      'Owner: ', { todo: 'Inhaber-Name — to be filled' }, { br: 1 },
      'Business address: ', { todo: 'Geschäftsadresse — to be filled' }, { br: 1 },
      'Email: ', { a: MAIL, href: `mailto:${MAIL}` },
    ] }] },
    { id: 'roles', heading: '2. Who is responsible for what', blocks: [
      { p: [{ b: 'We as controller: ' }, 'for the data of the businesses that use ServiceMarket (account and contract data) and for visitors to this website.'] },
      { p: [{ b: 'We as processor: ' }, 'for the data a business records about its own clients, staff and subcontractors – such as names, addresses, quotes, invoices, photos and signatures. The business is the controller of that data; we process it only on its instructions under the ', { a: 'Data Processing Agreement', href: '/avv' }, '.'] },
      { p: ['If you are a client of a business and, for example, received a link to a quote, please contact that business first with questions about your data. We help it answer them.'] },
    ] },
    { id: 'data', heading: '3. Data we process as controller', blocks: [{ ul: [
      [{ b: 'Account data' }, ' – name, email address, password (stored only as a bcrypt hash), phone number, language, country. Purpose: account and contract. Legal basis: Art. 6(1)(b) GDPR.'],
      [{ b: 'Company data' }, ' – company name, address, VAT number, tax number, bank details, logo. Purpose: shown on the business\'s documents. Legal basis: Art. 6(1)(b) GDPR.'],
      [{ b: 'Business documents (optional)' }, ' – trade licence, master craftsman certificate, insurance certificate. Purpose: checking them and showing the matching badges. Legal basis: Art. 6(1)(b) GDPR.'],
      [{ b: 'Proof of consent' }, ' – time of accepting the Terms and Privacy Policy, version of the texts, IP address and browser identifier. Purpose: evidence. Legal basis: Art. 6(1)(c) and (f) GDPR.'],
      [{ b: 'Technical access data' }, ' – IP address, time, requested address, browser identifier. Purpose: operation and security. Legal basis: Art. 6(1)(f) GDPR. Retention: ', { todo: 'Speicherdauer der Server-Logs — to be confirmed' }, '.'],
    ] }] },
    { id: 'recipients', heading: '4. Service providers and recipients', blocks: [
      { p: ['We use the following service providers as processors:'] },
      { ul: [
        [{ b: 'Supabase' }, ' – database and file storage. Server location: ', { todo: 'Region — to be confirmed' }, '.'],
        [{ b: 'Vercel' }, ' – application hosting. Server location: ', { todo: 'Region — to be confirmed' }, '.'],
        [{ b: 'Resend' }, ' – sending system emails (e.g. password reset).'],
        [{ b: 'Cloudflare (Turnstile)' }, ' – protecting registration against automated sign-ups.'],
      ] },
      { p: ['Where data is transferred to countries outside the EEA, this is based on ', { todo: 'Angemessenheitsbeschluss (EU-US Data Privacy Framework) bzw. Standardvertragsklauseln je Anbieter — to be confirmed' }, '.'] },
      { p: ['For weather forecasts at a job site only a place or coordinates are sent to Open-Meteo, never a name. Map views load map tiles from OpenStreetMap, which sends your IP address to the OpenStreetMap Foundation.'] },
      { p: ['Fonts are served from our own server; no requests are made to Google.'] },
    ] },
    { id: 'cookies', heading: '5. Cookies and analytics', blocks: [{ p: [
      'We use only technically necessary cookies to keep you signed in, and store your language setting in the browser. We currently use no analytics or marketing services. If that changes, it will only be with your consent (Art. 6(1)(a) GDPR), which you can withdraw at any time via "Cookie settings" in the footer.',
    ] }] },
    { id: 'retention', heading: '6. Retention', blocks: [{ ul: [
      ['We keep account data for the duration of the contract. After an account is deleted there is a seven-day period in which the deletion can be undone; the data is then deleted.'],
      ['Data we must keep for tax or company-law reasons (e.g. our own invoices to businesses, § 132 BAO: seven years) is kept, restricted, until that period ends.'],
      ['Keeping the documents a business creates with ServiceMarket is the business\'s duty (see Terms and AVV).'],
    ] }] },
    { id: 'rights', heading: '7. Your rights', blocks: [
      { p: ['You have the right of access, rectification, erasure, restriction, data portability and objection (Art. 15–21 GDPR), and may withdraw consent at any time. Many of these rights can be exercised directly under ', { a: 'Data rights', href: '/data-rights' }, ', otherwise by email to ', { a: MAIL, href: `mailto:${MAIL}` }, '.'] },
      { p: ['You may lodge a complaint with the Austrian Data Protection Authority: ', { a: 'www.dsb.gv.at', href: DSB }, '.'] },
    ] },
    { id: 'automated', heading: '8. No automated decisions', blocks: [{ p: [
      'We make no decisions based solely on automated processing that have legal effect on you (Art. 22 GDPR).',
    ] }] },
  ],
};

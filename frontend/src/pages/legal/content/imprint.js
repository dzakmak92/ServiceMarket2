/**
 * Imprint / Impressum, in four languages.
 *
 * Disclosure required by § 5 Austrian E-Commerce Act (ECG) and § 25 Austrian
 * Media Act (MedienG). The facts themselves live in `operator.js` and were
 * supplied by the owner; never guess or "improve" one here.
 *
 * Statute names and citations (Gewerbeordnung 1994, § 5 ECG, § 25 MedienG,
 * § 17 ECG) stay in German in every language. They identify documents; a
 * translated citation cannot be looked up.
 */
import { ADDRESS, ADDRESS_EN, AUTHORITY, BUSINESS, CHAMBER, OWNER, TRADE } from './operator';

const MAIL = 'contact@servicemarket.at';
const SITE = 'https://servicemarket.at';
const RIS = 'https://www.ris.bka.gv.at';

export const IMPRINT = {
  en: {
    title: 'Imprint (Impressum)',
    intro: [{ lead: ['Information disclosed in accordance with § 5 Austrian E-Commerce Act (ECG) and § 25 Austrian Media Act (MedienG).'] }],
    sections: [
      { id: 'operator', heading: 'Operator', blocks: [{ p: [
        { b: BUSINESS }, { br: 1 },
        'Operator: ', OWNER, { br: 1 },
        'Business address: ', ADDRESS_EN, { br: 1 },
        'Email: ', { a: MAIL, href: `mailto:${MAIL}` }, { br: 1 },
        'Website: ', { a: SITE, href: SITE }, { br: 1 },
        'Legal form: sole trader, not entered in the commercial register (Firmenbuch)', { br: 1 },
        'Business activity: ', TRADE, { br: 1 },
        'VAT: small business under § 6 (1) no. 27 UStG, no VAT is charged',
      ] }] },
      { id: 'authority', heading: 'Trade authority', blocks: [{ p: [
        AUTHORITY, { br: 1 },
        'Chamber: ', CHAMBER,
      ] }] },
      { id: 'regulations', heading: 'Applicable trade regulations', blocks: [{ p: [
        'Gewerbeordnung 1994 (GewO), available at ', { a: 'www.ris.bka.gv.at', href: RIS }, '.',
      ] }] },
      { id: 'media', heading: 'Disclosure under § 25 MedienG', blocks: [{ p: [
        'Media owner and publisher: ', BUSINESS, ', ', ADDRESS_EN, '.', { br: 1 },
        'General direction: information about the software ServiceMarket and its functions.',
      ] }] },
      { id: 'liability', heading: 'Content liability', blocks: [{ p: [
        'We curate the content on this Platform carefully. Despite all care we cannot guarantee that it is accurate, complete or up to date. Under § 17 ECG we are not obliged to monitor third-party information; obligations to remove or block unlawful information under general law remain unaffected.',
      ] }] },
    ],
  },

  de: {
    title: 'Impressum',
    intro: [{ lead: ['Offenlegung gemäß § 5 E-Commerce-Gesetz (ECG) und § 25 Mediengesetz (MedienG).'] }],
    sections: [
      { id: 'operator', heading: 'Betreiber', blocks: [{ p: [
        { b: BUSINESS }, { br: 1 },
        'Inhaber: ', OWNER, { br: 1 },
        'Geschäftsanschrift: ', ADDRESS, { br: 1 },
        'E-Mail: ', { a: MAIL, href: `mailto:${MAIL}` }, { br: 1 },
        'Website: ', { a: SITE, href: SITE }, { br: 1 },
        'Rechtsform: Einzelunternehmen, nicht im Firmenbuch eingetragen', { br: 1 },
        'Unternehmensgegenstand: ', TRADE, { br: 1 },
        'Umsatzsteuer: Kleinunternehmer gemäß § 6 Abs. 1 Z 27 UStG, es wird keine Umsatzsteuer ausgewiesen',
      ] }] },
      { id: 'authority', heading: 'Gewerbebehörde', blocks: [{ p: [
        AUTHORITY, { br: 1 },
        'Kammerzugehörigkeit: ', CHAMBER,
      ] }] },
      { id: 'regulations', heading: 'Anwendbare Gewerbevorschriften', blocks: [{ p: [
        'Gewerbeordnung 1994 (GewO), abrufbar unter ', { a: 'www.ris.bka.gv.at', href: RIS }, '.',
      ] }] },
      { id: 'media', heading: 'Offenlegung gemäß § 25 MedienG', blocks: [{ p: [
        'Medieninhaber und Herausgeber: ', BUSINESS, ', ', ADDRESS, '.', { br: 1 },
        'Grundlegende Richtung: Information über die Software ServiceMarket und ihre Funktionen.',
      ] }] },
      { id: 'liability', heading: 'Haftung für Inhalte', blocks: [{ p: [
        'Die Inhalte dieser Plattform werden sorgfältig gepflegt. Für Richtigkeit, Vollständigkeit und Aktualität kann trotz aller Sorgfalt keine Gewähr übernommen werden. Nach § 17 ECG sind wir nicht verpflichtet, fremde Informationen zu überwachen; Verpflichtungen zur Entfernung oder Sperrung rechtswidriger Informationen nach den allgemeinen Gesetzen bleiben unberührt.',
      ] }] },
    ],
  },

  tr: {
    title: 'Künye (Impressum)',
    intro: [{ lead: ['Avusturya E-Ticaret Kanunu (ECG) § 5 ve Avusturya Medya Kanunu (MedienG) § 25 uyarınca yapılan bilgilendirme.'] }],
    sections: [
      { id: 'operator', heading: 'İşletmeci', blocks: [{ p: [
        { b: BUSINESS }, { br: 1 },
        'Sahibi: ', OWNER, { br: 1 },
        'İş adresi: ', ADDRESS, { br: 1 },
        'E-posta: ', { a: MAIL, href: `mailto:${MAIL}` }, { br: 1 },
        'Web sitesi: ', { a: SITE, href: SITE }, { br: 1 },
        'Hukuki yapı: şahıs işletmesi, ticaret siciline (Firmenbuch) kayıtlı değil', { br: 1 },
        'Faaliyet konusu: ', TRADE, { br: 1 },
        'KDV: UStG § 6 fıkra 1 no. 27 uyarınca küçük işletme, KDV uygulanmaz',
      ] }] },
      { id: 'authority', heading: 'Ticaret makamı', blocks: [{ p: [
        AUTHORITY, { br: 1 },
        'Oda üyeliği: ', CHAMBER,
      ] }] },
      { id: 'regulations', heading: 'Geçerli ticaret mevzuatı', blocks: [{ p: [
        'Gewerbeordnung 1994 (GewO), şu adresten erişilebilir: ', { a: 'www.ris.bka.gv.at', href: RIS }, '.',
      ] }] },
      { id: 'media', heading: 'MedienG § 25 uyarınca açıklama', blocks: [{ p: [
        'Medya sahibi ve yayıncı: ', BUSINESS, ', ', ADDRESS, '.', { br: 1 },
        'Temel yayın çizgisi: ServiceMarket yazılımı ve işlevleri hakkında bilgi.',
      ] }] },
      { id: 'liability', heading: 'İçerik sorumluluğu', blocks: [{ p: [
        'Bu platformdaki içerikler özenle hazırlanmaktadır. Tüm özene rağmen içeriğin doğruluğu, eksiksizliği ve güncelliği garanti edilemez. ECG § 17 uyarınca üçüncü taraf bilgilerini izleme yükümlülüğümüz yoktur; genel mevzuat uyarınca hukuka aykırı bilgilerin kaldırılması veya engellenmesine ilişkin yükümlülükler saklıdır.',
      ] }] },
    ],
  },

  es: {
    title: 'Aviso legal (Impressum)',
    intro: [{ lead: ['Información facilitada conforme al § 5 de la Ley austriaca de comercio electrónico (ECG) y al § 25 de la Ley austriaca de medios (MedienG).'] }],
    sections: [
      { id: 'operator', heading: 'Titular', blocks: [{ p: [
        { b: BUSINESS }, { br: 1 },
        'Titular: ', OWNER, { br: 1 },
        'Domicilio social: ', ADDRESS, { br: 1 },
        'Correo electrónico: ', { a: MAIL, href: `mailto:${MAIL}` }, { br: 1 },
        'Sitio web: ', { a: SITE, href: SITE }, { br: 1 },
        'Forma jurídica: empresario individual, no inscrito en el registro mercantil (Firmenbuch)', { br: 1 },
        'Objeto de la empresa: ', TRADE, { br: 1 },
        'IVA: pequeña empresa según el § 6, apdo. 1, n.º 27 UStG, no se repercute IVA',
      ] }] },
      { id: 'authority', heading: 'Autoridad competente', blocks: [{ p: [
        AUTHORITY, { br: 1 },
        'Cámara: ', CHAMBER,
      ] }] },
      { id: 'regulations', heading: 'Normativa aplicable', blocks: [{ p: [
        'Gewerbeordnung 1994 (GewO), disponible en ', { a: 'www.ris.bka.gv.at', href: RIS }, '.',
      ] }] },
      { id: 'media', heading: 'Información conforme al § 25 MedienG', blocks: [{ p: [
        'Titular del medio y editor: ', BUSINESS, ', ', ADDRESS, '.', { br: 1 },
        'Línea editorial básica: información sobre el software ServiceMarket y sus funciones.',
      ] }] },
      { id: 'liability', heading: 'Responsabilidad por los contenidos', blocks: [{ p: [
        'Los contenidos de esta plataforma se elaboran con cuidado. Pese a ello, no podemos garantizar su exactitud, integridad ni actualidad. Conforme al § 17 ECG no estamos obligados a supervisar información de terceros; las obligaciones de retirar o bloquear información ilícita conforme a la legislación general no se ven afectadas.',
      ] }] },
    ],
  },
};

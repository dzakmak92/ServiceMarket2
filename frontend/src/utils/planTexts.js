/* The plan cards in English, Turkish and Spanish. The owner catalogue is
   written in German only, so each text is keyed by its German wording, as in
   backend/services/catalogue_i18n.py: once the owner rewords a line it shows
   as written, never a translation of something else.
   planTexts.test.mjs fails when a catalogue line has no entry here. */
const RECHNER_EXCL = {
  en: 'Website calculator for enquiries (only in Solo Plus / Team Plus)',
  tr: 'Web sitesi hesaplayıcısı (yalnızca Solo Plus / Team Plus)',
  es: 'Calculadora web para solicitudes (solo en Solo Plus / Team Plus)',
};

export const PLAN_TEXTS = {
  '1 Monat gratis': { en: '1 month free', tr: '1 ay ücretsiz', es: '1 mes gratis' },
  'pro Monat und Betrieb': { en: 'per month and business', tr: 'işletme başına aylık', es: 'al mes por empresa' },
  'pro Monat': { en: 'per month', tr: 'aylık', es: 'al mes' },
  'endet automatisch, keine Zahlungsdaten nötig': {
    en: 'ends by itself, no payment details needed',
    tr: 'kendiliğinden biter, ödeme bilgisi gerekmez',
    es: 'termina solo, sin datos de pago',
  },
  'monatlich kündbar': { en: 'cancel any month', tr: 'her ay iptal edilebilir', es: 'cancelable cada mes' },
  'monatlich kündbar, Preis 24 Monate fest': {
    en: 'cancel any month, price fixed for 24 months',
    tr: 'her ay iptal edilebilir, fiyat 24 ay sabit',
    es: 'cancelable cada mes, precio fijo durante 24 meses',
  },
  'alles aus „Team“': { en: 'everything in “Team”', tr: '“Team” içindeki her şey', es: 'todo lo de «Team»' },
  'alles aus „Solo“': { en: 'everything in “Solo”', tr: '“Solo” içindeki her şey', es: 'todo lo de «Solo»' },
  'danach Solo oder Team wählen – Daten bleiben erhalten': {
    en: 'then choose Solo or Team – your data stays',
    tr: 'sonra Solo veya Team seçin – verileriniz korunur',
    es: 'después elija Solo o Team; sus datos se conservan',
  },
  'Kalkulation mit dem Katalog des eigenen Gewerks (Aufmaß, eigene Sätze, eigene Pakete)': {
    en: 'Calculation with the catalogue of your own trade (measurements, your own rates, your own packages)',
    tr: 'Kendi mesleğinizin kataloğuyla hesaplama (ölçüm, kendi ücretleriniz, kendi paketleriniz)',
    es: 'Cálculo con el catálogo de su propio oficio (mediciones, tarifas propias, paquetes propios)',
  },
  'Angebote mit Versionen, PDF und Annahme-Link für den Kunden': {
    en: 'Quotes with versions, PDF and an acceptance link for the customer',
    tr: 'Sürümler, PDF ve müşteri için kabul bağlantısıyla teklifler',
    es: 'Presupuestos con versiones, PDF y enlace de aceptación para el cliente',
  },
  'Aufträge mit Bautagebuch, Zeiterfassung, Fotos (vorher, während, nachher) und Material': {
    en: 'Jobs with site diary, time tracking, photos (before, during, after) and material',
    tr: 'Şantiye günlüğü, süre kaydı, fotoğraflar (önce, sırasında, sonra) ve malzemeyle işler',
    es: 'Trabajos con diario de obra, registro de horas, fotos (antes, durante, después) y material',
  },
  'Artikelkataloge vom Großhandel: DATANORM 4/5 oder CSV einlesen, Artikel suchen und mit Preis ins Angebot übernehmen': {
    en: 'Wholesale article catalogues: import DATANORM 4/5 or CSV, search articles and take them into the quote with their price',
    tr: 'Toptancı ürün katalogları: DATANORM 4/5 veya CSV içe aktarma, ürün arama ve fiyatıyla teklife ekleme',
    es: 'Catálogos de artículos del mayorista: importar DATANORM 4/5 o CSV, buscar artículos y pasarlos al presupuesto con su precio',
  },
  'Rechnungen: Abschlag, Schluss, Storno, Zahlungseingänge, GiroCode': {
    en: 'Invoices: progress, final, cancellation, incoming payments, GiroCode',
    tr: 'Faturalar: ara hakediş, kesin fatura, iptal, gelen ödemeler, GiroCode',
    es: 'Facturas: parciales, finales, rectificativas, cobros, GiroCode',
  },
  'Mahnstufen mit fertigen Texten': {
    en: 'Payment reminder levels with ready-made texts',
    tr: 'Hazır metinlerle ihtar kademeleri',
    es: 'Niveles de reclamación de pago con textos preparados',
  },
  'Kundenportal ohne Login (Angebot annehmen, Rechnung abrufen)': {
    en: 'Customer portal without login (accept a quote, get the invoice)',
    tr: 'Girişsiz müşteri portalı (teklif kabul etme, fatura görüntüleme)',
    es: 'Portal del cliente sin inicio de sesión (aceptar presupuestos, consultar facturas)',
  },
  'Kalender Tag/Woche/Monat': { en: 'Calendar by day/week/month', tr: 'Gün/hafta/ay takvimi', es: 'Calendario por día/semana/mes' },
  'Wartungsverträge mit Besuchen, Rechnungsentwürfe je Besuch, Monat oder Quartal; Hinweis auf fällige Wartungen, auf Wunsch Erinnerung per E-Mail an den Kunden': {
    en: 'Maintenance contracts with visits, draft invoices per visit, month or quarter; notice of maintenance that is due, with an e-mail reminder to the customer if you wish',
    tr: 'Ziyaretli bakım sözleşmeleri, ziyaret, ay veya çeyrek başına fatura taslakları; zamanı gelen bakımlar için uyarı, isterseniz müşteriye e-postayla hatırlatma',
    es: 'Contratos de mantenimiento con visitas, borradores de factura por visita, mes o trimestre; aviso de mantenimientos pendientes y, si lo desea, recordatorio por correo al cliente',
  },
  'Bewertungsanfrage an den Kunden nach dem Auftrag, per Klick (nichts geht von selbst hinaus)': {
    en: 'Review request to the customer after the job, with one click (nothing is sent by itself)',
    tr: 'İşten sonra müşteriye tek tıkla değerlendirme isteği (kendiliğinden hiçbir şey gönderilmez)',
    es: 'Solicitud de valoración al cliente tras el trabajo, con un clic (nada se envía solo)',
  },
  'E-Rechnung als XML (XRechnung, EN 16931 CII, ebInterface) und DATEV-Export der Erlöse; für Österreich Dateien für BMD und RZL (noch nicht mit einem echten Import getestet)': {
    en: 'E-invoice as XML (XRechnung, EN 16931 CII, ebInterface) and DATEV export of revenue; for Austria files for BMD and RZL (not yet tested with a real import)',
    tr: 'XML olarak e-fatura (XRechnung, EN 16931 CII, ebInterface) ve gelirlerin DATEV dışa aktarımı; Avusturya için BMD ve RZL dosyaları (henüz gerçek bir içe aktarmayla test edilmedi)',
    es: 'Factura electrónica en XML (XRechnung, EN 16931 CII, ebInterface) y exportación DATEV de los ingresos; para Austria, archivos para BMD y RZL (aún sin probar con una importación real)',
  },
  'Steuer-Übersicht: Zahlen für die USt-Voranmeldung AT/DE, EÜR, Ausgaben mit Belegen, Steuerberater-Zugang zum Lesen': {
    en: 'Tax overview: figures for the advance VAT return AT/DE, EÜR (income statement), expenses with receipts, read-only access for your tax adviser',
    tr: 'Vergi özeti: AT/DE KDV ön beyanı rakamları, EÜR (gelir-gider hesabı), belgeli giderler, mali müşavir için salt okunur erişim',
    es: 'Resumen fiscal: cifras para la declaración periódica de IVA AT/DE, EÜR (ingresos y gastos), gastos con justificantes, acceso de solo lectura para la asesoría',
  },
  'Anfragen von Hand erfassen (Telefon, E-Mail)': {
    en: 'Capture enquiries by hand (phone, e-mail)',
    tr: 'Talepleri elle kaydetme (telefon, e-posta)',
    es: 'Registrar solicitudes a mano (teléfono, correo)',
  },
  'Projekte (Bauzeitplan, Nachträge, Abnahme, Subunternehmer)': {
    en: 'Projects (schedule, change orders, handover, subcontractors)',
    tr: 'Projeler (iş programı, ek işler, teslim, taşeronlar)',
    es: 'Proyectos (plan de obra, trabajos adicionales, entrega, subcontratistas)',
  },
  'eigene Logins für Mitarbeiter (nur in Team / Team Plus)': {
    en: 'separate logins for staff (only in Team / Team Plus)',
    tr: 'çalışanlar için ayrı girişler (yalnızca Team / Team Plus)',
    es: 'accesos propios para empleados (solo en Team / Team Plus)',
  },
  'Anfragen-Rechner auf der Website (nur in Solo Plus / Team Plus)': RECHNER_EXCL,
  'Projekte mit Bauzeitplan, Nachträgen, Abnahme mit Bestätigung des Kunden per Link, Subunternehmer-Link': {
    en: 'Projects with schedule, change orders, handover confirmed by the customer through a link, subcontractor link',
    tr: 'İş programı, ek işler, müşterinin bağlantıyla onayladığı teslim ve taşeron bağlantısıyla projeler',
    es: 'Proyectos con plan de obra, trabajos adicionales, entrega confirmada por el cliente mediante enlace y enlace para subcontratistas',
  },
  'Mitarbeiter: eigene Logins per Einladung, Rollen Büro und Monteur, bis 25 Personen': {
    en: 'Staff: separate logins by invitation, roles office and fitter, up to 25 people',
    tr: 'Çalışanlar: davetle ayrı girişler, büro ve montajcı rolleri, 25 kişiye kadar',
    es: 'Empleados: accesos propios por invitación, roles de oficina y montador, hasta 25 personas',
  },
  'Monteure sehen am Handy nur die eigenen Aufträge und erfassen Zeiten, Fotos und Notizen, auch ohne Empfang': {
    en: 'Fitters see only their own jobs on the phone and record times, photos and notes, even without reception',
    tr: 'Montajcılar telefonda yalnızca kendi işlerini görür; süre, fotoğraf ve notları çekim olmadan da kaydeder',
    es: 'Los montadores ven en el móvil solo sus trabajos y registran horas, fotos y notas, también sin cobertura',
  },
  'Aufträge und Baustellen Personen zuteilen, Stunden je Person mit CSV-Datei': {
    en: 'Assign people to jobs and sites, hours per person as a CSV file',
    tr: 'İşlere ve şantiyelere kişi atama, kişi başına saatler CSV dosyası olarak',
    es: 'Asignar personas a trabajos y obras, horas por persona en archivo CSV',
  },
  'Software „Solo“': { en: 'Software “Solo”', tr: '“Solo” yazılımı', es: 'Software «Solo»' },
  'Software „Team“': { en: 'Software “Team”', tr: '“Team” yazılımı', es: 'Software «Team»' },
  'Website (wie „Website“)': { en: 'Website (as in “Website”)', tr: 'Web sitesi (“Website” paketindeki gibi)', es: 'Sitio web (como en «Website»)' },
  'Anfragen-Rechner auf der Website: Sofort-Preis auf der Website aus dem Katalog des eigenen Gewerks; Anfrageformular, das direkt in „Anfragen“ landet': {
    en: 'Website calculator: instant price on your website from the catalogue of your own trade; enquiry form that goes straight to “Enquiries”',
    tr: 'Web sitesi hesaplayıcısı: kendi mesleğinizin kataloğundan sitenizde anında fiyat; doğrudan “Talepler”e düşen talep formu',
    es: 'Calculadora web: precio al instante en su web con el catálogo de su propio oficio; formulario que llega directamente a «Solicitudes»',
  },
  'Einrichtung gratis': { en: 'Set-up free of charge', tr: 'Kurulum ücretsiz', es: 'Configuración gratis' },
};

export const planText = (text, lang) => PLAN_TEXTS[text]?.[lang] || text;

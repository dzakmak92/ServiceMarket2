/* When the cash-register notice shows: an Austrian business recording cash,
   or a card payment, which § 131b Abs. 1 Z 3 BAO counts as a cash sale when
   it is made on site. The figures in the text (b4t_cash) are from § 131b
   Abs. 1 Z 2 BAO, 15.000 € turnover and 7.500 € cash sales a year:
   https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10003940&Paragraf=131b&FassungVom=2027-01-01
   both net (BMF, Erlass zu Registrierkassen, 3.8.1), and the receipt duty
   without any limit:
   https://www.bmf.gv.at/themen/steuern/fuer-unternehmen/registrierkassen.html */
export const showCashNotice = (country, method) => (
  country === 'AT' && (method === 'cash' || method === 'card'));

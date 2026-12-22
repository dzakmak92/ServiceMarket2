/**
 * node src/utils/leadParse.test.mjs
 *
 * The pasted-lead prefill. The case that started this: a postcode line with
 * the street after the town put the street into the city field.
 */
import { parseLead } from './leadParse.js';

let pass = 0, fail = 0;
const eq = (got, want, msg) => {
  if (got === want) { pass++; console.log('  ok  ', msg); }
  else { fail++; console.log('  FAIL', msg, `(got ${JSON.stringify(got)}, want ${JSON.stringify(want)})`); }
};

let p = parseLead('Auftrag: Bad fliesen\nOrt: 1100 Wien, Favoritenstraße 12\nTel: 0664 1234567');
eq(p.customer.postal_code, '1100', 'PLZ from a labelled line');
eq(p.customer.city, 'Wien', 'town without the street after it');
eq(p.customer.address, 'Favoritenstraße 12', 'street into the address, not the city');
eq(p.title, 'Bad fliesen', 'labelled subject');

p = parseLead('Hallo,\nKüche ausmalen\nHauptstraße 3, 1010 Wien\nmax@example.at');
eq(p.customer.city, 'Wien', 'street before the PLZ: town after it');
eq(p.customer.address, 'Hauptstraße 3', 'street before the PLZ is the address');
eq(p.customer.email, 'max@example.at', 'email');

p = parseLead('Neue Anfrage\n8010 Graz\nAdresse: Herrengasse 7');
eq(p.customer.city, 'Graz', 'plain "PLZ Town" line');
eq(p.customer.address, 'Herrengasse 7', 'labelled address without PLZ kept whole');

p = parseLead('Fenster tauschen\n4020 Linz Landstraße 15/3');
eq(p.customer.city, 'Linz', 'no comma: town is the first word');
eq(p.customer.address, 'Landstraße 15/3', 'and the rest is the street');

p = parseLead('Dach prüfen\n2500 Baden bei Wien');
eq(p.customer.city, 'Baden bei Wien', 'a town of several words stays whole');
eq(p.customer.address, undefined, 'and no street is invented');

console.log(fail ? `\n${fail} FAILED, ${pass} passed` : `\nALL PASS  (${pass} checks)`);
if (fail) process.exit(1);

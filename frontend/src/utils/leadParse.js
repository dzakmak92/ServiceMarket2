/**
 * Rule-based prefill from a pasted lead (MyHammer mail, WhatsApp, SMS).
 * Moved out of LeadCapturePage so it can be tested with plain node:
 *   node src/utils/leadParse.test.mjs
 */

// Austrian PLZ: four digits, first non-zero. Deliberately not a general
// postcode matcher — a loose one grabs house numbers and years.
const PLZ = /\b([1-9]\d{3})\b/;
const EMAIL = /[\w.+-]+@[\w-]+\.[A-Za-z]{2,}/;
// Austrian formats: +43…, 0043…, or a national 0-prefixed number. The
// separators are horizontal whitespace only — \s matches newlines, which made
// this run past the end of the line and swallow the postcode below it.
const PHONE = /(?:\+43|0043|0)[ \t]?\d{2,4}[ \t/-]?\d{3,}[\d \t/-]*/;

// A greeting is not a job title. Without this the first line of any polite
// message becomes the subject.
const SALUTATION = /^(sehr geehrte|hallo|guten (tag|morgen|abend)|liebe[rs]?\b|servus|grüß|hi\b)/i;

// A street, not a town: a street word, or a house number at the end.
const STREET = /(stra(ß|ss)e|str\.|gasse|weg\b|platz|allee|ring\b|zeile|ufer|steig|\s\d+[a-z]?(\/\d+)*\s*$)/i;

/* The line holding the postcode, split into town and street. The town used
   to be "everything after the PLZ", so "1100 Wien, Favoritenstraße 12" put
   the street into the city field. Now the parts are told apart: the town is
   the first part after the PLZ that is not a street, and a street may stand
   before the PLZ ("Hauptstraße 3, 1010 Wien") or after it. */
function splitPlzLine(line, code) {
  const text = line.replace(/^[\wäöüÄÖÜß .-]{2,25}\s*[:：]\s*/, '');
  const i = text.indexOf(code);
  if (i < 0) return { city: '', street: '' };
  const before = text.slice(0, i).replace(/[,;\s]+$/, '').trim();
  const parts = text.slice(i + code.length).split(/[,;]/).map((x) => x.trim()).filter(Boolean);
  let city = '';
  const streets = [];
  for (const part of parts) {
    if (!city && !STREET.test(part)) city = part;
    else if (STREET.test(part)) streets.push(part);
  }
  // "1010 Wien Hauptstraße 5" without a comma: the town is the first word.
  if (!city && parts[0]) {
    const m = parts[0].match(/^([A-ZÄÖÜ][\wäöüß.-]+(?: (?:an der|am|im|bei) [\wäöüß.-]+)?)\s+(.+)$/);
    if (m && STREET.test(m[2])) { city = m[1]; streets.unshift(m[2]); }
  }
  if (before && STREET.test(before)) streets.unshift(before);
  return {
    city: city && city.length < 40 ? city : '',
    street: streets[0] || '',
  };
}

/**
 * Parse a pasted lead into a prefill.
 *
 * Rule-based on purpose. This runs on text a tradesperson pastes out of a
 * marketplace notification or a WhatsApp message, and it is a *prefill* —
 * every field stays editable and nothing is submitted without being seen.
 * A confidently-wrong extraction that is silently accepted is worse than no
 * extraction at all, so anything not recognised is simply left blank.
 */
export function parseLead(text) {
  const out = { customer: {} };
  const raw = (text || '').replace(/\r/g, '');
  if (!raw.trim()) return out;

  const email = raw.match(EMAIL);
  if (email) out.customer.email = email[0].toLowerCase();

  const phone = raw.match(PHONE);
  if (phone) out.customer.phone = phone[0].replace(/\s+/g, ' ').trim();

  const plz = raw.match(PLZ);
  let streetNearPlz = '';
  if (plz) {
    out.customer.postal_code = plz[1];
    const { city, street } = splitPlzLine(
      raw.split('\n').find((l) => l.includes(plz[1])) || '', plz[1]);
    if (city) out.customer.city = city;
    streetNearPlz = street;
  }

  const lines = raw.split('\n').map((l) => l.trim()).filter(Boolean);

  // Explicit "Label: value" pairs win over positional guessing.
  const labelled = (labels) => {
    for (const l of lines) {
      const m = l.match(/^([\wäöüÄÖÜß .-]{2,25})\s*[:：]\s*(.+)$/);
      if (m && labels.some((lb) => m[1].toLowerCase().includes(lb))) return m[2].trim();
    }
    return '';
  };

  const name = labelled(['name', 'kunde', 'auftraggeber', 'kontakt']);
  if (name) out.customer.name = name;

  const subject = labelled(['betreff', 'auftrag', 'projekt', 'leistung', 'titel']);
  if (subject) out.title = subject;
  else {
    // Otherwise the first line that is not contact detail reads as the subject.
    const first = lines.find(
      (l) => !EMAIL.test(l) && !PHONE.test(l) && !PLZ.test(l)
             && !SALUTATION.test(l) && l.length > 5 && l.length < 120
    );
    if (first) out.title = first;
  }

  // A labelled address often carries the postcode and town as well
  // ("Ort: 1100 Wien, Favoritenstraße 12"); only the street belongs here.
  const addr = labelled(['adresse', 'anschrift', 'strasse', 'straße', 'ort']);
  const street = addr && plz && addr.includes(plz[1])
    ? splitPlzLine(addr, plz[1]).street : addr;
  if (street || streetNearPlz) out.customer.address = street || streetNearPlz;

  out.description = raw.trim();
  return out;
}


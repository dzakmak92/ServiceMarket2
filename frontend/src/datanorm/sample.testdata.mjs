/* Generated SAMPLE catalogues for the tests ("MUSTER"). No real wholesaler,
   no real article, no real price. */

const WORDS = ['Kupferrohr', 'Winkel', 'Muffe', 'Schraube', 'Kabel', 'Dose', 'Schalter', 'Dübel', 'Ventil', 'Farbe'];
export const sampleNo = (i) => `MU${String(i).padStart(6, '0')}`;

export function header4(date = '040127', currency = 'EUR') {
  const line = `V ${date}${'MUSTERDATEN GENERIERT'.padEnd(40)}${''.padEnd(40)}${''.padEnd(35)}04${currency}`;
  if (line.length !== 128) throw new Error(`header ${line.length}`);
  return line;
}

/** One article file of version 4 with n articles, as text. */
export function sample4(n) {
  const out = [header4()];
  for (let i = 1; i <= n; i += 1) {
    const no = sampleNo(i); const long = i % 4 === 0;
    out.push(`A;N;${no};${long ? 4 : 0};Muster ${WORDS[i % 10]} ${i % 97} mm;Ausführung ${i % 13};1;${i % 5 ? 0 : 2};${i % 3 ? 'Stk' : 'm'};${100 + (i % 9000)};G${i % 200};${i % 40};${long ? `T${i}` : ''};`);
    out.push(`B;N;${no};M${i % 1000};T-${i};;0;99${String(i).padStart(11, '0')};;${i % 40};0;1;;;`);
    if (long) out.push(`T;N;T${i};;1;;Generierter Langtext eines Musterartikels, Zeile eins.;2;;Zeile zwei für Größe ${i % 50}.;`);
  }
  return `${out.join('\r\n')}\r\n\u001a`;
}

/** The same kind of file in version 5. */
export function sample5(n) {
  const out = ['V;050;A;20270104;EUR;MUSTERDATEN;GENERIERT;;;'];
  for (let i = 1; i <= n; i += 1) {
    out.push(`A;N;${sampleNo(i)};Muster ${WORDS[i % 10]};Ausführung ${i % 13};PCE;1;1;${100 + i};G${i % 200};H1;W1;M${i};;;MU;T-${i};;99${String(i).padStart(11, '0')};;1;;0;;;;;;;`);
  }
  out.push(`E;${n};MUSTER;`);
  return `${out.join('\r\n')}\r\n`;
}

const HIGH = {
  cp850: { ä: 0x84, ö: 0x94, ü: 0x81, Ä: 0x8e, Ö: 0x99, Ü: 0x9a, ß: 0xe1, '²': 0xfd, Ø: 0x9d },
  cp437: { ä: 0x84, ö: 0x94, ü: 0x81, Ä: 0x8e, Ö: 0x99, Ü: 0x9a, ß: 0xe1, '²': 0xfd },
};
/** Text as the bytes of an old codepage. */
export function encode(text, enc) {
  if (enc === 'utf-8') return new TextEncoder().encode(text);
  const out = new Uint8Array(text.length);
  for (let i = 0; i < text.length; i += 1) {
    const c = text.charCodeAt(i);
    out[i] = c < 128 ? c : enc === 'iso-8859-1' ? c : HIGH[enc][text[i]];
  }
  return out;
}

/** A File as the picker gives it, as far as the reader uses it. */
export function sampleFile(name, bytes) {
  const b = typeof bytes === 'string' ? encode(bytes, 'cp850') : bytes;
  return {
    name, size: b.length,
    arrayBuffer: async () => b.slice().buffer,
    slice: (x, y) => ({ arrayBuffer: async () => b.slice(x, y).buffer }),
  };
}

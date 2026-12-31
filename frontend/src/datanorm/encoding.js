/**
 * Reading the bytes of a catalogue file.
 *
 * DATANORM is a DOS format: its files are written in codepage 850, many in
 * 437, newer ones in ISO-8859-1 or UTF-8, and no file says which. The browser
 * decodes the last two; for the DOS codepages the upper half is here.
 *
 * `detectEncoding` decides from the bytes, the screen lets the person choose
 * another one, because a guess about an umlaut is a guess.
 */

const HIGH = {
  cp850: 'ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜø£Ø×ƒáíóúñÑªº¿®¬½¼¡«»░▒▓│┤ÁÂÀ©╣║╗╝¢¥┐└┴┬├─┼ãÃ╚╔╩╦╠═╬¤ðÐÊËÈıÍÎÏ┘┌█▄¦Ì▀ÓßÔÒõÕµþÞÚÛÙýÝ¯´\u00ad±‗¾¶§÷¸°¨·¹³²■\u00a0',
  cp437: 'ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜ¢£¥₧ƒáíóúñÑªº¿⌐¬½¼¡«»░▒▓│┤╡╢╖╕╣║╗╝╜╛┐└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀αßΓπΣσµτΦΘΩδ∞φε∩≡±≥≤⌠⌡÷≈°∙·√ⁿ²■\u00a0',
};

export const ENCODINGS = ['cp850', 'cp437', 'iso-8859-1', 'utf-8'];

/* Letters German, Austrian and neighbouring catalogues really use. */
const LETTERS = new Set('äöüÄÖÜßéèêàáâçñóôíúøØåÅæÆ²³°µ½¼±®'.split(''));
const UMLAUT = new Set('äöüÄÖÜß'.split(''));

const table = (enc) => (enc === 'iso-8859-1' ? null : HIGH[enc]);

/** A decoder with `decode(bytes, last)`; `last` false keeps an unfinished
 *  character for the next piece (UTF-8 only). */
export function makeDecoder(enc) {
  const high = table(enc);
  if (!high) {
    // The browser reads "iso-8859-1" as windows-1252, which is the same for
    // every letter and adds the typographic signs.
    const td = new TextDecoder(enc === 'utf-8' ? 'utf-8' : 'windows-1252');
    return { decode: (bytes, last = true) => td.decode(bytes, { stream: !last }) };
  }
  const map = Array.from({ length: 256 }, (_, i) => (i < 128 ? i : high.charCodeAt(i - 128)));
  return {
    decode(bytes) {
      const parts = [];
      for (let i = 0; i < bytes.length; i += 8192) {
        const part = bytes.subarray(i, i + 8192);
        const codes = new Uint16Array(part.length);
        for (let j = 0; j < part.length; j += 1) codes[j] = map[part[j]];
        parts.push(String.fromCharCode.apply(null, codes));
      }
      return parts.join('');
    },
  };
}

function validUtf8(bytes) {
  let end = bytes.length;
  // A sample may stop in the middle of a character: leave the tail out.
  for (let i = 0; i < 3 && end > 0 && bytes[end - 1] >= 0x80; i += 1) end -= 1;
  try {
    new TextDecoder('utf-8', { fatal: true }).decode(bytes.subarray(0, end));
    return true;
  } catch { return false; }
}

/** The most likely encoding of a file, from its bytes. */
export function detectEncoding(bytes) {
  if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) return 'utf-8';
  const high = [];
  for (let i = 0; i < bytes.length && high.length < 20000; i += 1) {
    if (bytes[i] >= 0x80) high.push(bytes[i]);
  }
  if (!high.length) return 'cp850';
  if (validUtf8(bytes)) return 'utf-8';
  const score = (enc) => {
    const text = makeDecoder(enc).decode(Uint8Array.from(high));
    let n = 0;
    for (const ch of text) {
      if (UMLAUT.has(ch)) n += 3;
      else if (LETTERS.has(ch)) n += 1;
      else n -= 2;
    }
    return n;
  };
  // In this order: 850 is the format's own codepage and wins a tie.
  return ['cp850', 'cp437', 'iso-8859-1'].reduce(
    (best, enc) => (score(enc) > score(best) ? enc : best), 'cp850');
}

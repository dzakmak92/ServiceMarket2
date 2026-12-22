/**
 * A phone number as dialled from abroad, read with the country it belongs to.
 *
 * Mirrors backend/services/phone.py. WhatsApp links need the full
 * international number, and this used to be built by replacing a leading 0
 * with 43 — so "0151 2345678", a German mobile, became wa.me/431512345678 and
 * the quote went to a stranger in Austria (or nowhere). "00" is now read as
 * the international prefix it is, and the trunk 0 is replaced by the
 * customer's own country code.
 */
const CALLING_CODE = {
  AT: '43', DE: '49', IT: '39', CH: '41', LI: '423', SI: '386', HU: '36', SK: '421',
  CZ: '420', PL: '48', HR: '385', NL: '31', BE: '32', LU: '352', FR: '33', ES: '34',
  PT: '351', DK: '45', SE: '46', FI: '358', IE: '353', EE: '372', LV: '371', LT: '370',
  RO: '40', BG: '359', GR: '30', CY: '357', MT: '356',
};
const KEEP_LEADING_ZERO = new Set(['IT']);
const NO_TRUNK = new Set(['DK', 'LU', 'MT', 'CY', 'GR', 'ES', 'PT', 'PL', 'EE', 'LV', 'NO']);

/** Digits without the "+", or null when it cannot be a phone number. */
export function e164Digits(raw, country = 'AT') {
  if (!raw) return null;
  // "+43 (0) 664 …": the bracketed trunk 0 is not dialled after the code.
  const s = String(raw).replace(/\(\s*0\s*\)/g, '').trim();
  const plus = s.startsWith('+');
  const digits = s.replace(/\D/g, '');
  if (digits.length < 6) return null;
  if (plus) return digits;
  if (digits.startsWith('00')) return digits.slice(2);
  const c = String(country || 'AT').toUpperCase();
  const code = CALLING_CODE[c];
  if (!code) return digits;
  if (digits.startsWith('0')) {
    if (KEEP_LEADING_ZERO.has(c) || NO_TRUNK.has(c)) return code + digits;
    return code + digits.replace(/^0+/, '');
  }
  if (NO_TRUNK.has(c) || KEEP_LEADING_ZERO.has(c)) return code + digits;
  if (digits.startsWith(code) && digits.length >= code.length + 8) return digits;
  return code + digits;
}

/** wa.me link: to the number when there is one, otherwise WhatsApp asks for
 *  the contact itself rather than being sent to a wrong one. */
export function waLink(phone, country, text) {
  const n = e164Digits(phone, country);
  return `https://wa.me/${n || ''}?text=${encodeURIComponent(text || '')}`;
}

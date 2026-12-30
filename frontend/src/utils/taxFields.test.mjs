// node --test utils/taxFields.test.mjs — the onboarding tax fields
import test from 'node:test';
import assert from 'node:assert/strict';
import { isValidIban, normalizeIban } from './ibanBicLookup.js';
import { isVatIdShapeOk, normalizeVatId } from './vatId.js';

test('isValidIban never throws on pasted forms (it runs during render)', () => {
  for (const raw of ['AT61-1904-3002-3457-3201', 'IBAN: AT61 1904 3002 3457 3201',
    'AT61 1904 3002 3457 3201.', 'AT61.1904.3002.3457.3201', 'AT61/1904/3002/3457/3201',
    'ÄT61 1904 3002 3457 3201', '', '   ']) {
    assert.doesNotThrow(() => isValidIban(raw), raw);
  }
});

test('hyphens and spaces are dropped as on the server; other characters are refused', () => {
  assert.equal(normalizeIban(' at61-1904 3002-3457-3201 '), 'AT611904300234573201');
  assert.equal(isValidIban('AT61-1904-3002-3457-3201'), true);
  assert.equal(isValidIban('AT61 1904 3002 3457 3201'), true);
  assert.equal(isValidIban('IBAN: AT61 1904 3002 3457 3201'), false);
  assert.equal(isValidIban('AT61 1904 3002 3457 3201.'), false);
  assert.equal(isValidIban('AT61 1904 3002 3457 3202'), false);
  assert.equal(isValidIban('DE89 3704 0044 0532 0130 00'), true);
});

test('VAT ID shape follows clean_vat_id', () => {
  assert.equal(isVatIdShapeOk(''), true);
  assert.equal(isVatIdShapeOk('ATU12345678'), true);
  assert.equal(isVatIdShapeOk('atu 123.456-78'), true);
  assert.equal(isVatIdShapeOk('DE123456789'), true);
  assert.equal(normalizeVatId('atu 123.456-78'), 'ATU12345678');
  assert.equal(isVatIdShapeOk('U12345678'), false);
  assert.equal(isVatIdShapeOk('12/345/67890'), false);
  assert.equal(isVatIdShapeOk('12 345/6789'), false);
  assert.equal(isVatIdShapeOk('ATU1234567890123'), false);
});

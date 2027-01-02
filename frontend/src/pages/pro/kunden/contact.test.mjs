/* node src/pages/pro/kunden/contact.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { addressLine, mapsHref, plzMode } from './contact.js';

test('address line and route', () => {
  assert.equal(addressLine({ address: 'Parkweg 3', postal_code: '4040', city: 'Linz' }), 'Parkweg 3, 4040 Linz');
  assert.equal(addressLine({ city: 'Linz' }), 'Linz');
  assert.equal(mapsHref({}), undefined);
  assert.ok(mapsHref({ address: 'Parkweg 3', city: 'Linz' }).endsWith('query=Parkweg%203%20Linz'));
});

test('number pad for the postcode, except where it has letters', () => {
  assert.equal(plzMode('AT'), 'numeric');
  assert.equal(plzMode(undefined), 'numeric');
  assert.equal(plzMode('NL'), 'text');
});

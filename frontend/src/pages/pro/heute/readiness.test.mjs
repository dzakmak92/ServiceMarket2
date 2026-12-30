/* node src/pages/pro/heute/readiness.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import { cardRows, itemLabel } from './readiness.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

ok('nothing to draw before the answer arrives', () => {
  assert.deepEqual(cardRows(null), []);
  assert.deepEqual(cardRows({}), []);
});

ok('a ready business has no card, even without a logo', () => {
  assert.deepEqual(cardRows({ ready: true, missing: [{ key: 'logo', optional: true, to: '/x' }] }), []);
});

ok('only missing items, required first, logo marked optional', () => {
  const rows = cardRows({
    ready: false,
    missing: [
      { key: 'logo', optional: true, to: '/settings?tab=invoice_details' },
      { key: 'tax_status', optional: false, to: '/settings?tab=invoice_details' },
      { key: 'licence', optional: false, status: 'missing', to: '/settings?tab=services_areas' },
    ],
  });
  assert.deepEqual(rows.map((r) => r.key), ['tax_status', 'licence', 'logo']);
  assert.equal(rows[2].optional, true);
  assert.equal(rows[1].to, '/settings?tab=services_areas');
});

ok('a Gewerbeschein under review says so', () => {
  assert.equal(itemLabel({ key: 'licence', status: 'pending' }), 'w1s_item_licence_pending');
  assert.equal(itemLabel({ key: 'licence', status: 'rejected' }), 'w1s_item_licence');
  const [row] = cardRows({ ready: false, missing: [{ key: 'licence', status: 'pending', to: '/s' }] });
  assert.equal(row.waiting, true);
});

console.log(`${n} passed`);

import test from 'node:test';
import assert from 'node:assert/strict';
import t from '../translations/index.js';

/* English copied into the Turkish and Spanish blocks as a stand-in looks
   translated to every check that only asks whether the key is there. */
test('the screens of a business are not English in Turkish and Spanish', () => {
  const screens = /^(rse|rsc|rsw|rsq|rsk|rsr|rch|anf|notfound|home|ov|qv|send_sheet)_/;
  const same = ['tr', 'es'].map((l) => [l, Object.keys(t.en).filter((k) => screens.test(k)
    && /\b[a-z]{2,} [a-z]{2,}\b/i.test(t.en[k].replace(/\{\w+\}/g, '')) && (t[l][k] ?? t.en[k]) === t.en[k])]);
  assert.deepEqual(same, [['tr', []], ['es', []]]);
});
